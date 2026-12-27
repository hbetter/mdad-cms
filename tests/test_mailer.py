"""mailer.py: Mailversand ueber SMTP (mit einem Ersatz fuer smtplib,
es wird keine echte Verbindung aufgebaut)."""

import smtplib
import ssl

import pytest

from cms import mailer
from conftest import configure_smtp
from cms.models import db


class FakeSMTP:
    """Ersatz fuer smtplib.SMTP/SMTP_SSL; merkt sich alle Aufrufe."""
    instances = []
    fail_with = None

    def __init__(self, host, port, timeout=None, context=None):
        self.host, self.port, self.context = host, port, context
        self.calls = []
        self.sent = []
        FakeSMTP.instances.append(self)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def starttls(self, context=None):
        self.calls.append("starttls")

    def login(self, username, password):
        self.calls.append(("login", username, password))
        if FakeSMTP.fail_with:
            raise FakeSMTP.fail_with

    def send_message(self, msg):
        self.sent.append(msg)


@pytest.fixture
def smtp(app, monkeypatch):
    FakeSMTP.instances = []
    FakeSMTP.fail_with = None
    monkeypatch.setattr(smtplib, "SMTP", FakeSMTP)
    monkeypatch.setattr(smtplib, "SMTP_SSL", FakeSMTP)
    configure_smtp(app)
    return FakeSMTP


def set_settings(app, **values):
    with app.app_context():
        settings = mailer.get_settings()
        for key, value in values.items():
            setattr(settings, key, value)
        db.session.commit()


def test_send_mail_with_starttls_and_login(app, smtp):
    with app.app_context():
        set_settings(app, smtp_username="user", mail_from_name="Portal",
                     smtp_password_encrypted=mailer.encrypt_secret("geheim"))
        mailer.send_mail("an@example.org", "Betreff", "Hallo")
    [server] = smtp.instances
    assert (server.host, server.port) == ("smtp.example.org", 587)
    assert server.calls == ["starttls", ("login", "user", "geheim")]
    [msg] = server.sent
    assert (msg["To"], msg["Subject"]) == ("an@example.org", "Betreff")
    assert msg["From"] == "Portal <portal@example.org>"
    assert msg.get_content().strip() == "Hallo"


def test_send_mail_with_ssl_without_login(app, smtp):
    set_settings(app, smtp_security="ssl", smtp_port=465)
    with app.app_context():
        mailer.send_mail("an@example.org", "B", "T")
    [server] = smtp.instances
    assert isinstance(server.context, ssl.SSLContext)
    assert server.calls == []


def test_send_mail_without_encryption(app, smtp):
    set_settings(app, smtp_security="none")
    with app.app_context():
        mailer.send_mail("an@example.org", "B", "T")
    assert smtp.instances[0].calls == []


def test_send_mail_not_configured(app):
    with app.app_context():
        with pytest.raises(mailer.MailError, match="noch nicht eingerichtet"):
            mailer.send_mail("an@example.org", "B", "T")


@pytest.mark.parametrize("error,message", [
    (smtplib.SMTPAuthenticationError(535, b"nein"), "Benutzername oder Passwort falsch"),
    (smtplib.SMTPRecipientsRefused({}), "hat die Mail abgelehnt"),
    (OSError("Verbindung verweigert"), "Keine Verbindung zum SMTP-Server smtp.example.org:587"),
])
def test_send_mail_errors(app, smtp, error, message):
    set_settings(app, smtp_username="user")
    smtp.fail_with = error
    with app.app_context():
        with pytest.raises(mailer.MailError, match=message):
            mailer.send_mail("an@example.org", "B", "T")


def test_password_unreadable_after_secret_key_change(app, monkeypatch):
    with app.app_context():
        token = mailer.encrypt_secret("geheim")
        assert mailer.decrypt_secret(token) == "geheim"
        assert mailer.decrypt_secret(None) == ""
        monkeypatch.setitem(app.config, "SECRET_KEY", "anderer-schluessel")
        with pytest.raises(mailer.MailError, match="SECRET_KEY"):
            mailer.decrypt_secret(token)


def test_missing_settings(app):
    with app.app_context():
        assert mailer.missing_settings() == ["SMTP-Server", "Port", "Absenderadresse"]
        assert mailer.is_configured() is False
    configure_smtp(app)
    with app.app_context():
        assert mailer.is_configured() is True
