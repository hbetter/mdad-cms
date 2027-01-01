"""Artikel von Community-Mitgliedern: schreiben, einreichen, pruefen,
veroeffentlichen oder ablehnen - mit Korrespondenz je Artikel.

Zustaende (models.STATUS_*):
    Entwurf --einreichen--> Eingereicht --veroeffentlichen--> Veroeffentlicht
    Eingereicht --zurueckziehen--> Entwurf
    Eingereicht --ablehnen--> Abgelehnt --erneut einreichen--> Eingereicht
    Abgelehnt --veroeffentlichen--> Veroeffentlicht
    Veroeffentlicht --zuruecknehmen--> Eingereicht

Rechte:
- /account/articles...      nur Mitglieder (member_required), immer nur die
                            EIGENEN Artikel. Bearbeiten nur als Entwurf oder
                            abgelehnt. Seiten, Banner, Reihenfolge, Breite und
                            Bilddarstellung setzen Mitglieder nie.
- /admin/submissions...     nur Admins. Entwuerfe der Mitglieder sind fuer
                            Admins unsichtbar (404). Veroeffentlichte Artikel
                            sind auch fuer Admins inhaltlich gesperrt (Titel,
                            Kurzbeschreibung, Text, Bild); aenderbar bleibt nur
                            die Platzierung. Fuer Aenderungen: Veroeffentlichung
                            zuruecknehmen.

Jeder Zustandswechsel und jede Bearbeitung durch eine Admin wird ein Eintrag
in der Korrespondenz (ArticleMessage, mit Name und Zeitpunkt), optional mit
Mitteilung. Bei jedem Zustandswechsel geht eine E-Mail an die andere Seite
(Einreichen/Zurueckziehen -> alle aktiven Admins mit E-Mail-Adresse, sonst
-> Verfasserin).

Text von Mitgliedern (Artikel und Mitteilungen) laeuft durch richtext.clean(),
weil Beitragstexte mit |safe ausgegeben werden. Admins bearbeiten den Text
wie ihre eigenen Beitraege als HTML.
"""

import html
import os
import re
from datetime import datetime, timezone

from flask import (
    Blueprint, abort, current_app, flash, redirect, render_template, request, url_for,
)
from flask_login import current_user

from cms import images
from cms import mailer
from cms import richtext
from cms.auth import admin_required, member_required
from cms.models import (
    db, Article, ArticleMessage, User, ROLE_ADMIN,
    STATUS_DRAFT, STATUS_LABELS, STATUS_PUBLISHED, STATUS_REJECTED, STATUS_SUBMITTED,
)

bp = Blueprint("submissions", __name__)

ALLOWED_IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp"}
TITLE_MAX = 200
DESCRIPTION_MAX = 300
DEFAULT_COL_SIZE = "col-12 col-md-6 col-lg-4"
COL_SIZE_CHOICES = [
    ("col-12 col-md-6 col-lg-4", "Normale Breite"),
    ("col-12 col-md-6 col-lg-8", "Doppelte Breite"),
    ("col-12", "Volle Breite"),
]
COL_SIZE_VALUES = {value for value, _ in COL_SIZE_CHOICES}
PAGE_FLAGS = [
    ("on_index", "Indexseite"),
    ("on_consulting", "Beratung"),
    ("on_academy", "Akademie"),
    ("on_stories", "Erfolgsgeschichten"),
]
# Bootstrap-Farbe der Zustandsabzeichen
STATUS_BADGES = {
    STATUS_DRAFT: "secondary",
    STATUS_SUBMITTED: "primary",
    STATUS_REJECTED: "danger",
    STATUS_PUBLISHED: "success",
}
# Reiter der Admin-Uebersicht (Entwuerfe gehoeren den Mitgliedern allein)
REVIEW_TABS = [STATUS_SUBMITTED, STATUS_PUBLISHED, STATUS_REJECTED]
# Betreff der Benachrichtigungen je Art des Zustandswechsels
MAIL_SUBJECTS = {
    "submitted": "Neuer Artikel eingereicht",
    "withdrawn": "Einreichung zurückgezogen",
    "rejected": "Dein Artikel wurde abgelehnt",
    "published": "Dein Artikel ist veröffentlicht",
    "unpublished": "Veröffentlichung deines Artikels zurückgenommen",
}


