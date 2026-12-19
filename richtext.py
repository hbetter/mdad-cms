"""Formatierter Text von Mitgliedern (Artikel und Mitteilungen) sicher machen.

Beitragstexte werden in den Templates mit |safe ausgegeben, damit Admins HTML
verwenden koennen. Text von Mitgliedern darf aber nicht ungeprueft als HTML
auf die Website. clean() laesst deshalb nur eine kleine Liste von Tags durch
(fett, kursiv, unterstrichen, Aufzaehlungen, Zitat, Links) und maskiert
alles andere. Zeilenumbrueche und der Trenner "##" (Weiterlesen) bleiben
unveraendert, weil die Kacheln den Text mit white-space: pre-line anzeigen.

Bewusst ohne zusaetzliches Paket (stdlib html.parser), wie manual.py.
"""

import html
from html.parser import HTMLParser

# Tag -> erlaubte Attribute
ALLOWED_TAGS = {
    "strong": (), "b": (), "em": (), "i": (), "u": (),
    "ul": (), "ol": (), "li": (), "blockquote": (), "br": (),
    "a": ("href",),
}
VOID_TAGS = {"br"}
# Inhalt dieser Tags faellt komplett weg (nicht nur das Tag)
DROP_CONTENT_TAGS = {"script", "style", "iframe", "object", "embed", "template", "noscript", "textarea", "select"}
ALLOWED_URL_SCHEMES = ("https://", "http://", "mailto:")


def safe_url(value):
    value = (value or "").strip()
    if value.lower().startswith(ALLOWED_URL_SCHEMES):
        return value
    return None


class _Cleaner(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out = []
        self.open_tags = []   # nur erlaubte, tatsaechlich geoeffnete Tags
        self.drop_depth = 0

    def handle_starttag(self, tag, attrs):
        if tag in DROP_CONTENT_TAGS:
            self.drop_depth += 1
            return
        if self.drop_depth or tag not in ALLOWED_TAGS:
            return
        if tag == "a":
            href = safe_url(dict(attrs).get("href"))
            if not href:
                # Link ohne erlaubtes Ziel: Text bleibt, Link faellt weg
                self.open_tags.append(None)
                return
            self.out.append(f'<a href="{html.escape(href, quote=True)}" target="_blank" rel="noopener nofollow">')
            self.open_tags.append("a")
            return
        self.out.append(f"<{tag}>")
        if tag not in VOID_TAGS:
            self.open_tags.append(tag)

    def handle_startendtag(self, tag, attrs):
        if tag in VOID_TAGS and not self.drop_depth:
            self.out.append(f"<{tag}>")

    def handle_endtag(self, tag):
        if tag in DROP_CONTENT_TAGS:
            self.drop_depth = max(0, self.drop_depth - 1)
            return
        if self.drop_depth or tag not in ALLOWED_TAGS or tag in VOID_TAGS:
            return
        # nur schliessen, was offen ist (Link ohne Ziel ist als None vermerkt)
        for index in range(len(self.open_tags) - 1, -1, -1):
            if self.open_tags[index] == tag or (tag == "a" and self.open_tags[index] is None):
                for open_tag in reversed(self.open_tags[index:]):
                    if open_tag:
                        self.out.append(f"</{open_tag}>")
                del self.open_tags[index:]
                return

    def handle_data(self, data):
        if not self.drop_depth:
            self.out.append(html.escape(data, quote=False))

    def result(self):
        for tag in reversed(self.open_tags):
            if tag:
                self.out.append(f"</{tag}>")
        self.open_tags = []
        return "".join(self.out)


def clean(text):
    """Liefert den Text mit ausschliesslich erlaubten Tags (sonst maskiert)."""
    if not text:
        return ""
    parser = _Cleaner()
    parser.feed(text.replace("\r\n", "\n"))
    parser.close()
    return parser.result().strip()
