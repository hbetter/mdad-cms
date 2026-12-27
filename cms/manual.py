# Bedienungsanleitung fuer Mitarbeiterinnen in der Administration
# (/admin/manual, templates/admin/manual.html).
#
# Die Anleitung steht als Markdown in docs/Bedienungsanleitung.md und wird
# hier in HTML umgewandelt. Die Datei wird bei jeder Aenderung (Aenderungszeit)
# neu eingelesen, ein Neustart des Servers ist nicht noetig.
#
# Bewusst ohne Markdown-Bibliothek: Unterstuetzt wird genau das, was die
# Anleitung benutzt -
#   Ueberschriften (#, ##, ###, mit id wie bei GitHub, damit die Links im
#   Inhaltsverzeichnis funktionieren), Trennlinie (---), Absaetze,
#   Listen (-, 1., verschachtelt per Einrueckung), Tabellen (| a | b |),
#   Hinweise (> ...), Codebloecke (```), **fett**, *kursiv*, `Code` und
#   [Links](#anker oder https://...).
# Alles andere erscheint als normaler Text. HTML in der Datei wird nicht
# ausgefuehrt, sondern als Text angezeigt.
#
# Pruefen auf der Kommandozeile:
#   python -m cms.manual

import html
import os
import re


_DOCS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "docs")
MANUAL_FILE = os.path.join(_DOCS, "Bedienungsanleitung.md")
# Anleitung fuer Community-Mitglieder (/account/help, members.manual)
MEMBER_MANUAL_FILE = os.path.join(_DOCS, "Anleitung-Community.md")

_HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
_LIST_ITEM = re.compile(r"^(\s*)([-*]|\d+\.)\s+(.*)$")
_RULE = re.compile(r"^\s*(-{3,}|\*{3,})\s*$")
_TABLE_SEPARATOR = re.compile(r"^\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)*\|?\s*$")
_CODE_SPAN = re.compile(r"`([^`]+)`")
_LINK = re.compile(r"\[([^\]]+)\]\(([^)\s]+)\)")

_cache = {}  # Pfad -> (Aenderungszeit, HTML)


def slugify(text):
    """Anker einer Ueberschrift wie bei GitHub: Kleinbuchstaben, Satzzeichen
    weg, Leerzeichen zu Bindestrichen ("1. Das Wichtigste in Kürze" ->
    "1-das-wichtigste-in-kürze")."""
    text = re.sub(r"[*`]", "", text).strip().lower()
    text = re.sub(r"[^\w\- ]", "", text)
    return text.replace(" ", "-")


def _link(match):
    label, href = match.group(1), match.group(2)
    if href.startswith("#") or href.startswith("/"):
        return f'<a href="{href}">{label}</a>'
    if href.startswith(("https://", "http://")):
        return f'<a href="{href}" target="_blank" rel="noopener">{label}</a>'
    return label


def inline(text):
    """Fett, kursiv, Code und Links innerhalb einer Zeile; alles andere
    wird maskiert."""
    codes = []

    def keep_code(match):
        codes.append(f"<code>{html.escape(match.group(1))}</code>")
        return f"\x00{len(codes) - 1}\x00"

    text = _CODE_SPAN.sub(keep_code, text)
    text = html.escape(text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<![*\w])\*(?=\S)(.+?)(?<=\S)\*(?![*\w])", r"<em>\1</em>", text)
    text = _LINK.sub(_link, text)
    return re.sub(r"\x00(\d+)\x00", lambda m: codes[int(m.group(1))], text)


def _render_list(items):
    # items: Liste von [Einrueckung, nummeriert?, Text]
    out, stack = [], []
    for indent, ordered, text in items:
        tag = "ol" if ordered else "ul"
        while stack and indent < stack[-1][0]:
            out.append(f"</li></{stack.pop()[1]}>")
        if stack and indent == stack[-1][0]:
            out.append("</li>")
        else:
            out.append(f"<{tag}>")
            stack.append((indent, tag))
        out.append(f"<li>{inline(text)}")
    while stack:
        out.append(f"</li></{stack.pop()[1]}>")
    return "".join(out)