# ---------------------------------------------------------------------------
# Hilfsfunktionen
# ---------------------------------------------------------------------------

def now_utc():
    return datetime.now(timezone.utc)


def display_name(user):
    if user.profile and user.profile.name:
        return user.profile.name
    return user.email or user.username


def plain_text(value):
    """HTML einer Mitteilung als reiner Text (fuer E-Mails)."""
    value = re.sub(r"<br\s*/?>|</(p|li|blockquote)>", "\n", value or "")
    value = re.sub(r"<li>", "- ", value)
    return html.unescape(re.sub(r"<[^>]+>", "", value)).strip()


def add_message(article, kind, text=None):
    """Neuer Eintrag in der Korrespondenz, vom angemeldeten Nutzer."""
    user = current_user._get_current_object()
    text = richtext.clean(text) if text and text.strip() else None
    message = ArticleMessage(
        article=article, sender_id=user.id, sender_name=display_name(user),
        kind=kind, text=text, created_at=now_utc(),
    )
    db.session.add(message)
    return message


def notify(article, message):
    """E-Mail zum Zustandswechsel an die andere Seite. Liefert eine
    Fehlermeldung oder None; der Zustandswechsel gilt in jedem Fall."""
    if message.kind in ("submitted", "withdrawn"):
        recipients = [
            user for user in User.query.filter_by(role=ROLE_ADMIN, is_active=True).all()
            if user.email
        ]
        link = url_for("submissions.review", article_id=article.id, _external=True)
    else:
        author = article.author
        recipients = [author] if author.email and author.is_active else []
        link = url_for("submissions.my_article", article_id=article.id, _external=True)
    if not recipients:
        return None
    errors = []
    for recipient in recipients:
        body = render_template(
            "mail/article_status.txt", recipient=recipient, article=article,
            message=message, message_text=plain_text(message.text), link=link,
        )
        try:
            mailer.send_mail(recipient.email, f"{MAIL_SUBJECTS[message.kind]}: {article.title}", body)
        except mailer.MailError as e:
            errors.append(str(e))
    return errors[0] if errors else None


def change_status(article, new_status, kind, text=None):
    """Zustandswechsel + Korrespondenz-Eintrag + E-Mail."""
    article.status = new_status
    if new_status == STATUS_SUBMITTED and kind == "submitted":
        article.submitted_at = now_utc()
    if new_status == STATUS_PUBLISHED:
        article.published_at = now_utc()
    if new_status != STATUS_PUBLISHED:
        # Ein nicht veroeffentlichter Beitrag darf keinen Banner blockieren.
        article.is_banner = False
    message = add_message(article, kind, text)
    db.session.commit()
    problem = notify(article, message)
    if problem:
        flash(f"Gespeichert, aber die Benachrichtigung per E-Mail ging nicht raus: {problem}", "warning")


