"""Beitragkarten (Article): anlegen, bearbeiten, loeschen, Banner, Bilder."""

import os

from PIL import Image

from conftest import (
    create_article, create_user, flashes, get, image_bytes, photo_bytes, uploaded_files,
)
from cms.models import Article, db

FULL_FORM = {
    "title": "Neuer Beitrag", "description": "Kurz", "body": "Langer Text",
    "on_index": "1", "on_stories": "1", "order_number": "5",
    "col_size": "col-12 col-lg-8",
}


def articles(app):
    with app.app_context():
        items = Article.query.order_by(Article.id).all()
        for item in items:
            db.session.expunge(item)
        return items


def test_add_article_form_loads(admin_client):
    assert "Indexseite" in admin_client.get("/add-article").get_data(as_text=True)


def test_add_article(app, admin_client, admin_id):
    response = admin_client.post("/add-article", data=FULL_FORM)
    assert response.headers["Location"] == "/dashboard"
    [item] = articles(app)
    assert (item.title, item.description, item.body) == ("Neuer Beitrag", "Kurz", "Langer Text")
    assert (item.on_index, item.on_consulting, item.on_academy, item.on_stories) == (True, False, False, True)
    assert item.order_number == 5
    assert item.col_size == "col-12 col-lg-8"
    assert item.user_id == admin_id
    assert item.image_filename is None
    assert "Inhalt hinzugefügt!" in flashes(admin_client)


def test_add_article_defaults(app, admin_client):
    admin_client.post("/add-article", data={"title": "T", "body": "B"})
    [item] = articles(app)
    assert item.order_number == 0
    assert item.col_size == "col-12 col-md-6 col-lg-4"
    assert item.is_banner is False


def test_add_article_with_photo(app, admin_client):
    data = dict(FULL_FORM, image=(photo_bytes(2000, 1000), "foto.jpg"))
    admin_client.post("/add-article", data=data, content_type="multipart/form-data")
    [item] = articles(app)
    assert item.image_filename.endswith(".webp")
    assert item.image_fit == "cover"
    assert uploaded_files(app) == [item.image_filename]
    with Image.open(os.path.join(app.config["UPLOAD_FOLDER"], item.image_filename)) as img:
        assert img.size == (1600, 800)  # nur verkleinert, nicht zugeschnitten


def test_add_article_with_logo_chooses_contain(app, admin_client):
    data = dict(FULL_FORM, image=(image_bytes(), "firmen-logo.png"))
    admin_client.post("/add-article", data=data, content_type="multipart/form-data")
    assert articles(app)[0].image_fit == "contain"


def test_add_article_with_explicit_fit(app, admin_client):
    data = dict(FULL_FORM, image_fit="blur", image=(photo_bytes(), "foto.jpg"))
    admin_client.post("/add-article", data=data, content_type="multipart/form-data")
    assert articles(app)[0].image_fit == "blur"


def test_add_article_rejects_wrong_file_type(app, admin_client):
    data = dict(FULL_FORM, image=(image_bytes(), "dokument.pdf"))
    response = admin_client.post("/add-article", data=data, content_type="multipart/form-data")
    assert response.headers["Location"] == "/add-article"
    assert articles(app) == []
    assert any("Nur Bilddateien" in m for m in flashes(admin_client))


def test_add_article_rejects_unreadable_image(app, admin_client):
    import io
    data = dict(FULL_FORM, image=(io.BytesIO(b"kein bild"), "kaputt.png"))
    response = admin_client.post("/add-article", data=data, content_type="multipart/form-data")
    assert response.headers["Location"] == "/add-article"
    assert articles(app) == []
    assert uploaded_files(app) == []
    assert "Die Datei ist keine lesbare Bilddatei." in flashes(admin_client)


def test_only_one_banner(app, admin_client, admin_id):
    create_article(app, admin_id, title="Banner", is_banner=True)
    response = admin_client.post("/add-article", data=dict(FULL_FORM, is_banner="1"))
    assert response.headers["Location"] == "/dashboard"
    assert len(articles(app)) == 1
    assert any("Banner existiert bereits" in m for m in flashes(admin_client))


