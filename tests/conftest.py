"""Gemeinsame Test-Hilfen (pytest-Fixtures).

Die App entsteht beim Import von views.py (keine App-Factory). Deshalb
werden Datenbank und SECRET_KEY hier ueber Umgebungsvariablen gesetzt,
BEVOR views importiert wird:

- Datenbank: eine SQLite-Datei in einem temporaeren Ordner, nie die
  Postgres-Datenbank aus docker-compose.yml. Vor jedem Test werden alle
  Tabellen geloescht und neu angelegt, jeder Test beginnt also leer.
- Hochgeladene Bilder landen in einem temporaeren Ordner je Test (tmp_path),
  nie in data/uploads.
- Mails werden nicht verschickt, sondern in der Liste `outbox` gesammelt.
- CSRF-Schutz und Rate-Limiter sind abgeschaltet; eigene Tests in
  test_auth.py schalten sie gezielt ein.

Waehrend eines Requests darf kein App-Kontext des Tests aktiv sein: Flask
wuerde ihn sonst fuer den Request weiterverwenden, und Flask-Login merkt sich
den angemeldeten Nutzer in diesem Kontext (g) ueber Requests hinweg. Tests
oeffnen fuer Datenbankzugriffe deshalb jeweils kurz `with app.app_context():`.
"""

import io
import os
import tempfile

import pytest

_DB_DIR = tempfile.mkdtemp(prefix="mdad-cms-tests-")
os.environ["DATABASE_URL"] = "sqlite:///" + os.path.join(_DB_DIR, "test.db")
os.environ["SECRET_KEY"] = "test-secret-key"

import flask_bcrypt  # noqa: E402
from PIL import Image  # noqa: E402

from cms import mailer  # noqa: E402
from cms import views  # noqa: E402
from cms.extensions import limiter  # noqa: E402
from cms.models import db, Article, Event, Profile, Section, User, ROLE_ADMIN, ROLE_MEMBER  # noqa: E402

# Sicherheitsriegel: niemals gegen eine andere als die Test-Datenbank laufen.
assert views.app.config["SQLALCHEMY_DATABASE_URI"].startswith("sqlite:///" + _DB_DIR), \
    "Tests duerfen nur mit der temporaeren SQLite-Datenbank laufen."

# bcrypt mit wenigen Runden: sonst dauert jedes Passwort ~0,3 s. Betrifft nur
# neu erzeugte Hashes; die Pruefung liest die Rundenzahl aus dem Hash.
views.bcrypt._log_rounds = 4
flask_bcrypt.Bcrypt._log_rounds = 4  # members.py/admin.py: generate_password_hash()

PASSWORD = "Test-Passwort-123"


@pytest.fixture
def app(tmp_path, monkeypatch):
    app = views.app
    upload_folder = tmp_path / "uploads"
    (upload_folder / "avatars").mkdir(parents=True)
    monkeypatch.setitem(app.config, "TESTING", True)
    monkeypatch.setitem(app.config, "WTF_CSRF_ENABLED", False)
    monkeypatch.setitem(app.config, "SESSION_COOKIE_SECURE", False)
    monkeypatch.setitem(app.config, "UPLOAD_FOLDER", str(upload_folder))
    monkeypatch.setattr(limiter, "enabled", False)
    with app.app_context():
        db.drop_all()
        db.create_all()
    yield app
    with app.app_context():
        db.session.remove()
        db.engine.dispose()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def outbox(monkeypatch):
    """Statt SMTP: verschickte Mails als (an, Betreff, Text) sammeln."""
    sent = []

    def fake_send_mail(to, subject, body):
        mailer.get_settings()  # wie das Original: braucht den App-Kontext
        sent.append({"to": to, "subject": subject, "body": body})

    monkeypatch.setattr(mailer, "send_mail", fake_send_mail)
    return sent


# ---------------------------------------------------------------------------
# Testdaten
# ---------------------------------------------------------------------------

