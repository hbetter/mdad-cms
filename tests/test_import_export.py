"""CSV-Export und -Import (csv_transfer.py): in der Administration als ZIP
und ueber die Kommandozeile."""

import csv
import io
import os
import zipfile
from datetime import datetime

import pytest

from cms import csv_transfer
from conftest import (
    PASSWORD, create_article, create_event, create_member, create_section,
    image_bytes, login, photo_bytes, uploaded_files,
)
from cms.models import Article, Event, Profile, Section, User, db


def write_csv(folder, name, columns, rows):
    with open(os.path.join(folder, name), "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f, delimiter=";")
        writer.writerow(columns)
        writer.writerows(rows)


def write_image(folder, name, buffer=None):
    with open(os.path.join(folder, name), "wb") as f:
        f.write((buffer or image_bytes()).read())


def count(app, model):
    with app.app_context():
        return model.query.count()


@pytest.fixture
def content(app, admin_id, admin_client):
    """Einige Inhalte, darunter Bilder (ueber die Formulare hochgeladen)."""
    admin_client.post("/add-article", content_type="multipart/form-data", data={
        "title": "Beitrag mit Bild", "body": "Text", "on_index": "1", "is_banner": "1",
        "description": "Banner", "image": (photo_bytes(), "foto.jpg")})
    admin_client.post("/add-section", content_type="multipart/form-data", data={
        "title": "Sektion", "body": "Text", "on_index": "1", "slot_index": "2:1",
        "image": (image_bytes(), "bild.png")})
    create_event(app, admin_id, title="Termin", subtitle="Sub",
                 starts_at=datetime(2030, 1, 1, 9), ends_at=datetime(2030, 1, 1, 11))
    member = create_member(app, "m@example.org", profile={
        "functions": ["coach"], "bio": "Bio", "phone": "123"})
    member_client = app.test_client()
    login(member_client, "m@example.org")
    member_client.post("/account/photo", content_type="multipart/form-data",
                       data={"photo": (image_bytes(), "ich.png")})
    create_article(app, member, title="Entwurf eines Mitglieds", status="submitted",
                   submitted_at=datetime(2030, 2, 3, 4, 5), order_number=99)
    return member


# ---------------------------------------------------------------------------
# Export
# ---------------------------------------------------------------------------

def test_export_zip(app, admin_client, content):
    response = admin_client.get("/export")
    assert response.mimetype == "application/zip"
    assert "mdad-export-" in response.headers["Content-Disposition"]
    with zipfile.ZipFile(io.BytesIO(response.data)) as zf:
        names = zf.namelist()
        users = zf.read("users.csv").decode("utf-8-sig")
        articles = zf.read("articles.csv").decode("utf-8-sig")
    assert {"articles.csv", "sections.csv", "events.csv", "users.csv"} <= set(names)
    assert len([n for n in names if n.endswith(".webp")]) == 3  # Beitrag, Sektion, Profilfoto
    assert "export_hinweise.txt" not in names
    assert "m@example.org" in users and "$2b$" in users
    assert "Beitrag mit Bild" in articles


def test_export_has_same_subfolders_as_uploads(app, admin_client, content):
    stored = uploaded_files(app) + [f"avatars/{name}" for name in uploaded_files(app, "avatars")]
    assert [name.split("/")[0] for name in stored] == ["articles", "sections", "avatars"]
    with zipfile.ZipFile(io.BytesIO(admin_client.get("/export").data)) as zf:
        names = zf.namelist()
        for name, csv_name in zip(stored, ("articles.csv", "sections.csv", "users.csv")):
            assert name in names and os.path.basename(name) not in names
            assert f";{name};" in zf.read(csv_name).decode("utf-8")


def test_export_question_counts_all_articles(admin_client, content):
    html = admin_client.get("/dashboard").get_data(as_text=True)
    assert "<li>2 Beiträge</li>" in html  # veroeffentlichter Beitrag und Entwurf


def test_export_warns_about_missing_images(app, admin_client, content):
    for name in uploaded_files(app):
        os.remove(os.path.join(app.config["UPLOAD_FOLDER"], name))
    for name in uploaded_files(app, "avatars"):
        os.remove(os.path.join(app.config["UPLOAD_FOLDER"], "avatars", name))
    response = admin_client.get("/export")
    with zipfile.ZipFile(io.BytesIO(response.data)) as zf:
        hints = zf.read("export_hinweise.txt").decode("utf-8")
    assert hints.count("fehlt in data/uploads") == 3


# ---------------------------------------------------------------------------
# Rundlauf: Export -> leere Datenbank -> Import
# ---------------------------------------------------------------------------

def test_roundtrip_via_zip(app, admin_client, content, tmp_path):
    zip_data = admin_client.get("/export").data
    # Datenbank leeren bis auf den Admin, Uploads leeren
    with app.app_context():
        for model in (Article, Section, Event, Profile):
            model.query.delete()
        User.query.filter(User.username != "admin").delete()
        db.session.commit()
    for sub in ("", "articles", "sections", "avatars"):
        for name in uploaded_files(app, sub):
            os.remove(os.path.join(app.config["UPLOAD_FOLDER"], sub, name))

    response = admin_client.post("/import", content_type="multipart/form-data",
                                 data={"files": [(io.BytesIO(zip_data), "export.zip")]})
    assert response.headers["Location"] == "/dashboard"
    html = admin_client.get("/dashboard").get_data(as_text=True)
    assert "Import abgeschlossen: 2 Beiträge, 1 Sektionen, 1 Termine, 1 neuer Nutzer" in html
    assert "2 Bilder und 1 Profilfotos" in html

    with app.app_context():
        article = Article.query.filter_by(title="Beitrag mit Bild").one()
        assert (article.title, article.is_banner, article.order_number) == ("Beitrag mit Bild", True, 10)
        assert article.image_filename.startswith("articles/beitrag-mit-bild-")
        assert article.status == "published" and article.author.username == "admin"
        draft = Article.query.filter_by(title="Entwurf eines Mitglieds").one()
        assert (draft.status, draft.submitted_at, draft.order_number) == (
            "submitted", datetime(2030, 2, 3, 4, 5), 20)
        assert draft.author.email == "m@example.org"
        section = Section.query.one()
        assert section.image_filename.startswith("sections/")
        assert (section.slot_index_index, section.slot_position_index) == (2, 1)
        event = Event.query.one()
        assert event.starts_at == datetime(2030, 1, 1, 9)
        member = User.query.filter_by(email="m@example.org").one()
        assert member.profile.functions == ["coach"]
        assert member.profile.photo_filename.startswith("avatars/")
    assert len(uploaded_files(app)) == 2
    assert len(uploaded_files(app, "avatars")) == 1
    # Passwort-Hash wurde uebernommen
    assert login(app.test_client(), "m@example.org", PASSWORD).headers["Location"] == "/account/profile"


def test_reimport_with_banner_is_refused(app, admin_client, content):
    zip_data = admin_client.get("/export").data
    before = count(app, Article)
    admin_client.post("/import", content_type="multipart/form-data",
                      data={"files": [(io.BytesIO(zip_data), "export.zip")]})
    assert "Es existiert bereits ein Banner" in admin_client.get("/dashboard").get_data(as_text=True)
    assert count(app, Article) == before == 2  # nichts importiert


def test_reimport_with_existing_slugs_is_refused(app, admin_client, content):
    with app.app_context():
        Article.query.update({"is_banner": False})
        db.session.commit()
    zip_data = admin_client.get("/export").data
    admin_client.post("/import", content_type="multipart/form-data",
                      data={"files": [(io.BytesIO(zip_data), "export.zip")]})
    html = admin_client.get("/dashboard").get_data(as_text=True)
    assert "slug „beitrag-mit-bild“ gibt es schon" in html
    assert count(app, Article) == 2  # nichts importiert


def test_import_into_existing_data_updates_profiles(app, admin_client, content):
    zip_data = admin_client.get("/export").data
    # Beitraege vorher entfernen: ihre Slugs gibt es sonst schon (eigener Test)
    with app.app_context():
        Article.query.delete()
        db.session.commit()
    old_photo = uploaded_files(app, "avatars")
    admin_client.post("/import", content_type="multipart/form-data",
                      data={"files": [(io.BytesIO(zip_data), "export.zip")]})
    assert "1 bestehendes Profil aktualisiert" in admin_client.get("/dashboard").get_data(as_text=True)
    assert count(app, Article) == 2  # beide Beitraege (auch der Entwurf) wieder angelegt
    # Bestehendes Konto bleibt, nur das Profil(foto) wird ersetzt
    assert count(app, User) == 2
    assert uploaded_files(app, "avatars") != old_photo
    assert len(uploaded_files(app, "avatars")) == 1


# ---------------------------------------------------------------------------
# Import aus einem Ordner (wie beim Ordner-Upload)
# ---------------------------------------------------------------------------

def test_import_folder_upload(app, admin_client, admin_id):
    files = []
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=";")
    writer.writerow(csv_transfer.ARTICLE_COLUMNS)
    writer.writerow(["", "<b>Titel</b>", "", "<p>Absatz eins</p><p>Absatz <strong>zwei</strong></p>",
                     "logo.png", "", "1", "0", "0", "0", "0", "", "", ""])
    files.append((io.BytesIO(buffer.getvalue().encode("utf-8-sig")), "ordner/articles.csv"))
    files.append((image_bytes(), "ordner/logo.png"))
    files.append((io.BytesIO(b"x"), "ordner/.DS_Store"))
    response = admin_client.post("/import", content_type="multipart/form-data", data={"files": files})
    assert response.headers["Location"] == "/dashboard"
    with app.app_context():
        article = Article.query.one()
        assert article.title == "Titel"
        assert article.body == "Absatz eins\n\nAbsatz <strong>zwei</strong>"
        assert article.image_fit == "contain"
        assert article.col_size == "col-12 col-md-6 col-lg-4"


