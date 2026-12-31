"""Artikel aus der Community (submissions.py, richtext.py): schreiben,
einreichen, zurueckziehen, pruefen, veroeffentlichen, ablehnen,
Korrespondenz und E-Mail-Benachrichtigungen."""

import csv
import io
import re
import zipfile

from cms import manual
from cms import richtext
from conftest import (
    configure_smtp, create_article, create_member, create_user, flashes, get, image_bytes, login,
    uploaded_files,
)
from cms.models import (
    db, Article, ArticleMessage, User,
    STATUS_DRAFT, STATUS_PUBLISHED, STATUS_REJECTED, STATUS_SUBMITTED,
)

ARTICLE_FORM = {"title": "Spielen im Team", "description": "Ein Erfahrungsbericht",
                "body": "Erster Absatz ## Rest des Textes"}


def messages(app, article_id):
    with app.app_context():
        items = ArticleMessage.query.filter_by(article_id=article_id).order_by(ArticleMessage.id).all()
        return [(m.kind, m.sender_name, m.text) for m in items]


def only_article(app):
    with app.app_context():
        [item] = Article.query.all()
        db.session.expunge(item)
        return item


def community_article(app, member_id, status=STATUS_SUBMITTED, **fields):
    return create_article(app, member_id, status=status, title="Community-Artikel",
                          body="Text aus der Community", **fields)


def add_admin_with_email(app, email="redaktion@example.org", **kwargs):
    return create_user(app, username="redaktion", email=email, **kwargs)


# ---------------------------------------------------------------------------
# richtext.clean
# ---------------------------------------------------------------------------

def test_clean_keeps_allowed_formatting():
    text = "<strong>fett</strong>, <em>kursiv</em>, <u>u</u>\n<ul><li>a</li></ul><blockquote>z</blockquote>"
    assert richtext.clean(text) == text


def test_clean_removes_scripts_attributes_and_unknown_tags():
    assert richtext.clean('<p onclick="x()">a</p><script>alert(1)</script><img src=x onerror=y>b') == "ab"
    assert richtext.clean('<strong style="color:red">x</strong>') == "<strong>x</strong>"
    assert richtext.clean("<style>body{}</style>Text") == "Text"


def test_clean_links():
    assert richtext.clean('<a href="https://example.org" onclick="x">L</a>') == \
        '<a href="https://example.org" target="_blank" rel="noopener nofollow">L</a>'
    assert richtext.clean('<a href="javascript:alert(1)">L</a>') == "L"
    assert richtext.clean('<a href="mailto:a@b.de">M</a>').startswith('<a href="mailto:a@b.de"')


def test_clean_escapes_text_and_closes_tags():
    assert richtext.clean("a < b & c ## d") == "a &lt; b &amp; c ## d"
    assert richtext.clean("<strong>offen") == "<strong>offen</strong>"
    assert richtext.clean("<em><strong>x</em></strong>") == "<em><strong>x</strong></em>"
    assert richtext.clean("") == "" and richtext.clean(None) == ""
    assert richtext.clean("Zeile<br/>zwei<br>") == "Zeile<br>zwei<br>"


# ---------------------------------------------------------------------------
# Zugriff
# ---------------------------------------------------------------------------

def test_member_pages_require_member(client, admin_client):
    assert client.get("/account/articles").status_code == 302
    assert admin_client.get("/account/articles").status_code == 403
    assert admin_client.get("/account/articles/new").status_code == 403
    assert admin_client.get("/account/help").status_code == 403


def test_admin_pages_require_admin(client, member_client):
    assert client.get("/admin/submissions").status_code == 302
    assert member_client.get("/admin/submissions").status_code == 403


def test_member_sees_only_own_articles(app, member_client):
    other = create_member(app, email="andere@example.org")
    article_id = community_article(app, other, status=STATUS_DRAFT)
    assert member_client.get(f"/account/articles/{article_id}").status_code == 404
    assert member_client.post(f"/account/articles/{article_id}", data=ARTICLE_FORM).status_code == 404
    assert member_client.post(f"/account/articles/{article_id}/delete").status_code == 404


