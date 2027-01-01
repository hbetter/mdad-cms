"""Oeffentliche Seiten: Indexseite, Beratung, Akademie, Erfolgsgeschichten,
Impressum, Datenschutz, Lexikon, Sitemap, Community und Uploads."""

import os
import re
from datetime import datetime, timedelta, timezone

import pytest
from PIL import Image

from conftest import create_article, create_event, create_member, create_section


@pytest.mark.parametrize("path", [
    "/", "/consulting", "/academy", "/stories", "/imprint", "/privacy",
    "/lexicon", "/community", "/contact", "/login", "/password-reset",
])
def test_public_pages_load(client, path):
    response = client.get(path)
    assert response.status_code == 200


def test_imprint_names_photographer(client):
    html = client.get("/imprint").get_data(as_text=True)
    assert "Bildnachweis" in html
    assert "© Sebastian Höhn" in html


def test_unknown_page_is_404(client):
    assert client.get("/gibt-es-nicht").status_code == 404
    assert client.get("/archive").status_code == 404  # Archiv abgeschafft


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
    for path in ("/", "/consulting", "/academy", "/stories", "/contact", "/imprint", "/privacy", "/lexicon"):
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


def test_index_shows_no_events(app, client, admin_id):
    # Die Angebotskacheln der Indexseite nennen keine Termine mehr.
    for category in ("trial", "certification"):
        create_event(app, admin_id, subtitle=f"Termin {category}", category=category)
    index = client.get("/").get_data(as_text=True)
    assert "Termin trial" not in index
    assert "Termin certification" not in index
    assert "Nächste Termine" not in index
    assert "Neue Termine folgen" not in index


def test_index_offer_tiles_and_facts(client):
    html = client.get("/").get_data(as_text=True)
    main = html[html.index("<main"):html.index("</main>")]
    # Alle fuenf Kacheln haben ein Foto, kein Platzhalter mehr
    assert 'class="placeholder-media' not in main
    start = main[main.index("Spielend durchstarten</p>"):main.index("Faktencheck</p>")]
    assert re.findall(r'<img src="/static/([^"?]+)', start) == [
        "img/spiel-im-unternehmen.webp", "img/zertifizierter-coach.webp"]
    free = main[main.index("Kostenfreie Angebote</p>"):main.index("Einblicke</p>")]
    assert re.findall(r'<img src="/static/([^"?]+)', free) == [
        "img/verstehen.webp", "img/erleben.webp", "img/informieren.webp"]
    for caption, modal, button in (("Verstehen", "bookingModal", "Gespräch buchen"),
                                   ("Erleben", "spieleEventModal", "Kostenlos mitspielen"),
                                   ("Informieren", "newsletterModal", "Playletter abonnieren")):
        tile = free[free.index(f'<p class="kicker mb-2">{caption}</p>'):]
        assert tile.index(f'data-bs-target="#{modal}"') < tile.index(button)
    # Gross stehen nur Zahl, Prozent- und Pluszeichen, die Einheiten im Text
    assert re.findall(r'<span class="stat-inline">([^<]+)</span>', main) == [
        "10", "90", "96&nbsp;%", "140", "5000+"]
    assert "Minuten, die nachweislich wirken" in main


def academy_main(client):
    html = client.get("/academy").get_data(as_text=True)
    return html[html.index("<main"):html.index("</main>")]


def test_academy_course_schema_lists_all_upcoming_certifications(app, client, admin_id):
    # Die Seite zeigt keine Terminliste mehr; alle kommenden Zertifizierungen
    # stehen weiterhin im Course-Schema, aber weder vergangene noch Termine
    # anderer Kategorien.
    import json
    import re
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    for day in range(1, 9):
        create_event(app, admin_id, title=f"Zertifizierung {day}", category="certification",
                     location=f"Ort {day}",
                     starts_at=now + timedelta(days=day), ends_at=now + timedelta(days=day, hours=1))
    create_event(app, admin_id, title="Alte Zertifizierung", category="certification",
                 starts_at=now - timedelta(days=3), ends_at=now - timedelta(days=2))
    create_event(app, admin_id, title="Anderes Webinar", category="webinar")

    html = client.get("/academy").get_data(as_text=True)
    schemas = [json.loads(block) for block in
               re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S)]
    course = next(schema for schema in schemas if schema.get("@type") == "Course")
    assert [item["location"]["name"] for item in course["hasCourseInstance"]] == [
        f"Ort {day}" for day in range(1, 9)]

    main = academy_main(client)
    assert "Nächste Termine" not in main
    assert "Zertifizierung 1" not in main