def test_import_exported_folder_upload(app, admin_client, content):
    """Entpacktes Export-ZIP als Ordner hochladen: Unterordner bleiben erhalten."""
    with zipfile.ZipFile(io.BytesIO(admin_client.get("/export").data)) as zf:
        files = [(io.BytesIO(zf.read(name)), f"mdad-export/{name}") for name in zf.namelist()]
    with app.app_context():
        for model in (Article, Section, Event):
            model.query.delete()
        db.session.commit()
    admin_client.post("/import", content_type="multipart/form-data", data={"files": files})
    with app.app_context():
        assert Article.query.filter(Article.image_filename.startswith("articles/")).count() == 1
        assert Section.query.one().image_filename.startswith("sections/")
    assert uploaded_files(app, "") == []


def test_import_target_keeps_csv_on_top(tmp_path):
    from cms.views import _import_target
    tmp = str(tmp_path)
    # Ordner heisst zufaellig wie ein Unterordner des Exports
    assert _import_target(tmp, "articles/articles.csv", "articles.csv") == os.path.join(tmp, "articles.csv")
    assert _import_target(tmp, "x/sections/a.png", "a.png") == os.path.join(tmp, "sections", "a.png")
    assert _import_target(tmp, "x/andere/a.png", "a.png") == os.path.join(tmp, "a.png")