def test_add_banner(app, admin_client):
    admin_client.post("/add-article", data=dict(FULL_FORM, is_banner="1", description="Hinweis"))
    [item] = articles(app)
    assert item.is_banner is True
    assert "Hinweis" in admin_client.get("/").get_data(as_text=True)


def test_dashboard_lists_own_articles(app, admin_client, admin_id):
    own_id = create_article(app, admin_id, title="Mein Beitrag")
    other = create_user(app, username="admin2")
    foreign_id = create_article(app, other, title="Fremder Beitrag")
    html = admin_client.get("/dashboard").get_data(as_text=True)
    assert f"/edit-article/{own_id}" in html
    # Fremde Beitraege erscheinen nur in der Uebersicht der Reihenfolgen,
    # ohne Bearbeiten-Link
    assert "Fremder Beitrag" in html
    assert f"/edit-article/{foreign_id}" not in html


# ---------------------------------------------------------------------------
# Bearbeiten
# ---------------------------------------------------------------------------

def test_edit_article_form_loads(app, admin_client, admin_id):
    item_id = create_article(app, admin_id, title="Zum Bearbeiten")
    assert "Zum Bearbeiten" in admin_client.get(f"/edit-article/{item_id}").get_data(as_text=True)


def test_edit_article(app, admin_client, admin_id):
    item_id = create_article(app, admin_id, title="Alt", description="Alt", on_index=True)
    response = admin_client.post(f"/edit-article/{item_id}", data={
        "title": "  Neu  ", "description": " Neue Beschreibung ", "body": " Neuer Text ",
        "on_academy": "1", "order_number": "7", "col_size": "col-12",
    })
    assert response.headers["Location"] == "/dashboard"
    item = get(app, Article, item_id)
    assert (item.title, item.description, item.body) == ("Neu", "Neue Beschreibung", "Neuer Text")
    assert (item.on_index, item.on_academy) == (False, True)
    assert (item.order_number, item.col_size) == (7, "col-12")
    assert "Beitrag aktualisiert." in flashes(admin_client)


def test_edit_article_keeps_title_and_body_when_empty(app, admin_client, admin_id):
    item_id = create_article(app, admin_id, title="Bleibt", body="Bleibt auch")
    admin_client.post(f"/edit-article/{item_id}", data={
        "title": " ", "body": "", "order_number": "0", "col_size": "col-12",
    })
    item = get(app, Article, item_id)
    assert (item.title, item.body) == ("Bleibt", "Bleibt auch")


def test_edit_article_second_banner_refused(app, admin_client, admin_id):
    create_article(app, admin_id, title="Banner", is_banner=True)
    item_id = create_article(app, admin_id, title="Anderer")
    admin_client.post(f"/edit-article/{item_id}", data={
        "is_banner": "1", "order_number": "0", "col_size": "col-12"})
    assert get(app, Article, item_id).is_banner is False
    assert "Ein Banner existiert bereits." in flashes(admin_client)


def test_edit_article_banner_can_stay_banner(app, admin_client, admin_id):
    item_id = create_article(app, admin_id, title="Banner", is_banner=True)
    admin_client.post(f"/edit-article/{item_id}", data={
        "is_banner": "1", "order_number": "0", "col_size": "col-12"})
    assert get(app, Article, item_id).is_banner is True


def test_edit_article_replace_image(app, admin_client, admin_id):
    admin_client.post("/add-article", data=dict(FULL_FORM, image=(photo_bytes(), "a.jpg")),
                      content_type="multipart/form-data")
    item = articles(app)[0]
    old_name = item.image_filename
    admin_client.post(f"/edit-article/{item.id}", data={
        "order_number": "0", "col_size": "col-12", "image_fit": "contain",
        "image": (photo_bytes(), "b.jpg")}, content_type="multipart/form-data")
    item = get(app, Article, item.id)
    assert item.image_filename != old_name
    assert item.image_fit == "contain"
    assert uploaded_files(app) == [item.image_filename]  # altes Bild geloescht


