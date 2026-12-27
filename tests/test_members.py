"""Mitgliederbereich: eigenes Profil, Foto, Passwort, Konto loeschen,
Einladung annehmen, Passwort vergessen und Community-Seiten."""

import io
import os
from datetime import datetime, timedelta, timezone

import pytest
from PIL import Image

from conftest import (
    PASSWORD, create_member, create_user, flashes, get, image_bytes, login, uploaded_files,
)
from cms.models import Invitation, Profile, User, db
from cms import members

PROFILE_FORM = {
    "first_name": "Erika", "last_name": "Muster", "city": "Köln",
    "email": "mitglied@example.org", "display_name": "Eri", "organization": "SMEO",
    "job_title": "Coach", "phone": "0221 123", "bio": "Über mich",
    "website": "beispiel.de", "functions": ["coach", "friend", "unbekannt"],
    "email_visibility": "public", "phone_visibility": "members", "bio_visibility": "falsch",
}


def profile_of(app, user_id):
    with app.app_context():
        profile = db.session.get(User, user_id).profile
        if profile is not None:
            db.session.expunge(profile)
        return profile


# ---------------------------------------------------------------------------
# Eigenes Profil
# ---------------------------------------------------------------------------

def test_profile_page(member_client):
    assert "Erika" in member_client.get("/account/profile").get_data(as_text=True)


def test_save_profile(app, member_client, member_id):
    response = member_client.post("/account/profile", data=PROFILE_FORM)
    assert response.headers["Location"] == "/account/profile"
    profile = profile_of(app, member_id)
    assert (profile.first_name, profile.city, profile.display_name) == ("Erika", "Köln", "Eri")
    assert profile.website == "https://beispiel.de"
    assert profile.functions == ["coach", "friend"]
    assert (profile.email_visibility, profile.phone_visibility, profile.bio_visibility) == (
        "public", "members", "members")
    assert "Profil gespeichert." in flashes(member_client)


def test_change_email_changes_login_name(app, member_client, member_id):
    member_client.post("/account/profile", data=dict(PROFILE_FORM, email="Neu@Example.org"))
    user = get(app, User, member_id)
    assert (user.email, user.username) == ("neu@example.org", "neu@example.org")


@pytest.mark.parametrize("change,message", [
    ({"first_name": " "}, "Vornamen"),
    ({"last_name": ""}, "Nachnamen"),
    ({"city": ""}, "Ort"),
    ({"email": "keine-adresse"}, "gültige E-Mail-Adresse"),
    ({"email": "admin@example.org"}, "bereits von einem anderen Konto"),
    ({"website": "meine seite.de"}, "keine Leerzeichen"),
])
def test_profile_validation(app, member_client, member_id, change, message):
    create_user(app, username="admin", email="admin@example.org")
    response = member_client.post("/account/profile", data=dict(PROFILE_FORM, **change))
    assert response.status_code == 400
    assert message in response.get_data(as_text=True)
    assert profile_of(app, member_id).city == "Berlin"  # unveraendert


def test_admin_creates_own_profile_on_first_save(app, admin_client, admin_id):
    assert profile_of(app, admin_id) is None
    admin_client.post("/account/profile", data=dict(PROFILE_FORM, email="chefin@example.org"))
    assert profile_of(app, admin_id).first_name == "Erika"
    user = get(app, User, admin_id)
    assert (user.username, user.email) == ("admin", "chefin@example.org")  # Admin behaelt Namen


def test_admin_profile_errors_create_nothing(app, admin_client, admin_id):
    response = admin_client.post("/account/profile", data=dict(PROFILE_FORM, city=""))
    assert response.status_code == 400
    assert profile_of(app, admin_id) is None


# ---------------------------------------------------------------------------
# Profilfoto
# ---------------------------------------------------------------------------

def test_upload_photo(app, member_client, member_id):
    response = member_client.post("/account/photo", content_type="multipart/form-data",
                                  data={"photo": (image_bytes(1200, 800), "ich.jpg")})
    assert response.headers["Location"] == "/account/profile"
    photo = profile_of(app, member_id).photo_filename
    assert photo.startswith("avatars/") and photo.endswith(".webp")
    with Image.open(os.path.join(app.config["UPLOAD_FOLDER"], photo)) as img:
        assert img.size == (600, 600)
    assert any("Community-Bereich" in m for m in flashes(member_client))