def test_academy_buttons_lead_to_contact_sections(client):
    main = academy_main(client)
    contact = client.get("/contact").get_data(as_text=True)
    buttons = {
        "Mehr zur Zertifizierung": "qualifizierung",
        "Gehe zur Inhouse Qualifizierung": "inhouse-qualifizierung",
        "Gehe zu den Qualifizierungsterminen": "qualifizierung",
        "Mehr zur Inhouse Qualifizierung": "inhouse-qualifizierung",
        "Mehr zu den offenen Qualifizierungen": "qualifizierung",
    }
    for label, anchor in buttons.items():
        end = main.index(f">{label}</a>")
        link = main[main.rindex("<a ", 0, end):end]
        assert f'href="/contact#{anchor}"' in link, label
        assert contact.count(f'id="{anchor}"') == 1
    # Formulare oeffnen sich erst auf der Kontaktseite
    assert "data-bs-target" not in main


def test_template_images_exist_and_follow_naming():
    # Kurze Namen nach dem Titel auf der Seite: klein, Bindestriche, keine Umlaute
    from cms.views import app as flask_app
    names = set()
    for folder, _, files in os.walk(os.path.join(flask_app.root_path, "templates")):
        for name in files:
            if not name.endswith(".html"):
                continue
            with open(os.path.join(folder, name), encoding="utf-8") as f:
                names |= set(re.findall(r"filename='img/([^/']+\.\w+)'", f.read()))
    assert "logo.png" in names
    for name in sorted(names):
        assert re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*\.[a-z]+", name), name
        assert os.path.isfile(os.path.join(flask_app.static_folder, "img", name)), name


def test_academy_sections_in_order(client):
    main = academy_main(client)
    kickers = ["Akademie", "Dein Booster im Veränderungsprozess",
               "Feedback von zertifizierten Spiele Coaches",
               "Qualifizierung zum Spiele Coach", "Deine Trainerin"]
    positions = [main.index(f'<p class="kicker mb-2">{kicker}</p>') for kicker in kickers]
    assert positions == sorted(positions)
    assert main.count('class="kicker') == len(kickers)
    assert "Die 2-tägige Qualifizierung beinhaltet:" in main
    # Das Aufklappmenue uebernimmt die Kicker (academy_chapters in base.html)
    html = client.get("/academy").get_data(as_text=True)
    for anchor, kicker in zip(("booster", "stimmen", "qualifizierung", "trainerin"), kickers[1:]):
        assert f'href="/academy#{anchor}">{kicker}</a>' in html
    for removed in ("Aus der Sackgasse ins Handeln kommen", "learning-path", "TODO"):
        assert removed not in main


def test_summary_is_not_a_heading(client):
    # Der Satz ist so gross wie die h2 "Lass uns über dein Vorhaben sprechen",
    # zaehlt aber nicht zur Kapitelstruktur. Er steht unter der Tabelle der
    # Beratungsseite, nicht mehr auf der Indexseite.
    consulting = client.get("/consulting").get_data(as_text=True)
    summary = '<p class="h4 mb-0">Wir spielen nicht, um'
    assert consulting.count(summary) == 1
    assert consulting.index("</table>") < consulting.index(summary) < consulting.index('id="kraft-des-spielens"')
    assert "Wir spielen nicht" not in client.get("/").get_data(as_text=True)


def test_consulting_chapters_match_page(client):
    # Das Aufklappmenue uebernimmt Kicker und Sprungmarken der Sektionen
    # (consulting_chapters in base.html)
    html = client.get("/consulting").get_data(as_text=True)
    main = html[html.index("<main"):html.index("</main>")]
    chapters = re.findall(r'href="/consulting#([^"]+)">([^<]+)</a>', html[:html.index("<main")])
    assert chapters == [
        ("hebel-durch-spiel", "Wirksamer Hebel durch Spielen"),
        ("kraft-des-spielens", "Die transformative Kraft des Spielens"),
        ("volles-potential", "Entfalte das volle Potential"),
        ("referenzen", "Referenzen")]
    for anchor, kicker in chapters:
        section = main[main.index(f'id="{anchor}"'):]
        assert re.search(r'<p class="kicker mb-2">(.*?)</p>', section).group(1) == kicker
    for removed in ("geschaeftsfuehrung", "personal-und-gesundheit"):
        assert removed not in html


