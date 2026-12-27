"""Administration: Nutzerverwaltung, Einladungen und Portalkonfiguration."""

import io

import pytest

from cms import mailer
from conftest import (
    configure_smtp, create_article, create_member, create_user, flashes, get,
    image_bytes, login, uploaded_files,
)
from cms.models import Invitation, PortalSettings, Profile, User, db
from cms import members

NEW_USER = {
    "account_email": " Neu@Example.org ", "role": "member", "is_active": "1",
    "password_mode": "set", "password": "Start-Passwort-1", "password_confirm": "Start-Passwort-1",
    "first_name": "Nina", "last_name": "Neu", "city": "Bonn",
}


def user_by_email(app, email):
    with app.app_context():
        user = User.query.filter_by(email=email).first()
        if user is not None:
            db.session.expunge(user)
        return user


# ---------------------------------------------------------------------------
# Nutzerliste und neues Konto
# ---------------------------------------------------------------------------

def test_user_list(app, admin_client, member_id):
    html = admin_client.get("/admin/users").get_data(as_text=True)
    assert "mitglied@example.org" in html and "admin" in html


def test_create_user_with_password(app, admin_client, outbox):
    response = admin_client.post("/admin/users/new", data=NEW_USER)
    user = user_by_email(app, "neu@example.org")
    assert response.headers["Location"] == f"/admin/users/{user.id}"
    assert (user.username, user.role, user.is_active) == ("neu@example.org", "member", True)
    assert outbox == []
    client = app.test_client()
    assert login(client, "neu@example.org", "Start-Passwort-1").status_code == 302


def test_create_user_with_mail_link(app, admin_client, outbox):
    configure_smtp(app)
    admin_client.post("/admin/users/new", data=dict(NEW_USER, password_mode="mail", role="admin",
                                                    is_active=""))
    user = user_by_email(app, "neu@example.org")
    assert (user.role, user.is_active) == ("admin", False)
    [mail] = outbox
    assert mail["to"] == "neu@example.org"
    assert "/password-reset/" in mail["body"]
    assert any("hat einen Link zum Passwortsetzen bekommen" in m for m in flashes(admin_client))


def test_create_user_mail_failure_keeps_account(app, admin_client, monkeypatch):
    configure_smtp(app)

    def failing(*_args):
        raise mailer.MailError("Server nicht erreichbar.")

    monkeypatch.setattr(mailer, "send_mail", failing)
    admin_client.post("/admin/users/new", data=dict(NEW_USER, password_mode="mail"))
    assert user_by_email(app, "neu@example.org") is not None
    assert any("Mail wurde nicht verschickt: Server nicht erreichbar." in m for m in flashes(admin_client))


@pytest.mark.parametrize("change,message", [
    ({"account_email": "kaputt"}, "gültige E-Mail-Adresse"),
    ({"account_email": "mitglied@example.org"}, "bereits von einem anderen Konto"),
    ({"role": "chef"}, "Bitte eine Rolle auswählen."),
    ({"password": "kurz", "password_confirm": "kurz"}, "erfüllt die Vorgaben nicht"),
    ({"password_mode": "mail"}, "zuerst den Mailversand"),
    ({"password_mode": ""}, "wie das Passwort gesetzt wird"),
    ({"city": ""}, "Bitte einen Ort angeben."),
])
def test_create_user_validation(app, admin_client, member_id, change, message):
    response = admin_client.post("/admin/users/new", data=dict(NEW_USER, **change))
    assert response.status_code == 400
    assert message in response.get_data(as_text=True)
    with app.app_context():
        assert User.query.count() == 2  # nur Admin und Mitglied


# ---------------------------------------------------------------------------
# Nutzer bearbeiten
# ---------------------------------------------------------------------------

def test_user_detail_page(admin_client, member_id):
    assert "mitglied@example.org" in admin_client.get(f"/admin/users/{member_id}").get_data(as_text=True)
    assert admin_client.get("/admin/users/999").status_code == 404


def test_edit_profile_of_user(app, admin_client, member_id):
    response = admin_client.post(f"/admin/users/{member_id}", data={
        "action": "profile", "first_name": "Maria", "last_name": "Muster", "city": "Essen",
        "email": "wird-ignoriert@example.org"})
    assert response.headers["Location"] == f"/admin/users/{member_id}"
    with app.app_context():
        user = db.session.get(User, member_id)
        assert (user.profile.first_name, user.email) == ("Maria", "mitglied@example.org")


def test_edit_profile_creates_missing_profile(app, admin_client):
    user_id = create_user(app, username="ohne@example.org", email="ohne@example.org", role="member")
    admin_client.post(f"/admin/users/{user_id}", data={
        "action": "profile", "first_name": "A", "last_name": "B", "city": "C"})
    with app.app_context():
        assert db.session.get(User, user_id).profile.city == "C"