def test_edit_article_delete_image(app, admin_client):
    admin_client.post("/add-article", data=dict(FULL_FORM, image=(photo_bytes(), "a.jpg")),
                      content_type="multipart/form-data")
    item = articles(app)[0]
    admin_client.post(f"/edit-article/{item.id}", data={
        "order_number": "0", "col_size": "col-12", "delete_image": "1"})
    assert get(app, Article, item.id).image_filename is None
    assert uploaded_files(app) == []


def test_edit_article_change_fit_without_new_image(app, admin_client):
    admin_client.post("/add-article", data=dict(FULL_FORM, image=(photo_bytes(), "a.jpg")),
                      content_type="multipart/form-data")
    item = articles(app)[0]
    base = {"order_number": "0", "col_size": "col-12"}
    admin_client.post(f"/edit-article/{item.id}", data=dict(base, image_fit="blur"))
    assert get(app, Article, item.id).image_fit == "blur"
    # "auto" wertet das gespeicherte Bild neu aus
    admin_client.post(f"/edit-article/{item.id}", data=dict(base, image_fit="auto"))
    assert get(app, Article, item.id).image_fit == "cover"
    # ohne image_fit (Schnellbearbeitung) bleibt die Darstellung
    admin_client.post(f"/edit-article/{item.id}", data=dict(base, image_fit="blur"))
    admin_client.post(f"/edit-article/{item.id}", data=base)
    assert get(app, Article, item.id).image_fit == "blur"


def test_edit_article_rejects_bad_images(app, admin_client, admin_id):
    import io
    item_id = create_article(app, admin_id)
    base = {"order_number": "0", "col_size": "col-12"}
    response = admin_client.post(f"/edit-article/{item_id}", content_type="multipart/form-data",
                                 data=dict(base, image=(image_bytes(), "x.txt")))
    assert response.headers["Location"] == f"/edit-article/{item_id}"
    response = admin_client.post(f"/edit-article/{item_id}", content_type="multipart/form-data",
                                 data=dict(base, image=(io.BytesIO(b"kaputt"), "x.png")))
    assert response.headers["Location"] == f"/edit-article/{item_id}"
    assert get(app, Article, item_id).image_filename is None


def test_cannot_edit_or_delete_foreign_article(app, admin_client):
    other = create_user(app, username="admin2")
    item_id = create_article(app, other, title="Fremd")
    assert admin_client.get(f"/edit-article/{item_id}").headers["Location"] == "/dashboard"
    admin_client.post(f"/edit-article/{item_id}", data={"title": "Geaendert"})
    admin_client.post(f"/delete-article/{item_id}")
    assert get(app, Article, item_id).title == "Fremd"


def test_missing_article_is_404(admin_client):
    assert admin_client.get("/edit-article/999").status_code == 404
    assert admin_client.post("/delete-article/999").status_code == 404


def test_delete_article_with_image(app, admin_client):
    admin_client.post("/add-article", data=dict(FULL_FORM, image=(photo_bytes(), "a.jpg")),
                      content_type="multipart/form-data")
    item = articles(app)[0]
    response = admin_client.post(f"/delete-article/{item.id}")
    assert response.headers["Location"] == "/dashboard"
    assert articles(app) == []
    assert uploaded_files(app) == []
    assert "Beitrag gelöscht." in flashes(admin_client)


def test_upload_too_large(app, admin_client, monkeypatch):
    monkeypatch.setitem(app.config, "MAX_CONTENT_LENGTH", 1024)
    data = dict(FULL_FORM, image=(photo_bytes(), "gross.jpg"))
    response = admin_client.post("/add-article", data=data, content_type="multipart/form-data")
    assert response.status_code == 302
    assert response.headers["Location"] == "http://localhost/add-article"
    assert articles(app) == []
    assert any("größer als 0 MB" in m for m in flashes(admin_client))