def create_user(app, username="admin", email=None, role=ROLE_ADMIN, password=PASSWORD,
                is_active=True, profile=None):
    """Legt einen Nutzer an (optional mit Profil als dict) und liefert die id."""
    with app.app_context():
        user = User(
            username=username, email=email, role=role, is_active=is_active,
            password_hash=views.bcrypt.generate_password_hash(password).decode("utf-8"),
        )
        if profile is not None:
            data = {"first_name": "Erika", "last_name": "Muster", "city": "Berlin"}
            data.update(profile)
            user.profile = Profile(**data)
        db.session.add(user)
        db.session.commit()
        return user.id


def create_member(app, email="mitglied@example.org", **kwargs):
    kwargs.setdefault("profile", {})
    return create_user(app, username=email, email=email, role=ROLE_MEMBER, **kwargs)


def login(client, username="admin", password=PASSWORD):
    return client.post("/login", data={"username": username, "password": password})


@pytest.fixture
def admin_id(app):
    return create_user(app)


@pytest.fixture
def admin_client(app, admin_id):
    client = app.test_client()
    response = login(client)
    assert response.status_code == 302
    return client


@pytest.fixture
def member_id(app):
    return create_member(app)


@pytest.fixture
def member_client(app, member_id):
    client = app.test_client()
    response = login(client, "mitglied@example.org")
    assert response.status_code == 302
    return client


def create_article(app, user_id, **fields):
    data = {"title": "Beitrag", "body": "Text", "user_id": user_id}
    data.update(fields)
    with app.app_context():
        item = Article(**data)
        db.session.add(item)
        db.session.commit()
        return item.id


def create_section(app, user_id, **fields):
    data = {"title": "Sektion", "body": "Text", "user_id": user_id}
    data.update(fields)
    with app.app_context():
        item = Section(**data)
        db.session.add(item)
        db.session.commit()
        return item.id


def create_event(app, user_id, **fields):
    from datetime import datetime, timedelta, timezone
    start = datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(days=7)
    data = {"title": "Termin", "category": "webinar", "location": "Online",
            "starts_at": start, "ends_at": start + timedelta(hours=2), "user_id": user_id}
    data.update(fields)
    with app.app_context():
        item = Event(**data)
        db.session.add(item)
        db.session.commit()
        return item.id


def get(app, model, item_id):
    """Datensatz frisch aus der Datenbank (losgeloest vom Kontext)."""
    with app.app_context():
        item = db.session.get(model, item_id)
        if item is not None:
            db.session.expunge(item)
        return item


def image_bytes(width=800, height=600, color=(200, 30, 30), fmt="PNG", mode="RGB"):
    """Ein echtes kleines Bild im Arbeitsspeicher (keine Dateien im Repo)."""
    buffer = io.BytesIO()
    Image.new(mode, (width, height), color).save(buffer, fmt)
    buffer.seek(0)
    return buffer


def photo_bytes(width=800, height=600, fmt="JPEG"):
    """Bild mit vielen Farben (gilt in images.py als Foto, nicht als Logo)."""
    img = Image.merge("RGB", [Image.effect_noise((width, height), 100) for _ in range(3)])
    buffer = io.BytesIO()
    img.save(buffer, fmt)
    buffer.seek(0)
    return buffer


def uploaded_files(app, subfolder=None):
    """Dateien in einem Unterordner von data/uploads ("" = direkt darin). Ohne
    subfolder: alle Beitrags- und Sektionsbilder mit Unterordner im Namen wie
    in image_filename, dazu alles, was faelschlich direkt im Ordner liegt."""
    if subfolder is None:
        return uploaded_files(app, "") + [
            f"{sub}/{name}" for sub in ("articles", "sections") for name in uploaded_files(app, sub)]
    folder = os.path.join(app.config["UPLOAD_FOLDER"], subfolder)
    if not os.path.isdir(folder):
        return []
    return sorted(name for name in os.listdir(folder) if os.path.isfile(os.path.join(folder, name)))


def configure_smtp(app):
    with app.app_context():
        settings = mailer.get_settings()
        settings.smtp_host = "smtp.example.org"
        settings.smtp_port = 587
        settings.mail_from_address = "portal@example.org"
        db.session.commit()


def flashes(client):
    """Flash-Meldungen der laufenden Sitzung (ohne sie zu verbrauchen)."""
    with client.session_transaction() as session:
        return [message for _category, message in session.get("_flashes", [])]