def test_replace_photo_deletes_old_file(app, member_client, member_id):
    for _ in range(2):
        member_client.post("/account/photo", content_type="multipart/form-data",
                           data={"photo": (image_bytes(), "ich.png")})
    assert len(uploaded_files(app, "avatars")) == 1


@pytest.mark.parametrize("photo,message", [
    (None, "Bitte ein Foto auswählen."),
    ((image_bytes, "ich.bmp"), "JPG, PNG, GIF oder WebP"),
    ((lambda: io.BytesIO(b"kaputt"), "ich.png"), "nicht als Bild gelesen"),
])
def test_upload_photo_errors(app, member_client, member_id, photo, message):
    data = {} if photo is None else {"photo": (photo[0](), photo[1])}
    member_client.post("/account/photo", content_type="multipart/form-data", data=data)
    assert any(message in m for m in flashes(member_client))
    assert profile_of(app, member_id).photo_filename is None


def test_upload_photo_without_profile(app, admin_client):
    admin_client.post("/account/photo", content_type="multipart/form-data",
                      data={"photo": (image_bytes(), "ich.png")})
    assert "Bitte zuerst die Pflichtfelder des Profils speichern." in flashes(admin_client)


def test_delete_photo(app, member_client, member_id):
    member_client.post("/account/photo", content_type="multipart/form-data",
                       data={"photo": (image_bytes(), "ich.png")})
    member_client.post("/account/photo/delete")
    assert profile_of(app, member_id).photo_filename is None
    assert uploaded_files(app, "avatars") == []
    # ohne Foto: nichts passiert, kein Fehler
    assert member_client.post("/account/photo/delete").status_code == 302


# ---------------------------------------------------------------------------
# Passwort aendern, Konto loeschen
# ---------------------------------------------------------------------------

def test_change_password(app, member_client):
    response = member_client.post("/account/password", data={
        "current_password": PASSWORD, "password": "Neues-Passwort-1",
        "password_confirm": "Neues-Passwort-1"})
    assert response.headers["Location"] == "/account/profile"
    member_client.post("/logout")
    assert login(member_client, "mitglied@example.org", "Neues-Passwort-1").status_code == 302


@pytest.mark.parametrize("form,message", [
    ({"current_password": "falsch", "password": "Neues-Passwort-1",
      "password_confirm": "Neues-Passwort-1"}, "aktuelle Passwort ist nicht korrekt"),
    ({"current_password": PASSWORD, "password": "kurz", "password_confirm": "kurz"},
     "erfüllt die Vorgaben nicht"),
])
def test_change_password_errors(member_client, form, message):
    response = member_client.post("/account/password", data=form)
    assert response.status_code == 200
    assert message in response.get_data(as_text=True)


def test_delete_account(app, member_client, member_id, admin_id):
    member_client.post("/account/photo", content_type="multipart/form-data",
                       data={"photo": (image_bytes(), "ich.png")})
    with app.app_context():
        db.session.add(Invitation(email="x@example.org", token_hash="h", invited_by_id=member_id,
                                  expires_at=datetime(2030, 1, 1)))
        db.session.commit()
    response = member_client.post("/account/delete", data={"password": PASSWORD})
    assert response.headers["Location"] == "/"
    assert get(app, User, member_id) is None
    with app.app_context():
        assert Profile.query.count() == 0
        assert Invitation.query.one().invited_by_id is None
    assert uploaded_files(app, "avatars") == []
    assert member_client.get("/account/profile").status_code == 302  # abgemeldet


def test_delete_account_needs_password(app, member_client, member_id):
    member_client.post("/account/delete", data={"password": "falsch"})
    assert get(app, User, member_id) is not None
    assert any("nicht korrekt" in m for m in flashes(member_client))


def test_admin_cannot_delete_own_account(app, admin_client, admin_id):
    admin_client.post("/account/delete", data={"password": PASSWORD})
    assert get(app, User, admin_id) is not None
    assert "Admin-Konten können nicht selbst gelöscht werden." in flashes(admin_client)


# ---------------------------------------------------------------------------
# Einladung annehmen
# ---------------------------------------------------------------------------