@pytest.mark.parametrize("name", [
    "../x.png", "/x.png", "articles/../x.png", "articles/", "files/x.png", "a/articles/x.png",
    "articles/a/x.png", ".."])
def test_image_path_must_be_known_subfolder(app, tmp_path, name):
    with app.app_context():
        with pytest.raises(ValueError, match="darf keinen Pfad enthalten"):
            csv_transfer._ImageImporter(str(tmp_path)).check(name)


def test_import_images_with_and_without_subfolder(app, admin_id, tmp_path):
    # Mit Unterordner wie im Export, ohne wie in aelteren Exporten
    (tmp_path / "articles").mkdir()
    write_image(tmp_path, "articles/neu.png")
    write_image(tmp_path, "beitrag-1.png")
    write_csv(tmp_path, "articles.csv", ["title", "body", "image_filename"],
              [["Neu", "B", "articles/neu.png"], ["Alt", "B", "beitrag-1.png"]])
    assert run_import(app, tmp_path, admin_id)["images"] == 2
    with app.app_context():
        names = sorted(a.image_filename for a in Article.query)
    assert names[0].startswith("articles/alt-") and names[1].startswith("articles/neu-")


def test_import_without_files(app, admin_client):
    response = admin_client.post("/import", data={})
    assert response.headers["Location"] == "/dashboard"
    html = admin_client.get("/dashboard").get_data(as_text=True)
    assert "Bitte einen Ordner oder eine ZIP-Datei auswählen." in html


def test_import_bad_zip(app, admin_client):
    admin_client.post("/import", content_type="multipart/form-data",
                      data={"files": [(io.BytesIO(b"kein zip"), "daten.zip")]})
    assert "ist keine gültige ZIP-Datei" in admin_client.get("/dashboard").get_data(as_text=True)


def test_import_errors_are_listed_and_nothing_saved(app, admin_client):
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=";")
    writer.writerow(["title", "body", "on_index"])
    for i in range(25):
        writer.writerow([f"T{i}", "", "1"])
    admin_client.post("/import", content_type="multipart/form-data", data={
        "files": [(io.BytesIO(buffer.getvalue().encode()), "articles.csv")]})
    html = admin_client.get("/dashboard").get_data(as_text=True)
    assert "articles.csv Zeile 2: title und body dürfen nicht leer sein" in html
    assert "… und 5 weitere Fehler." in html
    assert count(app, Article) == 0


def test_import_get_opens_dashboard_modal(admin_client):
    response = admin_client.get("/import")
    assert response.headers["Location"] == "/dashboard?import=1"
    assert admin_client.get("/dashboard?import=1").status_code == 200


def test_import_too_large(app, admin_client, monkeypatch):
    monkeypatch.setitem(app.config, "MAX_CONTENT_LENGTH", 1024 * 1024)
    big = io.BytesIO(b"x" * (2 * 1024 * 1024))
    response = admin_client.post("/import", content_type="multipart/form-data",
                                 data={"files": [(big, "gross.zip")]})
    assert response.headers["Location"] == "/dashboard"
    html = admin_client.get("/dashboard").get_data(as_text=True)
    assert "größer als 1 MB" in html and "Kommandozeile" in html


# ---------------------------------------------------------------------------
# import_from_dir: Pruefungen der CSV-Dateien
# ---------------------------------------------------------------------------

def run_import(app, folder, user_id):
    with app.app_context():
        return csv_transfer.import_from_dir(str(folder), db.session.get(User, user_id))


def import_errors(app, folder, user_id):
    with pytest.raises(csv_transfer.CsvImportError) as exc:
        run_import(app, folder, user_id)
    return "\n".join(exc.value.errors)