def test_member_navigation(member_client, admin_client):
    html = member_client.get("/account/profile").get_data(as_text=True)
    assert 'href="/account/articles"' in html and 'href="/account/help"' in html
    html = admin_client.get("/account/profile").get_data(as_text=True)
    assert 'href="/account/articles"' not in html and 'href="/account/help"' not in html


# ---------------------------------------------------------------------------
# Mitglied: Entwurf, Einreichen, Zurueckziehen, Loeschen
# ---------------------------------------------------------------------------

def test_new_article_form(member_client):
    html = member_client.get("/account/articles/new").get_data(as_text=True)
    assert "Neuer Artikel" in html and 'name="title"' in html
    assert 'name="on_index"' not in html and 'name="col_size"' not in html and 'name="image_fit"' not in html


def test_member_saves_draft_and_cannot_place_it(app, member_client, member_id):
    data = dict(ARTICLE_FORM, on_index="1", is_banner="1", col_size="col-12", order_number="7",
                image_fit="contain", action="save")
    response = member_client.post("/account/articles/new", data=data)
    item = only_article(app)
    assert response.headers["Location"] == f"/account/articles/{item.id}"
    assert item.status == STATUS_DRAFT and item.user_id == member_id
    assert (item.on_index, item.is_banner, item.order_number) == (False, False, 0)
    assert item.col_size == "col-12 col-md-6 col-lg-4"
    assert messages(app, item.id) == []
    assert "Spielen im Team" not in member_client.get("/").get_data(as_text=True)


def test_member_text_is_sanitized(app, member_client):
    data = dict(ARTICLE_FORM, body='<strong>ok</strong><script>alert(1)</script> & <a href="javascript:x">l</a>')
    member_client.post("/account/articles/new", data=data)
    assert only_article(app).body == "<strong>ok</strong> &amp; l"
    html = member_client.get(f"/account/articles/{only_article(app).id}").get_data(as_text=True)
    assert "&lt;strong&gt;ok&lt;/strong&gt; &amp; l</textarea>" in html  # "&" statt "&amp;" im Feld


def test_member_form_errors(app, member_client):
    response = member_client.post("/account/articles/new", data={"title": " ", "body": ""})
    assert response.status_code == 400
    html = response.get_data(as_text=True)
    assert "Bitte einen Titel angeben." in html and "Bitte einen Text schreiben." in html
    response = member_client.post("/account/articles/new", data=dict(ARTICLE_FORM, description="x" * 301))
    assert response.status_code == 400
    with app.app_context():
        assert Article.query.count() == 0


def test_member_edit_errors_keep_saved_version(app, member_client, member_id):
    article_id = community_article(app, member_id, status=STATUS_DRAFT)
    response = member_client.post(f"/account/articles/{article_id}", data=dict(ARTICLE_FORM, title="x" * 201))
    assert response.status_code == 400
    assert "höchstens 200 Zeichen" in response.get_data(as_text=True)
    assert get(app, Article, article_id).title == "Community-Artikel"


def test_member_image_upload_and_delete(app, member_client):
    member_client.post("/account/articles/new", data=dict(ARTICLE_FORM, image=(image_bytes(), "foto.png")),
                       content_type="multipart/form-data")
    item = only_article(app)
    assert item.image_filename and uploaded_files(app) == [item.image_filename]
    member_client.post(f"/account/articles/{item.id}", data=dict(ARTICLE_FORM, delete_image="1"))
    assert only_article(app).image_filename is None and uploaded_files(app) == []


def test_member_image_upload_rejects_non_images(app, member_client):
    response = member_client.post(
        "/account/articles/new", data=dict(ARTICLE_FORM, image=(io.BytesIO(b"x"), "datei.txt")),
        content_type="multipart/form-data")
    assert response.status_code == 400
    response = member_client.post(
        "/account/articles/new", data=dict(ARTICLE_FORM, image=(io.BytesIO(b"kein bild"), "x.png")),
        content_type="multipart/form-data")
    assert response.status_code == 400 and "keine lesbare Bilddatei" in response.get_data(as_text=True)