def test_consulting_body_text_has_same_size(client):
    # Wie auf der Akademieseite: Nur der Einleitungssatz (fs-4) und der Satz
    # unter der Tabelle (h4) sind groesser, klein sind nur die Funktionen
    # unter den Zitaten. Zwischenueberschriften gibt es nur als Titel der drei
    # Gesundheits-Kacheln.
    html = client.get("/consulting").get_data(as_text=True)
    main = html[html.index("<main"):html.index("</main>")]
    sized = re.findall(r'<p class="([^"]*\b(?:fs-\d|h\d|small)\b[^"]*)"', main)
    assert sized == ["fs-4 mb-4", "h4 mb-0"] + ["small text-muted"] * 4
    assert re.findall(r"<h3[^>]*>(.*?)</h3>", main) == [
        "Mentale Gesundheit", "Resiliente Führung", "Engagierte Teams"]


def test_application_fields_graphic_on_consulting(client):
    # Texte links, Grafik rechts, darunter die Kacheln; die Begriffe stehen
    # nur im Bild, deshalb muss der Alternativtext alle sieben nennen
    html = client.get("/consulting").get_data(as_text=True)
    section = html[html.index('id="kraft-des-spielens"'):html.index('id="volles-potential"')]
    tag = re.search(r'<img src="/static/img/anwendungsfelder\.webp[^>]*>', section)
    columns = [m.start() for m in re.finditer(r'<div class="col-xl-\d[^"]*">', section)]
    assert len(columns) == 2
    for text in ("Seit zehn Jahren", "So vielfältig die", "Das Workshopdesign"):
        assert columns[0] < section.index(text) < columns[1], text
    # So hoch wie der Text (custom.css)
    assert "figure-text-height" in section[columns[1]:tag.start()]
    assert columns[1] < tag.start() < section.index("Hierarchieübergreifend wirksam")
    alt = re.search(r'alt="([^"]*)"', tag.group()).group(1)
    for field in ("Kommunikation und Kooperation", "Betriebliche Gesundheitsförderung",
                  "Arbeitsschutz und Sicherheitskultur", "Diversity und Inklusion",
                  "Nachhaltigkeitstransformation", "Kulturwandel und Resilienzförderung",
                  "Werteentwicklung und -verankerung"):
        assert field in alt


def test_consulting_content(client):
    html = client.get("/consulting").get_data(as_text=True)
    main = html[html.index("<main"):html.index("</main>")]
    hero = main[:main.index('id="hebel-durch-spiel"')]
    assert re.search(r'data-bs-target="#bookingModal"[^>]*>Persönliches Beratungsgespräch</a>', hero)
    names = re.findall(r'<p class="fw-semibold mb-0 mt-3"[^>]*>(.*?)</p>', main)
    assert names == ["Dr. Frank Mindermann-Nogly", "Rebekka Lehmann", "Dr. Lars Börner", "Roland Haug"]
    assert re.findall(r"<li><strong>([\w-]+-Spielraum):", main) == [
        "Auftakt-Spielraum", "Lösungs-Spielraum", "Nachhaltigkeits-Spielraum"]
    for removed in ("Fallbeispiel", "XYZ", "xxx", "yyy", "Angebot für", "engagiert?"):
        assert removed not in main


def test_academy_body_text_has_same_size(client):
    # Diese Absaetze haben die normale Textgroesse, keine Groessenklasse (fs-5)
    main = academy_main(client)
    for text in ("flexibel in deine Angebote", "MENSCH DENK AN DICH® gewann 2026",
                 "Wer kennt das nicht", "Was wäre, wenn", "In nur 90 Minuten",
                 "<strong>Überzeuge dich selbst",
                 "140 zertifizierte Spiele Coaches", "Ob du den Wandel"):
        end = main.index(text)
        assert "fs-" not in main[main.rindex("<p", 0, end):end], text


