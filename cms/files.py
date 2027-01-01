"""Bereich "Dateien": PDFs und Bilder, die in Beitragstexten verlinkt bzw.
eingebunden werden.

- Ablage: data/uploads/files/ (wie alle Uploads nicht im Repository).
  Es gibt kein Datenbankfeld; die Liste entsteht aus dem Ordner.
- Oeffentlich unter /files/<name>. PDFs behalten ihren Dateinamen, Bilder
  werden beim Hochladen wie Beitragsbilder auf hoechstens 1600 px verkleinert
  und als WebP gespeichert.
- Verwaltung in der Administration unter /admin/files (nur Admins).
- Bilder stehen im Beitragstext als eigene Zeile
  [[bild: <dateiname> | <Bildunterschrift>]]; die Detailseite zeigt daraus
  ein Bild mit Bildunterschrift, Kacheln und Anreisser blenden die Zeile aus.
"""

import os
import re
from datetime import datetime, timezone
from html import escape, unescape

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, send_from_directory, url_for
from flask_login import current_user
from markupsafe import Markup
from PIL import Image, ImageOps

from cms.auth import admin_required
from cms.images import MAX_SIDE
from cms.models import Article, STATUS_DRAFT

bp = Blueprint("files", __name__)

SUBFOLDER = "files"
IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp"}
EXTENSIONS = IMAGE_EXTENSIONS | {"pdf"}
NAME_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
_UMLAUTS = str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue", "Ä": "Ae", "Ö": "Oe", "Ü": "Ue", "ß": "ss"})

# Eine Zeile [[bild: name.webp]] oder [[bild: name.webp | Bildunterschrift]]
MARKER = re.compile(r"^[ \t]*\[\[bild:\s*([^|\]\s]+)\s*(?:\|\s*([^\]]*?)\s*)?\]\][ \t]*$", re.MULTILINE)


def folder():
    return os.path.join(current_app.config["UPLOAD_FOLDER"], SUBFOLDER)


def extension(name):
    return name.rsplit(".", 1)[-1].lower() if "." in name else ""


def is_image(name):
    return extension(name) in IMAGE_EXTENSIONS


def valid_name(name):
    """Reiner Dateiname ohne Pfad, mit erlaubter Endung."""
    return bool(name) and bool(NAME_PATTERN.match(name)) and ".." not in name and extension(name) in EXTENSIONS


def clean_name(filename):
    """Hochgeladenen Dateinamen in einen sicheren Namen umwandeln
    (Umlaute umschreiben, Leerzeichen zu Bindestrichen, sonst nur
    Buchstaben, Ziffern, Punkt, Unterstrich und Bindestrich)."""
    name = os.path.basename((filename or "").replace("\\", "/")).translate(_UMLAUTS)
    name = re.sub(r"\s+", "-", name.strip())
    name = re.sub(r"[^A-Za-z0-9._-]", "", name).lstrip("._-")
    return name


def path(name):
    return os.path.join(folder(), name)


def exists(name):
    return valid_name(name) and os.path.isfile(path(name))


def articles_using(name):
    """Beitraege, in deren Text die Datei vorkommt, nach Titel sortiert. Die
    Datenbank sucht nur grob; das Muster verlangt den ganzen Dateinamen
    ("plan.pdf" steckt sonst auch in "lageplan.pdf")."""
    pattern = re.compile(rf"(?<![A-Za-z0-9._-]){re.escape(name)}(?![A-Za-z0-9_-]|\.[A-Za-z0-9])")
    found = Article.query.filter(Article.body.contains(name, autoescape=True)).all()
    return sorted((a for a in found if pattern.search(a.body)), key=lambda a: (a.title.lower(), a.id))


def usage_count(name):
    """In wie vielen Beitragstexten die Datei vorkommt."""
    return len(articles_using(name))


def usage_entry(article):
    """Zeile fuer die Spalte "Verwendet": Titel, Ziel des Links und Zustand
    (nur wenn nicht veroeffentlicht). Veroeffentlichte Beitraege fuehren zu
    ihrer Seite, andere dorthin, wo die Admin sie bearbeiten kann. Entwuerfe
    von Mitgliedern sieht die Redaktion nicht, deshalb ohne Titel und Link."""
    if article.is_published:
        return {"title": article.title, "url": url_for("story_detail", slug=article.slug), "status": None}
    if article.is_community:
        if article.status == STATUS_DRAFT:
            return {"title": "Entwurf eines Mitglieds", "url": None, "status": None}
        url = url_for("submissions.review", article_id=article.id)
    else:
        url = url_for("edit_article", article_id=article.id) if article.author == current_user else None
    return {"title": article.title, "url": url, "status": article.status_label}


def snippet(name):
    """Was zum Einfuegen in den Beitragstext kopiert wird."""
    if is_image(name):
        return f"[[bild: {name} | Bildunterschrift]]"
    return f'<a href="{url_for("files.public_file", filename=name)}" target="_blank">PDF herunterladen</a>'


def list_files():
    if not os.path.isdir(folder()):
        return []
    items = []
    for name in sorted(os.listdir(folder()), key=str.lower):
        full = path(name)
        if not os.path.isfile(full) or not valid_name(name):
            continue
        stat = os.stat(full)
        items.append({
            "name": name,
            "size": stat.st_size,
            "modified": datetime.fromtimestamp(stat.st_mtime, timezone.utc),
            "is_image": is_image(name),
            "snippet": snippet(name),
            "usage": [usage_entry(article) for article in articles_using(name)],
        })
    return items