def _cells(line):
    line = line.strip()
    if line.startswith("|"):
        line = line[1:]
    if line.endswith("|"):
        line = line[:-1]
    return [cell.strip() for cell in line.split("|")]


def _render_table(rows):
    head, body = rows[0], rows[1:]
    if body and _TABLE_SEPARATOR.match(body[0]):
        body = body[1:]
    out = ['<div class="table-responsive"><table class="table table-sm table-bordered align-top">',
           "<thead><tr>"]
    out += [f"<th>{inline(cell)}</th>" for cell in _cells(head)]
    out.append("</tr></thead><tbody>")
    for row in body:
        out.append("<tr>" + "".join(f"<td>{inline(cell)}</td>" for cell in _cells(row)) + "</tr>")
    out.append("</tbody></table></div>")
    return "".join(out)


def render(markdown):
    """Markdown-Text der Anleitung -> HTML."""
    lines = markdown.splitlines()
    out, paragraph = [], []
    used_ids = {}

    def flush_paragraph():
        if paragraph:
            out.append(f"<p>{inline(' '.join(paragraph))}</p>")
            paragraph.clear()

    i = 0
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        if stripped.startswith("```"):
            flush_paragraph()
            code = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code.append(lines[i])
                i += 1
            out.append(f"<pre><code>{html.escape(chr(10).join(code))}</code></pre>")
            i += 1
            continue

        if not stripped:
            flush_paragraph()
            i += 1
            continue

        heading = _HEADING.match(line)
        if heading:
            flush_paragraph()
            level, text = len(heading.group(1)), heading.group(2)
            anchor = slugify(text)
            if anchor in used_ids:
                used_ids[anchor] += 1
                anchor = f"{anchor}-{used_ids[anchor]}"
            else:
                used_ids[anchor] = 0
            out.append(f'<h{level} id="{html.escape(anchor)}">{inline(text)}</h{level}>')
            i += 1
            continue

        if _RULE.match(line):
            flush_paragraph()
            out.append("<hr>")
            i += 1
            continue

        if stripped.startswith("|"):
            flush_paragraph()
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows.append(lines[i])
                i += 1
            out.append(_render_table(rows))
            continue

        if stripped.startswith(">"):
            flush_paragraph()
            quote = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                quote.append(lines[i].strip()[1:].strip())
                i += 1
            out.append(f'<blockquote class="manual-note"><p>{inline(" ".join(q for q in quote if q))}</p></blockquote>')
            continue

        if _LIST_ITEM.match(line):
            flush_paragraph()
            items = []
            while i < len(lines):
                match = _LIST_ITEM.match(lines[i])
                if match:
                    indent = len(match.group(1).expandtabs(4))
                    items.append([indent, match.group(2)[0].isdigit(), match.group(3)])
                elif lines[i].strip() and lines[i].startswith((" ", "\t")) and items:
                    items[-1][2] += " " + lines[i].strip()   # Fortsetzungszeile
                else:
                    break
                i += 1
            out.append(_render_list(items))
            continue

        paragraph.append(stripped)
        i += 1

    flush_paragraph()
    return "\n".join(out)


def manual_html(path=MANUAL_FILE):
    """HTML einer Anleitung; neu erzeugt, sobald sich die Datei aendert."""
    mtime = os.path.getmtime(path)
    cached = _cache.get(path)
    if cached is None or cached[0] != mtime:
        with open(path, encoding="utf-8") as f:
            cached = (mtime, render(f.read()))
        _cache[path] = cached
    return cached[1]


if __name__ == "__main__":
    for path in (MANUAL_FILE, MEMBER_MANUAL_FILE):
        result = manual_html(path)
        print(f"{path}: {len(result)} Zeichen HTML, "
              f"{result.count('<h2')} Kapitel, {result.count('<table')} Tabellen")