def test_trainer_photo_on_academy(app, client):
    """Foto mit Bildnachweis in "Deine Trainerin"."""
    main = academy_main(client)
    trainer = main[main.index('id="trainerin"'):]
    assert "img/irene-preussner.webp" in trainer
    assert "Foto: Sebastian Höhn</figcaption>" in trainer
    assert os.path.isfile(os.path.join(app.static_folder, "img/irene-preussner.webp"))


def test_photo_in_academy_hero(app, client):
    """Foto im Kopfbereich im Format 4:3; auf der Seite fehlt kein Foto mehr."""
    main = academy_main(client)
    hero = main[main.index("<h1"):main.index('id="booster"')]
    assert re.findall(r'<img src="/static/([^"?]+)', hero) == ["img/spiele-coach.webp"]
    with Image.open(os.path.join(app.static_folder, "img/spiele-coach.webp")) as photo:
        assert photo.width * 3 == photo.height * 4
    assert 'class="placeholder-media' not in main


def test_photos_in_academy_booster(client):
    """Je ein Foto in den beiden Kacheln von "Dein Booster"."""
    main = academy_main(client)
    booster = main[main.index('id="booster"'):main.index('id="stimmen"')]
    assert re.findall(r'<img src="/static/([^"?]+)', booster) == [
        "img/wandel-im-haus.webp", "img/kunden-begleiten.webp"]
    # Titel unter dem Foto, wie in "Spielend durchstarten" auf der Indexseite
    assert re.findall(r'</figure>\s*<h3 class="h5 mb-2">([^<]+)</h3>', booster) == [
        "Du verantwortest den Wandel im eigenen Haus",
        "Du begleitest deine Kunden im Veränderungsprozess"]


@pytest.mark.parametrize("path", ["/", "/consulting", "/academy", "/contact"])
def test_large_images_are_webp(app, client, path):
    """Alle eingebundenen Bilder existieren; ab 90 KB nur als WebP."""
    html = client.get(path).get_data(as_text=True)
    images = set(re.findall(r'<img[^>]+src="/static/([^"?]+)', html))
    assert images
    for name in images:
        file = os.path.join(app.static_folder, name)
        assert os.path.isfile(file), name
        if not name.endswith((".webp", ".svg")):
            assert os.path.getsize(file) < 90_000, name


def test_photo_in_index_hero(app, client):
    """Foto im Kopfbereich der Indexseite, als Webfassung im Format 4:3."""
    index = client.get("/").get_data(as_text=True)
    hero = index[index.index("<h1"):index.index("Auszeichnungen</p>")]
    assert re.findall(r'<img src="/static/([^"?]+)', hero) == ["img/zukunft-gestalten.webp"]
    assert "Foto: Sebastian Höhn</figcaption>" in hero
    with Image.open(os.path.join(app.static_folder, "img/zukunft-gestalten.webp")) as photo:
        assert photo.width * 3 == photo.height * 4


def test_photo_in_consulting_hero(app, client):
    """Foto im Kopfbereich der Beratungsseite im Format 4:3."""
    html = client.get("/consulting").get_data(as_text=True)
    hero = html[html.index("<h1"):html.index('id="hebel-durch-spiel"')]
    assert re.findall(r'<img src="/static/([^"?]+)', hero) == ["img/veraenderung.webp"]
    with Image.open(os.path.join(app.static_folder, "img/veraenderung.webp")) as photo:
        assert photo.width * 3 == photo.height * 4


def test_film_on_index(app, client):
    """Film als erstes Video der "Einblicke", nicht mehr im Kopfbereich; er
    startet nur auf Klick (mit Ton)."""
    index = client.get("/").get_data(as_text=True)
    hero = index[index.index("<h1"):index.index("Auszeichnungen</p>")]
    assert "<video" not in hero
    insights = index[index.index("Einblicke</p>"):index.index("Projektpartner</p>")]
    assert re.findall(r'video/([\w-]+\.mp4)', insights) == [
        "play2change-film.mp4", "melanie-scharf.mp4", "interview-margot-dietz.mp4"]
    assert "autoplay" not in insights
    assert "twiggy" not in index
    for name in ("video/play2change-film.mp4", "img/video-methode.webp"):
        assert os.path.isfile(os.path.join(app.static_folder, name)), name


