"""Bereich "Dateien" (files.py): Verwaltung, Auslieferung unter /files/ und
Bildzeilen [[bild: ...]] im Beitragstext."""

import io
import os

from markupsafe import escape
from PIL import Image

from conftest import create_article, create_user, image_bytes, login, photo_bytes
from cms import files
from cms.models import STATUS_DRAFT, STATUS_SUBMITTED

PDF = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n"


def files_dir(app):
    return os.path.join(app.config["UPLOAD_FOLDER"], files.SUBFOLDER)


def put(app, name, data=PDF):
    os.makedirs(files_dir(app), exist_ok=True)
    with open(os.path.join(files_dir(app), name), "wb") as f:
        f.write(data)


def upload(client, *items):
    return client.post("/admin/files/upload", content_type="multipart/form-data",
                       data={"files": list(items)}, follow_redirects=True)


# ---------------------------------------------------------------------------
# Verwaltung
# ---------------------------------------------------------------------------

def test_files_page_only_for_admins(app, client, member_client):
    assert client.get("/admin/files").status_code == 302
    assert member_client.get("/admin/files").status_code == 403
    assert member_client.post("/admin/files/upload").status_code == 403
    assert member_client.post("/admin/files/delete", data={"name": "x.pdf"}).status_code == 403


def test_files_in_admin_nav(admin_client):
    html = admin_client.get("/admin/files").get_data(as_text=True)
    assert html.index("Inhalte</a>") < html.index("Dateien</a>") < html.index("Einreichungen")
    assert "Noch keine Dateien" in html


def test_upload_pdf_keeps_name(app, admin_client):
    html = upload(admin_client, (io.BytesIO(PDF), "Artikel Ärzte_2019.pdf")).get_data(as_text=True)
    assert "„Artikel-Aerzte_2019.pdf“ hochgeladen" in html
    assert os.listdir(files_dir(app)) == ["Artikel-Aerzte_2019.pdf"]
    assert "/files/Artikel-Aerzte_2019.pdf" in html  # Adresse zum Kopieren


def test_upload_image_becomes_small_webp(app, admin_client):
    upload(admin_client, (photo_bytes(3000, 2000), "Großes Foto.JPG"))
    [name] = os.listdir(files_dir(app))
    assert name == "Grosses-Foto.webp"
    with Image.open(os.path.join(files_dir(app), name)) as img:
        assert img.format == "WEBP" and max(img.size) == 1600
    html = admin_client.get("/admin/files").get_data(as_text=True)
    assert "[[bild: Grosses-Foto.webp | Bildunterschrift]]" in html


def test_upload_problems(app, admin_client):
    put(app, "da.pdf")
    html = upload(admin_client,
                  (io.BytesIO(PDF), "da.pdf"),
                  (io.BytesIO(b"kein pdf"), "falsch.pdf"),
                  (io.BytesIO(b"x"), "skript.exe"),
                  (io.BytesIO(b"kein bild"), "kaputt.png")).get_data(as_text=True)
    assert "gibt es schon" in html
    assert "kein PDF" in html
    assert "Erlaubt sind PDF-Dateien und Bilder" in html
    assert "keine lesbare Bilddatei" in html
    assert os.listdir(files_dir(app)) == ["da.pdf"]


def test_upload_without_file(admin_client):
    html = admin_client.post("/admin/files/upload", follow_redirects=True).get_data(as_text=True)
    assert "Bitte mindestens eine Datei auswählen" in html


def test_list_shows_usage(app, admin_client, admin_id):
    put(app, "genutzt.pdf")
    put(app, "frei.pdf")
    create_article(app, admin_id, body='Siehe <a href="/files/genutzt.pdf">PDF</a>')
    html = admin_client.get("/admin/files").get_data(as_text=True)
    row = html[html.index("genutzt.pdf"):]
    assert "1 Beitrag" in row[:1500]


def test_copy_complete_pdf_link(app, admin_client):
    put(app, "artikel.pdf")
    html = admin_client.get("/admin/files").get_data(as_text=True)
    link = '<a href="/files/artikel.pdf" target="_blank">PDF herunterladen</a>'
    assert f'data-copy="{escape(link)}"' in html
    assert "PDF-Link kopieren" in html