def test_import_empty_folder(app, admin_id, tmp_path):
    assert "Keine der Dateien" in import_errors(app, tmp_path, admin_id)


def test_import_missing_columns(app, admin_id, tmp_path):
    for name in csv_transfer.FILES:
        write_csv(tmp_path, name, ["id"], [])
    errors = import_errors(app, tmp_path, admin_id)
    for name in csv_transfer.FILES:
        assert f"{name}: Spalte(n) fehlen" in errors


@pytest.mark.parametrize("row,message", [
    (["T", "B", "vielleicht", "", "", "", "", "", "", "", ""], "ungültiger Ja/Nein-Wert"),
    (["T", "B", "1", "abc", "", "", "", "", "", "", ""], "ungültige Zahl"),
    (["T", "B", "1", "", "fehlt.png", "", "", "", "", "", ""], "liegt nicht im Importordner"),
    (["T", "B", "1", "", "../x.png", "", "", "", "", "", ""], "darf keinen Pfad enthalten"),
    (["T", "B", "1", "", "x.txt", "", "", "", "", "", ""], "keinen erlaubten Dateityp"),
    (["T", "B", "1", "", "kaputt.png", "", "", "", "", "", ""], "keine lesbare Bilddatei"),
    (["T", "B", "1", "", "", "rund", "", "", "", "", ""], "image_fit „rund“"),
    (["T", "B", "1", "", "", "", "morgen", "", "", "", ""], "ungültiges Datum"),
])
def test_article_row_errors(app, admin_id, tmp_path, row, message):
    with open(tmp_path / "kaputt.png", "wb") as f:
        f.write(b"kein bild")
    with open(tmp_path / "x.txt", "w") as f:
        f.write("x")
    columns = ["title", "body", "on_index", "order_number", "image_filename", "image_fit",
               "updated_at", "on_consulting", "on_academy", "on_stories", "is_banner"]
    write_csv(tmp_path, "articles.csv", columns, [row])
    assert message in import_errors(app, tmp_path, admin_id)


def test_article_banner_rules(app, admin_id, tmp_path):
    columns = ["title", "body", "is_banner"]
    write_csv(tmp_path, "articles.csv", columns, [["A", "B", "1"], ["C", "D", "ja"]])
    assert "höchstens ein Beitrag als Banner" in import_errors(app, tmp_path, admin_id)
    create_article(app, admin_id, is_banner=True)
    write_csv(tmp_path, "articles.csv", columns, [["A", "B", "1"]])
    assert "Es existiert bereits ein Banner" in import_errors(app, tmp_path, admin_id)


def test_article_order_numbers_follow_existing(app, admin_id, tmp_path):
    create_article(app, admin_id, order_number=25)
    write_csv(tmp_path, "articles.csv", ["title", "body", "order_number"],
              [["Zweiter", "B", "5"], ["Erster", "B", "1"], ["Dritter", "B", "5"]])
    run_import(app, tmp_path, admin_id)
    with app.app_context():
        numbers = {a.title: a.order_number for a in Article.query.all()}
    assert (numbers["Erster"], numbers["Zweiter"], numbers["Dritter"]) == (30, 40, 50)



def test_article_without_status_columns_is_published_by_importer(app, admin_id, tmp_path):
    # Aeltere Exporte ohne die Spalten status/author: wie bisher
    write_csv(tmp_path, "articles.csv", ["title", "body"], [["Alt", "B"]])
    run_import(app, tmp_path, admin_id)
    with app.app_context():
        article = Article.query.one()
        assert (article.status, article.user_id) == ("published", admin_id)
        assert (article.submitted_at, article.published_at) == (None, None)


def test_article_status_dates_and_author(app, admin_id, tmp_path):
    member = create_member(app, "m@example.org")
    columns = ["title", "body", "status", "submitted_at", "published_at", "author"]
    write_csv(tmp_path, "articles.csv", columns, [
        ["Entwurf", "B", "draft", "", "", "m@example.org"],
        ["Eingereicht", "B", "SUBMITTED", "2026-12-01 10:00", "", "M@Example.org"],
        ["Veröffentlicht", "B", "published", "2026-11-01 09:00", "2026-11-02 18:30", "m@example.org"],
        ["Neu im Import", "B", "", "", "2020-02-02", "neu@example.org"],
    ])
    write_csv(tmp_path, "users.csv", ["username", "email"], [["neu@example.org", "neu@example.org"]])
    run_import(app, tmp_path, admin_id)
    with app.app_context():
        articles = {a.title: a for a in Article.query.all()}
        assert articles["Entwurf"].status == "draft"
        assert articles["Entwurf"].user_id == member
        submitted = articles["Eingereicht"]
        assert (submitted.status, submitted.user_id) == ("submitted", member)
        assert submitted.submitted_at == datetime(2026, 12, 1, 9)  # UTC
        published = articles["Veröffentlicht"]
        assert published.published_at == datetime(2026, 11, 2, 17, 30)
        new = articles["Neu im Import"]
        assert new.status == "published"
        assert new.published_at == datetime(2020, 2, 1, 23)
        assert new.author.username == "neu@example.org"