def test_submit_new_article_notifies_admins(app, member_client, outbox):
    configure_smtp(app)
    create_user(app)                                   # Admin ohne E-Mail: keine Mail
    add_admin_with_email(app)
    data = dict(ARTICLE_FORM, action="submit", message="Bitte <em>bald</em> prüfen")
    member_client.post("/account/articles/new", data=data)
    item = only_article(app)
    assert item.status == STATUS_SUBMITTED and item.submitted_at is not None
    assert messages(app, item.id) == [("submitted", "Erika Muster", "Bitte <em>bald</em> prüfen")]
    [mail] = outbox
    assert mail["to"] == "redaktion@example.org"
    assert mail["subject"] == "Neuer Artikel eingereicht: Spielen im Team"
    assert "Erika Muster hat den Artikel eingereicht" in mail["body"]
    assert "Bitte bald prüfen" in mail["body"]
    assert f"/admin/submissions/{item.id}" in mail["body"]


def test_submit_existing_draft(app, member_client, member_id, outbox):
    configure_smtp(app)
    add_admin_with_email(app)
    article_id = community_article(app, member_id, status=STATUS_DRAFT)
    member_client.post(f"/account/articles/{article_id}", data=dict(ARTICLE_FORM, action="submit"))
    assert get(app, Article, article_id).status == STATUS_SUBMITTED
    assert messages(app, article_id) == [("submitted", "Erika Muster", None)]
    assert len(outbox) == 1


def test_submitted_article_is_locked(app, member_client, member_id):
    article_id = community_article(app, member_id)
    html = member_client.get(f"/account/articles/{article_id}").get_data(as_text=True)
    assert "Einreichung zurückziehen" in html and 'name="title"' not in html
    member_client.post(f"/account/articles/{article_id}", data=dict(ARTICLE_FORM, title="Neu"))
    assert get(app, Article, article_id).title == "Community-Artikel"
    response = member_client.post(f"/account/articles/{article_id}/delete")
    assert get(app, Article, article_id) is not None
    assert "kannst du nicht löschen" in flashes(member_client)[-1]


def test_withdraw(app, member_client, member_id, outbox):
    configure_smtp(app)
    add_admin_with_email(app)
    article_id = community_article(app, member_id)
    member_client.post(f"/account/articles/{article_id}/withdraw", data={"message": "Ich ergänze noch etwas"})
    assert get(app, Article, article_id).status == STATUS_DRAFT
    assert messages(app, article_id) == [("withdrawn", "Erika Muster", "Ich ergänze noch etwas")]
    assert outbox[0]["subject"].startswith("Einreichung zurückgezogen")
    # zweites Mal: nichts passiert
    member_client.post(f"/account/articles/{article_id}/withdraw")
    assert len(messages(app, article_id)) == 1


def test_delete_draft(app, member_client, member_id):
    member_client.post("/account/articles/new", data=dict(ARTICLE_FORM, image=(image_bytes(), "f.png")),
                       content_type="multipart/form-data")
    item = only_article(app)
    response = member_client.post(f"/account/articles/{item.id}/delete")
    assert response.headers["Location"] == "/account/articles"
    assert get(app, Article, item.id) is None and uploaded_files(app) == []


def test_my_articles_list(app, member_client, member_id):
    assert "noch keinen Artikel" in member_client.get("/account/articles").get_data(as_text=True)
    community_article(app, member_id, status=STATUS_REJECTED)
    html = member_client.get("/account/articles").get_data(as_text=True)
    assert "Community-Artikel" in html and "Abgelehnt" in html


