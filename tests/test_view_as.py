"""Ansicht als Mitglied (view_as.py): Admin sieht das Portal wie ein
Mitglied, kann dabei aber nichts aendern."""

from conftest import create_article, create_member, create_user, flashes
from cms.models import db, Article, User, STATUS_DRAFT


def start(client, member_id):
    return client.post(f"/admin/users/{member_id}/view-as")


def test_admin_sees_member_area(app, admin_client, member_id):
    response = start(admin_client, member_id)
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/account/profile")
    page = admin_client.get("/account/profile").get_data(as_text=True)
    assert "Nur Ansicht" in page
    assert "Erika Muster" in page
    assert "mitglied@example.org" in page
    # Mitglieder-Seiten sind erreichbar, die Administration nicht
    assert admin_client.get("/account/articles").status_code == 200
    assert admin_client.get("/account/help").status_code == 200
    assert admin_client.get("/dashboard").status_code == 403


def test_member_articles_are_visible(app, admin_client, member_id):
    create_article(app, member_id, status=STATUS_DRAFT, title="Mein Entwurf")
    start(admin_client, member_id)
    assert "Mein Entwurf" in admin_client.get("/account/articles").get_data(as_text=True)


def test_changes_are_blocked(app, admin_client, member_id):
    start(admin_client, member_id)
    response = admin_client.post("/account/profile", data={
        "first_name": "Geändert", "last_name": "Muster", "city": "Köln",
        "email": "mitglied@example.org"})
    assert response.status_code == 302
    assert "Nur Ansicht" in flashes(admin_client)[-1]
    with app.app_context():
        assert db.session.get(User, member_id).profile.first_name == "Erika"
    article_count = 0
    admin_client.post("/account/articles/new", data={"title": "x", "body": "y"})
    admin_client.post("/account/delete", data={"password": "egal"})
    with app.app_context():
        assert Article.query.count() == article_count
        assert db.session.get(User, member_id) is not None


def test_stop_returns_to_admin(app, admin_client, member_id):
    start(admin_client, member_id)
    response = admin_client.post("/view-as/stop")
    assert response.headers["Location"].endswith(f"/admin/users/{member_id}")
    assert admin_client.get("/dashboard").status_code == 200
    assert "Nur Ansicht" not in admin_client.get(f"/admin/users/{member_id}").get_data(as_text=True)


def test_stop_without_view_goes_home(client):
    assert client.post("/view-as/stop").headers["Location"].endswith("/")


def test_logout_ends_view(app, admin_client, member_id):
    start(admin_client, member_id)
    admin_client.post("/logout")
    with admin_client.session_transaction() as session:
        assert "view_as_user_id" not in session
    assert admin_client.get("/account/profile").status_code == 302


def test_only_admins_can_start(app, member_client):
    other = create_member(app, email="andere@example.org")
    assert start(member_client, other).status_code == 403


def test_not_for_admins_or_locked_or_missing(app, admin_client):
    other_admin = create_user(app, username="zweiter")
    locked = create_member(app, email="gesperrt@example.org", is_active=False)
    for target in (other_admin, locked):
        response = start(admin_client, target)
        assert response.headers["Location"].endswith(f"/admin/users/{target}")
        with admin_client.session_transaction() as session:
            assert "view_as_user_id" not in session
    assert start(admin_client, 9999).status_code == 404


def test_view_ends_when_member_is_locked(app, admin_client, member_id):
    start(admin_client, member_id)
    with app.app_context():
        db.session.get(User, member_id).is_active = False
        db.session.commit()
    # zurueck in der eigenen (Admin-)Sicht
    assert admin_client.get("/dashboard").status_code == 200
    with admin_client.session_transaction() as session:
        assert "view_as_user_id" not in session


def test_detail_page_shows_button_only_for_active_members(app, admin_client, admin_id, member_id):
    assert "Als dieses Mitglied ansehen" in admin_client.get(f"/admin/users/{member_id}").get_data(as_text=True)
    assert "Als dieses Mitglied ansehen" not in admin_client.get(f"/admin/users/{admin_id}").get_data(as_text=True)


def test_community_uses_member_visibility(app, admin_client, member_id):
    other = create_member(app, email="andere@example.org",
                          profile={"first_name": "Bea", "phone": "0301234", "phone_visibility": "members",
                                  
                                   "photo_filename": "avatars/x.webp"})
    with app.app_context():
        profile_id = db.session.get(User, other).profile.id
    start(admin_client, member_id)
    page = admin_client.get(f"/community/{profile_id}").get_data(as_text=True)
    assert "0301234" in page  # fuer Mitglieder sichtbar
