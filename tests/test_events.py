"""Termine: anlegen, bearbeiten, loeschen, vergangene loeschen, Zeitzonen
und Anzeige-Filter."""

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from conftest import create_event, create_user, flashes, get
from cms.models import Event, db
from cms import views

FORM = {
    "title": "Webinar Resilienz", "subtitle": "Einstieg", "location": "Online",
    "category": "webinar",
    "starts_at_date": "2030-03-10", "starts_at_time": "10:00",
    "ends_at_date": "2030-03-10", "ends_at_time": "11:30",
}


def events(app):
    with app.app_context():
        items = Event.query.order_by(Event.id).all()
        for item in items:
            db.session.expunge(item)
        return items


def test_add_event_form_lists_categories(admin_client):
    html = admin_client.get("/add-event").get_data(as_text=True)
    assert "Spiele Coach Zertifizierung" in html


def test_add_event_stores_utc(app, admin_client, admin_id):
    response = admin_client.post("/add-event", data=FORM)
    assert response.headers["Location"] == "/dashboard"
    [item] = events(app)
    # 10:00 Berliner Zeit im Maerz (MEZ, UTC+1) = 09:00 UTC
    assert item.starts_at == datetime(2030, 3, 10, 9, 0)
    assert item.ends_at == datetime(2030, 3, 10, 10, 30)
    assert (item.title, item.subtitle, item.location, item.category) == (
        "Webinar Resilienz", "Einstieg", "Online", "webinar")
    assert item.all_day is False
    assert item.user_id == admin_id
    assert "Termin hinzugefügt!" in flashes(admin_client)


def test_add_event_summer_time(app, admin_client):
    admin_client.post("/add-event", data=dict(FORM, starts_at_date="2030-07-01",
                                              ends_at_date="2030-07-01"))
    assert events(app)[0].starts_at == datetime(2030, 7, 1, 8, 0)  # MESZ, UTC+2


def test_add_all_day_event_ignores_time(app, admin_client):
    admin_client.post("/add-event", data=dict(FORM, all_day="1", starts_at_time="",
                                              ends_at_date="2030-03-11", ends_at_time=""))
    item = events(app)[0]
    assert item.all_day is True
    assert item.starts_at == datetime(2030, 3, 9, 23, 0)  # 00:00 Berliner Zeit


@pytest.mark.parametrize("change,message", [
    ({"starts_at_date": ""}, "gültiges Start- und Enddatum"),
    ({"ends_at_time": ""}, "gültiges Start- und Enddatum"),
    ({"starts_at_date": "10.03.2030"}, "gültiges Start- und Enddatum"),
    ({"ends_at_time": "09:00"}, "Enddatum darf nicht vor dem Startdatum"),
    ({"category": "party"}, "gültige Eventkategorie"),
])
def test_add_event_validation(app, admin_client, change, message):
    response = admin_client.post("/add-event", data=dict(FORM, **change))
    assert response.headers["Location"] == "/add-event"
    assert events(app) == []
    assert any(message in m for m in flashes(admin_client))


def test_edit_event_form_prefills_local_time(app, admin_client, admin_id):
    item_id = create_event(app, admin_id, starts_at=datetime(2030, 3, 10, 9, 0),
                           ends_at=datetime(2030, 3, 10, 10, 0))
    html = admin_client.get(f"/edit-event/{item_id}").get_data(as_text=True)
    assert 'value="2030-03-10"' in html
    assert 'value="10:00"' in html


def test_edit_event(app, admin_client, admin_id):
    item_id = create_event(app, admin_id)
    response = admin_client.post(f"/edit-event/{item_id}", data=dict(
        FORM, title=" Neu ", subtitle=" Neuer Untertitel ", location=" Hamburg ",
        category="trial"))
    assert response.headers["Location"] == "/dashboard"
    item = get(app, Event, item_id)
    assert (item.title, item.subtitle, item.location, item.category) == (
        "Neu", "Neuer Untertitel", "Hamburg", "trial")
    assert item.starts_at == datetime(2030, 3, 10, 9, 0)
    assert "Termin aktualisiert." in flashes(admin_client)


def test_edit_event_keeps_title_and_location_when_empty(app, admin_client, admin_id):
    item_id = create_event(app, admin_id, title="Bleibt", location="Auch")
    admin_client.post(f"/edit-event/{item_id}", data=dict(FORM, title=" ", location=""))
    item = get(app, Event, item_id)
    assert (item.title, item.location) == ("Bleibt", "Auch")


@pytest.mark.parametrize("change", [
    {"starts_at_date": ""}, {"ends_at_date": "2030-03-09"}, {"category": ""},
])
def test_edit_event_validation(app, admin_client, admin_id, change):
    item_id = create_event(app, admin_id, title="Original")
    response = admin_client.post(f"/edit-event/{item_id}", data=dict(FORM, title="X", **change))
    assert response.headers["Location"] == f"/edit-event/{item_id}"
    assert get(app, Event, item_id).title == "Original"