def test_published_article_view_for_member(app, member_client, member_id):
    article_id = community_article(app, member_id, status=STATUS_PUBLISHED, on_index=True)
    html = member_client.get(f"/account/articles/{article_id}").get_data(as_text=True)
    assert "ist auf der Website veröffentlicht" in html and 'name="title"' not in html


# ---------------------------------------------------------------------------
# Admin: Uebersicht und Pruefung
# ---------------------------------------------------------------------------

def test_review_list(app, admin_client, admin_id, member_id):
    community_article(app, member_id, status=STATUS_DRAFT, description="geheimer Entwurf")
    submitted = community_article(app, member_id)
    create_article(app, admin_id, title="Admin-Beitrag")
    html = admin_client.get("/admin/submissions").get_data(as_text=True)
    assert f"/admin/submissions/{submitted}" in html
    assert "Admin-Beitrag" not in html and "geheimer Entwurf" not in html
    assert re.search(r"Einreichungen <span[^>]*>1<", html)          # Zahl in der Leiste
    assert "Keine Artikel" in admin_client.get("/admin/submissions?status=published").get_data(as_text=True)
    assert admin_client.get("/admin/submissions?status=draft").status_code == 200  # faellt auf Eingereicht


def test_review_hides_drafts_and_admin_articles(app, admin_client, admin_id, member_id):
    draft = community_article(app, member_id, status=STATUS_DRAFT)
    own = create_article(app, admin_id)
    assert admin_client.get(f"/admin/submissions/{draft}").status_code == 404
    assert admin_client.get(f"/admin/submissions/{own}").status_code == 404


def test_review_page(app, admin_client, member_id):
    article_id = community_article(app, member_id)
    html = admin_client.get(f"/admin/submissions/{article_id}").get_data(as_text=True)
    assert "Veröffentlichen …" in html and "Ablehnen …" in html and "Korrespondenz" in html
    assert "zurücknehmen" not in html


def review_form(**changes):
    data = {"title": "Community-Artikel", "description": "", "body": "Text aus der Community",
            "order_number": "3", "col_size": "col-12", "image_fit": "auto"}
    data.update(changes)
    return data


def test_publish_requires_a_page(app, admin_client, member_id, outbox):
    article_id = community_article(app, member_id)
    response = admin_client.post(f"/admin/submissions/{article_id}", data=review_form(action="publish"))
    assert response.status_code == 400
    assert "mindestens eine Seite" in response.get_data(as_text=True)
    item = get(app, Article, article_id)
    assert item.status == STATUS_SUBMITTED and item.col_size != "col-12"
    assert outbox == []


def test_publish(app, admin_client, member_id, outbox, client):
    configure_smtp(app)
    article_id = community_article(app, member_id)
    response = admin_client.post(f"/admin/submissions/{article_id}", data=review_form(
        action="publish", on_index="1", message_publish="Danke, <strong>toller</strong> Text!"))
    assert response.headers["Location"] == f"/admin/submissions/{article_id}"
    item = get(app, Article, article_id)
    assert item.status == STATUS_PUBLISHED and item.published_at is not None
    assert (item.on_index, item.col_size, item.order_number) == (True, "col-12", 3)
    assert messages(app, article_id) == [("published", "admin", "Danke, <strong>toller</strong> Text!")]
    [mail] = outbox
    assert mail["to"] == "mitglied@example.org"
    assert mail["subject"] == "Dein Artikel ist veröffentlicht: Community-Artikel"
    assert "Danke, toller Text!" in mail["body"] and f"/account/articles/{article_id}" in mail["body"]
    html = client.get("/").get_data(as_text=True)
    assert "Community-Artikel" in html and "von\n" in html and "Erika Muster" in html


def test_byline_links_to_visible_profile(app, admin_client, client):
    member = create_member(app, email="foto@example.org", profile={"photo_filename": "avatars/p.webp",
                                                                    "first_name": "Fiona"})
    community_article(app, member, status=STATUS_PUBLISHED, on_stories=True)
    html = client.get("/stories").get_data(as_text=True)
    assert re.search(r'href="/community/\d+" class="article-byline-link">Fiona Muster</a>', html)


