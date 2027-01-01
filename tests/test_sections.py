"""Sektionen: anlegen, bearbeiten, loeschen, Platzierung in Slots, Bilder."""

import io
import os

from PIL import Image

from conftest import create_section, create_user, flashes, get, image_bytes, uploaded_files
from cms.models import Section, db
from cms import views


def sections(app):
    with app.app_context():
        items = Section.query.order_by(Section.id).all()
        for item in items:
            db.session.expunge(item)
        return items


def slot_of(app, section_id, page):
    item = get(app, Section, section_id)
    return getattr(item, f"slot_index_{page}"), getattr(item, f"slot_position_{page}")


def test_add_section_form_lists_slots(app, admin_client, admin_id):
    create_section(app, admin_id, on_index=True, slot_index_index=2, slot_position_index=1)
    html = admin_client.get("/add-section").get_data(as_text=True)
    assert "Slot 1" in html
    assert "Slot 2a" in html and "Slot 2b" in html


def test_add_section_on_two_pages(app, admin_client, admin_id):
    response = admin_client.post("/add-section", data={
        "title": "Neue Sektion", "kicker": "Kicker", "description": "D", "body": "Text",
        "on_index": "1", "slot_index": "3:1", "on_academy": "1", "slot_academy": "2:1",
        "image_position": "left",
    })
    assert response.headers["Location"] == "/dashboard"
    [item] = sections(app)
    assert (item.title, item.kicker, item.image_position) == ("Neue Sektion", "Kicker", "left")
    assert (item.on_index, item.on_consulting, item.on_academy) == (True, False, True)
    assert slot_of(app, item.id, "index") == (3, 1)
    assert slot_of(app, item.id, "academy") == (2, 1)
    assert slot_of(app, item.id, "consulting") == (None, None)
    assert item.user_id == admin_id


def test_add_section_invalid_image_position_falls_back(app, admin_client):
    admin_client.post("/add-section", data={"title": "T", "body": "B", "image_position": "oben"})
    assert sections(app)[0].image_position == "right"


def test_add_section_requires_valid_slot(app, admin_client):
    for slot in ("", "99:1", "x:1", "1:0", "1"):
        response = admin_client.post("/add-section", data={
            "title": "T", "body": "B", "on_consulting": "1", "slot_consulting": slot})
        assert response.headers["Location"] == "/add-section", slot
    assert sections(app) == []
    assert any("gültigen Slot" in m for m in flashes(admin_client))


def test_insert_before_existing_section_renumbers(app, admin_client, admin_id):
    first = create_section(app, admin_id, title="Erste", on_index=True,
                           slot_index_index=1, slot_position_index=1)
    admin_client.post("/add-section", data={
        "title": "Davor", "body": "B", "on_index": "1", "slot_index": "1:1"})
    new = [s for s in sections(app) if s.title == "Davor"][0]
    assert slot_of(app, new.id, "index") == (1, 1)
    assert slot_of(app, first, "index") == (1, 2)
    html = admin_client.get("/").get_data(as_text=True)
    assert html.index("Davor") < html.index("Erste")


def test_insert_position_beyond_end_is_clamped(app, admin_client, admin_id):
    create_section(app, admin_id, on_index=True, slot_index_index=1, slot_position_index=1)
    admin_client.post("/add-section", data={
        "title": "Ans Ende", "body": "B", "on_index": "1", "slot_index": "1:50"})
    new = [s for s in sections(app) if s.title == "Ans Ende"][0]
    assert slot_of(app, new.id, "index") == (1, 2)


def test_add_section_with_landscape_and_portrait_image(app, admin_client):
    for orientation, size in (("landscape", (1280, 715)), ("portrait", (900, 1200))):
        admin_client.post("/add-section", content_type="multipart/form-data", data={
            "title": orientation, "body": "B", "image_orientation": orientation,
            "image": (image_bytes(1000, 1000), "bild.png")})
    for item, size in zip(sections(app), [(1280, 715), (900, 1200)]):
        with Image.open(os.path.join(app.config["UPLOAD_FOLDER"], item.image_filename)) as img:
            assert img.size == size
        assert item.image_filename.startswith(f"sections/{item.title}-")


def test_add_section_rejects_bad_image(app, admin_client):
    for name, data in (("x.pdf", image_bytes()), ("x.png", io.BytesIO(b"kaputt"))):
        response = admin_client.post("/add-section", content_type="multipart/form-data", data={
            "title": "T", "body": "B", "image": (data, name)})
        assert response.headers["Location"] == "/add-section"
    assert sections(app) == []


def test_dashboard_shows_slot_labels(app, admin_client, admin_id):
    create_section(app, admin_id, title="A", on_index=True, slot_index_index=4, slot_position_index=1)
    create_section(app, admin_id, title="B", on_index=True, slot_index_index=4, slot_position_index=2)
    create_section(app, admin_id, title="C", on_consulting=True,
                   slot_index_consulting=1, slot_position_consulting=1)
    html = admin_client.get("/dashboard").get_data(as_text=True)
    assert "Indexseite: Slot 4a" in html
    assert "Indexseite: Slot 4b" in html
    assert "Beratung: Slot 1" in html


def test_edit_section_form_loads(app, admin_client, admin_id):
    item_id = create_section(app, admin_id, title="Bearbeiten", on_index=True,
                             slot_index_index=2, slot_position_index=1)
    html = admin_client.get(f"/edit-section/{item_id}").get_data(as_text=True)
    assert "Bearbeiten" in html
    assert 'value="2:1"' in html