def test_usage_links_to_articles(app, admin_client, admin_id, member_id):
    put(app, "genutzt.pdf")
    body = '<a href="/files/genutzt.pdf">PDF</a>'
    other_admin = create_user(app, username="zweite")
    create_article(app, admin_id, title="Öffentlich & gut", slug="oeffentlich", body=body)
    own = create_article(app, admin_id, title="Eigener Entwurf", status=STATUS_DRAFT, body=body)
    create_article(app, other_admin, title="Fremder Entwurf", status=STATUS_DRAFT, body=body)
    submitted = create_article(app, member_id, title="Eingereichtes", status=STATUS_SUBMITTED, body=body)
    create_article(app, member_id, title="Geheimer Titel", status=STATUS_DRAFT, body=body)
    html = admin_client.get("/admin/files").get_data(as_text=True)
    assert "5 Beiträge" in html
    assert '<a href="/stories/oeffentlich" target="_blank" rel="noopener">Öffentlich &amp; gut</a></li>' in html
    assert f'<a href="/edit-article/{own}" target="_blank" rel="noopener">Eigener Entwurf</a> (Entwurf)' in html
    assert "<li>Fremder Entwurf (Entwurf)</li>" in html
    assert f'<a href="/admin/submissions/{submitted}" target="_blank" rel="noopener">Eingereichtes</a> (Eingereicht)' in html
    # Entwuerfe von Mitgliedern bleiben fuer die Redaktion unsichtbar
    assert "Geheimer Titel" not in html and "<li>Entwurf eines Mitglieds</li>" in html


def test_usage_needs_whole_file_name(app, admin_id):
    create_article(app, admin_id, body='<a href="/files/lageplan.pdf">A</a> <a href="/files/a-b.pdf">B</a>')
    create_article(app, admin_id, body="Siehe /files/plan.pdf.")
    with app.app_context():
        assert files.usage_count("lageplan.pdf") == 1
        assert files.usage_count("plan.pdf") == 1
        assert files.usage_count("a_b.pdf") == 0  # "_" ist kein Platzhalter


def test_delete_file(app, admin_client, admin_id):
    put(app, "weg.pdf")
    put(app, "genutzt.pdf")
    create_article(app, admin_id, body='<a href="/files/genutzt.pdf">PDF</a>')
    html = admin_client.post("/admin/files/delete", data={"name": "weg.pdf"},
                             follow_redirects=True).get_data(as_text=True)
    assert "„weg.pdf“ gelöscht" in html
    html = admin_client.post("/admin/files/delete", data={"name": "genutzt.pdf"},
                             follow_redirects=True).get_data(as_text=True)
    assert "1 Beitrag verweist" in html
    html = admin_client.post("/admin/files/delete", data={"name": "../geheim.pdf"},
                             follow_redirects=True).get_data(as_text=True)
    assert "gibt es nicht" in html
    assert os.listdir(files_dir(app)) == []


def test_public_file(app, client):
    put(app, "artikel.pdf")
    response = client.get("/files/artikel.pdf")
    assert response.status_code == 200 and response.data == PDF
    assert client.get("/files/fehlt.pdf").status_code == 404
    assert client.get("/files/.versteckt.pdf").status_code == 404
    assert client.get("/files/x.exe").status_code == 404


def test_valid_and_clean_names():
    assert files.valid_name("CK_49_2019_S12_Preussner.pdf")
    for bad in ("", "../a.pdf", ".a.pdf", "a b.pdf", "a.exe", "a/b.pdf", "a..pdf"):
        assert not files.valid_name(bad), bad
    assert files.clean_name("C:\\Pfad\\Mein Bild (1).png") == "Mein-Bild-1.png"


# ---------------------------------------------------------------------------
# Bildzeilen im Text
# ---------------------------------------------------------------------------