@pytest.mark.parametrize("row,message", [
    (["T", "B", "geheim", "", "0"], "status „geheim“"),
    (["T", "B", "draft", "", "1"], "Banner ist nur bei veröffentlichten Beiträgen"),
    (["T", "B", "", "gibtsnicht@example.org", "0"], "author „gibtsnicht@example.org“ ist kein vorhandenes Konto"),
])
def test_article_status_errors(app, admin_id, tmp_path, row, message):
    write_csv(tmp_path, "articles.csv", ["title", "body", "status", "author", "is_banner"], [row])
    assert message in import_errors(app, tmp_path, admin_id)
    assert count(app, Article) == 0

def test_import_sections_with_slots_and_images(app, admin_id, tmp_path):
    existing = create_section(app, admin_id, on_index=True, slot_index_index=1, slot_position_index=1)
    write_image(tmp_path, "quer.png")
    write_csv(tmp_path, "sections.csv",
              ["title", "body", "kicker", "image_filename", "image_orientation", "image_position",
               "on_index", "slot_index_index", "slot_position_index", "on_academy", "slot_index_academy"],
              [["Neu B", "Text", "K", "quer.png", "portrait", "LEFT", "1", "1", "2", "0", "3"],
               ["Neu A", "Text", "", "quer.png", "", "", "1", "1", "1", "", ""],
               ["Neu C", "Text", "", "quer.png", "landscape", "", "", "", "", "", ""]])
    counts = run_import(app, tmp_path, admin_id)
    assert counts["sections"] == 3 and counts["images"] == 3
    with app.app_context():
        by_title = {s.title: s for s in Section.query.all()}
        assert by_title["Neu A"].slot_position_index == 2       # hinter der bestehenden
        assert by_title["Neu B"].slot_position_index == 3
        assert db.session.get(Section, existing).slot_position_index == 1
        assert by_title["Neu B"].image_position == "left"
        assert by_title["Neu B"].slot_index_academy is None     # Slot ohne Haekchen
        assert by_title["Neu A"].image_filename.endswith(".png")  # unveraendert kopiert
        assert by_title["Neu C"].image_filename.endswith(".webp")


@pytest.mark.parametrize("values,message", [
    (["", "Text", "", "", "", ""], "title und body"),
    (["T", "Text", "schief", "", "", ""], "image_orientation „schief“"),
    (["T", "Text", "", "mitte", "", ""], "image_position „mitte“"),
    (["T", "Text", "", "", "1", "99"], "slot_index_index muss zwischen 1 und 8"),
])
def test_section_row_errors(app, admin_id, tmp_path, values, message):
    write_csv(tmp_path, "sections.csv",
              ["title", "body", "image_orientation", "image_position", "on_index", "slot_index_index"],
              [values])
    assert message in import_errors(app, tmp_path, admin_id)


def test_import_events(app, admin_id, tmp_path):
    write_csv(tmp_path, "events.csv", csv_transfer.EVENT_COLUMNS, [
        ["", "Webinar", "webinar", "Sub", "0", "2030-03-10 10:00", "2030-03-10T11:00:00", "Online",
         "2030-01-01"]])
    run_import(app, tmp_path, admin_id)
    with app.app_context():
        event = Event.query.one()
        assert event.starts_at == datetime(2030, 3, 10, 9, 0)
        assert event.ends_at == datetime(2030, 3, 10, 10, 0)


@pytest.mark.parametrize("row,message", [
    (["", "webinar", "2030-01-01", "2030-01-01", "Ort"], "title darf nicht leer sein"),
    (["T", "party", "2030-01-01", "2030-01-01", "Ort"], "unbekannte category „party“"),
    (["T", "webinar", "2030-01-02", "2030-01-01", "Ort"], "ends_at liegt vor starts_at"),
])
def test_event_row_errors(app, admin_id, tmp_path, row, message):
    write_csv(tmp_path, "events.csv", ["title", "category", "starts_at", "ends_at", "location"], [row])
    assert message in import_errors(app, tmp_path, admin_id)


USER_COLUMNS = ["username", "email", "role", "is_active", "password_hash", "first_name",
                "last_name", "city", "functions", "email_visibility", "photo_filename", "website"]


def test_import_users(app, admin_id, tmp_path):
    write_image(tmp_path, "foto.png")
    write_csv(tmp_path, "users.csv", USER_COLUMNS, [
        ["neu@example.org", "Neu@Example.org", "", "", "", "Nina", "Neu", "Bonn", "coach, friend",
         "PUBLIC", "foto.png", "nina.de"],
        ["redakteur", "", "admin", "0", "", "", "", "", "", "", "", ""],
    ])
    counts = run_import(app, tmp_path, admin_id)
    assert (counts["users"], counts["users_updated"], counts["photos"]) == (2, 0, 1)
    with app.app_context():
        nina = User.query.filter_by(username="neu@example.org").one()
        assert (nina.email, nina.role, nina.is_active) == ("neu@example.org", "member", True)
        assert nina.profile.functions == ["coach", "friend"]
        assert nina.profile.email_visibility == "public"
        assert nina.profile.website == "https://nina.de"
        editor = User.query.filter_by(username="redakteur").one()
        assert (editor.role, editor.is_active, editor.profile) == ("admin", False, None)