def test_admin_articles_have_no_byline(app, admin_id, client):
    create_article(app, admin_id, on_index=True)
    assert "article-byline" not in client.get("/").get_data(as_text=True)


def test_reject_and_resubmit(app, admin_client, member_client, member_id, outbox):
    configure_smtp(app)
    add_admin_with_email(app)
    article_id = community_article(app, member_id)
    admin_client.post(f"/admin/submissions/{article_id}",
                      data=review_form(action="reject", message_reject="Bitte kürzen."))
    assert get(app, Article, article_id).status == STATUS_REJECTED
    assert outbox[-1]["subject"].startswith("Dein Artikel wurde abgelehnt")
    assert "Bitte kürzen." in outbox[-1]["body"]
    html = member_client.get(f"/account/articles/{article_id}").get_data(as_text=True)
    assert "Erneut einreichen" in html and "Bitte kürzen." in html
    member_client.post(f"/account/articles/{article_id}",
                       data=dict(ARTICLE_FORM, title="Gekürzt", action="submit"))
    item = get(app, Article, article_id)
    assert item.status == STATUS_SUBMITTED and item.title == "Gekürzt"
    assert [kind for kind, _, _ in messages(app, article_id)] == ["rejected", "submitted"]
    assert flashes(member_client)[-1] == "Dein Artikel ist erneut eingereicht."


def test_publish_rejected_article(app, admin_client, member_id):
    article_id = community_article(app, member_id, status=STATUS_REJECTED)
    admin_client.post(f"/admin/submissions/{article_id}", data=review_form(action="publish", on_stories="1"))
    assert get(app, Article, article_id).status == STATUS_PUBLISHED


def test_unpublish(app, admin_client, member_id, client, outbox):
    configure_smtp(app)
    article_id = community_article(app, member_id, status=STATUS_PUBLISHED, on_index=True, is_banner=True,
                                   description="Bannertext")
    assert "Bannertext" in client.get("/").get_data(as_text=True)
    admin_client.post(f"/admin/submissions/{article_id}",
                      data=review_form(action="unpublish", on_index="1", is_banner="1", description="Bannertext"))
    item = get(app, Article, article_id)
    assert item.status == STATUS_SUBMITTED and item.is_banner is False and item.on_index is True
    assert "Community-Artikel" not in client.get("/").get_data(as_text=True)
    assert outbox[-1]["subject"].startswith("Veröffentlichung deines Artikels zurückgenommen")


def test_published_content_is_locked_for_admins(app, admin_client, member_id):
    article_id = community_article(app, member_id, status=STATUS_PUBLISHED, on_index=True,
                                   image_filename="alt.webp", image_fit="cover")
    html = admin_client.get(f"/admin/submissions/{article_id}").get_data(as_text=True)
    assert "wird nicht mehr verändert" in html and 'name="image"' not in html
    assert re.search(r'id="body" name="body"[^>]*readonly', html)
    response = admin_client.post(
        f"/admin/submissions/{article_id}",
        data=review_form(action="save", title="Neu", body="Anderer Text", description="Neu", delete_image="1",
                         on_index="1", on_stories="1", image_fit="blur", image=(image_bytes(), "neu.png")),
        content_type="multipart/form-data")
    assert response.status_code == 302
    item = get(app, Article, article_id)
    assert (item.title, item.body, item.description) == ("Community-Artikel", "Text aus der Community", None)
    assert item.image_filename == "alt.webp" and uploaded_files(app) == []
    assert (item.on_stories, item.col_size, item.order_number, item.image_fit) == (True, "col-12", 3, "blur")
    assert messages(app, article_id) == []                          # kein "bearbeitet"