def test_edit_profile_validation(app, admin_client, member_id):
    response = admin_client.post(f"/admin/users/{member_id}", data={
        "action": "profile", "first_name": "", "last_name": "B", "city": "C"})
    assert response.status_code == 400
    assert "Bitte einen Vornamen angeben." in response.get_data(as_text=True)


def test_edit_account(app, admin_client, member_id):
    admin_client.post(f"/admin/users/{member_id}", data={
        "action": "account", "role": "admin", "is_active": "", "account_email": "Neu@Example.org"})
    user = get(app, User, member_id)
    assert (user.role, user.is_active, user.email, user.username) == (
        "admin", False, "neu@example.org", "neu@example.org")
    assert "Konto gespeichert." in flashes(admin_client)


def test_edit_account_admin_username_stays(app, admin_client):
    other = create_user(app, username="zweiter-admin", email="z@example.org")
    admin_client.post(f"/admin/users/{other}", data={
        "action": "account", "role": "admin", "is_active": "1", "account_email": ""})
    user = get(app, User, other)
    assert (user.username, user.email) == ("zweiter-admin", None)


@pytest.mark.parametrize("form,message", [
    ({"role": "chef", "is_active": "1", "account_email": "mitglied@example.org"}, "Unbekannte Rolle."),
    ({"role": "member", "is_active": "1", "account_email": ""}, "gültige E-Mail-Adresse"),
    ({"role": "member", "is_active": "1", "account_email": "admin@example.org"}, "bereits von einem"),
])
def test_edit_account_validation(app, admin_client, member_id, form, message):
    create_user(app, username="admin2", email="admin@example.org")
    admin_client.post(f"/admin/users/{member_id}", data=dict(form, action="account"))
    assert any(message in m for m in flashes(admin_client))
    assert get(app, User, member_id).role == "member"


def test_admin_cannot_demote_or_block_self(app, admin_client, admin_id):
    for form in ({"role": "member", "is_active": "1"}, {"role": "admin", "is_active": ""}):
        admin_client.post(f"/admin/users/{admin_id}", data=dict(form, action="account"))
        assert "Die eigene Rolle und Sperre kannst du nicht ändern." in flashes(admin_client)
    user = get(app, User, admin_id)
    assert (user.role, user.is_active) == ("admin", True)


def test_set_password_for_user(app, admin_client, member_id):
    admin_client.post(f"/admin/users/{member_id}", data={
        "action": "password", "password": "Vom-Admin-123", "password_confirm": "Vom-Admin-123"})
    assert login(app.test_client(), "mitglied@example.org", "Vom-Admin-123").status_code == 302
    admin_client.post(f"/admin/users/{member_id}", data={
        "action": "password", "password": "kurz", "password_confirm": "kurz"})
    assert any("erfüllt die Vorgaben nicht" in m for m in flashes(admin_client))


def test_send_password_link(app, admin_client, member_id, outbox):
    admin_client.post(f"/admin/users/{member_id}", data={"action": "send_link"})
    assert outbox[0]["to"] == "mitglied@example.org"
    assert "Link zum Passwortsetzen an mitglied@example.org verschickt." in flashes(admin_client)


def test_send_password_link_errors(app, admin_client):
    no_mail = create_user(app, username="ohne-mail")
    admin_client.post(f"/admin/users/{no_mail}", data={"action": "send_link"})
    assert any("keine E-Mail-Adresse hinterlegt" in m for m in flashes(admin_client))
    member = create_member(app, "m@example.org")
    admin_client.post(f"/admin/users/{member}", data={"action": "send_link"})  # SMTP fehlt
    assert any("Mail wurde nicht verschickt" in m for m in flashes(admin_client))


def test_account_setup_link_sets_password(app, admin_client, member_id, outbox):
    admin_client.post(f"/admin/users/{member_id}", data={"action": "send_link"})
    body = outbox[0]["body"]
    link = body[body.index("http://localhost") + len("http://localhost"):].split()[0]
    client = app.test_client()
    client.post(link, data={"password": "Selbst-gesetzt-1", "password_confirm": "Selbst-gesetzt-1"})
    assert login(client, "mitglied@example.org", "Selbst-gesetzt-1").status_code == 302


# ---------------------------------------------------------------------------
# Fotos und Loeschen durch den Admin
# ---------------------------------------------------------------------------

def test_admin_uploads_and_deletes_photo(app, admin_client, member_id):
    admin_client.post(f"/admin/users/{member_id}/photo", content_type="multipart/form-data",
                      data={"photo": (image_bytes(), "foto.png")})
    with app.app_context():
        photo = db.session.get(User, member_id).profile.photo_filename
    assert photo.startswith("avatars/")
    assert any("erscheint jetzt im Community-Bereich" in m for m in flashes(admin_client))
    admin_client.post(f"/admin/users/{member_id}/photo", content_type="multipart/form-data",
                      data={"photo": (image_bytes(), "neu.png")})
    assert len(uploaded_files(app, "avatars")) == 1
    admin_client.post(f"/admin/users/{member_id}/photo/delete")
    assert uploaded_files(app, "avatars") == []