@pytest.mark.parametrize("row,message", [
    (["", "a@example.org", "", "", "", "", "", "", "", "", "", ""], "username darf nicht leer sein"),
    (["a", "kaputt", "", "", "", "", "", "", "", "", "", ""], "ungültige E-Mail-Adresse"),
    (["a", "a@example.org", "chef", "", "", "", "", "", "", "", "", ""], "role „chef“"),
    (["a", "", "member", "", "", "", "", "", "", "", "", ""], "Mitglieder brauchen eine E-Mail"),
    (["a", "a@example.org", "", "", "klartext", "", "", "", "", "", "", ""], "kein bcrypt-Hash"),
    (["a", "a@example.org", "", "", "", "Nur", "", "", "", "", "", ""], "Profil braucht"),
    (["a", "a@example.org", "", "", "", "A", "B", "C", "boss", "", "", ""], "unbekannte functions boss"),
    (["a", "a@example.org", "", "", "", "A", "B", "C", "", "alle", "", ""], "email_visibility „alle“"),
])
def test_user_row_errors(app, admin_id, tmp_path, row, message):
    write_csv(tmp_path, "users.csv", USER_COLUMNS, [row])
    assert message in import_errors(app, tmp_path, admin_id)


def test_duplicate_users_in_csv(app, admin_id, tmp_path):
    write_csv(tmp_path, "users.csv", ["username", "email"],
              [["a", "a@example.org"], ["A", "b@example.org"]])
    assert "„a“ kommt in users.csv mehrfach vor" in import_errors(app, tmp_path, admin_id)


def test_import_rollback_removes_new_images(app, admin_id, tmp_path, monkeypatch):
    write_image(tmp_path, "bild.png")
    write_csv(tmp_path, "articles.csv", ["title", "body", "image_filename"], [["T", "B", "bild.png"]])
    write_csv(tmp_path, "events.csv", ["title", "category", "starts_at", "ends_at", "location"],
              [["T", "webinar", "2030-01-01", "2030-01-01", "Ort"]])

    def broken_event(**_kwargs):
        raise RuntimeError("Datenbankfehler")

    monkeypatch.setattr(csv_transfer, "Event", broken_event)
    with pytest.raises(RuntimeError):
        run_import(app, tmp_path, admin_id)
    assert uploaded_files(app) == []
    assert count(app, Article) == 0


# ---------------------------------------------------------------------------
# Slug und Bereich "Dateien" (Unterordner files/)
# ---------------------------------------------------------------------------

PDF = b"%PDF-1.4\n%%EOF\n"


def write_file(folder, name, data=PDF):
    os.makedirs(os.path.join(folder, "files"), exist_ok=True)
    with open(os.path.join(folder, "files", name), "wb") as f:
        f.write(data)


def test_export_contains_slugs_and_files(app, admin_client, content):
    write_file(app.config["UPLOAD_FOLDER"], "artikel.pdf")
    with zipfile.ZipFile(io.BytesIO(admin_client.get("/export").data)) as zf:
        names = zf.namelist()
        rows = list(csv.DictReader(io.StringIO(zf.read("articles.csv").decode("utf-8-sig")), delimiter=";"))
        assert zf.read("files/artikel.pdf") == PDF
    assert "files/artikel.pdf" in names
    assert {r["slug"] for r in rows} == {"beitrag-mit-bild", "entwurf-eines-mitglieds"}


def test_roundtrip_keeps_slugs_and_files(app, admin_client, content):
    write_file(app.config["UPLOAD_FOLDER"], "artikel.pdf")
    zip_data = admin_client.get("/export").data
    with app.app_context():
        for model in (Article, Section, Event, Profile):
            model.query.delete()
        User.query.filter(User.username != "admin").delete()
        db.session.commit()
    os.remove(os.path.join(app.config["UPLOAD_FOLDER"], "files", "artikel.pdf"))
    admin_client.post("/import", content_type="multipart/form-data",
                      data={"files": [(io.BytesIO(zip_data), "export.zip")]})
    html = admin_client.get("/dashboard").get_data(as_text=True)
    assert "1 Datei im Bereich „Dateien“" in html
    assert uploaded_files(app, "files") == ["artikel.pdf"]
    with app.app_context():
        assert {a.slug for a in Article.query.all()} == {"beitrag-mit-bild", "entwurf-eines-mitglieds"}