def test_marker_becomes_figure_on_detail_page(app, client, admin_id):
    put(app, "foto.webp", image_bytes(fmt="WEBP").read())
    create_article(app, admin_id, title="Mit Bild", slug="mit-bild",
                   body="Anreißer.\n##\n[[bild: foto.webp | Dr. Irene Preußner am Spieltisch]]\nDanach.")
    html = client.get("/stories/mit-bild").get_data(as_text=True)
    assert '<img src="/files/foto.webp"' in html
    assert 'alt="Dr. Irene Preußner am Spieltisch"' in html
    assert '<figcaption class="figure-caption">Dr. Irene Preußner am Spieltisch</figcaption>' in html
    assert "[[bild:" not in html


def test_marker_without_caption_and_missing_files(app, client, admin_id):
    put(app, "foto.webp", image_bytes(fmt="WEBP").read())
    put(app, "doku.pdf")
    create_article(app, admin_id, title="Bilder", slug="bilder",
                   body="Text\n[[bild: foto.webp]]\n[[bild: fehlt.webp]]\n[[bild: doku.pdf]]\nEnde")
    html = client.get("/stories/bilder").get_data(as_text=True)
    assert html.count('<figure') == 1 and "<figcaption" not in html
    assert "fehlt.webp" not in html and "doku.pdf" not in html


def test_marker_caption_is_escaped(app, client, admin_id):
    put(app, "foto.webp", image_bytes(fmt="WEBP").read())
    create_article(app, admin_id, title="XSS", slug="xss",
                   body='[[bild: foto.webp | <script>alert(1)</script>" onload="x]]')
    html = client.get("/stories/xss").get_data(as_text=True)
    assert "<script>alert(1)" not in html
    assert 'onload="x' not in html


def test_marker_hidden_on_tiles(app, client, admin_id):
    put(app, "foto.webp", image_bytes(fmt="WEBP").read())
    create_article(app, admin_id, title="Kachel", slug="kachel", on_stories=True,
                   body="[[bild: foto.webp]]\nAnreißer.\n##\nRest")
    html = client.get("/stories").get_data(as_text=True)
    assert "[[bild:" not in html and '<img src="/files/' not in html
    assert "Anreißer." in html


def test_marker_shown_in_preview_window(app, admin_client, admin_id):
    put(app, "foto.webp", image_bytes(fmt="WEBP").read())
    create_article(app, admin_id, title="Vorschau", body="Anreißer\n##\n[[bild: foto.webp]]")
    html = admin_client.get("/dashboard").get_data(as_text=True)
    assert '<img src="/files/foto.webp"' in html  # im Lese-Fenster der Administration


def test_no_extra_blank_lines_around_figures(app):
    put(app, "foto.webp", image_bytes(fmt="WEBP").read())
    with app.test_request_context():
        html = files.render_markers("Vorher\n\n[[bild: foto.webp]]\n\nNachher")
    assert html.startswith("Vorher<figure ") and html.endswith("</figure>Nachher")


def test_strip_and_render_markers():
    assert files.strip_markers("A\n\n[[bild: x.webp]]\n\nB") == "A\n\nB"
    assert files.strip_markers("kein [[bild: x.webp]] am Zeilenanfang") == "kein [[bild: x.webp]] am Zeilenanfang"


def test_draft_with_marker_not_public(app, client, admin_id):
    create_article(app, admin_id, title="Entwurf", slug="entwurf", status=STATUS_DRAFT,
                   body="[[bild: foto.webp]]")
    assert client.get("/stories/entwurf").status_code == 404


def test_marker_from_browser_form(app, admin_client, client):
    """Browser schicken Zeilenumbrueche als \\r\\n."""
    put(app, "foto.webp", image_bytes(fmt="WEBP").read())
    admin_client.post("/add-article", data={
        "title": "Formular", "on_stories": "1",
        "body": "[[bild: foto.webp]]\r\nAnreißer\r\n##\r\n[[bild: foto.webp | Text]]\r\nDanach"})
    html = client.get("/stories/formular").get_data(as_text=True)
    assert "[[bild:" not in html and html.count('<img src="/files/foto.webp"') == 2
    assert "[[bild:" not in client.get("/stories").get_data(as_text=True)