def test_action_not_allowed_in_state(app, admin_client, member_id):
    article_id = community_article(app, member_id, status=STATUS_PUBLISHED, on_index=True)
    for action in ("reject", "publish", "unknown"):
        response = admin_client.post(f"/admin/submissions/{article_id}", data=review_form(action=action, on_index="1"))
        assert response.status_code == 400
    assert get(app, Article, article_id).status == STATUS_PUBLISHED
    submitted = community_article(app, member_id)
    assert admin_client.post(f"/admin/submissions/{submitted}",
                             data=review_form(action="unpublish")).status_code == 400


def test_admin_edit_is_logged_once(app, admin_client, member_id, outbox):
    article_id = community_article(app, member_id)
    admin_client.post(f"/admin/submissions/{article_id}", data=review_form(action="save"))
    assert messages(app, article_id) == []                          # nichts am Inhalt geaendert
    with app.app_context():
        db.session.get(Article, article_id).body = "Zeile 1\nZeile 2"
        db.session.commit()
    admin_client.post(f"/admin/submissions/{article_id}", data=review_form(action="save", body="Zeile 1\r\nZeile 2"))
    assert messages(app, article_id) == []                          # \r\n aus dem Browser zaehlt nicht
    admin_client.post(f"/admin/submissions/{article_id}",
                      data=review_form(action="save", body="Redigiert: <em>HTML erlaubt</em>"))
    assert get(app, Article, article_id).body == "Redigiert: <em>HTML erlaubt</em>"
    assert messages(app, article_id) == [("edited", "admin", None)]
    assert outbox == []                                             # kein Zustandswechsel, keine Mail


def test_admin_form_validation(app, admin_client, admin_id, member_id):
    create_article(app, admin_id, is_banner=True)
    article_id = community_article(app, member_id)
    response = admin_client.post(f"/admin/submissions/{article_id}",
                                 data=review_form(action="save", is_banner="1", order_number="x", title=""))
    html = response.get_data(as_text=True)
    assert response.status_code == 400
    assert "Ein Banner existiert bereits" in html and "ganze Zahl" in html and "Titel" in html
    response = admin_client.post(f"/admin/submissions/{article_id}",
                                 data=review_form(action="save", order_number="", col_size="evil"))
    item = get(app, Article, article_id)
    assert (item.order_number, item.col_size) == (0, "col-12 col-md-6 col-lg-4")


def test_admin_image_and_fit(app, admin_client, member_id):
    article_id = community_article(app, member_id)
    admin_client.post(f"/admin/submissions/{article_id}",
                      data=review_form(action="save", image_fit="contain", image=(image_bytes(), "logo.png")),
                      content_type="multipart/form-data")
    item = get(app, Article, article_id)
    assert item.image_filename and item.image_fit == "contain"
    assert messages(app, article_id) == [("edited", "admin", None)]
    admin_client.post(f"/admin/submissions/{article_id}", data=review_form(action="save", image_fit="blur"))
    assert get(app, Article, article_id).image_fit == "blur"
    admin_client.post(f"/admin/submissions/{article_id}", data=review_form(action="save", image_fit="auto"))
    assert get(app, Article, article_id).image_fit in ("cover", "contain", "blur")
    admin_client.post(f"/admin/submissions/{article_id}", data=review_form(action="save", delete_image="1"))
    assert get(app, Article, article_id).image_filename is None and uploaded_files(app) == []
    response = admin_client.post(f"/admin/submissions/{article_id}",
                                 data=review_form(action="save", image=(io.BytesIO(b"x"), "a.txt")),
                                 content_type="multipart/form-data")
    assert response.status_code == 400


def test_mail_problem_does_not_block_status_change(app, admin_client, member_id):
    article_id = community_article(app, member_id)                  # SMTP nicht eingerichtet
    admin_client.post(f"/admin/submissions/{article_id}", data=review_form(action="reject"))
    assert get(app, Article, article_id).status == STATUS_REJECTED
    assert "Benachrichtigung per E-Mail ging nicht raus" in flashes(admin_client)[0]


def test_no_mail_to_inactive_author(app, admin_client, outbox):
    configure_smtp(app)
    member = create_member(app, email="weg@example.org", is_active=False)
    article_id = community_article(app, member)
    admin_client.post(f"/admin/submissions/{article_id}", data=review_form(action="reject"))
    assert outbox == []