def test_videos_get_play_button(client):
    """Jedes Video steckt in .video-embed und behaelt controls: Darauf baut das
    Skript in base.html auf, das die Leiste bis zum Start ausblendet."""
    index = client.get("/").get_data(as_text=True)
    videos = re.findall(r'<div class="([^"]*)">\s*<video ([^>]*)>', index)
    assert len(videos) == index.count("<video ") == 3
    for wrapper, attributes in videos:
        assert "video-embed" in wrapper.split()
        assert "controls" in attributes.split()
        assert "aria-label=" in attributes
    assert '.video-embed video[controls]' in index


def test_twiggy_animation_on_academy(app, client):
    """Animation in der Zertifizierung; alle Dateien aus static/img/twiggy/."""
    academy = client.get("/academy").get_data(as_text=True)
    main = academy_main(client)
    section = main[main.index('id="qualifizierung"'):main.index('id="trainerin"')]
    assert 'class="mdad-twiggy"' in section
    assert section.count('class="tw-t"') == 7
    # Titel steht ueber der Buehne und bleibt stehen; Schluss auf der Buehne,
    # ohne Logo, damit die Liste sichtbar bleibt.
    stage = section.index('class="tw-stage"')
    assert section.index('class="tw-title"') < stage
    assert stage < section.index('class="tw-outro"') < section.index('class="tw-list"')
    assert section.count("twiggy-logo.webp") == 1
    assert "<video" not in main
    assert "spielebox.webp" not in main

    files = set(re.findall(r'(?:src|href)="/static/([^"?]*twiggy[^"?]*)', academy))
    assert files == {"img/twiggy/" + name for name in (
        "twiggy.css", "twiggy.js", "twiggy-body.webp", "twiggy-logo.webp")}
    with open(os.path.join(app.static_folder, "img/twiggy/twiggy.css"), encoding="utf-8") as f:
        images = set(re.findall(r'url\("([^"]+)"\)', f.read()))
    assert images == {"twiggy-bg.webp"}
    # Der Baustein liegt komplett im Ordner, die Seite bindet ihn nur ein.
    with open(os.path.join(app.root_path, "templates/academy.html"), encoding="utf-8") as f:
        template = f.read()
    assert '{% include "twiggy.html" %}' in template
    assert "mdad-twiggy" not in template
    for name in files | {"img/twiggy/twiggy-bg.webp"}:
        assert os.path.isfile(os.path.join(app.static_folder, name)), name


def test_academy_chapters_and_slots_match_page(app, admin_id, client):
    # Jeder Menueeintrag hat sein Sprungziel, und jeder Slot wird ausgegeben.
    import re
    from cms import views
    count = views.PAGE_SLOT_COUNT["academy"]
    for slot in range(1, count + 1):
        create_section(app, admin_id, title=f"Sektion in Slot {slot}", on_academy=True,
                       slot_index_academy=slot, slot_position_academy=1)
    academy = client.get("/academy").get_data(as_text=True)
    anchors = re.findall(r'href="/academy#([^"]+)"', academy)
    assert anchors
    for anchor in anchors:
        assert f'id="{anchor}"' in academy, anchor
    positions = [academy.index(f"Sektion in Slot {slot}") for slot in range(1, count + 1)]
    assert positions == sorted(positions)


def test_upcoming_events_limited_per_category(app, admin_id):
    from cms import views
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    for day in range(1, 6):
        create_event(app, admin_id, title=f"Webinar {day}", category="webinar",
                     starts_at=now + timedelta(days=day), ends_at=now + timedelta(days=day, hours=1))
    with app.app_context():
        upcoming = views.upcoming_events_by_category(limit=3)
    assert [e.title for e in upcoming["webinar"]] == ["Webinar 1", "Webinar 2", "Webinar 3"]


def test_running_event_still_counts_as_upcoming(app, admin_id):
    # Begonnen, aber noch nicht beendet: erscheint weiterhin
    from cms import views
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


def test_uploaded_file_in_subfolder_is_served(app, client):
    import os
    os.makedirs(os.path.join(app.config["UPLOAD_FOLDER"], "articles"))
    with open(os.path.join(app.config["UPLOAD_FOLDER"], "articles", "titel-12345678.webp"), "wb") as f:
        f.write(b"RIFF-test")
    response = client.get("/uploads/articles/titel-12345678.webp")
    assert response.status_code == 200
    response.close()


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
    for path in ("/", "/consulting", "/academy", "/lexicon", "/stories", "/community", "/contact"):
        assert f"<loc>http://localhost{path}</loc>" in xml, path
    assert xml.count("/community/") == 1