def test_import_slugs(app, admin_id, tmp_path):
    write_csv(tmp_path, "articles.csv", ["title", "body", "slug"],
              [["Neuer Titel", "B", "alter-slug"], ["Ohne Slug", "B", ""]])
    run_import(app, tmp_path, admin_id)
    with app.app_context():
        assert {a.title: a.slug for a in Article.query.all()} == {
            "Neuer Titel": "alter-slug", "Ohne Slug": "ohne-slug"}


@pytest.mark.parametrize("slugs,message", [
    (["Mit Leerzeichen"], "slug „Mit Leerzeichen“ ist ungültig"),
    (["doppelt", "doppelt"], "slug „doppelt“ steht schon in Zeile 2"),
    (["schon-da"], "slug „schon-da“ gibt es schon"),
])
def test_import_slug_errors(app, admin_id, tmp_path, slugs, message):
    create_article(app, admin_id, title="Vorhanden", slug="schon-da")
    write_csv(tmp_path, "articles.csv", ["title", "body", "slug"], [["T", "B", s] for s in slugs])
    assert message in import_errors(app, tmp_path, admin_id)
    assert count(app, Article) == 1


def test_import_files(app, admin_id, tmp_path):
    write_csv(tmp_path, "articles.csv", ["title", "body"], [["T", '<a href="/files/neu.pdf">PDF</a>']])
    write_file(tmp_path, "neu.pdf")
    write_file(tmp_path, "gleich.pdf")
    write_file(app.config["UPLOAD_FOLDER"], "gleich.pdf")  # gleicher Inhalt: uebersprungen
    with open(os.path.join(tmp_path, "files", ".DS_Store"), "wb") as f:
        f.write(b"x")
    counts = run_import(app, tmp_path, admin_id)
    assert counts["files"] == 1
    assert uploaded_files(app, "files") == ["gleich.pdf", "neu.pdf"]


def test_import_file_errors(app, admin_id, tmp_path):
    write_csv(tmp_path, "articles.csv", ["title", "body"], [["T", "B"]])
    write_file(tmp_path, "anders.pdf")
    write_file(app.config["UPLOAD_FOLDER"], "anders.pdf", b"%PDF-1.4 anderer Inhalt")
    write_file(tmp_path, "skript.exe", b"x")
    errors = import_errors(app, tmp_path, admin_id)
    assert "files/anders.pdf: eine andere Datei mit diesem Namen gibt es schon" in errors
    assert "files/skript.exe: ungültiger Dateiname oder Dateityp" in errors
    assert count(app, Article) == 0


def test_import_rollback_removes_new_files(app, admin_id, tmp_path, monkeypatch):
    write_csv(tmp_path, "articles.csv", ["title", "body"], [["T", "B"]])
    write_file(tmp_path, "a.pdf")
    write_file(tmp_path, "b.pdf")
    original = csv_transfer.shutil.copyfile

    def copy_once(src, dst):
        if dst.endswith("b.pdf"):
            raise OSError("Platte voll")
        return original(src, dst)

    monkeypatch.setattr(csv_transfer.shutil, "copyfile", copy_once)
    with pytest.raises(OSError):
        run_import(app, tmp_path, admin_id)
    assert uploaded_files(app, "files") == []
    assert count(app, Article) == 0


def test_folder_upload_keeps_files_subfolder(app, admin_client):
    buffer = io.StringIO()
    csv.writer(buffer, delimiter=";").writerows([["title", "body"], ["T", "B"]])
    admin_client.post("/import", content_type="multipart/form-data", data={"files": [
        (io.BytesIO(buffer.getvalue().encode("utf-8-sig")), "ordner/articles.csv"),
        (io.BytesIO(PDF), "ordner/files/artikel.pdf"),
    ]})
    assert uploaded_files(app, "files") == ["artikel.pdf"]
    assert uploaded_files(app) == []  # nicht flach in data/uploads


# ---------------------------------------------------------------------------
# Hilfsfunktionen
# ---------------------------------------------------------------------------

def test_clean_html():
    assert csv_transfer.clean_html(None) is None
    assert csv_transfer.clean_html("Nur Text\nmit Umbruch") == "Nur Text\nmit Umbruch"
    html = ('<div><h2>Titel</h2><ul><li>Eins</li><li>Zwei</li></ul>'
            '<p>Link <a href="https://x.de" target="_blank">hier</a> und '
            '<a href="javascript:alert(1)">böse</a><br>neu</p>'
            '<table><tr><td>A</td><td>B</td></tr></table>'
            '<script>alert(1)</script><style>p{}</style><p><b> </b>Ende <i>kursiv</i></p></div>')
    assert csv_transfer.clean_html(html) == (
        "Titel\n\n• Eins\n• Zwei\n\n"
        'Link <a href="https://x.de" target="_blank" rel="noopener">hier</a> und böse\nneu\n\n'
        "A B\n\nEnde <em>kursiv</em>")