def test_admin_deletes_submission(app, admin_client, member_id):
    article_id = community_article(app, member_id, status=STATUS_REJECTED)
    response = admin_client.post(f"/admin/submissions/{article_id}/delete")
    assert response.headers["Location"] == "/admin/submissions?status=rejected"
    assert get(app, Article, article_id) is None


def test_public_pages_show_only_published(app, member_id, client):
    for status in (STATUS_DRAFT, STATUS_SUBMITTED, STATUS_REJECTED):
        create_article(app, member_id, status=status, title=f"Titel-{status}", on_index=True,
                       on_consulting=True, on_academy=True, on_stories=True)
    for page in ("/", "/consulting", "/academy", "/stories"):
        html = client.get(page).get_data(as_text=True)
        assert "Titel-" not in html, page


# ---------------------------------------------------------------------------
# Konten loeschen, Export, Anleitung
# ---------------------------------------------------------------------------

def test_member_account_deletion_removes_unpublished_articles(app, member_client, member_id):
    article_id = community_article(app, member_id, status=STATUS_SUBMITTED)
    with app.app_context():
        db.session.add(ArticleMessage(article_id=article_id, sender_id=member_id, sender_name="E", kind="submitted"))
        db.session.commit()
    from conftest import PASSWORD
    member_client.post("/account/delete", data={"password": PASSWORD})
    assert get(app, User, member_id) is None and get(app, Article, article_id) is None
    with app.app_context():
        assert ArticleMessage.query.count() == 0


def test_member_account_deletion_blocked_by_published_article(app, member_client, member_id):
    community_article(app, member_id, status=STATUS_PUBLISHED)
    from conftest import PASSWORD
    member_client.post("/account/delete", data={"password": PASSWORD})
    assert get(app, User, member_id) is not None
    assert "veröffentlichte Artikel" in flashes(member_client)[-1]


def test_deleting_admin_keeps_correspondence(app, admin_client, member_id):
    other_admin = add_admin_with_email(app)
    article_id = community_article(app, member_id)
    with app.app_context():
        db.session.add(ArticleMessage(article_id=article_id, sender_id=other_admin,
                                      sender_name="Redaktion", kind="edited"))
        db.session.commit()
    admin_client.post(f"/admin/users/{other_admin}/delete")
    assert get(app, User, other_admin) is None
    with app.app_context():
        [message] = ArticleMessage.query.all()
        assert (message.sender_id, message.sender_name) == (None, "Redaktion")


def test_export_contains_all_states_with_author(app, admin_client, admin_id, member_id):
    # Entwuerfe und Einreichungen werden mit Zustand und Verfasserin
    # exportiert, damit sie beim Import wieder dem Mitglied gehoeren.
    create_article(app, admin_id, title="Veröffentlicht")
    community_article(app, member_id, status=STATUS_DRAFT)
    response = admin_client.get("/export")
    with zipfile.ZipFile(io.BytesIO(response.data)) as zf:
        rows = list(csv.DictReader(io.StringIO(zf.read("articles.csv").decode("utf-8-sig")),
                                   delimiter=";"))
    by_title = {row["title"]: row for row in rows}
    assert (by_title["Veröffentlicht"]["status"], by_title["Veröffentlicht"]["author"]) == (
        "published", "admin")
    assert (by_title["Community-Artikel"]["status"], by_title["Community-Artikel"]["author"]) == (
        "draft", "mitglied@example.org")


def test_member_manual(member_client):
    html = member_client.get("/account/help").get_data(as_text=True)
    assert "Anleitung" in html and "Artikel" in html
    ids = set(re.findall(r'id="([^"]+)"', html))
    links = re.findall(r'href="#([^"]+)"', manual.manual_html(manual.MEMBER_MANUAL_FILE))
    assert links and all(link in ids for link in links)