def test_robots_txt_points_to_sitemap(client):
    response = client.get("/robots.txt", headers={
        "X-Forwarded-Proto": "https", "X-Forwarded-Host": "playfulfuture.de"})
    assert response.status_code == 200
    assert response.mimetype == "text/plain"
    lines = response.get_data(as_text=True).splitlines()
    assert lines == ["User-agent: *", "Allow: /",
                     "Sitemap: https://playfulfuture.de/sitemap.xml"]


def test_lexicon_preview(client):
    from cms.lexicon_data import build_lexicon
    _groups, terms = build_lexicon()
    slug = next(iter(terms))
    response = client.get(f"/lexicon/{slug}/preview")
    assert response.status_code == 200
    assert terms[slug]["term"] in response.get_data(as_text=True)
    assert client.get("/lexicon/gibt-es-nicht/preview").status_code == 404


@pytest.mark.parametrize("path, expected", [
    ("/", {"mdad", "resilienz-spiele", "play2change", "spiele-coach",
           "spielraum"}),
    ("/consulting", {"bgm", "burnout", "fachkraeftemangel", "innere-kuendigung",
                     "intrinsische-motivation", "ko-kreation",
                     "organisationale-resilienz", "play2change",
                     "psychologische-sicherheit", "resilienz", "selbstwirksamkeit",
                     "soziale-verbundenheit", "teamgeist", "transformation",
                     "veraenderungskompetenz", "widerstand"}),
    ("/academy", {"mdad", "resilienz-spiele", "play2change", "spiele-coach",
                  "change-management", "selbstwirksamkeit", "evidenzbasiert",
                  "organisationale-resilienz", "playful-future", "spielraum"}),
    ("/contact", {"mdad", "play2change", "spiele-coach",
                  "veraenderungskompetenz", "transformation", "evidenzbasiert",
                  "organisationale-resilienz", "soziale-verbundenheit", "playful-future"}),
])
def test_lexicon_links_point_to_existing_terms(client, path, expected):
    # Ein unbekannter Slug wuerde im Lexikon-Fenster ins Leere fuehren.
    from cms.lexicon_data import build_lexicon
    _groups, terms = build_lexicon()
    slugs = set(re.findall(r'data-lexicon="([^"]+)"', client.get(path).get_data(as_text=True)))
    assert slugs == expected
    assert slugs <= set(terms)


def test_lexicon_page_contains_structured_data(client):
    html = client.get("/lexicon").get_data(as_text=True)
    assert "DefinedTermSet" in html


@pytest.mark.parametrize("path", ["/", "/consulting", "/academy", "/stories", "/community",
                                  "/lexicon", "/contact", "/imprint", "/privacy"])
def test_navbar_button_is_the_same_on_all_pages(client, path):
    # Gaeste sehen oben ueberall "Kostenlos mitspielen" (Spiele-Event-Formular);
    # der Login bleibt ueber den Footer erreichbar.
    html = client.get(path).get_data(as_text=True)
    navbar = html[html.index("<nav"):html.index("</nav>")]
    assert navbar.count("btn-maroon") == 1
    assert "#spieleEventModal" in navbar and "Kostenlos mitspielen" in navbar
    assert 'href="/login">Anmelden' in html


def test_navbar_button_hidden_when_logged_in(admin_client):
    html = admin_client.get("/").get_data(as_text=True)
    assert "Kostenlos mitspielen" not in html[html.index("<nav"):html.index("</nav>")]


def test_contact_page_shows_title_and_is_linked(client):
    html = client.get("/contact").get_data(as_text=True)
    main = html[html.index("<main"):html.index("</main>")]
    assert main.count("<h1") == 1 and ">Kontakt</h1>" in main
    navbar = html[html.index("<nav"):html.index("</nav>")]
    assert 'class="nav-link active" href="/contact" aria-current="page">Kontakt' in navbar


