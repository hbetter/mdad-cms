"""Lexikon: Einlesen von content/lexicon.md (lexicon_data.py)."""

import pytest

from cms import lexicon_data


@pytest.fixture(autouse=True)
def fresh_cache(monkeypatch):
    # Eigener Zwischenspeicher je Test, damit Testdaten nicht in andere
    # Tests (z. B. die Lexikonseite) durchsickern.
    monkeypatch.setattr(lexicon_data, "_cache", {"mtime": None, "data": None})

SAMPLE = """# Lexikon

<!-- Kommentar wird ignoriert -->

# Kategorien

- play: Spielbasierte Methoden
- health: Gesundheit
kaputte Zeile

# Häufig gesucht

- spiel: Spiel
- fehlt: Gibt es nicht

# Begriffe

## Spiel

- Slug: spiel
- Kategorie: Spielbasierte Methoden
- Auch: Game; Play
- Kurz: Eine freiwillige Tätigkeit.
- Siehe auch: aerger; unbekannt

Erster Absatz,
über zwei Zeilen.

- **Regeln:** geben Halt
  und Orientierung
- **Freiheit:** lässt Raum

Absatz danach.

## Ärger

- Slug: aerger
- Kategorie: health
- Kurz: Ein Gefühl.
- Unbekannt: Wert

## 1. Begriff

- Slug: eins
- Kategorie: play
- Kurz: Mit Ziffer.

## Doppelt

- Slug: spiel
- Kategorie: play
- Kurz: Zweimal.

## Fehlerhaft

- Slug: Mit Leerzeichen
- Kategorie: nichts
"""


def test_parse_lexicon():
    data = lexicon_data.parse_lexicon(SAMPLE)
    assert data["categories"] == [("play", "Spielbasierte Methoden"), ("health", "Gesundheit")]
    assert data["quick_terms"] == [("spiel", "Spiel")]
    terms = {t["slug"]: t for t in data["terms"]}
    assert sorted(terms) == ["aerger", "eins", "spiel"]
    spiel = terms["spiel"]
    assert spiel["category"] == "play"  # Anzeigename -> Schluessel
    assert spiel["aliases"] == ["Game", "Play"]
    assert spiel["body"] == ["Erster Absatz, über zwei Zeilen."]
    assert spiel["points"] == [("Regeln", "geben Halt und Orientierung"), ("Freiheit", "lässt Raum")]
    assert spiel["body_after"] == ["Absatz danach."]

    warnings = "\n".join(data["warnings"])
    assert "Zeile „kaputte Zeile“ nicht verstanden" in warnings
    assert "„Ärger“: unbekannte Zeile „- Unbekannt: Wert“" in warnings
    assert "Slug „spiel“ ist doppelt vergeben" in warnings
    assert "„Fehlerhaft“ wird übersprungen: Slug fehlt" in warnings
    assert "unbekannte Kategorie „nichts“" in warnings
    assert "Kurzdefinition" in warnings
    assert "Verweis „unbekannt“" in warnings
    assert "„Häufig gesucht“: Begriff „fehlt“ gibt es nicht" in warnings


def test_build_lexicon_groups_and_sorts(monkeypatch, tmp_path):
    path = tmp_path / "lexicon.md"
    path.write_text(SAMPLE, encoding="utf-8")
    monkeypatch.setattr(lexicon_data, "LEXICON_FILE", str(path))
    groups, terms_by_slug = lexicon_data.build_lexicon()
    assert [letter for letter, _ in groups] == ["#", "A", "S"]  # Ä wie A, Ziffer unter #
    spiel = dict(groups)["S"][0]
    assert spiel["category_label"] == "Spielbasierte Methoden"
    assert [r["slug"] for r in spiel["related"]] == ["aerger"]
    assert set(terms_by_slug) == {"spiel", "aerger", "eins"}
    # zweiter Aufruf kommt aus dem Zwischenspeicher
    assert lexicon_data.load_lexicon() is lexicon_data.load_lexicon()


def test_missing_lexicon_file(monkeypatch, tmp_path):
    monkeypatch.setattr(lexicon_data, "LEXICON_FILE", str(tmp_path / "fehlt.md"))
    data = lexicon_data.load_lexicon()
    assert data["terms"] == [] and data["warnings"] == []


def test_real_lexicon_file_has_no_warnings():
    data = lexicon_data.load_lexicon()
    assert data["terms"]
    assert data["warnings"] == []