def test_cannot_edit_or_delete_foreign_event(app, admin_client):
    other = create_user(app, username="admin2")
    item_id = create_event(app, other, title="Fremd")
    assert admin_client.get(f"/edit-event/{item_id}").headers["Location"] == "/dashboard"
    admin_client.post(f"/edit-event/{item_id}", data=dict(FORM, title="Geaendert"))
    admin_client.post(f"/delete-event/{item_id}")
    assert get(app, Event, item_id).title == "Fremd"


def test_missing_event_is_404(admin_client):
    assert admin_client.get("/edit-event/999").status_code == 404
    assert admin_client.post("/delete-event/999").status_code == 404


def test_delete_event(app, admin_client, admin_id):
    item_id = create_event(app, admin_id)
    assert admin_client.post(f"/delete-event/{item_id}").headers["Location"] == "/dashboard"
    assert events(app) == []
    assert "Termin gelöscht." in flashes(admin_client)


def test_delete_past_events(app, admin_client, admin_id):
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    create_event(app, admin_id, title="Vorbei", starts_at=now - timedelta(days=2),
                 ends_at=now - timedelta(days=1))
    create_event(app, admin_id, title="Kommt noch")
    other = create_user(app, username="admin2")
    create_event(app, other, title="Fremd vorbei", starts_at=now - timedelta(days=2),
                 ends_at=now - timedelta(days=1))

    assert "1 Termin ist" in admin_client.get("/dashboard").get_data(as_text=True)
    response = admin_client.post("/delete-past-events")
    assert response.headers["Location"] == "/dashboard#events"
    assert sorted(e.title for e in events(app)) == ["Fremd vorbei", "Kommt noch"]
    assert "1 vergangener Termin gelöscht." in flashes(admin_client)

    admin_client.post("/delete-past-events")
    assert "Es gibt keine vergangenen Termine." in flashes(admin_client)


def test_delete_several_past_events_message(app, admin_client, admin_id):
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    for _ in range(2):
        create_event(app, admin_id, starts_at=now - timedelta(days=2), ends_at=now - timedelta(days=1))
    admin_client.post("/delete-past-events")
    assert "2 vergangene Termine gelöscht." in flashes(admin_client)


def test_dashboard_lists_own_events(app, admin_client, admin_id):
    create_event(app, admin_id, title="Mein Termin")
    html = admin_client.get("/dashboard").get_data(as_text=True)
    assert "Mein Termin" in html


# ---------------------------------------------------------------------------
# Template-Filter und Zeit-Hilfsfunktionen
# ---------------------------------------------------------------------------

def test_datetime_filters_convert_to_berlin_time():
    utc_naive = datetime(2030, 1, 15, 23, 30)
    assert views.datetimeformat(utc_naive) == "16.01.2030 00:30"
    assert views.datetimeformat(utc_naive.replace(tzinfo=timezone.utc), "%H:%M") == "00:30"
    assert views.datetimeformat(None) == ""
    assert views.dateinput(utc_naive) == "2030-01-16"
    assert views.timeinput(utc_naive) == "00:30"
    assert views.dateinput(None) == "" and views.timeinput(None) == ""


def test_parse_local_datetime():
    assert views.parse_local_datetime("2030-01-01T12:00") == datetime(2030, 1, 1, 11, 0, tzinfo=timezone.utc)
    assert views.parse_local_datetime("") is None
    assert views.parse_local_datetime("morgen") is None


def test_event_category_filters():
    assert views.eventcategorylabel("inhouse") == "Probe Spielraum"
    assert views.eventcategorylabel("unbekannt") == "unbekannt"
    assert views.eventcategoryicon("webinar") == "camera-video"
    assert views.eventcategoryicon("unbekannt") == "calendar-event"
    assert views.eventcategorymodal("certification") == "spieleCoachModal"
    assert views.eventcategorymodal("inhouse") is None


@pytest.mark.parametrize("all_day,start,end,expected", [
    (True, datetime(2030, 5, 1, 22), datetime(2030, 5, 1, 22), "02.05.2030"),
    (True, datetime(2030, 5, 1, 22), datetime(2030, 5, 2, 22), "02.05.2030 – 03.05.2030"),
    (False, datetime(2030, 5, 2, 8), datetime(2030, 5, 2, 10), "02.05.2030, 10:00 – 12:00"),
    (False, datetime(2030, 5, 2, 8), None, "02.05.2030, 10:00"),
    (False, datetime(2030, 5, 2, 8), datetime(2030, 5, 3, 8), "02.05.2030 10:00 – 03.05.2030 10:00"),
])
def test_eventdaterange(all_day, start, end, expected):
    item = SimpleNamespace(all_day=all_day, starts_at=start, ends_at=end)
    assert views.eventdaterange(item) == expected


def test_keep_terms_filter():
    result = str(views.keep_terms("Mit play2change© & <b>"))
    assert '<span class="text-nowrap">play2change©</span>' in result
    assert "&amp; &lt;b&gt;" in result
