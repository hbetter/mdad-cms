"""Anmelden, Abmelden, Zugriffsrechte, CSRF-Schutz und Rate-Limiter."""

import pytest

from conftest import PASSWORD, create_member, flashes, get, login
from cms.extensions import limiter
from cms.models import User

ADMIN_PAGES = [
    "/dashboard", "/add-article", "/add-event", "/add-section", "/export",
    "/admin/users", "/admin/users/new", "/admin/invitations", "/admin/settings",
]
MEMBER_PAGES = ["/account/profile", "/account/password"]


def test_admin_login_goes_to_dashboard(app, client, admin_id):
    response = login(client)
    assert response.status_code == 302
    assert response.headers["Location"] == "/dashboard"
    assert get(app, User, admin_id).last_login_at is not None


def test_member_login_with_email_goes_to_profile(client, member_id):
    response = login(client, "Mitglied@Example.org ")  # Gross-/Kleinschreibung, Leerzeichen
    assert response.status_code == 302
    assert response.headers["Location"] == "/account/profile"


@pytest.mark.parametrize("username,password", [
    ("admin", "falsch"),
    ("niemand", PASSWORD),
])
def test_login_fails_with_wrong_credentials(client, admin_id, username, password):
    response = login(client, username, password)
    assert response.status_code == 200
    assert "falsches Passwort" in response.get_data(as_text=True)
    assert client.get("/dashboard").status_code == 302


def test_blocked_account_cannot_log_in(app, client):
    create_member(app, "gesperrt@example.org", is_active=False)
    response = login(client, "gesperrt@example.org")
    assert response.status_code == 200
    assert client.get("/account/profile").status_code == 302


def test_blocked_account_loses_running_session(app, member_client, member_id):
    from cms.models import db
    with app.app_context():
        db.session.get(User, member_id).is_active = False
        db.session.commit()
    response = member_client.get("/account/profile")
    assert response.status_code == 302
    assert response.headers["Location"].startswith("/login")


def test_logged_in_user_visiting_login_is_redirected(admin_client):
    response = admin_client.get("/login")
    assert response.status_code == 302
    assert response.headers["Location"] == "/dashboard"


def test_logout(admin_client):
    response = admin_client.post("/logout")
    assert response.status_code == 302
    assert admin_client.get("/dashboard").status_code == 302


def test_logout_only_via_post(admin_client):
    assert admin_client.get("/logout").status_code == 405


@pytest.mark.parametrize("path", ADMIN_PAGES + MEMBER_PAGES)
def test_guests_are_sent_to_login(client, path):
    response = client.get(path)
    assert response.status_code == 302
    assert response.headers["Location"].startswith("/login")


@pytest.mark.parametrize("path", ADMIN_PAGES)
def test_members_get_403_on_admin_pages(member_client, path):
    response = member_client.get(path)
    assert response.status_code == 403
    assert "Berechtigung" in response.get_data(as_text=True)


@pytest.mark.parametrize("path", ADMIN_PAGES + MEMBER_PAGES)
def test_admin_can_open_all_pages(admin_client, path):
    assert admin_client.get(path).status_code == 200


def test_navbar_for_guest_member_and_admin(client, member_client, admin_client):
    assert "spielraumModal" in client.get("/").get_data(as_text=True)
    assert "/dashboard" in admin_client.get("/").get_data(as_text=True)
    assert "/dashboard" not in member_client.get("/").get_data(as_text=True)


# ---------------------------------------------------------------------------
# CSRF-Schutz (in den uebrigen Tests abgeschaltet)
# ---------------------------------------------------------------------------

def test_post_without_csrf_token_is_rejected(app, client, admin_id, monkeypatch):
    monkeypatch.setitem(app.config, "WTF_CSRF_ENABLED", True)
    response = client.post("/login", data={"username": "admin", "password": PASSWORD},
                           headers={"Referer": "http://localhost/login"})
    assert response.status_code == 302
    assert response.headers["Location"] == "http://localhost/login"
    assert any("Sitzung ist abgelaufen" in m for m in flashes(client))
    assert client.get("/dashboard").status_code == 302  # nicht angemeldet


def test_post_with_csrf_token_is_accepted(app, client, admin_id, monkeypatch):
    import re
    monkeypatch.setitem(app.config, "WTF_CSRF_ENABLED", True)
    html = client.get("/login").get_data(as_text=True)
    token = re.search(r'name="csrf_token" value="([^"]+)"', html).group(1)
    response = client.post("/login", data={"username": "admin", "password": PASSWORD,
                                           "csrf_token": token})
    assert response.headers["Location"] == "/dashboard"


# ---------------------------------------------------------------------------
# Rate-Limiter (in den uebrigen Tests abgeschaltet)
# ---------------------------------------------------------------------------

@pytest.fixture
def rate_limited(monkeypatch):
    monkeypatch.setattr(limiter, "enabled", True)
    limiter.reset()
    yield
    limiter.reset()


def test_login_is_rate_limited(client, admin_id, rate_limited):
    for _ in range(10):
        assert login(client, "admin", "falsch").status_code == 200
    response = login(client, "admin", "falsch")
    assert response.status_code == 429
    assert "Zu viele Versuche" in response.get_data(as_text=True)
    # Lesen der Seite (GET) ist nicht begrenzt
    assert client.get("/login").status_code == 200


def test_password_reset_request_is_rate_limited(client, rate_limited, outbox):
    for _ in range(5):
        client.post("/password-reset", data={"email": "x@example.org"})
    assert client.post("/password-reset", data={"email": "x@example.org"}).status_code == 429


# ---------------------------------------------------------------------------
# auth.py: Passwort-Richtlinie
# ---------------------------------------------------------------------------

def test_password_policy_default(app):
    from cms.auth import describe_policy, password_problem
    with app.app_context():
        assert describe_policy() == "Mindestens 10 Zeichen."
        assert password_problem("kurz", "kurz").startswith("Das Passwort erfüllt die Vorgaben nicht")
        assert password_problem(None, None).startswith("Das Passwort erfüllt")
        assert password_problem("lang-genug-1", "anders") == "Die beiden Passwörter stimmen nicht überein."
        assert password_problem("lang-genug-1", "lang-genug-1") is None


def test_password_policy_with_character_rules(app):
    from cms.auth import describe_policy, password_problem
    from cms import mailer
    from cms.models import db
    with app.app_context():
        settings = mailer.get_settings()
        settings.password_min_length = 4
        settings.password_require_digit = True
        db.session.commit()
        assert describe_policy() == "Mindestens 4 Zeichen, davon mindestens eine Ziffer."
        settings.password_require_upper = True
        settings.password_require_special = True
        db.session.commit()
        assert describe_policy() == ("Mindestens 4 Zeichen, davon mindestens einen Großbuchstaben, "
                                     "eine Ziffer und ein Sonderzeichen.")
        assert password_problem("abcd", "abcd") is not None
        assert password_problem("Ab1!", "Ab1!") is None