def test_contact_page_sections_open_their_forms(client):
    html = client.get("/contact").get_data(as_text=True)
    main = html[html.index("<main"):html.index("</main>")]
    kickers = ["Persönliches Beratungsgespräch", "Spiele Coach Qualifizierung",
               "Dein Anliegen. Dein Spielraum.", "Inhouse Qualifizierung",
               "Wirkung durch Spielen", "Playletter"]
    positions = [main.index(f'<p class="kicker mb-2">{kicker}</p>') for kicker in kickers]
    assert positions == sorted(positions)
    assert "<h2" not in main  # Sektionen ohne Titel
    for modal in ("bookingModal", "spieleCoachModal", "spielraumModal",
                  "inhouseModal", "spieleEventModal"):
        assert main.count(f'data-bs-target="#{modal}"') == 1, modal
        assert html.count(f'id="{modal}"') == 1, modal


def test_index_shows_press_logos_before_free_offer(app, client, admin_id):
    # Slots bleiben von oben nach unten nummeriert: 5 hinter "Bekannt aus",
    # 6 hinter "Kostenfreie Angebote"
    for slot in range(4, 8):
        create_section(app, admin_id, title=f"Sektion in Slot {slot}", on_index=True,
                       slot_index_index=slot, slot_position_index=1)
    html = client.get("/").get_data(as_text=True)
    main = html[html.index("<main"):html.index("</main>")]
    markers = ["Faktencheck</p>", "Sektion in Slot 4", "Bekannt aus</p>",
               "Sektion in Slot 5", "Kostenfreie Angebote</p>", "Sektion in Slot 6",
               "Einblicke</p>", "Sektion in Slot 7"]
    positions = [main.index(marker) for marker in markers]
    assert positions == sorted(positions)


def test_index_shows_partners_after_insights(app, client, admin_id):
    # Slot 7 hinter "Einblicke", 8 hinter "Projektpartner"
    for slot in range(6, 9):
        create_section(app, admin_id, title=f"Sektion in Slot {slot}", on_index=True,
                       slot_index_index=slot, slot_position_index=1)
    html = client.get("/").get_data(as_text=True)
    main = html[html.index("<main"):html.index("</main>")]
    markers = ["Kostenfreie Angebote</p>", "Sektion in Slot 6", "Einblicke</p>", "Sektion in Slot 7",
               "Projektpartner</p>", "Sektion in Slot 8"]
    positions = [main.index(marker) for marker in markers]
    assert positions == sorted(positions)


def test_consulting_table_shows_effect_before_result(client):
    html = client.get("/consulting").get_data(as_text=True)
    table = html[html.index('<table class="table schmerz-table'):html.index("</table>")]
    assert re.findall(r"<th>(.*?)</th>", table) == [
        "Herausforderung", "Wirkung des Spiels", "Ergebnis"]
    assert re.findall(r'data-label="(.*?)"', table) == ["Wirkung des Spiels", "Ergebnis"] * 5


def test_references_on_consulting_page(app, client, admin_id):
    # "Referenzen" steht auf der Beratungs-, nicht mehr auf der Indexseite:
    # Slot 4 davor, 5 dahinter, 6 hinter den kostenfreien Angeboten
    for slot in range(4, 7):
        create_section(app, admin_id, title=f"Sektion in Slot {slot}", on_consulting=True,
                       slot_index_consulting=slot, slot_position_consulting=1)
    html = client.get("/consulting").get_data(as_text=True)
    main = html[html.index("<main"):html.index("</main>")]
    markers = ['id="volles-potential"', "Sektion in Slot 4", 'id="referenzen"',
               "Das erzählen unsere Kunden", "Sektion in Slot 5",
               'id="kostenfreie-angebote"', "Sektion in Slot 6"]
    positions = [main.index(marker) for marker in markers]
    assert positions == sorted(positions)
    assert 'href="/consulting#referenzen"' in html
    assert "Das erzählen unsere Kunden" not in client.get("/").get_data(as_text=True)


def test_script_keeps_play2change_unhyphenated(client):
    # Das Skript steht in base.html und gilt deshalb auf allen Seiten
    for path in ("/", "/consulting", "/academy", "/stories", "/contact", "/lexicon"):
        assert "var term = /play2change©?/i;" in client.get(path).get_data(as_text=True), path