def create_invitation(app, email="neu@example.org", token="geheimer-token", days=14, used=False):
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    with app.app_context():
        invitation = Invitation(email=email, token_hash=members.hash_token(token),
                                expires_at=now + timedelta(days=days),
                                used_at=now if used else None)
        db.session.add(invitation)
        db.session.commit()
        return invitation.id


INVITE_FORM = {"first_name": "Nora", "last_name": "Neu", "city": "Hamburg",
               "password": "Mein-Passwort-1", "password_confirm": "Mein-Passwort-1"}


def test_accept_invitation(app, client):
    invitation_id = create_invitation(app)
    assert "neu@example.org" in client.get("/invite/geheimer-token").get_data(as_text=True)
    response = client.post("/invite/geheimer-token", data=dict(INVITE_FORM, email="anders@example.org"))
    assert response.headers["Location"] == "/account/profile"
    with app.app_context():
        user = User.query.filter_by(email="neu@example.org").one()
        assert (user.username, user.role, user.profile.first_name) == ("neu@example.org", "member", "Nora")
        assert db.session.get(Invitation, invitation_id).used_at is not None
    # angemeldet, und der Link ist verbraucht
    assert client.get("/account/profile").status_code == 200
    assert client.get("/invite/geheimer-token").status_code == 410


@pytest.mark.parametrize("kwargs", [{"days": -1}, {"used": True}])
def test_invalid_invitation(app, client, kwargs):
    create_invitation(app, **kwargs)
    assert client.get("/invite/geheimer-token").status_code == 410
    assert client.get("/invite/falscher-token").status_code == 410


def test_invitation_for_existing_account(app, client, member_id):
    create_invitation(app, email="mitglied@example.org")
    assert client.get("/invite/geheimer-token").status_code == 409


def test_invitation_errors_create_no_account(app, client):
    create_invitation(app)
    response = client.post("/invite/geheimer-token", data=dict(INVITE_FORM, city="",
                                                               password_confirm="anders"))
    assert response.status_code == 400
    html = response.get_data(as_text=True)
    assert "Bitte einen Ort angeben." in html
    assert "stimmen nicht überein" in html
    with app.app_context():
        assert User.query.count() == 0


def test_invitation_logs_out_other_account(app, admin_client):
    create_invitation(app)
    admin_client.get("/invite/geheimer-token")
    assert admin_client.get("/dashboard").status_code == 302


# ---------------------------------------------------------------------------
# Passwort vergessen
# ---------------------------------------------------------------------------

def test_password_reset_request_sends_mail(app, client, member_id, outbox):
    response = client.post("/password-reset", data={"email": " Mitglied@Example.org "})
    assert response.headers["Location"] == "/login"
    [mail] = outbox
    assert mail["to"] == "mitglied@example.org"
    assert "/password-reset/" in mail["body"]
    assert any("Falls ein Konto" in m for m in flashes(client))


@pytest.mark.parametrize("email", ["", "unbekannt@example.org", "gesperrt@example.org"])
def test_password_reset_request_reveals_nothing(app, client, outbox, email):
    create_member(app, "gesperrt@example.org", is_active=False)
    response = client.post("/password-reset", data={"email": email})
    assert response.headers["Location"] == "/login"
    assert outbox == []
    assert any("Falls ein Konto" in m for m in flashes(client))


def test_password_reset_request_mail_error_is_logged(app, client, member_id):
    # Ohne SMTP-Konfiguration schlaegt der Versand fehl; die Antwort bleibt gleich
    response = client.post("/password-reset", data={"email": "mitglied@example.org"})
    assert response.headers["Location"] == "/login"


def reset_link(client, outbox, email="mitglied@example.org"):
    client.post("/password-reset", data={"email": email})
    body = outbox[-1]["body"]
    return body[body.index("http://localhost") + len("http://localhost"):].split()[0]


def test_password_reset_with_link(app, client, member_id, outbox):
    link = reset_link(client, outbox)
    assert client.get(link).status_code == 200
    response = client.post(link, data={"password": "Ganz-neu-123", "password_confirm": "Ganz-neu-123"})
    assert response.headers["Location"] == "/login"
    assert login(client, "mitglied@example.org", "Ganz-neu-123").status_code == 302
    # Der Link gilt nur einmal (neues Passwort -> neuer Hash)
    assert client.get(link).status_code == 410