def allowed_image(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_IMAGE_EXTENSIONS


def delete_image_file(filename):
    if filename:
        path = os.path.join(current_app.config["UPLOAD_FOLDER"], filename)
        if os.path.exists(path):
            os.remove(path)


def apply_image(article, form, files, fit=None):
    """Bild loeschen/ersetzen. Liefert eine Fehlermeldung oder None.
    fit=None: Darstellung automatisch waehlen (Mitglieder)."""
    file = files.get("image")
    if file and file.filename:
        if not allowed_image(file.filename):
            return "Nur Bilddateien sind erlaubt: png, jpg, jpeg, gif, webp"
        try:
            filename, image_fit = images.save_article_image(
                file.stream, file.filename, current_app.config["UPLOAD_FOLDER"], article.title,
                fit=fit or "auto",
            )
        except ValueError:
            return "Die Datei ist keine lesbare Bilddatei."
        delete_image_file(article.image_filename)
        article.image_filename = filename
        article.image_fit = image_fit
    elif form.get("delete_image") == "1" and article.image_filename:
        delete_image_file(article.image_filename)
        article.image_filename = None
    return None


def apply_text(article, form, clean):
    """Titel, Kurzbeschreibung, Text. Liefert eine Liste von Fehlermeldungen."""
    title = (form.get("title") or "").strip()
    description = (form.get("description") or "").strip()
    # Browser schicken Zeilenumbrueche als \r\n; ohne Angleichung saehe jedes
    # Speichern wie eine Textaenderung aus ("hat den Artikel bearbeitet").
    body = (form.get("body") or "").replace("\r\n", "\n").strip()
    if clean:
        body = richtext.clean(body)
    errors = []
    if not title:
        errors.append("Bitte einen Titel angeben.")
    elif len(title) > TITLE_MAX:
        errors.append(f"Der Titel darf höchstens {TITLE_MAX} Zeichen lang sein.")
    if len(description) > DESCRIPTION_MAX:
        errors.append(f"Die Kurzbeschreibung darf höchstens {DESCRIPTION_MAX} Zeichen lang sein.")
    if not body:
        errors.append("Bitte einen Text schreiben.")
    article.title = title[:TITLE_MAX]
    article.description = description[:DESCRIPTION_MAX] or None
    article.body = body
    return errors


@bp.app_context_processor
def inject_submission_helpers():
    def pending_submissions():
        # Zahl in der Admin-Leiste (admin/_nav.html, nur fuer Admins)
        return Article.query.filter_by(status=STATUS_SUBMITTED).count()

    return {
        "pending_submissions": pending_submissions,
        "status_badges": STATUS_BADGES,
        "status_labels": STATUS_LABELS,
    }


@bp.app_template_filter("editable")
def editable(value):
    """Text eines Mitglieds fuer das Eingabefeld: &amp; usw. wieder als
    Zeichen zeigen (beim Speichern maskiert richtext.clean() erneut)."""
    return html.unescape(value or "")


# ---------------------------------------------------------------------------
# Mitglieder: Meine Artikel
# ---------------------------------------------------------------------------

def _own_article(article_id):
    article = db.session.get(Article, article_id)
    if article is None or article.user_id != current_user.id:
        abort(404)
    return article


def _editable_by_author(article):
    return article.status in (STATUS_DRAFT, STATUS_REJECTED)


@bp.route("/account/articles")
@member_required
def my_articles():
    articles = (
        Article.query.filter_by(user_id=current_user.id)
        .order_by(Article.updated_at.desc(), Article.id.desc())
        .all()
    )
    return render_template("account/articles.html", articles=articles)


def _save_member_form(article):
    """Formular eines Mitglieds uebernehmen. Liefert Fehlermeldungen."""
    errors = apply_text(article, request.form, clean=True)
    problem = None if errors else apply_image(article, request.form, request.files)
    if problem:
        errors.append(problem)
    article.updated_at = now_utc()
    return errors


@bp.route("/account/articles/new", methods=["GET", "POST"])
@member_required
def new_article():
    if request.method == "POST":
        article = Article(user_id=current_user.id, status=STATUS_DRAFT, body="", title="")
        errors = _save_member_form(article)
        if errors:
            for message in errors:
                flash(message, "danger")
            return render_template("account/article_edit.html", article=article, form=request.form), 400
        db.session.add(article)
        db.session.commit()
        if request.form.get("action") == "submit":
            change_status(article, STATUS_SUBMITTED, "submitted", request.form.get("message"))
            flash("Dein Artikel ist eingereicht. Die Redaktion meldet sich bei dir.", "success")
        else:
            flash("Entwurf gespeichert.", "success")
        return redirect(url_for("submissions.my_article", article_id=article.id))
    return render_template("account/article_edit.html", article=None, form=None)


@bp.route("/account/articles/<int:article_id>", methods=["GET", "POST"])
@member_required
def my_article(article_id):
    article = _own_article(article_id)
    if request.method == "POST":
        if not _editable_by_author(article):
            flash("Dieser Artikel ist eingereicht oder veröffentlicht und kann nicht mehr geändert werden.",
                  "warning")
            return redirect(url_for("submissions.my_article", article_id=article.id))
        errors = _save_member_form(article)
        if errors:
            db.session.rollback()
            for message in errors:
                flash(message, "danger")
            return render_template("account/article_edit.html", article=article, form=request.form), 400
        db.session.commit()
        if request.form.get("action") == "submit":
            again = article.status == STATUS_REJECTED
            change_status(article, STATUS_SUBMITTED, "submitted", request.form.get("message"))
            flash("Dein Artikel ist erneut eingereicht." if again else
                  "Dein Artikel ist eingereicht. Die Redaktion meldet sich bei dir.", "success")
        else:
            flash("Gespeichert.", "success")
        return redirect(url_for("submissions.my_article", article_id=article.id))
    template = "account/article_edit.html" if _editable_by_author(article) else "account/article_view.html"
    return render_template(template, article=article, form=None)


@bp.route("/account/articles/<int:article_id>/withdraw", methods=["POST"])
@member_required
def withdraw_article(article_id):
    article = _own_article(article_id)
    if article.status != STATUS_SUBMITTED:
        flash("Nur eingereichte Artikel können zurückgezogen werden.", "warning")
    else:
        change_status(article, STATUS_DRAFT, "withdrawn", request.form.get("message"))
        flash("Einreichung zurückgezogen. Der Artikel ist wieder ein Entwurf.", "info")
    return redirect(url_for("submissions.my_article", article_id=article.id))


@bp.route("/account/articles/<int:article_id>/delete", methods=["POST"])
@member_required
def delete_my_article(article_id):
    article = _own_article(article_id)
    if not _editable_by_author(article):
        flash("Eingereichte oder veröffentlichte Artikel kannst du nicht löschen.", "warning")
        return redirect(url_for("submissions.my_article", article_id=article.id))
    delete_image_file(article.image_filename)
    db.session.delete(article)
    db.session.commit()
    flash("Artikel gelöscht.", "info")
    return redirect(url_for("submissions.my_articles"))


# ---------------------------------------------------------------------------
# Admins: Einreichungen pruefen
# ---------------------------------------------------------------------------

def _community_article(article_id):
    article = db.session.get(Article, article_id)
    if article is None or article.status == STATUS_DRAFT or not article.is_community:
        abort(404)
    return article


@bp.route("/admin/submissions")
@admin_required
def review_list():
    status = request.args.get("status", STATUS_SUBMITTED)
    if status not in REVIEW_TABS:
        status = STATUS_SUBMITTED
    community = Article.query.join(User, Article.user_id == User.id).filter(User.role != ROLE_ADMIN)
    counts = {key: community.filter(Article.status == key).count() for key in REVIEW_TABS}
    order = Article.submitted_at.asc() if status == STATUS_SUBMITTED else Article.updated_at.desc()
    articles = community.filter(Article.status == status).order_by(order, Article.id.asc()).all()
    return render_template(
        "admin/submissions.html", articles=articles, status=status,
        tabs=REVIEW_TABS, counts=counts,
    )


def _apply_admin_form(article, action):
    """Komplettes Admin-Formular. Liefert (Fehlermeldungen, Text geaendert?).
    Alle Pruefungen laufen vor dem Bild-Upload, damit bei einem Fehler keine
    Bilddatei geschrieben oder geloescht wird. Bei veroeffentlichten Artikeln
    bleibt der Inhalt unveraendert, egal was das Formular schickt."""
    form = request.form
    locked = article.status == STATUS_PUBLISHED
    before = (article.title, article.description, article.body, article.image_filename)
    errors = [] if locked else apply_text(article, form, clean=False)
    for key, _label in PAGE_FLAGS:
        setattr(article, key, form.get(key) == "1")
    article.is_banner = form.get("is_banner") == "1"
    if article.is_banner and Article.query.filter(
        Article.is_banner.is_(True), Article.id != article.id
    ).first():
        errors.append("Ein Banner existiert bereits. Bitte zuerst den anderen Banner entfernen.")
    try:
        article.order_number = int(form.get("order_number") or 0)
    except ValueError:
        errors.append("Die Reihenfolge muss eine ganze Zahl sein.")
    col_size = form.get("col_size")
    article.col_size = col_size if col_size in COL_SIZE_VALUES else DEFAULT_COL_SIZE
    allowed = {
        "save": True,
        "publish": article.status in (STATUS_SUBMITTED, STATUS_REJECTED),
        "reject": article.status == STATUS_SUBMITTED,
        "unpublish": article.status == STATUS_PUBLISHED,
    }
    if not allowed.get(action, False):
        errors.append("Diese Aktion ist im aktuellen Zustand nicht möglich.")
    elif action == "publish" and not (
        article.is_banner or any(getattr(article, key) for key, _ in PAGE_FLAGS)
    ):
        errors.append("Bitte mindestens eine Seite (oder den Banner) wählen, auf der der Artikel erscheint.")
    fit_choice = form.get("image_fit")
    if not errors:
        problem = None if locked else apply_image(article, form, request.files, fit=fit_choice)
        if problem:
            errors.append(problem)
        elif locked or not (request.files.get("image") and request.files["image"].filename):
            if fit_choice in images.FIT_VALUES:
                article.image_fit = fit_choice
            elif fit_choice == "auto" and article.image_filename:
                article.image_fit = images.fit_for_stored_image(
                    os.path.join(current_app.config["UPLOAD_FOLDER"], article.image_filename)
                )
    article.updated_at = now_utc()
    after = (article.title, article.description, article.body, article.image_filename)
    return errors, before != after


@bp.route("/admin/submissions/<int:article_id>", methods=["GET", "POST"])
@admin_required
def review(article_id):
    article = _community_article(article_id)
    if request.method == "POST":
        action = request.form.get("action", "save")
        errors, changed = _apply_admin_form(article, action)
        if errors:
            db.session.rollback()
            for message in errors:
                flash(message, "danger")
            article = _community_article(article_id)
            return render_template("admin/submission_review.html", article=article, form=request.form,
                                   page_flags=PAGE_FLAGS, col_size_choices=COL_SIZE_CHOICES,
                                   image_fit_choices=images.FIT_CHOICES), 400
        if changed:
            add_message(article, "edited")
        db.session.commit()
        message = request.form.get(f"message_{action}")
        if action == "publish":
            change_status(article, STATUS_PUBLISHED, "published", message)
            flash("Artikel veröffentlicht.", "success")
        elif action == "reject":
            change_status(article, STATUS_REJECTED, "rejected", message)
            flash("Artikel abgelehnt.", "info")
        elif action == "unpublish":
            change_status(article, STATUS_SUBMITTED, "unpublished", message)
            flash("Veröffentlichung zurückgenommen. Der Artikel steht wieder unter „Eingereicht“.", "info")
        else:
            flash("Gespeichert.", "success")
        return redirect(url_for("submissions.review", article_id=article.id))
    return render_template("admin/submission_review.html", article=article, form=None,
                           page_flags=PAGE_FLAGS, col_size_choices=COL_SIZE_CHOICES,
                           image_fit_choices=images.FIT_CHOICES)


@bp.route("/admin/submissions/<int:article_id>/delete", methods=["POST"])
@admin_required
def delete_submission(article_id):
    article = _community_article(article_id)
    status = article.status
    delete_image_file(article.image_filename)
    db.session.delete(article)
    db.session.commit()
    flash("Artikel gelöscht.", "info")
    return redirect(url_for("submissions.review_list", status=status))