def test_font_sizes_follow_rules(app, client):
    # Regeln in CLAUDE.md, "Schriftgrößen": Fliesstext ohne Groessenklasse, im
    # CSS unter 16 px nur .875rem und .8rem
    for path in ("/", "/consulting", "/academy", "/stories", "/contact", "/lexicon"):
        html = client.get(path).get_data(as_text=True)
        main = html[html.index("<main"):html.index("</main>")]
        assert not re.search(r'class="[^"]*\bfs-[356]\b', main), path
        assert len(re.findall(r'class="[^"]*\bfs-4\b', main)) <= 1, path
    exceptions = {
        ".navbar .btn-toggle-group .btn-maroon",  # Kopfzeile auf dem Smartphone
        ".badge-page-tag", ".manual table",  # Administration
    }
    for name in ("custom.css", "lexicon.css", "ac-formulare.css"):
        with open(os.path.join(app.static_folder, "css", name), encoding="utf-8") as f:
            css = re.sub(r"/\*.*?\*/", "", f.read(), flags=re.S)
        for selector, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
            for size in re.findall(r"font-size:\s*(0?\.\d+)rem", body):
                if selector.strip() not in exceptions:
                    assert float(size) in (.8, .875), (name, selector.strip(), size)


def test_no_large_buttons_on_public_pages(client):
    # Alle Buttons haben die normale Groesse (16 px), btn-lg gibt es nicht
    for path in ("/", "/consulting", "/academy", "/stories", "/contact", "/lexicon"):
        assert "btn-lg" not in client.get(path).get_data(as_text=True), path


def test_offer_buttons_lead_to_contact_sections(client):
    def main_of(path):
        html = client.get(path).get_data(as_text=True)
        return html[html.index("<main"):html.index("</main>")]

    spielraum = 'href="/contact#spielraum" class="btn btn-maroon">Spielraum anfragen</a>'
    index, consulting, contact = main_of("/"), main_of("/consulting"), main_of("/contact")
    # Je zweimal: Angebotskachel und unter den Videos der "Einblicke"
    assert index.count(spielraum) == 2
    assert consulting.count(spielraum) == 2
    # Spiele Coach: Angebotskachel "Zertifizierung", "Einblicke" "Qualifizierung"
    offers, insights = index.split("Spielend vorankommen")
    coach = 'href="/contact#qualifizierung" class="btn btn-maroon">{} anfragen</a>'
    assert offers.count(coach.format("Zertifizierung")) == 1
    assert insights.count(coach.format("Qualifizierung")) == 1
    assert index.count('href="/contact#qualifizierung"') == 2
    for path in ("/consulting", "/academy"):
        assert f'href="{path}" class="btn btn-maroon">Mehr erfahren</a>' in index
    for page in (index, consulting):
        assert "Probespielraum anfragen" not in page
        assert "Weitere Informationen" not in page
    # Die Sprungziele gibt es auf der Kontaktseite genau einmal
    for anchor in ("spielraum", "qualifizierung"):
        assert contact.count(f'id="{anchor}"') == 1


def test_newsletter_form_appears_once_per_page(client):
    # Kontaktseite: direkt auf der Seite, dafuer ohne Newsletter-Fenster
    html = client.get("/contact").get_data(as_text=True)
    main = html[html.index("<main"):html.index("</main>")]
    assert 'class="_form_14"' in main
    assert html.count('class="_form_14"') == 1
    assert 'id="newsletterModal"' not in html
    html = client.get("/").get_data(as_text=True)
    assert html.count('class="_form_14"') == 1
    assert 'id="newsletterModal"' in html


def test_form_modals_use_title_from_activecampaign(client):
    # Titel und Einleitung stehen nur im AC-Formular: kein eigener Titel im
    # Modal-Kopf und keine CSS-Regel, die sie im Formular ausblendet.
    html = client.get("/").get_data(as_text=True)
    for modal in ("spielraum", "spieleCoach", "spieleEvent", "newsletter", "webinar", "inhouse"):
        start = html.index(f'id="{modal}Modal"')
        block = html[start:html.index('class="_form_', start)]
        assert 'aria-label="Formular' in block
        assert "<h2" not in block and "text-secondary" not in block
    css = client.get("/static/css/ac-formulare.css").get_data(as_text=True)
    assert ".modal-body form._form:not(#_) ._field_html" not in css
    assert ".modal-body form._form_" not in css
