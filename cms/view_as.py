"""Ansicht als Mitglied: Ein Admin sieht das Portal so, wie ein bestimmtes
Community-Mitglied es sieht (Profil, Meine Artikel, Anleitung, Community mit
den Sichtbarkeitsregeln fuer Mitglieder) - ohne etwas aendern zu koennen.

Ablauf:
- Admin klickt in der Nutzerverwaltung (admin/user_detail.html) auf
  "Als dieses Mitglied ansehen" -> POST /admin/users/<id>/view-as.
  In der Sitzung steht dann SESSION_KEY = id des Mitglieds.
- load_user (views.py) ruft resolve_user() auf: Ist der angemeldete Nutzer
  ein Admin und SESSION_KEY gesetzt, wird current_user fuer diesen Request
  das Mitglied. Der echte Admin steht in g.view_as_admin. Alle Rechte-
  pruefungen (member_required, admin_required, visible_fields) und alle
  Templates sehen also genau das, was das Mitglied sieht.
- block_changes() laesst in diesem Modus nur lesende Anfragen (GET/HEAD/
  OPTIONS) durch, ausserdem "Ansicht beenden" und "Abmelden". Alles andere
  wird mit einer Meldung abgewiesen, bevor eine View laeuft. Das ist der
  eigentliche Schutz; dass base.html die Absende-Knoepfe ausgraut, ist nur
  ein Hinweis fuer die Bedienung.
- POST /view-as/stop (Balken oben auf jeder Seite) beendet die Ansicht und
  fuehrt zurueck zur Nutzerseite des Mitglieds. Abmelden beendet sie auch.

Die Ansicht endet automatisch, wenn das Mitglied gesperrt, geloescht oder
zum Admin gemacht wird oder der echte Nutzer kein Admin mehr ist.
"""

from flask import Blueprint, abort, flash, g, redirect, request, session, url_for
from flask_login import current_user

from cms.auth import admin_required
from cms.models import db, User

bp = Blueprint("view_as", __name__)

SESSION_KEY = "view_as_user_id"
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
# Auch in der Ansicht erlaubt (aendern keine Daten)
ALLOWED_ENDPOINTS = {"view_as.stop", "logout"}
READ_ONLY_MESSAGE = "Nur Ansicht: Als Admin in der Mitglieder-Ansicht kannst du nichts ändern."


def resolve_user(real_user):
    """Aus load_user aufgerufen: liefert das Mitglied, als das der Admin
    gerade schaut, sonst den echten Nutzer unveraendert."""
    target_id = session.get(SESSION_KEY)
    if target_id is None:
        return real_user
    target = db.session.get(User, target_id) if real_user.is_admin else None
    if target is None or not target.is_active or target.is_admin:
        session.pop(SESSION_KEY, None)
        return real_user
    g.view_as_admin = real_user
    return target


def viewing_admin():
    """Der echte Admin, wenn gerade die Mitglieder-Ansicht laeuft, sonst None."""
    if SESSION_KEY not in session:
        return None
    current_user.is_authenticated  # noqa: B018 - laedt den Nutzer (setzt g.view_as_admin)
    return g.get("view_as_admin")


@bp.app_context_processor
def inject_view_as():
    return {"view_as_admin": viewing_admin}


@bp.before_app_request
def block_changes():
    if request.method in SAFE_METHODS or request.endpoint in ALLOWED_ENDPOINTS:
        return None
    if viewing_admin() is None:
        return None
    flash(READ_ONLY_MESSAGE, "warning")
    return redirect(url_for("members.profile"))


@bp.route("/admin/users/<int:user_id>/view-as", methods=["POST"])
@admin_required
def start(user_id):
    user = db.session.get(User, user_id)
    if user is None:
        abort(404)
    if user.is_admin:
        flash("Die Ansicht gibt es nur für Mitglieder, nicht für Admins.", "warning")
        return redirect(url_for("admin.user_detail", user_id=user.id))
    if not user.is_active:
        flash("Das Konto ist gesperrt. Gesperrte Mitglieder sehen das Portal nicht.", "warning")
        return redirect(url_for("admin.user_detail", user_id=user.id))
    session[SESSION_KEY] = user.id
    name = user.profile.name if user.profile else (user.email or user.username)
    flash(f"Du siehst das Portal jetzt so, wie {name} es sieht. Änderungen sind gesperrt.", "info")
    return redirect(url_for("members.profile"))


@bp.route("/view-as/stop", methods=["POST"])
def stop():
    target_id = session.pop(SESSION_KEY, None)
    if target_id is None:
        return redirect(url_for("index"))
    return redirect(url_for("admin.user_detail", user_id=target_id))
