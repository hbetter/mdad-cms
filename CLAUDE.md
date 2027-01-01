# mdad-cms – Anweisungen für Claude

Website und CMS für MENSCH DENK AN DICH® (Python/Flask, PostgreSQL, Docker).
Das Projekt wird von einer Person gepflegt. Antworte auf Deutsch.

## Zuerst lesen

- `docs/Dokumentation.md`: Architektur, Datenmodell, Routen; Arbeitsregeln in B5
- `README.md`: Start, Befehle, CSV-Import/-Export

Der Anwendungscode liegt im Paket `cms/`; Importe immer mit Paketnamen
(`from cms.models import db`). `app.py` (Startpunkt), einmalige Skripte,
`templates/` und `static/` bleiben im Projektordner.

`equipe-pq/` und `mensch-pflege/` sind eigenständige statische Seiten, nicht
Teil des CMS. Alles darin ist öffentlich abrufbar.

## Ausführen

Nur in Docker, nichts auf dem Host installieren. Website: http://127.0.0.1:5001

- Start: `docker compose up -d --build`
- Tests: `docker compose exec web pytest -q`
- Nach Änderung an `content/lexicon.md`: `docker compose exec web python -m cms.lexicon_data`

## Änderungen

- Nur die aktuelle Aufgabe bearbeiten, nichts nebenbei umformatieren.
- Dateien vor dem Bearbeiten frisch einlesen; sie werden auch von Hand geändert.
- Dateinamen, Funktionen, Routen und Modellfelder englisch; sichtbare Texte und
  Kommentare deutsch.
- Keine Fakten erfinden (Kunden, Preise, Termine, Zitate). Fehlt etwas: nachfragen.
- Jede neue Funktion und jede Fehlerbehebung bekommt einen Test. Alle Tests laufen
  lassen, bevor du „fertig“ sagst. Tests nie abschwächen oder löschen, damit sie
  durchlaufen.
- Ändert sich der Aufbau der Website (öffentliche Seite neu, entfernt oder umbenannt),
  jedes Mal `sitemap()` in `cms/views.py` (`/sitemap.xml`) und den Test dazu anpassen.
  Leere oder nicht verlinkte Seiten gehören nicht hinein.
- Entfernte Sektionen samt nur dort genutztem CSS löschen, nicht archivieren.
- Neue oder geänderte Modellfelder immer auch in `cms/csv_transfer.py` (Export und
  Import) und in den Tests dazu nachziehen.
- Vor Änderungen am Datenbankschema fragen; dann ein wiederholbares Skript
  schreiben (mehrfaches Ausführen schadet nicht) und es löschen, sobald alle
  Datenbanken aktuell sind.

## Schriftgrößen

Gilt für alle öffentlichen Seiten. Keine Zwischengrößen einführen.

- **Einleitungssatz** direkt unter der h1: `fs-4` (24 px), höchstens einmal je Seite.
- **Fließtext:** 16 px, ohne Größenklasse. Kein `fs-5` und kein `small`, auch nicht
  in Kacheln, Listen und Untertiteln.
- **Buttons:** `btn` (16 px). Kleine Nebenaktionen wie „Weiterlesen“: `btn-sm`
  (14 px). Kein `btn-lg`.
- **Kleintext** (Nebeninformation: Funktion unter Zitaten, Bildnachweis, Datum,
  Filter, Schildchen, Infofenster, Formularbeschriftung, Fußzeile): `small` bzw.
  `.875rem` (14 px).
- **Kicker, Tabellentitel, Themen-Schildchen im Lexikon:** `.8rem` (12,8 px).
- **Ausnahmen:** Einleitung neben dem Foto im Kopfbereich von Startseite und
  Beratung ab 1200 px (`.text-larger-xl`, 20 px); Button in der Kopfzeile auf dem Smartphone (12 px); Zahlen im
  „Faktencheck“; die hervorgehobenen Sätze „Zukunftsgestaltung ist keine Frage des
  Glücks, …“ (Startseite) und „Wir spielen nicht, …“ (Beratung), beide `h4`;
  Untertitel auf der Seite eines Beitrags (`lead`); Name in der Fußzeile (`h5`);
  Twiggy-Animation, deren Schrift mit der Breite wächst.

## Dokumentation

Bei jeder Code-Änderung ohne Nachfrage anpassen:

- `docs/Dokumentation.md`
- `docs/Bedienungsanleitung.md`: einfache Sprache, kein Code, „Stand“ aktualisieren
- `docs/Anleitung-Community.md`, wenn es Mitglieder betrifft

## Sicherheit

- GET-Routen dürfen nie etwas speichern (sonst ist „Ansicht als Mitglied“ nicht
  mehr schreibgeschützt).
- POST-Formulare brauchen das CSRF-Feld, Admin-Routen `@admin_required`.
- Mitglieder-Texte vor `|safe` immer durch `richtext.clean()` schicken.
- Artikelzustände nur über `submissions.change_status()` ändern.
- `.env` und `data/` nie lesen oder ändern. Keine Passwörter oder echten
  Personendaten in Code, Tests oder Commits.
- Nie Datenbank oder nicht committete Arbeit löschen (`rm -rf data`, `DROP`,
  `git reset --hard`, `git clean`), außer auf ausdrücklichen Wunsch.

## Git

- Nur nach ausdrücklicher Freigabe committen; vorher Dateiliste und vollständige
  Commit-Message zeigen. Nie `git add .`: Im Ordner liegen absichtlich
  unversionierte Videos und Poster.
- Commit-Messages deutsch, mit kurzer Begründung.
- Keine „Co-Authored-By“-Zeilen, `Claude-Session`-Links oder andere Signaturen.
- Nie pushen.