def test_edit_section_moves_and_clears_slots(app, admin_client, admin_id):
    item_id = create_section(app, admin_id, title="Alt", on_index=True, on_consulting=True,
                             slot_index_index=1, slot_position_index=1,
                             slot_index_consulting=1, slot_position_consulting=1)
    response = admin_client.post(f"/edit-section/{item_id}", data={
        "title": " Neu ", "kicker": " K ", "description": " D ", "body": " Text ",
        "on_index": "1", "slot_index": "5:1", "image_position": "left"})
    assert response.headers["Location"] == "/dashboard"
    item = get(app, Section, item_id)
    assert (item.title, item.kicker, item.description, item.body) == ("Neu", "K", "D", "Text")
    assert item.image_position == "left"
    assert (item.on_index, item.on_consulting) == (True, False)
    assert slot_of(app, item_id, "index") == (5, 1)
    assert slot_of(app, item_id, "consulting") == (None, None)
    assert "Sektion aktualisiert." in flashes(admin_client)


def test_edit_section_keeps_title_and_body_when_empty(app, admin_client, admin_id):
    item_id = create_section(app, admin_id, title="Bleibt", body="Auch")
    admin_client.post(f"/edit-section/{item_id}", data={"title": "", "body": "  ",
                                                        "image_position": "quer"})
    item = get(app, Section, item_id)
    assert (item.title, item.body, item.image_position) == ("Bleibt", "Auch", "right")


def test_edit_section_requires_valid_slot(app, admin_client, admin_id):
    item_id = create_section(app, admin_id)
    response = admin_client.post(f"/edit-section/{item_id}", data={"on_academy": "1",
                                                                   "slot_academy": "9:1"})
    assert response.headers["Location"] == f"/edit-section/{item_id}"
    assert get(app, Section, item_id).on_academy is False


def test_edit_section_image_replace_and_delete(app, admin_client):
    admin_client.post("/add-section", content_type="multipart/form-data", data={
        "title": "T", "body": "B", "image": (image_bytes(), "a.png")})
    item = sections(app)[0]
    old = item.image_filename
    admin_client.post(f"/edit-section/{item.id}", content_type="multipart/form-data", data={
        "image_orientation": "portrait", "image": (image_bytes(), "b.png")})
    item = get(app, Section, item.id)
    assert item.image_filename != old
    assert uploaded_files(app) == [item.image_filename]

    admin_client.post(f"/edit-section/{item.id}", data={"delete_image": "1"})
    assert get(app, Section, item.id).image_filename is None
    assert uploaded_files(app) == []


def test_edit_section_rejects_bad_image(app, admin_client, admin_id):
    item_id = create_section(app, admin_id)
    response = admin_client.post(f"/edit-section/{item_id}", content_type="multipart/form-data",
                                 data={"image": (io.BytesIO(b"kaputt"), "x.png")})
    assert response.headers["Location"] == f"/edit-section/{item_id}"
    assert any("Nur Bilddateien" in m for m in flashes(admin_client))


def test_cannot_edit_or_delete_foreign_section(app, admin_client):
    other = create_user(app, username="admin2")
    item_id = create_section(app, other, title="Fremd")
    assert admin_client.get(f"/edit-section/{item_id}").headers["Location"] == "/dashboard"
    admin_client.post(f"/edit-section/{item_id}", data={"title": "Geaendert"})
    admin_client.post(f"/delete-section/{item_id}")
    assert get(app, Section, item_id).title == "Fremd"


def test_missing_section_is_404(admin_client):
    assert admin_client.get("/edit-section/999").status_code == 404
    assert admin_client.post("/delete-section/999").status_code == 404


def test_delete_section_with_image(app, admin_client):
    admin_client.post("/add-section", content_type="multipart/form-data", data={
        "title": "T", "body": "B", "image": (image_bytes(), "a.png")})
    item = sections(app)[0]
    admin_client.post(f"/delete-section/{item.id}")
    assert sections(app) == []
    assert uploaded_files(app) == []
    assert "Sektion gelöscht." in flashes(admin_client)


# ---------------------------------------------------------------------------
# Slot-Hilfsfunktionen (views.py)
# ---------------------------------------------------------------------------

def test_parse_slot_value():
    assert views.parse_slot_value("2:3", "index") == (2, 3)
    assert views.parse_slot_value("8:1", "index") == (8, 1)
    for value in (None, "", "2", "a:1", "1:b", "0:1", "10:1", "1:0"):
        assert views.parse_slot_value(value, "index") is None, value
    assert views.parse_slot_value("7:1", "consulting") is None  # Beratung hat 6 Slots


def test_slot_options_exclude_current_section(app, admin_id):
    section_id = create_section(app, admin_id, on_index=True, slot_index_index=1, slot_position_index=1)
    with app.app_context():
        assert views.slot_options("index")[:2] == [("1:1", "Slot 1a"), ("1:2", "Slot 1b")]
        assert views.slot_options("index", exclude_section_id=section_id)[0] == ("1:1", "Slot 1")
        assert len(views.slot_options("consulting")) == 6


def test_dashboard_slot_labels_ignore_foreign_sections(app, admin_client, admin_id):
    other = create_user(app, username="admin2")
    create_section(app, other, title="Fremd", on_index=True, slot_index_index=1, slot_position_index=1)
    create_section(app, admin_id, title="Eigen", on_index=True, slot_index_index=1, slot_position_index=2)
    html = admin_client.get("/dashboard").get_data(as_text=True)
    assert "Indexseite: Slot 1b" in html