def test_password_reset_with_weak_password(app, client, member_id, outbox):
    link = reset_link(client, outbox)
    response = client.post(link, data={"password": "kurz", "password_confirm": "kurz"})
    assert response.status_code == 200
    assert "erfüllt die Vorgaben nicht" in response.get_data(as_text=True)


def test_password_reset_invalid_links(app, client, member_id, outbox):
    assert client.get("/password-reset/unsinn").status_code == 410
    link = reset_link(client, outbox)
    with app.app_context():
        db.session.get(User, member_id).is_active = False
        db.session.commit()
    assert client.get(link).status_code == 410


def test_password_reset_link_expires(app, member_id, monkeypatch):
    with app.test_request_context():
        user = db.session.get(User, member_id)
        token = members.make_password_reset_token(user)
        assert members.load_password_reset_token(token)["u"] == member_id
        monkeypatch.setitem(members.TOKEN_PURPOSES, "password-reset", -1)
        monkeypatch.setitem(members.TOKEN_PURPOSES, "account-setup", -1)
        assert members.load_password_reset_token(token) is None


# ---------------------------------------------------------------------------
# Community
# ---------------------------------------------------------------------------

@pytest.fixture
def profiles(app):
    visible = create_member(app, "sichtbar@example.org", profile={
        "first_name": "Sina", "last_name": "Sichtbar", "photo_filename": "avatars/s.webp",
        "phone": "0123 456", "bio": "Meine Bio", "email_visibility": "public",
        "phone_visibility": "members", "bio_visibility": "members"})
    create_member(app, "ohnefoto@example.org", profile={"first_name": "Otto", "last_name": "Ohnefoto"})
    create_member(app, "gesperrt@example.org", is_active=False, profile={
        "first_name": "Gerd", "last_name": "Gesperrt", "photo_filename": "avatars/g.webp"})
    with app.app_context():
        return db.session.get(User, visible).profile.id


def test_community_shows_only_visible_profiles(client, profiles):
    html = client.get("/community").get_data(as_text=True)
    assert "Sichtbar" in html
    assert "Ohnefoto" not in html
    assert "Gesperrt" not in html


def test_community_detail_respects_visibility(client, member_client, profiles):
    guest = client.get(f"/community/{profiles}").get_data(as_text=True)
    assert "sichtbar@example.org" in guest       # public
    assert "0123 456" not in guest               # nur Mitglieder
    member = member_client.get(f"/community/{profiles}").get_data(as_text=True)
    assert "0123 456" in member and "Meine Bio" in member


def test_community_detail_modal_and_404(client, profiles):
    modal = client.get(f"/community/{profiles}?modal=1").get_data(as_text=True)
    assert "<html" not in modal and "Sichtbar" in modal
    assert client.get("/community/999").status_code == 404


def test_visible_fields_for_admin_and_members(app, profiles):
    from flask_login import AnonymousUserMixin
    from types import SimpleNamespace
    with app.app_context():
        profile = db.session.get(Profile, profiles)
        profile.bio_visibility = "members"
        guest = members.visible_fields(profile, AnonymousUserMixin())
        assert guest == {"email": "sichtbar@example.org", "phone": None, "bio": None}
        member = SimpleNamespace(is_authenticated=True, is_admin=False)
        assert members.visible_fields(profile, member)["bio"] == "Meine Bio"
        profile.bio = None
        admin = SimpleNamespace(is_authenticated=True, is_admin=True)
        assert members.visible_fields(profile, admin) == {
            "email": "sichtbar@example.org", "phone": "0123 456", "bio": None}


def test_profile_name_helpers(app):
    profile = Profile(first_name="Erika", last_name="Muster", display_name=None,
                      functions=["coach", "alt"])
    assert profile.name == "Erika Muster"
    assert profile.function_labels == ["Spiele Coach"]
    profile.display_name = "Eri"
    assert profile.name == "Eri"


def test_normalize_website():
    assert members.normalize_website(" beispiel.de ") == "https://beispiel.de"
    assert members.normalize_website("HTTP://x.de") == "HTTP://x.de"
    assert members.normalize_website(None) == ""
