"""Oeffentliche Seiten: Indexseite, Beratung, Akademie, Erfolgsgeschichten,
Impressum, Datenschutz, Archiv, Lexikon, Sitemap, Community und Uploads."""

from datetime import datetime, timedelta, timezone

import pytest

from conftest import create_article, create_event, create_member, create_section


@pytest.mark.parametrize("path", [
    "/", "/consulting", "/academy", "/stories", "/imprint", "/privacy",
    "/archive", "/lexicon", "/community", "/login", "/password-reset",
])
def test_public_pages_load(client, path):
    response = client.get(path)
    assert response.status_code == 200


def test_unknown_page_is_404(client):
    assert client.get("/gibt-es-nicht").status_code == 404


def test_articles_appear_only_on_their_pages(app, client, admin_id):
    create_article(app, admin_id, title="Nur Index", on_index=True)
    create_article(app, admin_id, title="Nur Beratung", on_consulting=True)
    create_article(app, admin_id, title="Nur Akademie", on_academy=True)
    create_article(app, admin_id, title="Nur Geschichten", on_stories=True)
    create_article(app, admin_id, title="Ueberall", on_index=True, on_consulting=True,
                   on_academy=True, on_stories=True)

    pages = {
        "/": "Nur Index", "/consulting": "Nur Beratung",
        "/academy": "Nur Akademie", "/stories": "Nur Geschichten",
    }
    for path, own_title in pages.items():
        html = client.get(path).get_data(as_text=True)
        assert own_title in html
        assert "Ueberall" in html
        for other in set(pages.values()) - {own_title}:
            assert other not in html, f"{other} darf nicht auf {path} stehen"


def test_articles_sorted_by_order_number(app, client, admin_id):
    create_article(app, admin_id, title="Zweiter Beitrag", on_index=True, order_number=20)
    create_article(app, admin_id, title="Erster Beitrag", on_index=True, order_number=10)
    html = client.get("/").get_data(as_text=True)
    assert html.index("Erster Beitrag") < html.index("Zweiter Beitrag")


def test_banner_text_shown_on_public_pages(app, client, admin_id):
    create_article(app, admin_id, title="Banner", is_banner=True,
                   description="Jetzt neu: Bannertext")
    for path in ("/", "/consulting", "/academy", "/stories", "/imprint", "/privacy", "/lexicon"):
        assert "Jetzt neu: Bannertext" in client.get(path).get_data(as_text=True), path


def test_sections_appear_in_their_slot(app, client, admin_id):
    create_section(app, admin_id, title="Sektion Index", on_index=True,
                   slot_index_index=1, slot_position_index=1)
    create_section(app, admin_id, title="Sektion Beratung", on_consulting=True,
                   slot_index_consulting=2, slot_position_consulting=1)
    create_section(app, admin_id, title="Sektion Akademie", on_academy=True,
                   slot_index_academy=3, slot_position_academy=1)
    # Haekchen gesetzt, aber ohne Slot: erscheint nirgends
    create_section(app, admin_id, title="Ohne Slot", on_index=True)

    assert "Sektion Index" in client.get("/").get_data(as_text=True)
    assert "Sektion Beratung" in client.get("/consulting").get_data(as_text=True)
    assert "Sektion Akademie" in client.get("/academy").get_data(as_text=True)
    assert "Sektion Beratung" not in client.get("/").get_data(as_text=True)
    assert "Ohne Slot" not in client.get("/").get_data(as_text=True)


def test_upcoming_events_on_index_and_academy(app, client, admin_id):
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    # Die Indexseite zeigt in den Angebotskacheln (Kategorien "certification"
    # und "trial") Datum und Untertitel der naechsten Termine.
    create_event(app, admin_id, subtitle="Kommendes Spiele Event", category="trial")
    create_event(app, admin_id, title="Kommende Zertifizierung", category="certification")
    create_event(app, admin_id, subtitle="Vergangenes Spiele Event", category="trial",
                 starts_at=now - timedelta(days=3), ends_at=now - timedelta(days=2))

    index = client.get("/").get_data(as_text=True)
    assert "Kommendes Spiele Event" in index
    assert "Vergangenes Spiele Event" not in index
    assert "Nächste Termine (1)" in index

    academy = client.get("/academy").get_data(as_text=True)
    assert "Kommende Zertifizierung" in academy


def test_upcoming_events_limited_per_category(app, admin_id):
    import views
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    for day in range(1, 6):
        create_event(app, admin_id, title=f"Webinar {day}", category="webinar",
                     starts_at=now + timedelta(days=day), ends_at=now + timedelta(days=day, hours=1))
    with app.app_context():
        upcoming = views.upcoming_events_by_category(limit=3)
    assert [e.title for e in upcoming["webinar"]] == ["Webinar 1", "Webinar 2", "Webinar 3"]


def test_running_event_still_counts_as_upcoming(app, admin_id):
    # Begonnen, aber noch nicht beendet: erscheint weiterhin
    import views
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    create_event(app, admin_id, title="Laeuft gerade",
                 starts_at=now - timedelta(hours=1), ends_at=now + timedelta(hours=1))
    with app.app_context():
        assert [e.title for e in views.upcoming_events_by_category()["webinar"]] == ["Laeuft gerade"]


def test_uploaded_file_is_served(app, client):
    import os
    path = os.path.join(app.config["UPLOAD_FOLDER"], "bild.webp")
    with open(path, "wb") as f:
        f.write(b"RIFF-test")
    response = client.get("/uploads/bild.webp")
    assert response.status_code == 200
    assert response.data == b"RIFF-test"
    response.close()
    assert client.get("/uploads/fehlt.webp").status_code == 404


def test_uploads_cannot_leave_upload_folder(client):
    assert client.get("/uploads/../conftest.py").status_code == 404


def test_static_urls_get_version_parameter(app):
    from flask import url_for
    with app.test_request_context():
        assert "?v=" in url_for("static", filename="css/custom.css")
        # fehlende Datei: keine Version, aber auch kein Fehler
        assert "?v=" not in url_for("static", filename="gibt-es-nicht.css")


def test_sitemap_lists_pages_and_visible_profiles(app, client):
    create_member(app, "sichtbar@example.org", profile={"photo_filename": "avatars/a.webp"})
    create_member(app, "ohne-foto@example.org")
    response = client.get("/sitemap.xml")
    assert response.status_code == 200
    xml = response.get_data(as_text=True)
    assert "http://localhost/stories" in xml
    assert "http://localhost/community" in xml
    assert xml.count("/community/") == 1


def test_robots_and_lexicon_preview(client):
    from lexicon_data import build_lexicon
    _groups, terms = build_lexicon()
    slug = next(iter(terms))
    response = client.get(f"/lexicon/{slug}/preview")
    assert response.status_code == 200
    assert terms[slug]["term"] in response.get_data(as_text=True)
    assert client.get("/lexicon/gibt-es-nicht/preview").status_code == 404


def test_lexicon_page_contains_structured_data(client):
    html = client.get("/lexicon").get_data(as_text=True)
    assert "DefinedTermSet" in html
