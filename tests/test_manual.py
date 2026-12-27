"""Bedienungsanleitung in der Administration (/admin/manual, manual.py)."""

import re

from cms import manual


def test_manual_page_for_admin(admin_client):
    html = admin_client.get("/admin/manual").get_data(as_text=True)
    assert "Bedienungsanleitung" in html
    assert 'id="1-das-wichtigste-in-kürze"' in html
    assert 'href="/admin/manual"' in html          # Eintrag in der Leiste


def test_manual_link_in_admin_nav(admin_client):
    html = admin_client.get("/admin/settings").get_data(as_text=True)
    assert html.index("Portalkonfiguration</a>") < html.index("Bedienungsanleitung</a>")


def test_manual_requires_admin(client, member_client):
    assert client.get("/admin/manual").status_code == 302      # Gast -> Login
    assert member_client.get("/admin/manual").status_code == 403


def test_manual_anchors_resolve():
    html = manual.manual_html()
    ids = set(re.findall(r'id="([^"]+)"', html))
    links = re.findall(r'href="#([^"]+)"', html)
    assert links and all(link in ids for link in links)


def test_render_markdown_subset():
    html = manual.render(
        "# Titel\n\n"
        "Text mit **fett**, *kursiv*, `<b>code</b>` und [Link](#titel).\n\n"
        "1. eins\n   - unter\n2. zwei\n\n"
        "| A | B |\n| --- | --- |\n| 1 | 2 |\n\n"
        "> Hinweis\n\n"
        "```\n<script>\n```\n"
    )
    assert '<h1 id="titel">Titel</h1>' in html
    assert "<strong>fett</strong>" in html and "<em>kursiv</em>" in html
    assert "<code>&lt;b&gt;code&lt;/b&gt;</code>" in html
    assert '<a href="#titel">Link</a>' in html
    assert "<ol><li>eins<ul><li>unter</li></ul></li><li>zwei</li></ol>" in html
    assert "<th>A</th>" in html and "<td>2</td>" in html
    assert 'class="manual-note"' in html
    assert "<pre><code>&lt;script&gt;</code></pre>" in html


def test_render_escapes_html_and_unsafe_links():
    html = manual.render("<script>alert(1)</script> [x](javascript:alert(1))")
    assert "<script>" not in html
    assert 'href="javascript' not in html


def test_slugify_like_github():
    assert manual.slugify("9. Sichern und Einspielen (Export/Import)") == "9-sichern-und-einspielen-exportimport"