def save_upload(file_storage):
    """Speichert eine hochgeladene Datei. Liefert (name, None) oder
    (None, Fehlermeldung). Vorhandene Dateien werden nicht ueberschrieben."""
    name = clean_name(file_storage.filename)
    if extension(name) not in EXTENSIONS:
        return None, "Erlaubt sind PDF-Dateien und Bilder (png, jpg, jpeg, gif, webp)."
    if is_image(name):
        name = name.rsplit(".", 1)[0] + ".webp"
    if not valid_name(name):
        return None, "Der Dateiname ist ungültig."
    if os.path.exists(path(name)):
        return None, f"Eine Datei „{name}“ gibt es schon. Bitte zuerst löschen oder umbenennen."
    os.makedirs(folder(), exist_ok=True)
    if is_image(name):
        try:
            img = Image.open(file_storage.stream)
            img.load()
        except Exception:
            return None, "Die Datei ist keine lesbare Bilddatei."
        img = ImageOps.exif_transpose(img)
        img = img.convert("RGBA" if img.mode in ("RGBA", "LA", "P") else "RGB")
        img.thumbnail((MAX_SIDE, MAX_SIDE), Image.LANCZOS)
        img.save(path(name), "WEBP", quality=85, method=6)
    else:
        data = file_storage.read()
        if not data.startswith(b"%PDF"):
            return None, "Die Datei ist kein PDF."
        with open(path(name), "wb") as f:
            f.write(data)
    return name, None


# ---------------------------------------------------------------------------
# Bildmarkierung im Beitragstext
# ---------------------------------------------------------------------------

def strip_markers(text):
    """Fuer Kacheln und Anreisser: Markierungszeilen entfernen."""
    # Browser schicken Zeilenumbrueche aus Formularen als \r\n
    text = MARKER.sub("", (text or "").replace("\r\n", "\n"))
    return re.sub(r"\n{3,}", "\n\n", text).strip("\n")


def render_markers(text):
    """Fuer die Detailseite (und Lese-Fenster): Markierungszeilen durch
    Bilder ersetzen. Nur vorhandene Bilder aus dem Bereich "Dateien"; eine
    Markierung auf eine fehlende Datei verschwindet. Der Text selbst ist
    schon bereinigtes HTML (Admins) bzw. durch richtext.clean() gegangen."""
    def figure(match):
        name, caption = match.group(1), unescape(match.group(2) or "").strip()
        if not (is_image(name) and exists(name)):
            return ""
        src = url_for("files.public_file", filename=name)
        img = f'<img src="{escape(src)}" class="figure-img img-fluid rounded" alt="{escape(caption)}" loading="lazy">'
        cap = f'<figcaption class="figure-caption">{escape(caption)}</figcaption>' if caption else ""
        return f'<figure class="figure d-block my-3">{img}{cap}</figure>'
    # Browser schicken Zeilenumbrueche aus Formularen als \r\n
    html = MARKER.sub(figure, (text or "").replace("\r\n", "\n"))
    # Zeilenumbrueche direkt um ein Bild entfernen: Der Text steht mit
    # "white-space: pre-line", das Bild hat schon eigenen Abstand.
    html = re.sub(r"\n+(<figure )", r"\1", html)
    return re.sub(r"(</figure>)\n+", r"\1", html)


# ---------------------------------------------------------------------------
# Routen
# ---------------------------------------------------------------------------

@bp.route("/files/<filename>")
def public_file(filename):
    if not valid_name(filename):
        abort(404)
    return send_from_directory(os.path.abspath(folder()), filename, max_age=7 * 24 * 3600)


@bp.route("/admin/files")
@admin_required
def manage():
    return render_template("admin/files.html", files=list_files(),
                           max_mb=current_app.config["MAX_CONTENT_LENGTH"] // (1024 * 1024))


@bp.route("/admin/files/upload", methods=["POST"])
@admin_required
def upload():
    uploads = [f for f in request.files.getlist("files") if f and f.filename]
    if not uploads:
        flash("Bitte mindestens eine Datei auswählen.", "warning")
        return redirect(url_for("files.manage"))
    for file_storage in uploads:
        name, problem = save_upload(file_storage)
        if problem:
            flash(f"{file_storage.filename}: {problem}", "warning")
        else:
            flash(f"„{name}“ hochgeladen.", "success")
    return redirect(url_for("files.manage"))


@bp.route("/admin/files/delete", methods=["POST"])
@admin_required
def delete():
    name = request.form.get("name", "")
    if not exists(name):
        flash("Die Datei gibt es nicht (mehr).", "warning")
        return redirect(url_for("files.manage"))
    os.remove(path(name))
    used = usage_count(name)
    if used:
        flash(f"„{name}“ gelöscht. Achtung: {used} {'Beitrag verweist' if used == 1 else 'Beiträge verweisen'} "
              "noch darauf; dort bitte Link oder Bildzeile entfernen.", "warning")
    else:
        flash(f"„{name}“ gelöscht.", "info")
    return redirect(url_for("files.manage"))