def test_admin_photo_errors(app, admin_client, member_id, admin_id):
    admin_client.post(f"/admin/users/{admin_id}/photo", content_type="multipart/form-data",
                      data={"photo": (image_bytes(), "foto.png")})
    assert "Bitte zuerst die Pflichtfelder des Profils speichern." in flashes(admin_client)
    admin_client.post(f"/admin/users/{member_id}/photo", content_type="multipart/form-data", data={})
    assert "Bitte ein Foto auswählen." in flashes(admin_client)
    admin_client.post(f"/admin/users/{member_id}/photo", content_type="multipart/form-data",
                      data={"photo": (io.BytesIO(b"x"), "foto.png")})
    assert any("nicht als Bild gelesen" in m for m in flashes(admin_client))
    assert admin_client.post("/admin/users/999/photo").status_code == 404
    assert admin_client.post("/admin/users/999/photo/delete").status_code == 404


def test_delete_user(app, admin_client, member_id):
    admin_client.post(f"/admin/users/{member_id}/photo", content_type="multipart/form-data",
                      data={"photo": (image_bytes(), "foto.png")})
    with app.app_context():
        db.session.add(Invitation(email="x@example.org", token_hash="h", invited_by_id=member_id,
                                  expires_at=members.now_utc()))
        db.session.commit()
    response = admin_client.post(f"/admin/users/{member_id}/delete")
    assert response.headers["Location"] == "/admin/users"
    assert get(app, User, member_id) is None
    with app.app_context():
        assert Profile.query.count() == 0
        assert Invitation.query.one().invited_by_id is None
    assert uploaded_files(app, "avatars") == []
    assert "Konto von Erika Muster gelöscht." in flashes(admin_client)


def test_delete_user_without_profile(app, admin_client):
    user_id = create_user(app, username="ohne", email="ohne@example.org", role="member")
    admin_client.post(f"/admin/users/{user_id}/delete")
    assert "Konto von ohne@example.org gelöscht." in flashes(admin_client)


def test_delete_user_refused(app, admin_client, admin_id):
    admin_client.post(f"/admin/users/{admin_id}/delete")
    assert "Das eigene Konto kannst du hier nicht löschen." in flashes(admin_client)
    author = create_user(app, username="autor")
    create_article(app, author)
    admin_client.post(f"/admin/users/{author}/delete")
    assert any("Stattdessen sperren" in m for m in flashes(admin_client))
    assert get(app, User, author) is not None
    assert admin_client.post("/admin/users/999/delete").status_code == 404


# ---------------------------------------------------------------------------
# Einladungen
# ---------------------------------------------------------------------------

def test_invite_member(app, admin_client, admin_id, outbox):
    configure_smtp(app)
    response = admin_client.post("/admin/invitations", data={"email": " Gast@Example.org ",
                                                             "note": "Willkommen!"})
    assert response.headers["Location"] == "/admin/invitations"
    [mail] = outbox
    assert mail["to"] == "gast@example.org"
    assert "Willkommen!" in mail["body"]
    with app.app_context():
        invitation = Invitation.query.one()
        assert (invitation.email, invitation.invited_by_id) == ("gast@example.org", admin_id)
    # Der Link aus der Mail funktioniert
    link = mail["body"][mail["body"].index("/invite/"):].split()[0]
    assert app.test_client().get(link).status_code == 200
    assert "gast@example.org" in admin_client.get("/admin/invitations").get_data(as_text=True)


def test_new_invitation_replaces_open_one(app, admin_client, outbox):
    configure_smtp(app)
    for _ in range(2):
        admin_client.post("/admin/invitations", data={"email": "gast@example.org"})
    with app.app_context():
        assert Invitation.query.count() == 1


@pytest.mark.parametrize("email,smtp,message", [
    ("gast@example.org", False, "zuerst den Mailversand"),
    ("kaputt", True, "gültige E-Mail-Adresse"),
    ("mitglied@example.org", True, "gibt es bereits ein Konto"),
])
def test_invitation_errors(app, admin_client, member_id, outbox, email, smtp, message):
    if smtp:
        configure_smtp(app)
    admin_client.post("/admin/invitations", data={"email": email})
    assert any(message in m for m in flashes(admin_client))
    assert outbox == []
    with app.app_context():
        assert Invitation.query.count() == 0


