"""Detailseiten der Beitraege (/stories/<slug>), Slugs und Umleitungen alter
WordPress-Adressen."""

import io
from datetime import datetime

import pytest

from conftest import create_article, create_user, flashes, get
from cms.models import Article, STATUS_DRAFT, db, slugify


# ---------------------------------------------------------------------------
# Slugs
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("title,slug", [
    ("Playfulness vs. Gamification", "playfulness-vs-gamification"),
    ("Zurück zum Spiel – Auftaktessay", "zurueck-zum-spiel-auftaktessay"),
    ("Größe & Maß: Übung", "groesse-mass-uebung"),
    ("  ¡¿  ", "beitrag"),
    ("", "beitrag"),
])
def test_slugify(title, slug):
    assert slugify(title) == slug


def test_slugify_limits_length():
    slug = slugify("wort " * 100)
    assert len(slug) <= 200 and not slug.endswith("-")


def test_new_article_gets_unique_slug(app, admin_id):
    first = create_article(app, admin_id, title="Gleicher Titel")
    second = create_article(app, admin_id, title="Gleicher Titel")
    assert get(app, Article, first).slug == "gleicher-titel"
    assert get(app, Article, second).slug == "gleicher-titel-2"


def test_same_title_in_one_commit_gets_unique_slugs(app, admin_id):
    with app.app_context():
        db.session.add_all([Article(title="Doppelt", body="B", user_id=admin_id) for _ in range(3)])
        db.session.commit()
        assert sorted(a.slug for a in Article.query.all()) == ["doppelt", "doppelt-2", "doppelt-3"]


def test_given_slug_is_kept(app, admin_id):
    article_id = create_article(app, admin_id, title="Neuer Titel", slug="alter-wordpress-slug")
    assert get(app, Article, article_id).slug == "alter-wordpress-slug"


def test_slug_stays_when_title_changes(app, admin_client, admin_id):
    article_id = create_article(app, admin_id, title="Erster Titel")
    admin_client.post(f"/edit-article/{article_id}", data={
        "title": "Zweiter Titel", "body": "Text", "order_number": "0", "col_size": "col-12"})
    article = get(app, Article, article_id)
    assert (article.title, article.slug) == ("Zweiter Titel", "erster-titel")


def test_add_article_sets_slug_and_published_at(app, admin_client):
    admin_client.post("/add-article", data={"title": "Ganz neu", "body": "Text"})
    with app.app_context():
        article = Article.query.one()
        assert article.slug == "ganz-neu"
        assert article.published_at is not None


def test_edit_form_shows_address(app, admin_client, admin_id):
    article_id = create_article(app, admin_id, title="Mit Adresse")
    html = admin_client.get(f"/edit-article/{article_id}").get_data(as_text=True)
    assert 'href="/stories/mit-adresse"' in html


# ---------------------------------------------------------------------------
# Detailseite
# ---------------------------------------------------------------------------

def test_detail_page_shows_whole_text(app, client, admin_id):
    create_article(app, admin_id, title="Ein Beitrag", slug="ein-beitrag", description="Kurz",
                   body="Anreißer mit genug Text.\n##\nRest des Textes.",
                   published_at=datetime(2024, 4, 12, 14, 56))
    response = client.get("/stories/ein-beitrag")
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "<h1" in html and "Ein Beitrag" in html
    assert "Anreißer mit genug Text." in html and "Rest des Textes." in html
    assert "##" not in html
    assert "12.04.2024" in html  # Ortszeit
    assert 'content="Kurz">' in html  # Meta-Beschreibung


def test_detail_page_without_published_at(app, client, admin_id):
    create_article(app, admin_id, title="Ohne Datum", slug="ohne-datum")
    assert client.get("/stories/ohne-datum").status_code == 200


def test_detail_page_only_for_published(app, client, admin_id):
    create_article(app, admin_id, title="Entwurf", slug="entwurf", status=STATUS_DRAFT)
    assert client.get("/stories/entwurf").status_code == 404
    assert client.get("/stories/gibt-es-nicht").status_code == 404


def test_detail_page_without_stories_flag(app, client, admin_id):
    create_article(app, admin_id, title="Nur Start", slug="nur-start", on_index=True, on_stories=False)
    assert client.get("/stories/nur-start").status_code == 200


def test_tiles_link_to_detail_page(app, client, admin_id):
    create_article(app, admin_id, title="Kachel", slug="kachel", on_stories=True, on_index=True,
                   body="Kurz genug für die Kachel.\n##\nWeiter.")
    for path in ("/stories", "/"):
        html = client.get(path).get_data(as_text=True)
        assert 'data-article-href="/stories/kachel"' in html
        assert 'href="/stories/kachel"' in html and "Weiterlesen" in html
        assert 'id="articleModal' not in html  # oeffentlich kein Lese-Fenster mehr
        assert "Weiter." not in html


def test_sitemap_lists_published_articles(app, client, admin_id):
    create_article(app, admin_id, title="Öffentlich", slug="oeffentlich")
    create_article(app, admin_id, title="Entwurf", slug="entwurf", status=STATUS_DRAFT)
    xml = client.get("/sitemap.xml").get_data(as_text=True)
    assert "<loc>http://localhost/stories/oeffentlich</loc>" in xml
    assert "/stories/entwurf" not in xml