def test_clean_html_closes_open_tags_and_marks_teaser():
    assert csv_transfer.clean_html("<p><strong>offen") == "<strong>offen</strong>"
    assert csv_transfer.clean_html("Anreisser ## Weiterlesen") == "Anreisser\n##\nWeiterlesen"
    assert csv_transfer.clean_html("<p><em>a <strong>b</em> c</p>") == "<em>a <strong>b</strong></em> c"
    assert csv_transfer.clean_html("<p>a<br/>b</p>") == "a\nb"
    assert csv_transfer.clean_html("<p></p>") is None


def test_plain_text():
    assert csv_transfer.plain_text("<b>Fett</b>&nbsp;&amp;  mehr") == "Fett & mehr"
    assert csv_transfer.plain_text("") == ""
    assert csv_transfer.plain_text("<br>") is None


def test_read_csv_with_comma_delimiter(tmp_path):
    path = tmp_path / "x.csv"
    path.write_text("title,body\nA,B\n", encoding="utf-8")
    fieldnames, rows = csv_transfer._read_csv(str(path))
    assert fieldnames == ["title", "body"]
    assert rows[0][1] == {"title": "A", "body": "B"}
    path.write_text("eine Spalte\n", encoding="utf-8")
    assert csv_transfer._read_csv(str(path))[0] == ["eine Spalte"]


def test_format_counts():
    counts = {"articles": 1, "sections": 2, "events": 3, "users": 4, "images": 5}
    assert csv_transfer.format_counts(counts) == (
        "Importiert: 1 Beiträge, 2 Sektionen, 3 Termine, 4 Nutzer, 5 Bilder")
    counts.update(users=1, users_updated=1, photos=0)
    assert csv_transfer.format_counts(counts, "Import") == (
        "Import: 1 Beiträge, 2 Sektionen, 3 Termine, 1 neuer Nutzer, "
        "1 bestehendes Profil aktualisiert, 5 Bilder und 0 Profilfotos")
    counts.update(files=2)
    assert csv_transfer.format_counts(counts).endswith("5 Bilder und 0 Profilfotos, 2 Dateien im Bereich „Dateien“")


# ---------------------------------------------------------------------------
# Kommandozeile: python -m cms.csv_transfer export|import <ordner>
# ---------------------------------------------------------------------------

def test_command_line_export_and_import(app, admin_id, tmp_path, capsys):
    create_article(app, admin_id, title="Per Kommandozeile", image_filename="fehlt.webp")
    assert csv_transfer.main(["export", str(tmp_path / "export")]) == 0
    output = capsys.readouterr().out
    assert "Hinweis: Bild „fehlt.webp“ fehlt" in output
    assert "Exportiert: 1 Beiträge" in output

    with app.app_context():
        Article.query.delete()
        db.session.commit()
    # Beitrag ohne das fehlende Bild importieren
    path = tmp_path / "export" / "articles.csv"
    path.write_text(path.read_text(encoding="utf-8-sig").replace("fehlt.webp", ""), encoding="utf-8-sig")
    assert csv_transfer.main(["import", str(tmp_path / "export")]) == 0
    assert "Importiert: 1 Beiträge" in capsys.readouterr().out
    assert count(app, Article) == 1


def test_command_line_import_errors(app, admin_id, tmp_path, capsys):
    assert csv_transfer.main(["import", str(tmp_path), "--user", "niemand"]) == 1
    assert "Nutzer „niemand“ nicht gefunden." in capsys.readouterr().err
    assert csv_transfer.main(["import", str(tmp_path)]) == 1
    assert "Import abgebrochen" in capsys.readouterr().err


def test_zip_with_folders_and_hidden_files(app, admin_client):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as zf:
        zf.writestr("export/", "")
        zf.writestr("export/.DS_Store", "x")
        zf.writestr("export/events.csv", "title;category;starts_at;ends_at;location\n"
                                         "T;webinar;2030-01-01;2030-01-01;Ort\n")
    buffer.seek(0)
    admin_client.post("/import", content_type="multipart/form-data",
                      data={"files": [(buffer, "export.zip")]})
    assert count(app, Event) == 1


def test_same_image_is_stored_once(app, admin_id, tmp_path):
    write_image(tmp_path, "bild.png")
    write_csv(tmp_path, "articles.csv", ["title", "body", "image_filename"],
              [["A", "B", "bild.png"], ["C", "D", "bild.png"]])
    write_csv(tmp_path, "sections.csv", ["title", "body", "image_filename"],
              [["A", "B", "bild.png"], ["C", "D", "bild.png"]])
    write_csv(tmp_path, "users.csv", ["username", "email", "first_name", "last_name", "city",
                                      "photo_filename"],
              [["a@example.org", "a@example.org", "A", "B", "C", "bild.png"],
               ["b@example.org", "b@example.org", "A", "B", "C", "bild.png"]])
    counts = run_import(app, tmp_path, admin_id)
    assert (counts["images"], counts["photos"]) == (2, 1)


def test_rollback_tolerates_missing_files(app, tmp_path):
    with app.app_context():
        importer = csv_transfer._ImageImporter(str(tmp_path))
        importer.created.append("gibt-es-nicht.webp")
        importer.rollback()  # kein Fehler