def test_invitation_mail_failure_saves_nothing(app, admin_client, monkeypatch):
    configure_smtp(app)
    monkeypatch.setattr(mailer, "send_mail", lambda *a: (_ for _ in ()).throw(mailer.MailError("weg")))
    admin_client.post("/admin/invitations", data={"email": "gast@example.org"})
    assert "Die Einladung wurde nicht verschickt: weg" in flashes(admin_client)
    with app.app_context():
        assert Invitation.query.count() == 0


def test_revoke_invitation(app, admin_client):
    with app.app_context():
        open_inv = Invitation(email="a@example.org", token_hash="a", expires_at=members.now_utc())
        used_inv = Invitation(email="b@example.org", token_hash="b", expires_at=members.now_utc(),
                              used_at=members.now_utc())
        db.session.add_all([open_inv, used_inv])
        db.session.commit()
        open_id, used_id = open_inv.id, used_inv.id
    admin_client.post(f"/admin/invitations/{open_id}/revoke")
    admin_client.post(f"/admin/invitations/{used_id}/revoke")
    admin_client.post("/admin/invitations/999/revoke")
    assert get(app, Invitation, open_id) is None
    assert get(app, Invitation, used_id) is not None  # angenommene bleiben


# ---------------------------------------------------------------------------
# Portalkonfiguration
# ---------------------------------------------------------------------------

def settings(app):
    return get(app, PortalSettings, 1)


def test_settings_page_shows_missing_smtp(admin_client):
    html = admin_client.get("/admin/settings").get_data(as_text=True)
    assert "SMTP-Server" in html


def test_save_smtp_settings(app, admin_client):
    response = admin_client.post("/admin/settings", data={
        "action": "smtp", "smtp_host": "mail.example.org", "smtp_port": "",
        "smtp_security": "ssl", "smtp_username": "user", "smtp_password": "geheim",
        "mail_from_address": "Portal@Example.org", "mail_from_name": "Portal"})
    assert response.headers["Location"] == "/admin/settings"
    config = settings(app)
    assert (config.smtp_host, config.smtp_port, config.smtp_security) == ("mail.example.org", 465, "ssl")
    assert config.mail_from_address == "portal@example.org"
    assert config.smtp_password_encrypted and "geheim" not in config.smtp_password_encrypted
    with app.app_context():
        assert mailer.decrypt_secret(config.smtp_password_encrypted) == "geheim"

    # leeres Passwortfeld: altes Passwort bleibt; clear_password loescht es
    base = {"action": "smtp", "smtp_host": "mail.example.org", "smtp_port": "2525",
            "smtp_security": "starttls", "mail_from_address": "portal@example.org"}
    admin_client.post("/admin/settings", data=base)
    assert settings(app).smtp_password_encrypted == config.smtp_password_encrypted
    assert settings(app).smtp_port == 2525
    admin_client.post("/admin/settings", data=dict(base, clear_password="1"))
    assert settings(app).smtp_password_encrypted is None


@pytest.mark.parametrize("change,message", [
    ({"smtp_port": "99999"}, "Der Port muss eine Zahl"),
    ({"smtp_security": "tls"}, "Bitte eine Verschlüsselung auswählen."),
    ({"mail_from_address": "kaputt"}, "keine gültige E-Mail-Adresse"),
])
def test_smtp_settings_validation(app, admin_client, change, message):
    form = dict({"action": "smtp", "smtp_host": "h", "smtp_security": "starttls"}, **change)
    response = admin_client.post("/admin/settings", data=form)
    assert response.status_code == 400
    assert message in response.get_data(as_text=True)
    assert settings(app).smtp_host is None


def test_save_password_policy(app, admin_client):
    admin_client.post("/admin/settings", data={
        "action": "password_policy", "password_min_length": "14",
        "password_require_digit": "1", "password_require_upper": "1"})
    config = settings(app)
    assert config.password_min_length == 14
    assert (config.password_require_digit, config.password_require_upper,
            config.password_require_lower) == (True, True, False)
    for value in ("0", "abc", ""):
        response = admin_client.post("/admin/settings", data={
            "action": "password_policy", "password_min_length": value})
        assert response.status_code == 400
    assert settings(app).password_min_length == 14


def test_send_test_mail(app, admin_client, outbox):
    admin_client.post("/admin/settings/test-mail", data={"to": "test@example.org"})
    assert outbox[0]["to"] == "test@example.org"
    assert "Testmail an test@example.org verschickt." in flashes(admin_client)


def test_send_test_mail_errors(app, admin_client):
    admin_client.post("/admin/settings/test-mail", data={"to": "kaputt"})
    assert any("gültige Empfängeradresse" in m for m in flashes(admin_client))
    admin_client.post("/admin/settings/test-mail", data={"to": "test@example.org"})
    assert any("Testmail fehlgeschlagen: Der Mailversand ist noch nicht eingerichtet" in m
               for m in flashes(admin_client))