# ---------------------------------------------------------------------------
# Umleitungen alter Adressen
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("path", ["/playfulness-vs-gamification/", "/playfulness-vs-gamification"])
def test_legacy_article_address_redirects(app, client, admin_id, path):
    create_article(app, admin_id, title="Playfulness", slug="playfulness-vs-gamification")
    response = client.get(path)
    assert response.status_code == 301
    assert response.headers["Location"] == "/stories/playfulness-vs-gamification"


def test_legacy_address_only_for_known_published_slugs(app, client, admin_id):
    create_article(app, admin_id, title="Entwurf", slug="entwurf", status=STATUS_DRAFT)
    assert client.get("/entwurf/").status_code == 404
    assert client.get("/gibt-es-nicht/").status_code == 404
    assert client.get("/angebote/spieltermine/").status_code == 404


def test_fixed_pages_and_methods_take_precedence(app, client, admin_id):
    # Ein Beitrag mit dem Slug einer festen Seite lenkt diese nicht um
    create_article(app, admin_id, title="Kontakt", slug="contact")
    assert client.get("/contact").status_code == 200
    assert client.get("/logout").status_code == 405


@pytest.mark.parametrize("path", ["/journal", "/journal/"])
def test_journal_redirects_to_stories(client, path):
    response = client.get(path)
    assert response.status_code == 301
    assert response.headers["Location"] == "/stories"


# ---------------------------------------------------------------------------
# Bearbeiten-Stift fuer Admins auf Kacheln und Seite des Beitrags
# ---------------------------------------------------------------------------

FLAGS = {"on_index": True, "on_consulting": True, "on_academy": True, "on_stories": True}
LIST_PAGES = ("/", "/consulting", "/academy", "/stories")


def test_edit_link_for_own_article(app, admin_client, admin_id):
    article_id = create_article(app, admin_id, title="Eigener", slug="eigener", **FLAGS)
    for path in LIST_PAGES:
        html = admin_client.get(path).get_data(as_text=True)
        assert f'href="/edit-article/{article_id}?next={path}%23article-{article_id}"' in html
        assert f'id="article-{article_id}"' in html  # Sprungziel der Rueckkehr
    html = admin_client.get("/stories/eigener").get_data(as_text=True)
    assert f'href="/edit-article/{article_id}?next=/stories/eigener"' in html


def test_no_edit_link_for_guests_and_members(app, client, member_client, admin_id):
    create_article(app, admin_id, title="Eigener", slug="eigener", **FLAGS)
    for path in LIST_PAGES + ("/stories/eigener",):
        for visitor in (client, member_client):
            assert "Beitrag bearbeiten" not in visitor.get(path).get_data(as_text=True)


def test_no_edit_link_in_member_view(app, admin_client, admin_id, member_id):
    create_article(app, admin_id, title="Eigener", slug="eigener", **FLAGS)
    admin_client.post(f"/admin/users/{member_id}/view-as")
    assert "Beitrag bearbeiten" not in admin_client.get("/stories").get_data(as_text=True)


def test_no_edit_link_for_article_of_other_admin(app, admin_client):
    other = create_user(app, username="admin2")
    create_article(app, other, title="Fremd", slug="fremd", **FLAGS)
    for path in ("/stories", "/stories/fremd"):
        assert "Beitrag bearbeiten" not in admin_client.get(path).get_data(as_text=True)


def test_edit_link_of_community_article_leads_to_review(app, admin_client, member_id):
    article_id = create_article(app, member_id, title="Community", slug="community-artikel", **FLAGS)
    for path in ("/stories", "/stories/community-artikel"):
        assert f'href="/admin/submissions/{article_id}"' in admin_client.get(path).get_data(as_text=True)
    assert admin_client.get(f"/admin/submissions/{article_id}").status_code == 200


def test_edit_returns_to_public_page(app, admin_client, admin_id):
    article_id = create_article(app, admin_id, title="Eigener")
    address = f"/edit-article/{article_id}?next=/consulting%23article-{article_id}"
    target = f"/consulting#article-{article_id}"
    assert f'href="{target}"' in admin_client.get(address).get_data(as_text=True)  # Abbrechen
    data = {"title": "Neu", "body": "Text", "order_number": "0", "col_size": "col-12"}
    assert admin_client.post(address, data=data).headers["Location"] == target
    assert get(app, Article, article_id).title == "Neu"
    assert flashes(admin_client) == []
    # Nach einem abgelehnten Bild bleibt das Ziel erhalten
    data["image"] = (io.BytesIO(b"x"), "text.txt")
    location = admin_client.post(address, data=data).headers["Location"]
    assert location.startswith(f"/edit-article/{article_id}?next=/consulting")


@pytest.mark.parametrize("target", [
    "https://example.org", "//example.org", "/\\example.org", "/\t/example.org", "stories", ""])
def test_edit_ignores_foreign_return_address(app, admin_client, admin_id, target):
    article_id = create_article(app, admin_id, title="Eigener")
    response = admin_client.post(f"/edit-article/{article_id}", query_string={"next": target}, data={
        "title": "Neu", "body": "Text", "order_number": "0", "col_size": "col-12"})
    assert response.headers["Location"] == "/dashboard"
