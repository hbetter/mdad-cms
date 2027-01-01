# CMS mdad-cms – Funktionsweise und Dokumentation

Oct 26, 2026

## Überblick

Das CMS von playfulfuture.de ist eine Flask-Anwendung (Repository `mdad-cms`), mit der Admins Beiträge, Termine und Sektionen der öffentlichen Seiten pflegen und Mitglieder ihr eigenes Profil im Community-Bereich verwalten sowie Artikel schreiben und zur Veröffentlichung einreichen. Die Seiten sind teils fest in Templates geschrieben, teils werden sie aus der Datenbank befüllt.

Diese Dokumentation hat zwei Teile:

- **Teil A – Anwender:** Bedienung der Administration und des Nutzerbereichs, ohne Programmierkenntnisse.
- **Teil B – Entwickler:** Architektur, Datenmodell, Routen, Templates und Arbeitsregeln.

Für die Mitarbeiterinnen gibt es zusätzlich eine allgemeinverständliche **Bedienungsanleitung** ohne technische Begriffe: `docs/Bedienungsanleitung.md`. Für Community-Mitglieder gibt es eine eigene **Anleitung**: `docs/Anleitung-Community.md` (im Konto unter dem Reiter „Anleitung“, nur für Mitglieder).

Stand: 26.10.2026, Commit `24e6e9a`; alle beschriebenen Funktionen sind committet. Ergänzt am 18.12.2026: automatisierte Tests (B5 „Tests“); am 19.12.2026: Bedienungsanleitung in der Administration (`/admin/manual`) sowie Artikel aus der Community mit Einreichen, Prüfen, Korrespondenz und Mitglieder-Anleitung (A7, `submissions.py`), danach die Ansicht als Mitglied (A5, `view_as.py`); am 23.12.2026: Anweisungen für Claude (`CLAUDE.md`, `.claude/settings.json`, siehe B5); am 27.12.2026: Anwendungscode im Paket `cms/` (B1 „Module“); am 29.12.2026: Kontaktseite `/contact`, `/sitemap.xml` vervollständigt, `/robots.txt` ergänzt, Formulartitel aus ActiveCampaign (A6), Buttons „Spielraum anfragen“ und „Zertifizierung anfragen“ führen zur Kontaktseite, „Bekannt aus“ steht auf der Indexseite vor „Kostenfreies Angebot“ (Slots 5 und 6 getauscht), „Projektpartner“ hinter „Einblicke“ (Slots 8 und 9 getauscht); am 30.12.2026: Texte und Kacheln der Indexseite überarbeitet, Termine dort entfernt; am 31.12.2026: CSV-Export/-Import der Beiträge mit Zustand, Einreichungs- und Veröffentlichungsdatum und Verfasserin (A6), danach eigene Seiten für Beiträge (`/stories/<slug>`, Umleitung alter WordPress-Adressen), der Bereich „Dateien“ für PDFs und Bilder im Text (`files.py`) und Spalte `slug` sowie Ordner `files/` im CSV-Transfer (A6); am 01.01.2027: „Dateien“ mit kopierbarem PDF-Link und verlinkten Beiträgen, Beitrags- und Sektionsbilder in eigenen Ordnern und nach dem Titel benannt (B1 „Ablage der Uploads“), Bearbeiten-Stift für Admins auf öffentlichen Beitragskacheln und der Seite eines Beitrags (A2), Bildzeilen auch nach dem Speichern im Formular erkannt, Importdaten der WordPress-Beiträge im Repository (A6), Silbentrennung auch im Fließtext (B4). Der Nutzerbereich kam mit `38b402c`, Nutzermenü und Passwort-Richtlinie mit `5e22e74`, Import/Export der Nutzer mit `730bc4f`, Community-Untertitel, sortierbare Nutzertabelle und Bearbeiten-Stift mit `5dd1ca5`, Textfilter, Testmail-Hinweise und die Umbenennung „Bedienfeld“ → „Administration“ mit `24e6e9a`. Grundlage sind die README, die Übergabedatei `mdad-cms-uebergabe.md` und der Quellcode.

| Begriff in der Oberfläche | Im Code | CSV-Datei |
| --- | --- | --- |
| Beitrag (früher „Karte“) | `Article` | `articles.csv` |
| Sektion | `Section` | `sections.csv` |
| Termin | `Event` | `events.csv` |
| Profil | `Profile` | – |
| Artikel aus der Community (Beitrag eines Mitglieds) | `Article` mit `status`, Korrespondenz `ArticleMessage` | `articles.csv` (alle Zustände, mit `author`) |
| Einreichungen | Blueprint `submissions` | – |
| Administration (früher „Bedienfeld“ bzw. „Dashboard“) | Route `/dashboard` | – |

## A1 Anmelden und Administration

Die Anmeldung läuft für alle über `/login`; danach landen Admins in der Administration (`/dashboard`) und Mitglieder auf ihrer Profilseite (`/account/profile`).

**Anmelden**

1. `/login` aufrufen.
2. Admins geben ihren Nutzernamen ein (z. B. `admin`), Mitglieder ihre E-Mail-Adresse.
3. Passwort eingeben. Nach zu vielen Fehlversuchen (10 pro Minute, 30 pro Stunde) sperrt die Seite vorübergehend weitere Versuche.
4. Abmelden über das Nutzermenü → „Abmelden“; es sendet ein Formular, ein einfacher Link reicht nicht. Den Link „Anmelden“ gibt es im Footer jeder Seite.

**Die Navigationsleiste** passt sich an: Gäste sehen rechts auf allen Seiten den Call-to-Action „Kostenlos mitspielen“ (Spiele-Event-Formular; steht in `templates/base.html`). Zum Login führt der Link „Anmelden“ im Footer. „Kontakt“ führt zur Kontaktseite (`/contact`). Unter 1200 px Breite ist das Menü eingeklappt (Menü-Icon), damit Logo, Menüpunkte und Call-to-Action in eine Zeile passen. Angemeldete sehen dort stattdessen das **Nutzermenü**: ihr Profilfoto bzw. ihre Initialen mit einem Aufklappmenü. Der Menüpunkt der gerade geöffneten Seite (Beratung, Akademie samt „Begriffe verständlich erklärt“, Erfolgsgeschichten, Community samt Profil-Detailseiten, Kontakt) ist rot hervorgehoben.

**Sitemap für Suchmaschinen (`/sitemap.xml`):** listet Startseite, Beratung, Akademie, „Begriffe verständlich erklärt“, Erfolgsgeschichten, Community, Kontakt, die Seiten der veröffentlichten Beiträge und die sichtbaren Profile. Bei jeder Änderung am Aufbau der Website `sitemap()` (`cms/views.py`) anpassen (siehe B5). `/robots.txt` (`templates/robots.txt`) verweist auf die Sitemap der jeweils aufgerufenen Domain.

**Kontaktseite (`/contact`, `templates/contact.html`):** Kopfbereich und sechs Sektionen, jede mit Kicker, Text und Button, ohne Titel. Die Texte stammen aus der Vorlage „Kontakte Seite mit CTA V3“.

| Sektion (Kicker) | Sprungmarke | Button | Öffnet |
| --- | --- | --- | --- |
| Persönliches Beratungsgespräch | `#beratungsgespraech` | Beratungsgespräch vereinbaren | Terminbuchung `#bookingModal` |
| Spiele Coach Qualifizierung | `#qualifizierung` | Qualifizierungstermin wählen | `#spieleCoachModal` (AC 8) |
| Dein Anliegen. Dein Spielraum. | `#spielraum` | Individuellen Spielraum anfragen | `#spielraumModal` (AC 16) |
| Inhouse Qualifizierung | `#inhouse-qualifizierung` | Inhouse Qualifizierung anfragen | `#inhouseModal` (AC 24) |
| Wirkung durch Spielen | `#mitspielen` | Kostenlos mitspielen | `#spieleEventModal` (AC 11) |
| Playletter | `#playletter` | Absende-Button des Formulars | Formular AC 14 direkt auf der Seite |

Das Newsletter-Formular steht in einem Rahmen mit der Klasse `ac-inline`; `ac-formulare.css` blendet dort Titel und Einleitung des AC-Formulars aus. `base.html` lässt auf dieser Seite `#newsletterModal` weg, weil dasselbe AC-Formular zweimal auf einer Seite doppelte IDs hätte. Ein Button zum Newsletter-Fenster funktioniert dort deshalb nicht.

**Beratung und Akademie** führen in der Navigation direkt zur jeweiligen Seite (oben). Fährt man mit der Maus darüber oder erreicht sie per Tab-Taste, klappt ein Menü auf: oben „Überblick“ (zum Seitenanfang, für alle, die nicht wissen, dass der Menüpunkt selbst anklickbar ist), darunter eine Trennlinie und dann die Kapitel der Seite in derselben Reihenfolge wie auf der Seite (bei Akademie nach einer weiteren Linie zusätzlich „Begriffe verständlich erklärt“). Auf der jeweiligen Seite ist „Überblick“ hervorgehoben. Auf Touch-Geräten und bei eingeklappter Navigation (unter 1200 px) öffnet der erste Tipp das Menü, der zweite die Seite. Gesteuert wird das über die Klasse `nav-hover` (CSS in `custom.css`, kleines Skript in `base.html`). Jeder Kapitel-Eintrag trägt den Kicker der Sektion als Text und springt zu deren `id`. Die Listen stehen in `templates/base.html` (`consulting_chapters`, `academy_chapters`) – ändern sich Kicker, `id` oder Reihenfolge einer Sektion in `consulting.html` bzw. `academy.html`, dort mitziehen.

| Eintrag im Nutzermenü | Für wen |
| --- | --- |
| Mein Profil | alle |
| Öffentliche Ansicht (Profil, wie es in der Community erscheint) | alle mit Profil |
| Passwort ändern | alle |
| Meine Artikel, Anleitung | nur Mitglieder |
| Administration | nur Admins |
| Abmelden | alle |

Auf dem Handy steht das Nutzermenü als eigener Block im aufgeklappten Hauptmenü.

**Die Administration** hat oben die Reiter Inhalte, Dateien (PDFs und Bilder für Beitragstexte, siehe unten), Einreichungen (mit roter Zahl der offenen Einreichungen, siehe A7), Nutzer, Einladungen, Portalkonfiguration und Bedienungsanleitung. Unter „Inhalte“ gibt es drei Reiter: **Beiträge**, **Termine** und **Sektionen**. Jeder Reiter hat einen eigenen Button zum Hinzufügen; daneben stehen **Export** und **Import**.

- Der zuletzt gewählte Reiter wird gemerkt und lässt sich direkt verlinken: `/dashboard#articles`, `#events`, `#sections`.
- Ein Klick auf eine Kachel öffnet ein Schnellbearbeitungs-Fenster für die Platzierung auf den öffentlichen Seiten (Tickboxen, Reihenfolge, Slot).
- Die Administration zeigt nur die Einträge, die der angemeldete Admin selbst angelegt hat. Der Export umfasst dagegen alle Einträge (Beiträge in jedem Zustand), die öffentlichen Seiten alle veröffentlichten. Artikel der Mitglieder stehen nicht unter „Inhalte“, sondern unter „Einreichungen“.
- Über die Leiste oben (Inhalte · Nutzer · Einladungen · Portalkonfiguration · Bedienungsanleitung) erreicht der Admin außerdem **Nutzer**, **Einladungen** und **Portalkonfiguration** (siehe A5) sowie die **Bedienungsanleitung**.
- **Bedienungsanleitung** (`/admin/manual`, nur Admins): zeigt `docs/Bedienungsanleitung.md` als Seite an, mit anklickbarem Inhaltsverzeichnis. Änderungen an der Datei sind nach dem Speichern sofort sichtbar (bei Produktion nach dem Neubau des Containers, weil `docs/` ins Image kopiert wird). Beim Drucken blendet die Seite Navigationsleiste, Admin-Leiste und Fußzeile aus.

Mitglieder haben keinen Zugang zur Administration; sie erhalten dort die Fehlerseite 403.

## A2 Beiträge

Ein Beitrag ist eine Kachel im Raster einer Seite; er kann gleichzeitig auf mehreren Seiten erscheinen und hat optional ein Bild und einen „Weiterlesen“-Text. Jeder veröffentlichte Beitrag hat außerdem eine eigene Seite `/stories/<slug>` (siehe unten), auch ohne Häkchen „Erfolgsgeschichten“.

**Beitrag anlegen:** Administration → Inhalte → Reiter Beiträge → Hinzufügen. Die Felder:

| Feld | Wirkung |
| --- | --- |
| Indexseite / Beratung / Akademie / Erfolgsgeschichten | Unabhängige Tickboxen: auf welchen Seiten der Beitrag erscheint |
| Banner | Macht den Beitrag zum Banner. Höchstens ein Banner gleichzeitig; ein zweiter wird abgelehnt |
| Titel | Pflicht |
| Text | Pflicht. Mit `##` wird der Anreißer abgetrennt (siehe unten) |
| Beschreibung | Kurzbeschreibung, höchstens 300 Zeichen |
| Reihenfolge | Ganze Zahl; kleinere Zahlen stehen weiter vorne. 10er-Schritte lassen Platz für spätere Beiträge |
| Breite | Normal (ein Drittel), Doppelt (zwei Drittel) oder Volle Breite |
| Bild | PNG, JPG, GIF oder WebP, höchstens 16 MB |
| Bilddarstellung | Automatisch, Füllend (`cover`), Vollständig (`contain`) oder Unscharfer Hintergrund (`blur`) |

**Anreißer mit `##`:** Nur der Text vor `##` steht auf der Kachel; der vollständige Text erscheint auf der Seite des Beitrags (Klick auf die Kachel oder „Weiterlesen“). In der Administration und in den Vorschauen der Mitglieder öffnet sich stattdessen weiter ein Fenster. Ohne `##` steht der ganze Text auf der Kachel. Tipp: `##` nach ein bis drei Sätzen setzen.

**Seite eines Beitrags (`/stories/<slug>`, `story_detail.html`):** Titel (h1), Veröffentlichungsdatum (`published_at`, Ortszeit), Autorenzeile bei Community-Artikeln, Untertitel, Beitragsbild und ganzer Text ohne `##`; Meta-Beschreibung aus dem Untertitel, sonst aus dem Anreißer. Nur für veröffentlichte Beiträge, sonst 404. Der **Slug** (`Article.slug`, eindeutig) entsteht beim Anlegen aus dem Titel (`slugify()`: Kleinbuchstaben, Umlaute als ae/oe/ue/ss, sonst Bindestriche; bei Gleichstand `-2`, `-3` …) und ändert sich danach nicht mehr, auch nicht bei neuem Titel. Vergeben wird er in einem `before_insert`-Listener in `models.py`, egal wo der Beitrag entsteht; der CSV-Import übernimmt einen Slug aus der Datei. Das Bearbeiten-Formular zeigt die Adresse. Beiträge der Admins bekommen beim Anlegen `published_at`.

**Alte WordPress-Adressen:** `/<slug>` und `/<slug>/` leiten per 301 auf `/stories/<slug>` um, `/journal` und `/journal/` auf `/stories`. Umgesetzt im 404-Handler (`legacy_article_redirect`), nicht als Route: Feste Seiten und Methoden-Fehler (z. B. `GET /logout` → 405) bleiben so unberührt; umgeleitet wird nur ein Slug eines veröffentlichten Beitrags, alles andere bleibt 404. Alte PDF-Adressen (`/wp-content/uploads/…`) werden bewusst nicht umgeleitet.

**Bereich „Dateien“ (`files.py`, Administration → Dateien):** PDFs und Bilder für Beitragstexte, abgelegt in `data/uploads/files/`, öffentlich unter `/files/<name>`. Kein Datenbankfeld; die Liste entsteht aus dem Ordner. Spalte „Im Text“: Ein Klick kopiert bei PDFs den vollständigen Link (`<a href="/files/<name>" target="_blank">PDF herunterladen</a>`), bei Bildern die Bildzeile (`snippet()`; ohne Zwischenablage, also ohne HTTPS, öffnet sich ein Fenster zum Kopieren von Hand). Spalte „Verwendet“: Anzahl und Titel der Beiträge, in deren Text der ganze Dateiname vorkommt (`articles_using()`), ab vier Beiträgen eingeklappt. Die Titel sind verlinkt (`usage_entry()`): veröffentlichte Beiträge auf `/stories/<slug>`, eigene unveröffentlichte auf das Bearbeiten-Formular, eingereichte und abgelehnte Artikel auf die Prüfseite. Entwürfe von Mitgliedern erscheinen ohne Titel und Link, weil die Redaktion sie nicht sehen soll. PDFs behalten ihren (bereinigten) Dateinamen und müssen mit `%PDF` beginnen; Bilder werden auf höchstens 1600 px verkleinert und als WebP gespeichert. Vorhandene Namen werden nicht überschrieben. Erlaubt sind nur Namen aus Buchstaben, Ziffern, `.`, `_`, `-` mit Endung pdf, png, jpg, jpeg, gif oder webp.

**Bilder im Text:** eigene Zeile `[[bild: <dateiname> | <Bildunterschrift>]]` (Bildunterschrift optional). Die Seite des Beitrags und die Lese-Fenster zeigen daraus ein Bild mit Bildunterschrift (Filter `article_body`), Kacheln und Anreißer blenden die Zeile aus (Filter `article_teaser`). Angezeigt werden nur vorhandene Bilder aus „Dateien“; die Bildunterschrift wird maskiert. Browser schicken Zeilenumbrüche aus Formularen als `\r\n`; `strip_markers()` und `render_markers()` gleichen sie beim Ausgeben an `\n` an, sonst würde die Bildzeile nicht erkannt. In der Datenbank bleibt der Text unverändert. Für Mitglieder ändert sich nichts: `richtext.clean()` erlaubt weiter kein `<img>`.

**Textformat:** Zeilenumbrüche bleiben erhalten. HTML wie `<strong>`, `<em>` und `<a href="…">` wird dargestellt.

**Bilder** werden nicht zugeschnitten, nur auf höchstens 1600 px verkleinert und als WebP gespeichert; Transparenz bleibt erhalten. Die Bilddarstellung lässt sich jederzeit ändern:

- **Füllend (`cover`):** Das Foto füllt die Kachel; der Ausschnitt sitzt leicht oberhalb der Mitte, wo meist Gesichter sind.
- **Vollständig (`contain`):** für Logos und Grafiken. Einfarbige oder transparente Ränder werden entfernt, damit das Logo nicht zu klein wirkt.
- **Unscharfer Hintergrund (`blur`):** Foto vollständig vor einer unscharfen Fassung desselben Bildes, für Hochkant- und quadratische Fotos.
- **Automatisch (Standard):** Logo oder Grafik (Transparenz, einfarbiger Rand, wenige Farben oder Dateiname mit „logo“, „award“, „preis“) → `contain`; Foto, das beim Zuschneiden mehr als 40 % verlöre → `blur`; sonst `cover`.

**Bearbeiten und löschen:** Kachel anklicken für die schnelle Platzierung (Seiten, Banner, Reihenfolge, Breite; darunter die Liste „Vergebene Reihenfolgen“ aller Beiträge), oder über das Bearbeiten-Formular alle Felder ändern. Die Kacheln in der Administration zeigen die Zahl als „Reihenfolge: N“. Die Oberfläche sagt überall „Reihenfolge“ (bis Dezember 2026 im Schnellfenster und auf den Kacheln „Ordnungsnummer“); im Code heißt das Feld `order_number`. Beim Löschen wird auch das Bild aus `data/uploads/articles/` entfernt.

**Direkt von der Website aus bearbeiten:** Eingeloggte Admins sehen auf den öffentlichen Kacheln (neben „Weiterlesen“) und auf der Seite eines Beitrags (oben rechts) einen Stift (Makro `article_edit_link`, Klasse `.edit-link`, auch für Profile). Das Ziel liefert `article_edit_url()` in `views.py`: eigene Beiträge → `/edit-article/<id>?next=<aktuelle Seite>`, Artikel aus der Community → Prüfseite `/admin/submissions/<id>` (Inhalt dort gesperrt, solange veröffentlicht, siehe A7). Kein Stift bei Beiträgen anderer Admins (jede bearbeitet nur ihre eigenen), für Gäste, Mitglieder und in der Ansicht als Mitglied. Mit `next` führen „Speichern“ und „Abbrechen“ zurück zur Ausgangsseite, bei Listen zur Kachel (`#article-<id>`), ohne Erfolgsmeldung, weil öffentliche Seiten keine anzeigen; `local_path()` lässt nur Pfade der eigenen Website zu.

**Zustand:** Beiträge der Admins sind sofort veröffentlicht (`status = "published"`). Die öffentlichen Seiten und der Banner zeigen nur veröffentlichte Beiträge; Entwürfe und Einreichungen von Mitgliedern (A7) erscheinen dort nie, auch wenn Seiten-Häkchen gesetzt sind.

## A3 Sektionen

Eine Sektion ist ein Abschnitt in voller Breite, der zwischen die festen Inhalte einer Seite eingeschoben wird – an einem nummerierten Platz, dem „Slot“.

Sektionen gibt es nur auf drei Seiten:

| Seite | Anzahl Slots |
| --- | --- |
| Indexseite (`/`) | 8 |
| Beratung (`/consulting`) | 6 |
| Akademie (`/academy`) | 5 |

**Nummerierung:** Die Slots einer Seite sind immer von oben nach unten durchnummeriert (Slot 1 hinter dem Kopfbereich usw.). Wird eine feste Sektion verschoben, eingefügt oder entfernt, werden die Slots der Seite neu nummeriert und `PAGE_SLOT_COUNT` in `views.py` angepasst; bereits platzierte Datenbank-Sektionen werden dabei bewusst nicht mitgeführt und müssen gegebenenfalls neu platziert werden.

**So funktionieren Slots:** Slot 1 liegt zwischen dem 1. und 2. festen Abschnitt der Seite, Slot 2 zwischen dem 2. und 3. und so weiter. Ist ein Slot leer, gibt es in der Auswahl nur „Slot 3“. Stehen dort schon Sektionen, bietet die Auswahl jede mögliche Einfügeposition an: „Slot 3a“ (davor), „Slot 3b“ (dahinter) usw. Beim Speichern werden die Positionen im Slot lückenlos neu durchnummeriert.

**Felder einer Sektion:**

- Seiten-Tickboxen Indexseite, Beratung, Akademie, je mit eigenem Slot.
- Kicker (kleine Zeile über der Überschrift), Titel (Pflicht), Text (Pflicht), Beschreibung.
- Bild mit **Bildformat** beim Hochladen: Querformat (zugeschnitten auf 1280 × 715 px) oder Hochformat (900 × 1200 px).
- **Bildposition:** links oder rechts vom Text, unabhängig vom Bildformat.

In der Administration zeigt jede Sektionskachel, wo sie steht, z. B. „Indexseite: Slot 2b“. Ein Klick auf die Kachel öffnet die Schnellplatzierung mit denselben Slot-Optionen wie im vollständigen Formular.

Anders als Beiträge haben Sektionen kein Banner, keine Erfolgsgeschichten-Seite und keine Spaltenbreite.

**Reihenfolge der Indexseite:** Kopfbereich (Slot 1 danach), „Auszeichnungen“ (2), „Spielend durchstarten – Mach spielerische Veränderung zu deinem Erfolg“ (3), „Faktencheck“ (4), „Bekannt aus“ (5), „Kostenfreie Angebote – Der erste Spielzug gehört dir“ (6), „Einblicke“ (7), „Projektpartner“ (8), danach die Erfolgsgeschichten. Die Zahl in Klammern ist der Slot direkt hinter der Sektion.

**Angebote auf der Indexseite:** Zwei Sektionen mit Angebotskacheln, jede Kachel mit Foto im Format 4:3 („Hole das Spiel in dein Unternehmen“: `static/img/spiel-im-unternehmen.webp`, 1200 × 900 px, aus `verantwortung_wandel.png`; „Werde zertifizierter Spiele Coach“: `static/img/zertifizierter-coach.webp`, 1200 × 900 px, aus `werde_zertifizierter_coach.jpeg`; VERSTEHEN: `static/img/verstehen.webp`, 960 × 720 px, aus `verstehen.jpg`; ERLEBEN: `static/img/erleben.webp`, 1200 × 900 px, aus `erleben.jpg` mit nur 600 × 480 px, daher vergrößert und nachgeschärft; INFORMIEREN: `static/img/informieren.webp`, 960 × 720 px, aus `playletter.png`), Titel, kurzem Text und Button. „Spielend durchstarten“ (Sprungmarke `#durchstarten`): „Hole das Spiel in dein Unternehmen“ (Buttons „Spielraum anfragen“ zur Kontaktseite, Sektion `#spielraum`, und „Mehr erfahren“ zur Beratungs-Seite) und „Werde zertifizierter Spiele Coach“ (Buttons „Zertifizierung anfragen“ zur Kontaktseite, Sektion `#qualifizierung`, und „Mehr erfahren“ zur Akademie-Seite). „Kostenfreie Angebote“ (`#events`), mit Bildunterschrift als Kicker unter dem Foto: VERSTEHEN („Gespräch buchen“, Terminbuchung), ERLEBEN („Kostenlos mitspielen“, Spiele-Event-Formular) und INFORMIEREN („Playletter abonnieren“, Newsletter-Formular). Termine zeigen die Kacheln seit dem 30.12.2026 nicht mehr. Unter den drei Videos der „Einblicke“ stehen noch einmal „Spielraum anfragen“ und, mit demselben Ziel wie „Zertifizierung anfragen“, „Qualifizierung anfragen“. Im „Faktencheck“ steht je Kachel nur die Zahl (mit % bzw. +) groß (`.stat-inline`), die Einheit im Text darunter. Die letzte Zeile im Kopfbereich („Evidenzbasiert. Effizient. Zukunftsweisend.“) und der Satz unter dem Faktencheck haben dieselbe Schrift und Größe (Klasse `h4`). Texte und Reihenfolge stehen direkt in `templates/index.html`.

**Kopfbereich der Indexseite:** Über die gesamte Breite stehen Kicker, Hauptüberschrift und Unterzeile, darunter ab 992 px Breite links die Einleitung und rechts ein Foto einer Spielrunde (`static/img/zukunft-gestalten.webp`, mit Bildnachweis „Foto: Sebastian Höhn“; auf 4:3 beschnitten und auf 1280 × 960 px verkleinert aus `bild_index_oben_lange_hose.jpg`, einer retuschierten Fassung von `bild_index_oben.jpg`), auf schmaleren Bildschirmen das Foto unter der Einleitung. Ab 1200 px Breite (`xl`) ist die Einleitung 20 px statt 16 px groß (`.text-larger-xl` in `custom.css`), damit neben dem Foto weniger Leerfläche bleibt. Zum Schluss folgt zentriert der Leitsatz „Zukunftsgestaltung ist keine Frage des Glücks, sondern eine erlernbare Kompetenz“ (ohne festen Zeilenumbruch, lange Wörter trennt der Browser). Der Film zur Methode play2change© stand bis zum 31.12.2026 hier und ist jetzt das erste Video der „Einblicke“.

**Film zur Methode play2change© (Indexseite, „Einblicke“):** Webfassung: `static/video/play2change-film.mp4` (1280 × 720, 1:56 min), Standbild: `static/img/video-methode.webp`, Original (nicht im Repository): `Play2change_Methode.mp4` (1280 × 720, 53 MB); verkleinert mit dem unten stehenden `ffmpeg`-Befehl. Der Ton ist im Original sehr leise und deshalb um 14,8 dB angehoben (auf etwa −16 LUFS, passend zu den anderen Videos dort), mit dem Zusatz `-af "volume=14.8dB,alimiter=limit=0.8:attack=5:release=80:level=false"`. Er ersetzt dort seit dem 31.12.2026 das Video „Intro der Spieleerfinderin“ (`bewerbungsfilm.mp4`, `video-intro.webp`); dessen Dateien liegen noch in `static/`, werden aber nirgends mehr eingebunden.

**Twiggy-Animation „Das Spiel spricht selbst“ (Akademie-Seite, Sektion „Qualifizierung zum Spiele Coach“; bis 30.12.2026 im Kopfbereich der Indexseite):** Sie steht ab 1200 px Breite rechts neben dem Text (je halbe Breite), darunter unter dem Text. Sie ist kein Film, sondern HTML, CSS und JavaScript: links das Foto mit der wippenden Spielfigur Twiggy (blinzelt, bewegt beim Sprechen den Mund), rechts ein Textfeld mit dem Titel „Das sagt Twiggy:“, der dauerhaft stehen bleibt. Darunter nennt Twiggy nacheinander sieben Gründe in einer Sprechblase; jeder Satz wandert danach in eine Liste. Am Ende bleiben alle sieben Sätze sichtbar, an der Stelle der Sprechblase stehen dann „Spiel mit mir!“ und der Button „Noch einmal abspielen“. Die Animation startet erst, wenn sie ins Bild gescrollt wird. Unter 768 px Breite entfällt das Foto, ein kleiner Twiggy steht unter der Sprechblase. **Alles liegt zusammen in `static/img/twiggy/`:** `twiggy.html` (HTML-Baustein, lädt CSS und Skript selbst), `twiggy.css` (Gestaltung), `twiggy.js` (Ablauf), `twiggy-bg.webp` (Hintergrundfoto), `twiggy-body.webp` (Twiggy ohne Gesicht), `twiggy-logo.webp`. In `templates/academy.html` steht nur die Zeile `{% include "twiggy.html" %}`; mit derselben Zeile lässt sich die Animation in jeder anderen Vorlage einbinden (höchstens einmal je Seite, sonst startet das Skript doppelt). Dass Jinja den Baustein außerhalb von `templates/` findet, regelt `app.jinja_loader` am Anfang von `cms/views.py`. Die sieben Sätze stehen als echter Text in `twiggy.html` (lesbar für Suchmaschinen und Screenreader) und werden dort geändert, das Gesicht (SVG) steht dort im Makro `twiggy_face`. Einstellungen am Element `<section class="mdad-twiggy">`: `data-ratio` (Seitenverhältnis ab 768 px, hier `1/1`; leer = Höhe nach Inhalt), `data-intro`, `data-slot`, `data-outro` (Wartezeit bis zur ersten Sprechblase, Dauer je Satz und, nur bei Endlosschleife, des Schlusses in Millisekunden), `data-loop="true"` (Endlosschleife). Wer im Betriebssystem „Bewegung reduzieren“ eingestellt hat, sieht alle Sätze sofort ohne Animation.

**Abspielknopf der Videos (ganze Website):** Jedes `<video controls>` in einem Element mit der Klasse `video-embed` zeigt bis zum Start nur das Standbild mit einem Abspielknopf. Die Abspielleiste des Browsers erscheint erst nach dem Klick (auf den Knopf oder irgendwo auf das Bild). Das Skript steht in `base.html` und gilt deshalb auch für neue Videos ohne weiteres Zutun; das Attribut `controls` bleibt im HTML, damit Videos auch ohne JavaScript bedienbar sind. Gestaltung: `.video-play` in `custom.css`.

**Videos „Einblicke – Im Gespräch“ (Indexseite):** Drei Videokacheln nebeneinander (unter 992 px Breite untereinander), alle als eigene Videodateien in `static/video/` (kein YouTube). Sie werden erst beim Abspielen geladen und zeigen bis dahin ein Standbild aus `static/img/`.

| Kachel | Webfassung | Standbild | Original (nicht im Repository) |
|---|---|---|---|
| Die Methode play2change© | `play2change-film.mp4` (1280 × 720, ca. 16 MB) | `video-methode.webp` | `Play2change_Methode.mp4` (1280 × 720, 53 MB) |
| Interview Melanie Scharf | `melanie-scharf.mp4` (640 × 360, 5 MB, nur umgepackt) | `video-werte.webp` | `Melanie_Scharf.mp4` |
| Interview Margot Dietz-Wittstock | `interview-margot-dietz.mp4` (1280 × 720, ca. 13 MB) | `video-begeisterung.webp` | `Margot-Dietz.mp4` (3840 × 2160, 204 MB) |

Verkleinert wird mit `ffmpeg -n -i ORIGINAL.mp4 -vf scale=1280:-2 -c:v libx264 -preset medium -crf 26 -c:a aac -b:a 128k -movflags +faststart ZIEL.mp4` (`-movflags +faststart`: Video startet im Browser sofort). **Achtung:** Das Dateisystem des Macs unterscheidet nicht zwischen Groß- und Kleinschreibung. Der Zielname muss sich deshalb in mehr als der Schreibweise vom Original unterscheiden (also nicht `Margot-Dietz.mp4` → `margot-dietz.mp4`), sonst überschreibt ffmpeg das Original. `-n` verhindert zusätzlich, dass eine vorhandene Datei überschrieben wird.

**Auszeichnungen (Indexseite, direkt unter dem Kopfbereich; zwischenzeitlich auf der Akademie-Seite):** Die Auszeichnungen erscheinen unter dem Kicker „Auszeichnungen“ (früher „Awards“) als Logo-Leiste auf einer gemeinsamen Sektionskarte (wie die Logos unter dem Kicker „Bekannt aus“), ohne Überschrift, ohne eigene Kachel je Logo und ohne sichtbaren Text unter den Logos. Zwischen Kicker und Logo-Leiste steht bei beiden Sektionen etwas mehr Abstand (`mt-3` an der Logo-Zeile). Der kurze Text zu jeder Auszeichnung öffnet sich als kleines Fenster (Bootstrap-Popover) unter dem Logo, sobald man mit der Maus darüberfährt, die Kachel per Tab-Taste erreicht oder sie antippt; Titel des Fensters ist der Name der Auszeichnung. Texte und Namen stehen in `templates/index.html` in den Attributen `data-bs-title`/`data-bs-content` (für Screenreader zusätzlich unsichtbar in der Kachel). Alle Elemente mit `data-bs-toggle="popover"` werden in `base.html` initialisiert; das Aussehen regelt `.info-popover` in `custom.css`.

**Bekannt aus (Indexseite):** Die Medienlogos stehen grundsätzlich in zwei Reihen untereinander, jede Reihe ist eine zusammengesetzte Bildleiste über die volle Breite (`static/img/bekannt-aus-1.webp` und `bekannt-aus-2.webp`, je 180 px hoch). Leiste 1: Human Resources Manager, Coaching Magazin, StartupValley.news, Praxis Kommunikation, care konkret. Leiste 2: gmbhchef, KU Gesundheitsmanagement, Betriebliche Prävention, Health&Care Management, health@work, rbb, Training aktuell. Ein neues Logo wird in eine der Leisten montiert (beide etwa gleich breit halten, damit die Logos gleich groß wirken) und im `alt`-Text in `templates/index.html` ergänzt.

**Projektpartner (Indexseite, hinter „Einblicke“, Sprungmarke `#referenzen`):** Die Sektion stand früher auf der Beratungsseite und ist im November 2026 auf die Indexseite verschoben worden; im Aufklappmenü „Beratung“ steht sie deshalb nicht mehr. Sie trägt nur den Kicker „Projektpartner“, ohne Überschrift; die Sprungmarke `#referenzen` ist geblieben. Die 46 Projektpartner erscheinen als kompakte Logo-Reihe ohne Untertitel und ohne Kategorien, die sich der Bildschirmbreite anpasst (Desktop etwa 7 Logos nebeneinander, Tablet etwa 5, Smartphone 3; eine unvollständige letzte Reihe steht mittig). Die Einträge stehen als Liste `references` direkt in `templates/index.html` (je Eintrag `file`, `name` als Alternativtext, `w`/`h` als Anzeigegröße; die Reihenfolge der Liste ist die Reihenfolge auf der Seite). `w`/`h` sind so gewählt, dass alle Logos optisch etwa gleich groß wirken; bei einem neuen Logo die Größe entsprechend anpassen. Die Logos liegen als WebP (200 px hoch) in `static/img/referenzen/`, der Dateiname entspricht `file`. Gestaltung: Klassen `.ref-wall`, `.ref-item`, `.ref-logo-frame`, `.ref-logo` in `custom.css`. Die Liste ersetzt die früheren zwei Textkacheln „Entwicklungs- und Veränderungsprozesse“ und „Einzelprojekte“; Einrichtungen ohne Logo (Proclusio, diverse KMU) werden nicht genannt; die frühere B·A·D erscheint mit dem Logo ihres neuen Namens BG prevent.

**Kopfbereich der Beratungsseite:** Links stehen Einleitung und der Button „Persönliches Beratungsgespräch“ (Terminbuchung), rechts ein Foto einer Spielrunde im Freien (`static/img/veraenderung.webp`, 4:3, 1240 × 930 px, aus `beratung_nachhaltig_wirkt.png`, links und unten beschnitten, damit das Weinglas am Bildrand nicht zu sehen ist). Ab 1200 px Breite (`xl`) ist der Text neben dem Foto wie auf der Indexseite 20 px statt 16 px groß (`.text-larger-xl`). Unter dem Einleitungssatz hat der Fließtext auf der ganzen Seite (außer dem Satz „Wir spielen nicht, …“ unter der Tabelle) wie auf der Akademieseite einheitlich die normale Textgröße (16 px), ohne Größenklasse wie `fs-5` oder `small`. Das Foto ersetzt seit dem 31.12.2026 die Aquarell-Illustration `static/img/spielrunde.webp`; die Datei ist gelöscht.

**„Wirksamer Hebel durch Spielen“ (Beratungsseite, Sprungmarke `#hebel-durch-spiel`):** Tabelle mit fünf Zeilen und den Spalten „Herausforderung“, „Wirkung des Spiels“ und „Ergebnis“. Unter 768 px Breite wird jede Zeile zur Kachel; die Spaltennamen kommen dann aus `data-label` der Zellen. Unter der Tabelle steht der Satz „Wir spielen nicht, um der Realität zu entfliehen. …“ (bis 31.12.2026 unter dem „Faktencheck“ der Indexseite), als `<p class="h4">` so groß wie „Lass uns über dein Vorhaben sprechen …“ am Seitenende und ohne festen Zeilenumbruch.

**„Die transformative Kraft des Spielens“ (Beratungsseite, Sprungmarke `#kraft-des-spielens`):** Links die Einleitung, rechts (unter 1200 px Breite darunter) die Grafik mit den sieben Anwendungsfeldern (`static/img/anwendungsfelder.webp`, 1600 × 962 px, aus `play2change_Anwendungsfelder.png`, Rand beschnitten; ändern sich die Felder, auch den Alternativtext anpassen; die Klasse `.figure-text-height` in `custom.css` hält sie so hoch wie den Text, soweit die Spaltenbreite reicht), dann drei Kacheln und die nummerierte Liste der drei Spielräume (Auftakt, Lösung, Nachhaltigkeit). Danach folgt „Entfalte das volle Potential“ (`#volles-potential`) mit drei Kacheln und einer nummerierten Liste zum Gesundheitsmanagement. Bis 31.12.2026 hießen die Sektionen „Für die Geschäftsführung und Führungskräfte“ (`#geschaeftsfuehrung`) und „Für Personal- und Gesundheits-Verantwortliche“ (`#personal-und-gesundheit`).

**Reihenfolge des unteren Teils der Beratungsseite:** Nach „Entfalte das volle Potential“ (Slot 4 danach) folgen „Referenzen – Das erzählen unsere Kunden“ (Sprungmarke `#referenzen`, vier Zitate; bis 31.12.2026 auf der Indexseite; Slot 5 danach) und die Sektion „Kostenfreie Angebote“ ohne Kicker und Titel mit dem Satz „Lass uns über dein Vorhaben sprechen und nutze eines unserer kostenfreien Angebote:“ und den Buttons „Beratungsgespräch“, „Kostenlos mitspielen“ und „Newsletter“ (Slot 6 danach), dann „Einblicke“.

**Entfernte feste Abschnitte** werden samt nur dort genutztem CSS gelöscht, nicht archiviert. Die frühere Archivseite `/archive` gibt es nicht mehr. Beim Entfernen: Slots der Seite neu durchnummerieren, `PAGE_SLOT_COUNT` in `views.py` verringern und den Menüeintrag in `base.html` entfernen.

## A4 Termine

Jeder Termin hat eine Kategorie, die Symbol und Anmeldeformular bestimmt. Die Indexseite zeigt seit dem 30.12.2026 keine Termine mehr. Die Akademie-Seite zeigt seit dem 29.12.2026 keine Terminliste mehr; alle noch nicht beendeten Termine der Kategorie `certification` (`limit=None`) fließen dort aber weiterhin als `CourseInstance` in das `Course`-Schema im Kopf der Seite (nur für Suchmaschinen). Dafür sorgt die Hilfsfunktion `upcoming_events_by_category()` in `views.py`. Auf keiner öffentlichen Seite ist damit derzeit ein Termin sichtbar; Termine werden also nur noch in der Administration gepflegt, auf keiner Seite mehr fest im Template. Preis, Dauer, Platzstatus und Inklusivleistungen kennt das Termin-Modell nicht.

**Felder:** Titel, Untertitel, Kategorie, Ort (Pflicht), Start und Ende. Mit „ganztägig“ entfallen die Uhrzeiten. Alle Zeiten gelten in deutscher Ortszeit.

**Kategorien:**

| Kategorie (Anzeige) | Interner Wert | Symbol | Formular (`EVENT_CATEGORY_MODAL`) |
| --- | --- | --- | --- |
| Webinar | `webinar` | Videokamera | Webinar-Formular (AC 22) |
| Probe Spielraum | `inhouse` | Haus | Sprung zum Kontaktbereich |
| Spiele Coach Zertifizierung | `certification` | Auszeichnung | Spiele-Coach-Formular (AC 8) |
| Spiele Event | `trial` | Würfel | Spiele-Event-Formular (AC 11) |

Das Symbol steht dezent im Hintergrund der Terminkarten in der Administration. Die Zuordnung Kategorie → Formular (`EVENT_CATEGORY_MODAL`, Filter `eventcategorymodal`) wird derzeit auf keiner öffentlichen Seite genutzt, seit die Indexseite keine einzelnen Terminkarten mehr zeigt. Beim **Anlegen** wird der Titel daher automatisch mit der gewählten Kategorie vorbelegt, solange noch kein eigener Titel eingetragen ist. Beim Bearbeiten passiert das nicht.

**Datumsanzeige:** Die Seite fasst Start und Ende lesbar zusammen, z. B. „12.11.2026, 10:00 – 11:30“ am selben Tag oder „12.11.2026 – 14.11.2026“ bei mehrtägigen ganztägigen Terminen.

**Vergangene Termine löschen:** Im Reiter Termine zeigt ein Button die Zahl der abgelaufenen Termine und löscht sie alle auf einmal.

## A5 Nutzerbereich, Profile und Community

Mitglieder kommen nur über den Admin ins Portal (per Einladung oder direkt angelegt), pflegen dort ihr eigenes Profil und erscheinen im öffentlichen Community-Bereich, sobald sie ein Profilfoto hochgeladen haben.

### Rollen

| Rolle | Darf |
| --- | --- |
| **Admin** | Website pflegen (Administration), Nutzer verwalten, Einladungen verschicken, Portalkonfiguration ändern, jedes Profil ansehen und bearbeiten |
| **Mitglied** | Nur das eigene Profil, Foto und Passwort ändern, das eigene Konto löschen, eigene Artikel schreiben und einreichen (A7) |

### Ablauf vom Einladen bis zum sichtbaren Profil

1. **Portal einrichten (einmalig, Admin):** Administration → Portalkonfiguration.
   - **Mailversand:** SMTP-Server, Port, Verschlüsselung (STARTTLS, meist Port 587, oder SSL/TLS, meist Port 465), Benutzername, Passwort, Absenderadresse und -name eintragen, speichern und mit „Testmail“ prüfen. Bleibt der Port leer, wird beim Speichern der übliche Port der Verschlüsselung eingetragen (587, bei SSL 465). Solange SMTP-Server, Port oder Absenderadresse fehlen, nennt die Testmail-Karte die fehlenden Angaben statt des Buttons. Ohne Mailversand gibt es keine Einladungen, keine Links zum Passwortsetzen und kein „Passwort vergessen“.
   - **Passwort-Richtlinie:** Mindestlänge (frei wählbar ab 1 Zeichen, Standard 10) und optional je mindestens ein Kleinbuchstabe, Großbuchstabe, eine Ziffer, ein Sonderzeichen. Gilt für jedes neu gesetzte Passwort; bestehende Passwörter bleiben gültig. Die Hinweistexte an allen Passwortfeldern folgen automatisch der Richtlinie.
2. **Zugang schaffen (Admin)**, auf einem von zwei Wegen:
   - **Einladung:** Administration → Einladungen → E-Mail-Adresse und optional eine persönliche Notiz eingeben. Der Link ist **14 Tage** gültig und nur **einmal** nutzbar. Eine neue Einladung an dieselbe Adresse ersetzt eine noch offene; offene Einladungen lassen sich widerrufen. Die Person füllt ihr Profil selbst aus.
   - **Direkt anlegen:** Administration → Nutzer → „Nutzer anlegen“. Der Admin trägt Login-E-Mail, Rolle, Sperre und das Profil ein und wählt, wie das Passwort entsteht: ein selbst festgelegtes **Startpasswort** (auf sicherem Weg weitergeben) oder ein **Link zum Passwortsetzen per Mail** (14 Tage gültig).
3. **Einladung annehmen (Mitglied):** Link öffnen, Pflichtfelder ausfüllen (Vorname, Nachname, Ort), Passwort nach Richtlinie zweimal eingeben. Die E-Mail-Adresse steht durch die Einladung fest. Danach ist das Mitglied angemeldet und landet auf „Mein Profil“. Wer direkt angelegt wurde, meldet sich mit dem Startpasswort an oder setzt sein Passwort über den zugeschickten Link.
4. **Profilfoto hochladen (Mitglied oder Admin):** Erst mit Foto erscheint das Profil unter `/community`. Wird das Foto entfernt, verschwindet das Profil wieder.

### Das eigene Profil (`/account/profile`)

| Feld | Pflicht | Hinweis |
| --- | --- | --- |
| Vorname, Nachname | ja |  |
| Ort | ja |  |
| E-Mail-Adresse | ja | ist zugleich der Anmeldename |
| Anzeigename | nein | ersetzt öffentlich „Vorname Nachname“ |
| Organisation, Position | nein |  |
| Funktion | nein | Mehrfachauswahl: „Spiele Coach“, „MitarbeiterIn SMEO GmbH“ |
| Telefon, Bio, Website | nein | `https://` wird bei der Website ergänzt, falls es fehlt |
| Foto | nein | wird quadratisch auf 600 × 600 px zugeschnitten |

**Sichtbarkeit:** Für E-Mail, Telefon und Bio wählt das Mitglied je Feld, wer sie sieht. Alle anderen Felder sind im Community-Bereich immer öffentlich.

| Einstellung | Gäste | Eingeloggte Mitglieder | Admins |
| --- | --- | --- | --- |
| „Für alle Portalbesucher“ | sichtbar | sichtbar | sichtbar |
| „Nur für eingeloggte Mitglieder“ (Standard) | verborgen | sichtbar | sichtbar |

Über Nutzermenü → **„Öffentliche Ansicht“** sieht das Mitglied sein Profil so, wie es im Community-Bereich erscheint.

**Passwort ändern:** Nutzermenü → „Passwort ändern“ (`/account/password`), aktuelles Passwort plus neues Passwort nach Richtlinie zweimal.

**Konto löschen:** Auf der Profilseite mit dem Passwort bestätigen. Konto, Profil, Foto und alle nicht veröffentlichten Artikel (samt Korrespondenz und Bildern) werden endgültig gelöscht. Hat das Mitglied veröffentlichte Artikel, wird das Löschen abgelehnt, bis eine Admin die Veröffentlichung zurückgenommen hat. Admin-Konten können sich nicht selbst löschen.

**Passwort vergessen:** Auf der Login-Seite den Link „Passwort vergessen“ wählen und die E-Mail-Adresse eingeben. Der zugeschickte Link ist **2 Stunden** gültig und wird ungültig, sobald ein neues Passwort gesetzt ist. Die Seite antwortet immer gleich, damit niemand herausfinden kann, welche Adressen ein Konto haben.

### Community-Bereich (`/community`, öffentlich)

- Zeigt Kacheln aller aktiven Mitglieder **mit Foto**, sortiert nach Nachname. Jede Kachel zeigt Foto, Name, den Untertitel „Position, Organisation“, Ort und Funktionen.
- Ein Klick öffnet das Profil als Fenster; `/community/<id>` ist die eigene Detailseite des Profils. Erst dort erscheinen E-Mail, Telefon und Bio, je nach Sichtbarkeit und Betrachter (auf den Kacheln nicht, damit sie schmal bleiben).
- Gesperrte Konten und Profile ohne Foto erscheinen nicht.
- Admins sehen im Fenster und auf der Detailseite unten rechts einen Stift, der direkt zur Bearbeiten-Seite des Nutzers führt.

### Nutzerverwaltung (Admin)

Unter Administration → **Nutzer** listet der Admin alle Konten und legt über „Nutzer anlegen“ neue an. Die Tabelle lässt sich per Klick auf eine Spaltenüberschrift sortieren (Name nach vollem Namen, ein zweiter Klick dreht die Reihenfolge um) und über das Suchfeld darüber filtern: Jedes eingegebene Wort muss irgendwo in der Zeile vorkommen, z. B. „anna admin“ oder „gesperrt“. Ein Klick auf eine Zeile öffnet die Detailansicht; dorthin führt auch der Stift im Community-Fenster und auf der Profil-Detailseite. Dort kann er:

- **Konto:** Login-E-Mail, Rolle (Admin/Mitglied) und Sperre ändern. Ein gesperrtes Konto kann sich nicht anmelden, verliert eine laufende Sitzung und verschwindet aus der Community.
- **Profil** bearbeiten und **Profilfoto** hochladen oder entfernen.
- **Passwort:** ein neues Passwort setzen (auf sicherem Weg weitergeben) oder einen Link zum Passwortsetzen per Mail schicken (14 Tage gültig).
- **Konto löschen**, samt Profil und Foto.
- **Als dieses Mitglied ansehen** (nur bei aktiven Mitgliedern): siehe „Ansicht als Mitglied“.

### Ansicht als Mitglied (nur lesen)

Mit „Als dieses Mitglied ansehen“ sieht ein Admin das Portal genau so, wie das Mitglied es sieht: Profil, Meine Artikel (auch Entwürfe), Anleitung, Nutzermenü und die Community mit den Sichtbarkeitsregeln für Mitglieder. Ein gelber Balken über jeder Seite zeigt „Nur Ansicht“ und den Namen; „Ansicht beenden“ führt zurück zur Bearbeiten-Seite des Mitglieds. Abmelden beendet die Ansicht ebenfalls.

Ändern lässt sich dabei nichts: Der Server weist jede speichernde Anfrage ab (Meldung „Nur Ansicht …“), die Speichern-Knöpfe sind zusätzlich ausgegraut. Die Administration ist währenddessen gesperrt (403), weil das Portal den Admin als Mitglied behandelt. Für Admins und gesperrte Konten gibt es die Ansicht nicht; wird das Mitglied währenddessen gesperrt, gelöscht oder zum Admin, endet sie von selbst. Das Mitglied merkt davon nichts, „Letzter Login“ bleibt unverändert.

Grenzen: Das eigene Konto kann ein Admin nicht sperren, herabstufen oder löschen, damit sich der letzte Admin nicht aussperrt. Konten, die Beiträge (auch Artikel-Entwürfe von Mitgliedern), Sektionen oder Termine verfasst haben, lassen sich nicht löschen, nur sperren. Einträge in der Korrespondenz bleiben beim Löschen eines Kontos mit dem gespeicherten Namen stehen (`sender_id` wird leer).

### Nutzername und ID

Beides vergibt das System beim Anlegen automatisch; keins von beiden lässt sich direkt bearbeiten.

|  | Nutzername | ID |
| --- | --- | --- |
| Was | Login-E-Mail-Adresse in Kleinbuchstaben (auch bei Einladung und CSV-Import) | fortlaufende Nummer der Datenbank, rein intern |
| Wo sichtbar | Nutzerliste, Spalte „E-Mail / Login“ | nur in der Adresszeile der Bearbeiten-Seite, z. B. `/admin/users/39`, und in der Spalte `id` des CSV-Exports |
| Ändern | indirekt: Wird die Login-E-Mail geändert (Nutzerverwaltung → Konto oder vom Mitglied im eigenen Profil), ändert sich der Nutzername mit | nicht möglich; beim CSV-Import wird die Spalte `id` ignoriert und neu vergeben |

- **Ausnahme:** Der Admin aus `init_db.py` heißt `admin` und behält diesen Nutzernamen, auch wenn er eine E-Mail-Adresse bekommt. Nur wenn Nutzername und E-Mail verschieden sind, zeigt die Bearbeiten-Seite unter „Konto“ die Zeile „Nutzername“.
- **Profil-ID:** Das Profil hat eine eigene, unabhängige ID. Die Community-Detailseite nutzt sie (z. B. `/community/12`); sie stimmt nicht unbedingt mit der Nutzer-ID überein.

## A6 Formulare, „Begriffe verständlich erklärt“ (Lexikon), Export und Import

### ActiveCampaign-Formulare

Sechs Formulare von ActiveCampaign (AC) sind als Fenster in jede Seite eingebunden und lassen sich von überall öffnen:

| Formular | AC-Nr. | Modal-ID |
| --- | --- | --- |
| Probe-Spielraum | 16 | `#spielraumModal` |
| Spiele Coach | 8 | `#spieleCoachModal` |
| Spiele Event | 11 | `#spieleEventModal` |
| Newsletter | 14 | `#newsletterModal` |
| Webinar | 22 | `#webinarModal` |
| Inhouse Zertifizierung | 24 | `#inhouseModal` |

**Titel und Einleitung** kommen aus dem AC-Formular und werden nur in ActiveCampaign gepflegt (Ausnahme: Newsletter-Formular auf der Kontaktseite). Der Kopf des Fensters enthält nur das Schließen-Kreuz (Klasse `ac-modal-header`) und liegt oben rechts über dem Formular, sodass Titel und Kreuz in einer Zeile stehen; beide bleiben beim Scrollen oben sichtbar; `aria-label` am Modal benennt das Fenster für Screenreader. Bis zum 29.12.2026 standen eigene Titel in `base.html`, und `ac-formulare.css` blendete die AC-Titel samt aller HTML-Blöcke der Formulare aus.

Die Angebotskacheln der Indexseite (Sektionen „Kostenfreie Angebote“ und „Spielend durchstarten“) öffnen Spiele-Event- und Newsletter-Formular sowie die Terminbuchung; „Mehr erfahren“ führt zur Beratungs- bzw. Akademie-Seite. „Spielraum anfragen“ (Indexseite und zwei Sektionen der Beratungs-Seite: Geschäftsführung, Personal/Gesundheit) und „Zertifizierung anfragen“ (Indexseite; unter den „Einblicken“ stehen „Spielraum anfragen“ und „Qualifizierung anfragen“ mit denselben Zielen) öffnen kein Formular, sondern führen zu den Sektionen `#spielraum` bzw. `#qualifizierung` der Kontaktseite; erst der Button dort öffnet das Formular. In der eigenen Sektion „Kostenfreie Angebote“ (ohne Kicker und Titel, Sprungmarke `#kostenfreie-angebote`) unter den Projektpartnern stehen unter dem Satz „Lass uns über dein Vorhaben sprechen …“ drei Buttons nebeneinander: „Beratungsgespräch“ (Terminbuchung), „Kostenlos mitspielen“ (Spiele-Event-Formular) und „Newsletter“ (Newsletter-Formular). Das Spiele-Event-Formular öffnet außerdem der Call-to-Action „Kostenlos mitspielen“ in der Navigationsleiste aller Seiten (für Gäste). Das Spiele-Coach-Formular öffnet nur „Qualifizierungstermin wählen“, das Formular Inhouse Zertifizierung nur „Inhouse Qualifizierung anfragen“, beide auf der Kontaktseite. Die Buttons der Akademie-Seite öffnen kein Formular, sondern führen zu diesen Sektionen: „Mehr zur Zertifizierung“, „Gehe zu den Qualifizierungsterminen“ und „Mehr zu den offenen Qualifizierungen“ zu `#qualifizierung`, „Gehe zur Inhouse Qualifizierung“ und „Mehr zur Inhouse Qualifizierung“ zu `#inhouse-qualifizierung`. Die Formularinhalte selbst werden in ActiveCampaign gepflegt, nicht im CMS.

### Terminbuchung Beratungsgespräch

Alle Buttons zum kostenfreien Beratungsgespräch (Sektion „Kostenfreie Angebote“ auf der Beratungs-Seite, auf der Indexseite „Gespräch buchen“ in der Sektion „Kostenfreie Angebote“) öffnen das Fenster `#bookingModal` in `base.html`. Es zeigt die Microsoft-Bookings-Seite von SMEO in einem eingebetteten Rahmen (iframe), auf dem Smartphone bildschirmfüllend; die Seite wird erst beim ersten Öffnen geladen. Darunter führt ein Link „Buchungsseite in neuem Tab öffnen“ zur Seite selbst, ebenso die Buttons, falls JavaScript fehlt. Die Adresse steht als `BOOKING_URL` in `views.py` und ist in allen Templates als `{{ BOOKING_URL }}` verfügbar.

### Begriffe verständlich erklärt (Lexikon, `/lexicon`)

Die Seite „Begriffe verständlich erklärt“ (im Code weiterhin „Lexikon“, Adresse `/lexicon`, Menü Akademie) listet Begriffe zu Gesundheit, Resilienz und Wandel alphabetisch, mit Kategorien und einer Liste „Häufig gesucht“. Die Inhalte stehen nicht in der Datenbank, sondern in der Datei `content/lexicon.md`; Änderungen dort sind nach dem Speichern sofort sichtbar. Der Aufbau ist am Anfang der Datei beschrieben: je Begriff ein Abschnitt `## Begriff` mit den Feldern Slug, Kategorie, Auch, Kurz und Siehe auch, danach der Text. Verweise im Fließtext öffnen den Eintrag als Fenster – mit der Maus erst, wenn sie 0,5 Sekunden ruhig auf dem Begriff steht (jede Bewegung startet die Wartezeit neu, einstellbar über `HOVER_DELAY` im Skript in `base.html`), auf Touch-Geräten und per Tastatur durch Antippen bzw. Enter; dessen Button „Auf der Übersichtsseite ansehen“ springt zum Eintrag auf der Seite.

Verlinkt sind Begriffe in den festen Texten von Startseite, Beratung, Akademie und Kontakt (Makro `lexicon_link`), in der Regel nur beim ersten Vorkommen je Seite. Nicht verlinkt werden Überschriften, Buttons, wörtliche Zitate und die Popover der Auszeichnungen. Kommt ein Begriff ins Lexikon oder ändert sich ein Text, die Links mitpflegen; `test_lexicon_links_point_to_existing_terms` prüft je Seite, welche Einträge verlinkt sind und dass es sie gibt. Der Eintrag „Playful Future“ ist noch leer (Platzhalter „Erklärung folgt.“); offene Punkte zu einzelnen Einträgen stehen als Kommentar „Offen: …“ in `content/lexicon.md`.

### Export und Import

Beiträge, Termine, Sektionen und **Nutzer mit Profil** lassen sich als CSV-Dateien sichern und wieder einspielen, etwa vor einem Neuaufbau der Datenbank oder zwischen Entwicklung und Produktion. Nicht enthalten sind Einladungen und die Portalkonfiguration (SMTP-Daten, Passwort-Richtlinie).

- **Export:** Nach einer Rückfrage mit der Anzahl der Beiträge, Sektionen, Termine und Nutzer lädt die Administration ein ZIP mit `articles.csv`, `sections.csv`, `events.csv`, `users.csv` und allen Bildern, Profilfotos und Dateien in Unterordnern. Fehlende Dateien stehen in `export_hinweise.txt`. **Das ZIP enthält personenbezogene Daten und die Passwort-Hashes aller Nutzer – sicher aufbewahren und nicht weitergeben.**
- **Import:** Einen ganzen Ordner (CSV-Dateien und Bilder) oder ein Export-ZIP auswählen, höchstens 16 MB. Bei Fehlern öffnet sich das Fenster erneut mit den Meldungen.

Regeln beim Import:

- Beiträge, Sektionen und Termine werden immer **neu** angelegt; ein zweiter Import erzeugt Duplikate.
- **Alles oder nichts:** Ein Fehler in einer Zeile verhindert den ganzen Import; die Meldung nennt Datei und Zeile.
- Pflichtspalten: `title` und `body` bei Beiträgen und Sektionen; `title`, `category`, `starts_at`, `ends_at`, `location` bei Terminen; `username` und `email` bei Nutzern (Mitglieder brauchen eine E-Mail-Adresse).
- Format: Semikolon als Trenner, UTF-8 mit BOM, Ja/Nein als `1`/`0`, Zeiten als `JJJJ-MM-TT HH:MM` in deutscher Ortszeit.
- Reihenfolgenummern der Beiträge werden in 10er-Schritten neu vergeben; importierte Beiträge stehen hinter den vorhandenen.
- Höchstens ein Banner, und nur wenn noch keiner existiert; nur bei veröffentlichten Beiträgen.
- **Slug:** Spalte `slug` (Adresse `/stories/<slug>`). Leer = aus dem Titel erzeugen. Ein ungültiger, in der Datei doppelter oder schon vorhandener Slug ist ein Fehler; ein Export lässt sich deshalb nicht ein zweites Mal in dieselbe Datenbank einspielen, solange die Beiträge noch da sind.
- **Bilder:** Der Export hat dieselben Unterordner wie `data/uploads` (`articles/`, `sections/`, `avatars/`, `files/`); `image_filename` und `photo_filename` enthalten den Namen mit Unterordner. Beim Import dürfen Bilder auch direkt neben den CSV-Dateien liegen, dann steht dort nur der Dateiname (ältere Exporte, von Hand zusammengestellte Ordner). Andere Pfade sind ein Fehler. Beitrags- und Sektionsbilder werden beim Import nach dem Titel neu benannt.
- **Dateien:** Der Unterordner `files/` (im ZIP, im hochgeladenen Ordner oder auf der Kommandozeile) wird in den Bereich „Dateien“ kopiert. Gleichnamige Dateien mit gleichem Inhalt werden übersprungen, mit anderem Inhalt sind sie ein Fehler. Der Export legt alle Dateien aus „Dateien“ in `files/`.
- **Beiträge in jedem Zustand:** Der Export enthält auch Entwürfe, Einreichungen und abgelehnte Artikel, mit den Spalten `status` (`draft`, `submitted`, `rejected`, `published`), `submitted_at`, `published_at` und `author` (Nutzername der Verfasserin). Beim Import gehört ein Beitrag dem Konto aus `author` (vorhanden oder in derselben `users.csv`), sonst der importierenden Admin; ein unbekanntes Konto ist ein Fehler. Leeres `status` bedeutet „veröffentlicht“, ältere Exporte ohne diese Spalten lassen sich also weiter einspielen. Die Korrespondenz wird nicht übertragen; der Import erzeugt keine Korrespondenz-Einträge und verschickt keine E-Mails.
- HTML im Text wird bereinigt: Nur Fett, Kursiv und Links bleiben; Absätze und Listen werden zu Zeilenumbrüchen.
- **Nutzer** (`users.csv`, eine Zeile je Konto mit Profil):
  - Neue Konten werden mit `role`, `is_active` und `password_hash` aus der CSV angelegt; die bisherigen Passwörter gelten also weiter. Ist `password_hash` leer, setzt die Person ihr Passwort über „Passwort vergessen“.
  - Gibt es schon ein Konto mit gleichem Nutzernamen oder gleicher E-Mail-Adresse (z. B. `admin` nach `init_db.py`), bleiben Rolle, Sperre und Passwort unverändert; nur das Profil wird übernommen. Ein wiederholter Import legt daher keine doppelten Konten an.
  - Profilspalten sind optional; wenn ausgefüllt, sind `first_name`, `last_name` und `city` Pflicht. `functions` = Schlüssel mit Komma getrennt (`coach,smeo_staff`), `*_visibility` = `public` oder `members`.
  - Profilfotos werden wie beim Upload quadratisch zugeschnitten und nach `data/uploads/avatars/` übernommen.

**Beiträge der bisherigen WordPress-Seite:** `import-mensch-denk-an-dich-de.zip` im Projektordner enthält die 28 Journal-Beiträge von mensch-denk-an-dich.de (Abzug vom 31.12.2026) mit 27 Beitragsbildern sowie 9 PDFs und 9 Bildern für „Dateien“, keine Nutzerdaten. Das ZIP liegt vorläufig im Repository, damit sich der Import leicht wiederholen lässt. Mit etwa 18 MB ist es zu groß für die Administration, und die Kommandozeile erwartet einen Ordner; deshalb im Container entpacken und von dort importieren (Entwicklung, dort ist der Projektordner eingebunden):

```bash
docker compose exec web python -m zipfile -e import-mensch-denk-an-dich-de.zip /tmp/wp-import
docker compose exec web python -m cms.csv_transfer import /tmp/wp-import/import-mensch-denk-an-dich-de --user admin
```

Vor einem erneuten Import die schon übernommenen Beiträge löschen, sonst bricht er wegen der vorhandenen Slugs ab. Unveränderte Dateien im Bereich „Dateien“ dürfen bleiben.

## A7 Artikel aus der Community

Mitglieder schreiben Artikel und reichen sie ein; eine Admin entscheidet, ob und wo sie erscheinen, oder lehnt sie ab. Zu jedem Artikel gibt es eine Korrespondenz zwischen Verfasserin und Admins.

### Zustände

| Zustand (`status`) | Bedeutung | Mitglied kann | Admin kann |
| --- | --- | --- | --- |
| Entwurf (`draft`) | nur für die Verfasserin sichtbar, auch nicht für Admins | bearbeiten, einreichen, löschen | – (404) |
| Eingereicht (`submitted`) | liegt bei der Redaktion | lesen, zurückziehen (→ Entwurf) | bearbeiten, veröffentlichen, ablehnen, löschen |
| Abgelehnt (`rejected`) | nicht angenommen | überarbeiten, erneut einreichen, löschen | bearbeiten, doch veröffentlichen, löschen |
| Veröffentlicht (`published`) | auf den gewählten Seiten sichtbar | lesen | **Inhalt gesperrt**; nur Platzierung und Bilddarstellung ändern, Veröffentlichung zurücknehmen (→ Eingereicht), löschen |

Bearbeiten kann die Verfasserin nur im Zustand Entwurf oder Abgelehnt. **Ein veröffentlichter Artikel wird inhaltlich nicht verändert, auch nicht von Admins:** Titel, Kurzbeschreibung, Text und Bild sind auf der Prüfseite schreibgeschützt (ohne Werkzeugleiste und Bild-Upload), und `_apply_admin_form` übernimmt sie serverseitig nicht, egal was das Formular schickt. Änderbar bleiben Seiten, Banner, Reihenfolge, Breite und Bilddarstellung („Platzierung speichern“). Für inhaltliche Änderungen: Veröffentlichung zurücknehmen, ändern, erneut veröffentlichen. Veröffentlichen geht nur, wenn mindestens eine Seite (Indexseite, Beratung, Akademie, Erfolgsgeschichten) oder der Banner gewählt ist. Beim Ablehnen und Zurücknehmen wird `is_banner` gelöscht, damit ein unsichtbarer Artikel keinen Banner blockiert; die Seiten-Häkchen bleiben für eine spätere Veröffentlichung stehen.

### Wer entscheidet was

Mitglieder geben Titel, Kurzbeschreibung, Text und optional ein Bild ein. **Seiten, Banner, Reihenfolge, Breite (`col_size`) und Bilddarstellung (`image_fit`)** setzen nur Admins; das Mitgliederformular hat diese Felder nicht, und der Server übernimmt sie von Mitgliedern auch dann nicht, wenn sie mitgeschickt werden. Die Bilddarstellung wird beim Hochladen durch ein Mitglied automatisch gewählt (wie „Automatisch“) und kann von der Admin geändert werden.

### Für Mitglieder (`/account/articles`)

- Im Konto gibt es für Mitglieder die Reiter **„Meine Artikel“** und **„Anleitung“** (auch im Nutzermenü). Admins sehen beide nicht.
- **„Neuer Artikel“** → Formular mit Werkzeugleiste über dem Textfeld (fett, kursiv, unterstrichen, Aufzählung, Zitat, Link, „Weiterlesen ab hier“ = `##`). Die Leiste fügt HTML-Tags ein; beim Speichern lässt `richtext.clean()` nur diese Tags durch (siehe B3 „Sicherheitsmechanismen“).
- **„Entwurf speichern“** oder **„Einreichen …“**. Einreichen öffnet ein Fenster mit dem optionalen Feld „Nachricht an die Redaktion“; der Artikel wird gespeichert und eingereicht.
- Unter dem Formular: **Vorschau** der Kachel (gespeicherter Stand), **Korrespondenz** und „Artikel löschen“.
- Eingereichte und veröffentlichte Artikel erscheinen nur zum Lesen, mit Vorschau und Korrespondenz; bei eingereichten gibt es „Einreichung zurückziehen …“ (mit optionaler Nachricht).

### Für Admins (Administration → Einreichungen, `/admin/submissions`)

- Reiter **Eingereicht** (älteste zuerst), **Veröffentlicht**, **Abgelehnt**, jeweils mit Anzahl. Die rote Zahl in der Admin-Leiste zeigt die offenen Einreichungen.
- Ein Klick öffnet die Prüfseite: oben die **Vorschau** in der gewählten Breite, darunter links das Formular (Platzierung wie bei eigenen Beiträgen, Inhalt, Bild, Bilddarstellung), rechts die **Korrespondenz** und „Artikel löschen“.
- Knöpfe je nach Zustand: **Speichern**, **Veröffentlichen …**, **Ablehnen …**, **Veröffentlichung zurücknehmen …**. Die Knöpfe mit „…“ öffnen ein Fenster mit optionaler „Nachricht an“ die Verfasserin; sie speichern zugleich alle Änderungen im Formular.
- **Redigieren:** Solange ein Artikel nicht veröffentlicht ist (eingereicht oder abgelehnt), dürfen Admins Titel, Kurzbeschreibung, Text und Bild ändern (Text als HTML wie bei eigenen Beiträgen, ohne Bereinigung). Jede solche Änderung wird in der Korrespondenz als „… hat den Artikel bearbeitet“ vermerkt; Platzierung, Breite und Bilddarstellung nicht.
- Öffentlich steht unter Titel und Kurzbeschreibung **„von“ und der Name** der Verfasserin (Anzeigename oder Vor- und Nachname), verlinkt auf ihr Community-Profil, wenn es sichtbar ist (Foto, aktives Konto). Beiträge der Admins haben keine Autorenzeile.

### Korrespondenz und E-Mails

- Jeder Zustandswechsel und jede inhaltliche Bearbeitung durch eine Admin ist ein Eintrag (`ArticleMessage`) mit Name, Datum und Uhrzeit (Anzeige in Berliner Zeit), älteste oben, optional mit Mitteilung. Mitteilungen ohne Zustandswechsel gibt es nicht.
- Bei **jedem Zustandswechsel** geht eine Textmail (`templates/mail/article_status.txt`) an die andere Seite, mit Mitteilung (als reiner Text) und Link: Einreichen und Zurückziehen → alle aktiven Admins mit E-Mail-Adresse; Veröffentlichen, Ablehnen, Zurücknehmen → die Verfasserin (nur wenn ihr Konto aktiv ist). Bearbeitungen lösen keine Mail aus.
- Ist der Mailversand nicht eingerichtet oder schlägt er fehl, gilt der Zustandswechsel trotzdem; es erscheint die Meldung „Gespeichert, aber die Benachrichtigung per E-Mail ging nicht raus: …“.

### Anleitung für Mitglieder (`/account/help`)

Zeigt `docs/Anleitung-Community.md` (umgewandelt von `manual.py` wie die Bedienungsanleitung), nur für Mitglieder (Admins: 403). Ändert sich etwas, das Mitglieder sehen oder bedienen (Profil, Artikel, Einreichen, Korrespondenz), dort mit anpassen und „Stand“ aktualisieren.

## B1 Architektur und Betrieb

Die App ist eine einzelne Flask-Anwendung mit vier Blueprints, PostgreSQL 15 als Datenbank und Nginx als vorgeschaltetem Webserver; alles läuft per Docker Compose.

&#91;embedded content: Architektur von mdad-cms · Nginx, Flask-App mit drei Modulen, Datenablagen\]

Die Flask-App liest und schreibt die Datenbank und den Upload-Ordner, verschickt Mails über SMTP und liest das Lexikon aus einer Markdown-Datei.

### Module

Der Code, den die Website im Betrieb braucht, liegt seit 27.12.2026 im Python-Paket `cms/`. Im Projektordner bleiben der Startpunkt `app.py`, die von Hand gestarteten Hilfsskripte, `tests/` sowie `templates/`, `static/`, `content/`, `docs/` und `data/`. Wo in dieser Dokumentation nur ein Dateiname wie `views.py` steht, ist die Datei in `cms/` gemeint.

- **Importe** immer mit Paketnamen: `from cms.models import db`, `from cms import mailer`.
- **Kommandozeile:** Module aus `cms/` mit `python -m` starten, z. B. `python -m cms.csv_transfer`; `python cms/csv_transfer.py` funktioniert nicht.
- **Pfade:** `PROJECT_ROOT` in `cms/views.py` ist der Projektordner. Er ist der `root_path` der App (daher findet Flask `templates/` und `static/`) und Grundlage von `UPLOAD_FOLDER`. `UPLOAD_FOLDER` ist ein vollständiger Pfad und wird überall unverändert verwendet, nie mit `root_path` zusammengesetzt.

| Datei | Aufgabe |
| --- | --- |
| `app.py` | Startpunkt, importiert `app` aus `cms/views.py`; bleibt im Projektordner, weil gunicorn (`app:app`) und `flask run` ihn dort erwarten |
| `cms/views.py` | Konfiguration, öffentliche Seiten, Administrations-Routen, Bild-Upload, Jinja-Filter, Konstanten; registriert die Blueprints |
| `cms/members.py` | Blueprint `members`: eigenes Profil, Foto, Passwort, Einladung annehmen, Passwort vergessen, Community |
| `cms/admin.py` | Blueprint `admin` (Präfix `/admin`): Nutzer, Einladungen, Portalkonfiguration, Bedienungsanleitung |
| `cms/submissions.py` | Blueprint `submissions`: Artikel der Mitglieder (`/account/articles…`) und deren Prüfung durch Admins (`/admin/submissions…`), Zustandswechsel, Korrespondenz, Benachrichtigungen (A7) |
| `cms/view_as.py` | Blueprint `view_as`: Ansicht als Mitglied für Admins (A5), nur lesend |
| `cms/richtext.py` | `clean()`: lässt in Texten von Mitgliedern nur erlaubte Tags durch (stdlib `html.parser`, kein Zusatzpaket) |
| `cms/auth.py` | Decorators `admin_required` und `member_required`, Passwort-Richtlinie (`password_policy`, `describe_policy`, `password_problem`) aus der Portalkonfiguration |
| `cms/extensions.py` | `CSRFProtect` und `Limiter`, getrennt angelegt, damit die Blueprints sie ohne Zirkelimport nutzen |
| `cms/mailer.py` | SMTP-Versand, Fernet-Verschlüsselung des SMTP-Passworts |
| `cms/models.py` | SQLAlchemy-Modelle |
| `cms/images.py` | Beitragsbilder: Verkleinern, Logo-Erkennung, Wahl von `image_fit`; Dateinamen der Beitrags- und Sektionsbilder (`new_image_name()`) |
| `cms/files.py` | Blueprint `files`: Bereich „Dateien“ (`/admin/files…`, `/files/<name>`) und Bildzeilen `[[bild: …]]` im Beitragstext |
| `cms/csv_transfer.py` | CSV-Import/-Export von Beiträgen, Sektionen, Terminen und Nutzern mit Profil, auch als Kommandozeilenwerkzeug |
| `cms/lexicon_data.py` | liest `content/lexicon.md` ein (neu bei jeder Änderungszeit der Datei) |
| `cms/manual.py` | wandelt `docs/Bedienungsanleitung.md` (Admins) und `docs/Anleitung-Community.md` (Mitglieder, `MEMBER_MANUAL_FILE`) in HTML um (neu bei jeder Änderungszeit der Datei). Eigener kleiner Umwandler ohne Markdown-Bibliothek; unterstützt Überschriften mit GitHub-kompatiblen Ankern, Trennlinien, Absätze, verschachtelte Listen, Tabellen, Hinweise (`>`), Codeblöcke, fett, kursiv, Code und Links (nur `#…`, `/…`, `http(s)://…`). HTML in der Datei wird maskiert, nicht ausgeführt. Prüfen: `python -m cms.manual` |
| `init_db.py` / `change_pw.py` | Tabellen und Nutzer `admin`/`pw` anlegen bzw. Passwort zurücksetzen |
| `tests/` | automatisierte Tests (pytest), siehe B5 „Tests“ |
| `CLAUDE.md`, `.claude/settings.json` | Anweisungen und Einstellungen für Claude Code, siehe B5 „Arbeiten mit Claude“ |

### Ablage der Uploads

| Ordner in `data/uploads/` | Inhalt | Dateiname | Adresse |
| --- | --- | --- | --- |
| `articles/` | Beitragsbilder | `<titel>-<8 Zufallszeichen>.webp` | `/uploads/articles/<name>` |
| `sections/` | Sektionsbilder | `<titel>-<8 Zufallszeichen>.webp` (beim Import ohne Zuschnitt mit der ursprünglichen Endung) | `/uploads/sections/<name>` |
| `avatars/` | Profilfotos | nur Zufallswert, damit die Adresse keinen Namen verrät | `/uploads/avatars/<name>` |
| `files/` | PDFs und Bilder im Beitragstext (A2, Bereich „Dateien“) | Name der hochgeladenen Datei, bereinigt | `/files/<name>` |

- `image_filename` und `photo_filename` enthalten den Namen mit Unterordner, z. B. `articles/innovationstag-pflege-3aa1622a.webp`.
- Der Name entsteht beim Hochladen aus dem Titel (höchstens 60 Zeichen, `images.new_image_name()`) und ändert sich nicht, wenn der Titel später geändert wird. Der Zufallsanhang verhindert, dass gleich betitelte Einträge sich überschreiben, und gibt einem ersetzten Bild eine neue Adresse (Browser behalten Bilder sieben Tage).
- **Ältere Bilder:** Bis 01.01.2027 lagen Beitrags- und Sektionsbilder mit reinem Zufallsnamen direkt in `data/uploads/`. Solche Einträge funktionieren weiter; ein Export mit anschließendem Import in eine leere Datenbank legt sie in die neuen Ordner.

### Abhängigkeiten

Flask, Flask-SQLAlchemy, Flask-Login, Flask-Bcrypt, Flask-Migrate, Flask-WTF (CSRF), Flask-Limiter, Pillow, cryptography (Fernet), gunicorn in Produktion (`requirements.txt`). Nur für die Entwicklung: pytest und pytest-cov (`requirements-dev.txt`); das Dockerfile installiert sie, wenn das Build-Argument `INSTALL_DEV=1` gesetzt ist, und das setzt nur `docker-compose.override.yml`. Bootstrap 5 liegt lokal in `static/`; Bootstrap Icons und Open Sans kommen aus dem Internet.

### Starten

```bash
# Entwicklung (docker-compose.yml + docker-compose.override.yml, FLASK_DEBUG=1,
# Image mit pytest)
docker compose up -d --build

# Produktion (gunicorn, ein Worker); vor dem ersten Start .env anlegen,
# Schritt für Schritt in README.md, "Start mit Docker"
docker compose -f docker-compose.yml -f docker-compose.prod.yml up --build -d

# Einmalig bei leerer Datenbank: Tabellen + Nutzer admin/pw
docker compose exec web python init_db.py
```

**Projektname:** Seit 01.12.2026 heißt das Projekt `mdad-cms` (vorher `flask-mdad`): GitHub-Repository `hbetter/mdad-cms`, Image `mdad-cms:latest`, Container `mdad_cms_db` und `mdad_cms_web`. Der Compose-Projektname ist mit `name: mdad-cms` in `docker-compose.yml` fest eingetragen und hängt damit nicht mehr vom Ordnernamen ab. Die Nginx-Konfigurationen in `nginx/` erwarten das Projekt auf dem Server unter `/home/henrik/Docker/mdad-cms`.

- Die App läuft unter http://127.0.0.1:5001 (Host 5001 → Container 5000). In Produktion ist der Port nur lokal offen; erreichbar ist sie nur über Nginx (`nginx/playfulfuture.de.conf`). `ProxyFix` übernimmt die `X-Forwarded-*`-Header, damit externe URLs mit `https://` erzeugt werden.
- Im Debug-Modus ist der Projektordner eingebunden (`.:/app`); Code- und Template-Änderungen wirken ohne Neubau. In Produktion steckt der Code im Image, Änderungen brauchen einen Neubau; siehe README, „Änderungen in Produktion einspielen“.
- Ohne `DATABASE_URL` nutzt die App eine lokale SQLite-Datei `app.db`.

### Konfiguration und Geheimnisse

- `SECRET_KEY` kommt aus der Umgebung (in Produktion aus `.env`, per `.gitignore` vom Repository und per `.dockerignore` vom Docker-Image ausgeschlossen). Ohne Schlüssel startet die App nur im Debug-Modus. Er signiert die Sitzungs-Cookies, die Passwort-Reset-Links und ist Grundlage der SMTP-Passwort-Verschlüsselung. **Ein neuer Schlüssel meldet alle ab und macht das gespeicherte SMTP-Passwort unlesbar**; es muss dann neu eingegeben werden.
- `POSTGRES_PASSWORD` kommt ebenfalls aus `.env` (Vorlage: `.env.example`); `docker-compose.yml` gibt es an die Datenbank und in der `DATABASE_URL` an die App weiter. Fehlt es, gilt `flaskpass` (Entwicklung, ältere Installationen). Postgres übernimmt es nur beim ersten Start mit leerem `data/postgres`; späteres Ändern siehe README, „Gut zu wissen“.
- Sitzungs-Cookie: `SameSite=Lax`, in Produktion nur über HTTPS. CSRF-Token gilt für die ganze Sitzung (`WTF_CSRF_TIME_LIMIT = None`).
- Uploads: `data/uploads` (Unterordner siehe „Ablage der Uploads“), ausgeliefert über `/uploads/<pfad>` bzw. in Produktion direkt von Nginx. Höchstens 16 MB pro Anfrage.
- Cache-Busting: Jede `url_for('static', …)`-Adresse bekommt die Änderungszeit der Datei als `?v=` angehängt, weil Nginx `static/` sieben Tage cachen lässt.

### Datensicherung

```bash
docker compose exec db pg_dump --clean --if-exists -U flaskuser -d flaskdb > dump.sql
cat dump.sql | docker compose exec -T db psql -U flaskuser -d flaskdb
```

Der Dump enthält nur Bild-Dateinamen; `data/uploads` muss separat gesichert werden. Der CSV-Export enthält Inhalte, Bilder, Nutzer, Profile und Profilfotos, aber keine Einladungen und keine Portalkonfiguration, und ersetzt daher kein vollständiges Backup.

## B2 Datenmodell (`models.py`)

Acht Tabellen: `User` steht im Zentrum; jedes `Article`, `Section` und `Event` gehört einem Autor, jedes Mitglied hat höchstens ein `Profile`, jeder Artikel hat eine Korrespondenz aus `ArticleMessage`. Zeitstempel werden naiv in UTC gespeichert.

| Modell | Wichtige Felder | Beziehungen und Regeln |
| --- | --- | --- |
| `User` | `username` (unique), `email` (unique), `password_hash` (bcrypt), `role` (`admin`/`member`, Standard `member`), `is_active`, `created_at`, `last_login_at` | 1:1 `profile` (cascade delete-orphan); 1:n `articles`, `sections`, `events`. `is_active` überschreibt `UserMixin.is_active`; `is_admin` ist eine Property. Bei Mitgliedern ist `username` = E-Mail |
| `Profile` | `first_name`, `last_name`, `city` (Pflicht), `display_name`, `organization`, `job_title`, `functions` (JSON-Liste von Schlüsseln), `phone`, `bio`, `website`, `photo_filename`, `email_/phone_/bio_visibility` (`public`/`members`, Standard `members`), `updated_at` | `user_id` unique. Properties `full_name`, `name` (Anzeigename oder voller Name), `function_labels` |
| `Invitation` | `email`, `token_hash` (SHA-256, unique), `created_at`, `expires_at`, `used_at`, `invited_by_id` | Nur der Hash des Tokens wird gespeichert; der Klartext steht nur in der Mail |
| `PortalSettings` | `smtp_host`, `smtp_port`, `smtp_security` (`starttls`/`ssl`/…), `smtp_username`, `smtp_password_encrypted`, `mail_from_address`, `mail_from_name`, `password_min_length` (Standard 10), `password_require_lower`, `password_require_upper`, `password_require_digit`, `password_require_special` (je Standard aus) | Genau ein Datensatz (id 1) |
| `Article` | `slug` (200, eindeutig, Pflicht; beim Anlegen aus dem Titel), `status` (`draft`/`submitted`/`rejected`/`published`, Standard `published`), `submitted_at`, `published_at`, `on_index`, `on_consulting`, `on_academy`, `on_stories`, `is_banner`, `title`, `body`, `description` (300), `image_filename`, `image_fit` (`cover`/`contain`/`blur`), `order_number`, `col_size` | Autor über `user_id`. Höchstens ein `is_banner` (in den Views geprüft, nicht per Constraint). 1:n `messages` (cascade delete-orphan, chronologisch). Properties `status_label`, `is_published`, `is_community` (Autor ist kein Admin). Konstanten `STATUS_*`, `STATUS_LABELS`, `SLUG_PATTERN`; `slugify()`, `unique_slug()` |
| `ArticleMessage` | `article_id`, `sender_id` (nullable), `sender_name`, `kind` (`submitted`/`withdrawn`/`rejected`/`published`/`unpublished`/`edited`), `text` (bereinigtes HTML, optional), `created_at` | Korrespondenz. `sender_name` wird beim Schreiben gespeichert, damit der Eintrag ein gelöschtes Konto überlebt. Property `kind_label` aus `MESSAGE_KIND_LABELS` |
| `Section` | `on_index`, `on_consulting`, `on_academy`, `kicker`, `title`, `body`, `description`, `image_filename`, `image_position` (`left`/`right`), `slot_index_<seite>`, `slot_position_<seite>` für index, consulting, academy | `None` im Slot = nicht auf dieser Seite platziert |
| `Event` | `title`, `category`, `all_day`, `subtitle`, `starts_at`, `ends_at`, `location` | Autor über `user_id` |

**Erweiterungspunkte ohne Schemaänderung:** neue Profilfunktion = neue Zeile in `PROFILE_FUNCTIONS` (`models.py`); neue Terminkategorie = Einträge in `EVENT_CATEGORIES`, `EVENT_CATEGORY_ICONS` und ggf. `EVENT_CATEGORY_MODAL` (`views.py`).

**Kein persistiertes Feld:** `image_orientation` ist nur ein Formularwert beim Sektions-Upload und bestimmt den Zuschnitt.

### Schemaänderungen

Flask-Migrate ist eingebunden, ein Ordner `migrations/` existiert aber noch nicht. `db.create_all()` legt nur fehlende Tabellen an und verändert keine bestehenden. Die neuen Tabellen `Profile` und `Invitation` entstehen so automatisch; die **neuen Spalten in `User`** (`email`, `role`, `is_active`, `created_at`, `last_login_at`) und in **`PortalSettings`** (Passwort-Richtlinie) aber nicht. Laut Commits muss die Datenbank deshalb neu aufgebaut werden: Backup und CSV-Export ziehen, DB löschen, `init_db.py`, CSV-Import (der jetzt auch Nutzer und Profile zurückholt). Dasselbe gilt für Datenbanken aus der Zeit vor den Community-Artikeln (Spalten `status`, `submitted_at`, `published_at` in `article`). Einmalige Migrationsskripte werden gelöscht, sobald alle Datenbanken aktuell sind; derzeit gibt es keins. Alternativ eine echte Migration:

```bash
docker compose exec web flask db init
docker compose exec web flask db migrate -m "Nutzerbereich"
docker compose exec web flask db upgrade
```

## B3 Routen, Zugriffsschutz und Sicherheit

Jede Route hat genau eine von vier Schutzstufen: öffentlich, `login_required` (jedes Konto), `member_required` (nur Mitglieder; Gäste → Login, Admins bekommen 403) oder `admin_required` (nur Admins; Gäste werden zum Login umgeleitet, Mitglieder bekommen 403).

| Route | Methode | Schutz | Datei / Funktion |
| --- | --- | --- | --- |
| `/`, `/consulting`, `/academy`, `/stories`, `/contact` | GET | öffentlich | `views.py` |
| `/stories/<slug>` | GET | öffentlich (nur veröffentlichte Beiträge) | `views.story_detail` |
| `/journal`, alte Beitragsadressen `/<slug>/` | GET | öffentlich, 301 | `views.legacy_journal`, 404-Handler `views.legacy_article_redirect` |
| `/files/<name>` | GET | öffentlich | `files.public_file` |
| `/lexicon`, `/lexicon/<slug>/preview` | GET | öffentlich | `views.py` |
| `/imprint`, `/privacy`, `/sitemap.xml`, `/robots.txt`, `/uploads/<pfad>` | GET | öffentlich | `views.py` |
| `/login` | GET, POST | öffentlich, Limit 10/min, 30/h | `views.login` |
| `/logout` | POST | – | `views.logout` |
| `/dashboard` | GET | Admin | `views.dashboard` |
| `/add-article`, `/edit-article/<id>`, `/delete-article/<id>` | GET/POST | Admin | `views.py` |
| `/add-section`, `/edit-section/<id>`, `/delete-section/<id>` | GET/POST | Admin | `views.py` |
| `/add-event`, `/edit-event/<id>`, `/delete-event/<id>`, `/delete-past-events` | GET/POST | Admin | `views.py` |
| `/export`, `/import` | GET/POST | Admin | `views.py` |
| `/admin/files`, `/admin/files/upload`, `/admin/files/delete` | GET/POST | Admin | `files.py` |
| `/account/profile`, `/account/password` | GET, POST | Login | `members.py` |
| `/account/photo`, `/account/photo/delete`, `/account/delete` | POST | Login | `members.py` |
| `/invite/<token>` | GET, POST | öffentlich, Limit 10/min | `members.accept_invitation` |
| `/password-reset`, `/password-reset/<token>` | GET, POST | öffentlich, Limit 5/min + 20/h bzw. 10/min | `members.py` |
| `/community`, `/community/<id>` (`?modal=1` liefert nur den Fensterinhalt) | GET | öffentlich | `members.py` |
| `/account/help` | GET | Mitglied | `members.manual` (Funktion `manual_page`) |
| `/account/articles`, `/account/articles/new` | GET, POST | Mitglied | `submissions.my_articles`, `submissions.new_article` |
| `/account/articles/<id>` (Formular-`action`: `save`, `submit`; Feld `message`) | GET, POST | Mitglied, nur eigene | `submissions.my_article` |
| `/account/articles/<id>/withdraw`, `/account/articles/<id>/delete` | POST | Mitglied, nur eigene | `submissions.py` |
| `/admin/submissions` (`?status=submitted/published/rejected`) | GET | Admin | `submissions.review_list` |
| `/admin/submissions/<id>` (Formular-`action`: `save`, `publish`, `reject`, `unpublish`; Felder `message_<action>`) | GET, POST | Admin, keine Entwürfe | `submissions.review` |
| `/admin/submissions/<id>/delete` | POST | Admin | `submissions.delete_submission` |
| `/admin/users`, `/admin/users/new` | GET, POST | Admin | `admin.users`, `admin.user_new` |
| `/admin/users/<id>` (Formular-`action`: `profile`, `account`, `password`, `send_link`) | GET, POST | Admin | `admin.user_detail` |
| `/admin/users/<id>/photo`, `/admin/users/<id>/photo/delete`, `/admin/users/<id>/delete` | POST | Admin | `admin.py` |
| `/admin/users/<id>/view-as` | POST | Admin, Ziel aktives Mitglied | `view_as.start` |
| `/view-as/stop` | POST | – | `view_as.stop` |
| `/admin/invitations`, `/admin/invitations/<id>/revoke` | GET, POST | Admin | `admin.py` |
| `/admin/settings`, `/admin/settings/test-mail` | GET, POST | Admin | `admin.py` |
| `/admin/manual` | GET | Admin | `admin.manual` (Funktion `manual_page`) |

Nach dem Login leitet `home_for(user)` Admins nach `/dashboard`, Mitglieder nach `/account/profile`. Fremde Artikel liefern Mitgliedern 404 (nicht 403), damit sich nicht erraten lässt, welche IDs es gibt.

### Sicherheitsmechanismen

- **CSRF:** Flask-WTF schützt alle POST-Anfragen. Jedes Formular braucht `<input type="hidden" name="csrf_token" value="{{ csrf_token() }}">`. Ein fehlendes Token führt zur Fehlerseite.
- **Rate-Limit:** Flask-Limiter mit Speicher im Arbeitsspeicher (`memory://`). Das passt nur zu genau einem gunicorn-Worker; bei mehreren Workern bräuchte es Redis o. Ä.
- **Passwörter:** bcrypt. Die Richtlinie steht in `PortalSettings` und wird von `auth.password_problem()` geprüft: Mindestlänge (Standard `DEFAULT_MIN_PASSWORD_LENGTH = 10`) und optionale Zeichenklassen aus `CHARACTER_RULES`. `describe_policy()` erzeugt den Hinweistext; die Passwortfelder setzen `minlength` passend.
- **Einladungstoken:** `secrets.token_urlsafe(32)`, gespeichert nur als SHA-256-Hash, 14 Tage, einmal nutzbar.
- **Passwort-Links:** `itsdangerous.URLSafeTimedSerializer` mit zwei Zwecken (Salt): `password-reset` („Passwort vergessen“, 2 Stunden) und `account-setup` (vom Admin angelegtes Konto oder per Admin verschickter Link, 14 Tage). Beide führen zu `/password-reset/<token>`. Das Token enthält die letzten 16 Zeichen des Passwort-Hashes; nach einem Passwortwechsel ist der Link automatisch ungültig.
- **Direkt angelegte Konten mit Link** bekommen bis zum Setzen ein unbekanntes Zufallspasswort.
- **SMTP-Passwort:** Fernet-verschlüsselt, Schlüssel per SHA-256 aus dem `SECRET_KEY` abgeleitet.
- **Gesperrte Konten:** `load_user` liefert für `is_active = False` nichts zurück; eine laufende Sitzung endet damit beim nächsten Aufruf.
- **Ansicht als Mitglied (`view_as.py`):** In der Sitzung steht `view_as_user_id`. `load_user` gibt den geladenen Nutzer an `view_as.resolve_user()`: Ist er Admin und das Ziel ein aktives Mitglied, wird `current_user` für den Request das Mitglied, der echte Admin steht in `g.view_as_admin` (Template-Funktion `view_as_admin()`). Sonst wird der Sitzungseintrag gelöscht. Der Hook `block_changes` (`before_app_request`) lässt in diesem Modus nur GET/HEAD/OPTIONS sowie `view_as.stop` und `logout` durch und leitet alles andere mit Meldung nach `/account/profile` um, bevor eine View läuft. Dass `base.html` die Absende-Knöpfe per Skript deaktiviert (Formulare mit Klasse `view-as-allowed` ausgenommen), ist nur Bedienhilfe. `logout` löscht den Eintrag mit. Neue GET-Routen dürfen deshalb nie etwas speichern.
- **Profilfotos:** Pillow liest das Bild, dreht es nach EXIF, schneidet es auf 600 × 600 px (Ausschnitt leicht oberhalb der Mitte) und speichert es neu als WebP mit zufälligem Namen. Dabei fallen EXIF-Daten wie GPS-Koordinaten weg.
- **CSV-Export** enthält die bcrypt-Hashes aller Nutzer; das ZIP ist entsprechend zu schützen. Beiträge exportiert er in jedem Zustand mit Verfasserin (Spalte `author`), damit Entwürfe und Einreichungen der Mitglieder beim Import wieder ihnen gehören; die Korrespondenz zu den Artikeln ist nicht enthalten.
- **Texte von Mitgliedern:** Beitragstexte werden mit `|safe` ausgegeben. Artikeltext und Mitteilungen von Mitgliedern laufen deshalb beim Speichern durch `richtext.clean()`: erlaubt sind nur `strong`, `b`, `em`, `i`, `u`, `ul`, `ol`, `li`, `blockquote`, `br` und `a` (nur `href` mit `https://`, `http://` oder `mailto:`; bekommt `target="_blank" rel="noopener nofollow"`). Andere Tags fallen weg, `script`/`style`/`iframe` u. a. samt Inhalt, alle Attribute werden entfernt, Text wird maskiert. Im Eingabefeld macht der Filter `editable` `&amp;` usw. wieder zu Zeichen. Mitteilungen der Admins laufen ebenfalls durch `clean()`, der Artikeltext der Admins nicht.

### Zentrale Hilfsfunktionen

| Funktion | Ort | Zweck |
| --- | --- | --- |
| `visible_fields(profile, viewer)` | `members.py` | **Einzige Stelle** der Sichtbarkeitsregel für E-Mail, Telefon, Bio |
| `visible_profiles_query()` | `members.py` | Profile für die Community: aktives Konto und Foto |
| `apply_profile_form(profile, user, form, email=None)` | `members.py` | Validiert und übernimmt Profilfelder; genutzt von Profil, Einladung und Admin |
| `slot_options`, `place_section_in_slot`, `sections_by_slot` | `views.py` | Slot-Logik der Sektionen |
| `upcoming_events_by_category` | `views.py` | Nächste noch nicht beendete Termine je Kategorie (Course-Schema der Akademie: alle mit `limit=None`) |
| `images.save_article_image` | `images.py` | Beitragsbild speichern und `image_fit` bestimmen |
| `mailer.send_mail`, `mailer.is_configured` | `mailer.py` | Mailversand (missing\_settings nennt fehlende Angaben), wirft `MailError` |
| `change_status`, `add_message`, `notify` | `submissions.py` | Zustandswechsel samt Korrespondenz-Eintrag und E-Mail; einzige Stelle für Übergänge der Artikel |
| `richtext.clean` | `richtext.py` | Text von Mitgliedern auf erlaubte Tags reduzieren |

### Aufbau der Akademie-Seite (`academy.html`)

Neuaufbau im Dezember 2026 nach der Textvorlage der Autorin (`Akademie-Seite-Neuaufbau-v2`), überarbeitet am 29.12.2026 nach ihrer Anweisung „Änderungen für Akademie“. **Die Texte sind wörtlich übernommen** (nur Tippfehler korrigiert) und werden nicht ohne Rücksprache umformuliert. Reihenfolge der festen Sektionen, jeweils mit einem Slot danach (`PAGE_SLOT_COUNT["academy"] = 5`):

| # | Sektion (Kicker) | Anker | Inhalt |
| --- | --- | --- | --- |
| 1 | Akademie (Hero) | – | H1 „Werde Spiele Coach“, links Subline, Einleitung, Aufzählung „Als zertifizierter Spiele Coach“ und Button „Mehr zur Zertifizierung“, rechts Foto (`static/img/spiele-coach.webp`, 4:3, 1280 × 960 px, aus `werde_spielecoach_retuschiert.png`: gegenüber `werde_spielecoach.png` ist die Eule durch das Foto der echten Trophäe ersetzt und die unleserliche Webadresse auf den Notizblöcken entfernt); darunter zwei Jurystimmen (BDVT, BBGM) nebeneinander, als kompakte Kacheln mit dem Zitatsymbol neben der Quelle |
| 2 | Dein Booster im Veränderungsprozess | `#booster` | Ausgangslage, daneben hervorgehoben „In nur 90 Minuten …“; zwei Kacheln (`.entry-card`), links „Du verantwortest den Wandel im eigenen Haus“, rechts „Du begleitest deine Kunden im Veränderungsprozess“, je mit Foto (etwas flacher als sonst: 3:2, 1200 × 800 px; links `static/img/wandel-im-haus.webp` aus `frauen.png`, oben beschnitten, rechts `static/img/kunden-begleiten.webp` aus `Kunden im Veränderungsprozess.jpg` mit nur 600 × 480 px, unten beschnitten, vergrößert und nachgeschärft), Titel unter dem Foto, Text, Button und Zitat |
| 3 | Feedback von zertifizierten Spiele Coaches | `#stimmen` | Drei Zitate ohne Überschrift, darunter der Satz zur Playful Future Community |
| 4 | Qualifizierung zum Spiele Coach | `#qualifizierung` | Inhalte, daneben die Twiggy-Animation „Das Spiel spricht selbst“, darunter die Buttons „Mehr zur Inhouse Qualifizierung“ und „Mehr zu den offenen Qualifizierungen“ |
| 5 | Deine Trainerin | `#trainerin` | H2 „Dr. Irene Preußner“, Foto (`static/img/irene-preussner.webp`, mit Bildnachweis „Foto: Sebastian Höhn“ darunter), persönliche Worte, zwei Zitate |

Danach folgen wie bisher die Beitragskarten mit Häkchen „Akademie“. Die Kapitel 2–5 stehen im Aufklappmenü (`academy_chapters` in `base.html`). Alle Buttons führen zur passenden Sektion der Kontaktseite (siehe Abschnitt zu den Formularen in Teil A). Zitate geben die Makros `quote(text, name, role, nested=False)` (`nested=True`: innerhalb einer Kachel) und `jury_quote(source, award, text)` am Anfang von `academy.html` aus. Fotos stehen als `<img>` in einer `.content-figure`; fehlt eines, erzeugt `m.photo_placeholder(text, css_class)` aus `_macros.html` so lange einen Platzhalter (derzeit nirgends nötig). Unter dem Einleitungssatz im Kopfbereich hat auf der ganzen Seite der Fließtext einheitlich die normale Textgröße (16 px), ohne Größenklasse wie `fs-5`.

**Strukturierte Daten:** Im Block `head_extra` steht ein `Course`-Schema (Anbieter: SMEO GmbH, alle kommenden Termine als `CourseInstance`). Das `FAQPage`-Schema ist mit der FAQ-Sektion entfallen. Den Canonical-Link setzt weiterhin `base.html`.

### Jinja-Filter und Konstanten in `views.py`

- Filter: `datetimeformat`, `dateinput`, `timeinput`, `eventdaterange`, `eventcategorylabel`, `eventcategoryicon`, `eventcategorymodal`, `keep_terms` (setzt Begriffe aus `UNBREAKABLE_TERMS` in Überschriften in ein `text-nowrap`-Span, damit die Silbentrennung sie nicht zerlegt; genutzt in `section_card`).
- Konstanten: `BOOKING_URL` (als Jinja-Global verfügbar), `ARTICLE_FLAGS`, `SECTION_FLAGS`, `EVENT_CATEGORIES`, `EVENT_CATEGORY_ICONS`, `EVENT_CATEGORY_MODAL`, `PAGE_SLOT_COUNT`, `UNBREAKABLE_TERMS`, Bildmaße `LANDSCAPE_*`/`PORTRAIT_*`.
- Kontextprozessor in `members.py` stellt allen Templates `password_policy`, `password_policy_text`, `visible_fields`, `profile_functions` und `visibility_choices` bereit; der in `submissions.py` `pending_submissions()` (Zahl in der Admin-Leiste), `status_badges` und `status_labels`, dazu den Filter `editable`.

## B4 Templates und statische Dateien

Alle Seiten erben von `templates/base.html`; die Listen auf den öffentlichen Seiten kommen aus wiederverwendeten Partials, die per `{% include %}` eingebunden werden.

| Template | Inhalt |
| --- | --- |
| `base.html` | Hinweisbalken „Nur Ansicht“ samt „Ansicht beenden“ in der Mitglieder-Ansicht (A5), Navbar („Kostenlos mitspielen“ für Gäste, sonst Nutzermenü; der Menüpunkt der geöffneten Seite bekommt per `request.endpoint` die Klasse `active` und `aria-current="page"`), Footer mit „Anmelden“, sechs AC-Formular-Modals, Lexikon-Modal |
| `_user_menu.html` | Nutzermenü: Avatar bzw. Initialen mit Dropdown (Mein Profil, Öffentliche Ansicht, Passwort ändern, Meine Artikel und Anleitung für Mitglieder, Administration für Admins, Abmelden); auf dem Handy als Block im aufgeklappten Menü |
| `index.html`, `consulting.html`, `academy.html`, `stories.html` | Öffentliche Seiten mit festen Abschnitten und Slots für Sektionen |
| `imprint.html`, `privacy.html` | Impressum (Angaben nach § 5 DDG, mit Abschnitt „Bildnachweis“ für die Fotos von Sebastian Höhn) und Datenschutz; fester Text |
| `contact.html` | Kontaktseite: je Formular eine Sektion, Newsletter-Formular direkt auf der Seite |
| `_articles_list.html`, `_article_tile.html` | Beitragsraster und Kachel (Text vor `##`); öffentlich führen Kachel und „Weiterlesen“ zur Seite des Beitrags (`href`), Admins sehen dort den Bearbeiten-Stift (`edit_url`), in Administration und Vorschau öffnet sich ein Fenster; Makro `article_byline` für „von …“ unter Community-Artikeln |
| `story_detail.html` | Seite eines Beitrags (`/stories/<slug>`), für Admins mit Bearbeiten-Stift |
| `_correspondence.html`, `_richtext_toolbar.html` | Korrespondenz eines Artikels; Werkzeugleiste für Textfelder (Skript `static/js/richtext-toolbar.js`) |
| `_sections_list.html` | Sektionen eines Slots |
| `twiggy.html` (liegt in `static/img/twiggy/`, nicht in `templates/`) | Twiggy-Animation samt CSS und Skript (Teil A) |
| `_macros.html` | Makros, u. a. `lexicon_link` für Lexikon-Verweise im Text, `photo_placeholder` für noch fehlende Fotos (`.placeholder-media` in `custom.css`) und `todo` für sichtbare Platzhalter fehlender Inhalte (gelb markiert, `.todo-marker` in `custom.css`) |
| `_flashes.html`, `_password_fields.html`, `_profile_form.html` | Gemeinsame Bausteine des Nutzerbereichs; die Passwortfelder zeigen den Hinweis der Richtlinie, das Profilformular teilen sich Profil, Einladung und Admin-Seiten |
| `dashboard.html`, `add_*/edit_*.html` | Administration und Formulare für Beiträge, Sektionen, Termine; Export-/Import-Fenster |
| `account/` | `profile.html`, `password.html`, `_nav.html` (Reiter; „Meine Artikel“ und „Anleitung“ nur für Mitglieder), `articles.html` (Liste), `article_edit.html` (Entwurf/abgelehnt: Formular, Einreichen-Fenster, Vorschau), `article_view.html` (eingereicht/veröffentlicht: Lesen, Zurückziehen), `manual.html` (Anleitung) |
| `admin/` | `users.html`, `user_new.html`, `user_detail.html`, `_password_choice.html` (Startpasswort oder Link per Mail), `invitations.html`, `settings.html` (SMTP und Passwort-Richtlinie), `manual.html` (Bedienungsanleitung in einer zentrierten Spalte `col-lg-9` samt Admin-Leiste, Gestaltung über `.manual` in `custom.css`), `submissions.html` und `submission_review.html` (Einreichungen), `files.html` (Bereich „Dateien“), `_nav.html` (Inhalte, Dateien, Einreichungen, Nutzer, Einladungen, Portalkonfiguration, Bedienungsanleitung); die Nutzerliste sortiert und filtert per Skript im Browser |
| `auth/` | `invite.html`, `password_reset_request.html`, `password_reset.html` |
| `community/` | `index.html` (Kacheln), `detail.html`, `_profile_view.html` (Inhalt für Modal und Detailseite; liefert für Admins das Ziel des Bearbeiten-Stifts) |
| `mail/` | `invitation.txt`, `account_created.txt`, `password_link.txt`, `password_reset.txt`, `article_status.txt` (Zustandswechsel eines Artikels) (reine Textmails) |
| `error.html` | Fehlerseite für 403, 409, 410, 429 und CSRF-Fehler |
| `lexicon.html`, `_lexicon_preview.html`, `_lexicon_entry_text.html` | Lexikonseite und -fenster |
| `alle_ac_formulare.html` | Sammelseite **ohne Route**, wird als Datei geöffnet; bindet CSS/JS deshalb mit relativen Pfaden statt `url_for()` ein |

**Statische Dateien (`static/`):** `bootstrap.min.css`, `bootstrap.bundle.min.js`, `custom.css` (Hausstil, Kartenoptik, Button-Farben über Bootstraps `--bs-btn-*`-Variablen, automatische Silbentrennung im gesamten Inhaltsbereich (`#main`) und in allen Überschriften über `hyphens: auto` mit `lang="de"`, ab 8 Zeichen, ausgenommen Buttons, Badges, Eingabefelder und `code`; „play2change©“ schützt ein Skript in `base.html` auf allen Seiten vor der Trennung, auch in Texten aus der Datenbank, u. a.), `lexicon.css`, `ac-formulare.css`/`ac-formulare.js` (Styling der AC-Formulare) sowie feste Bilder in `static/img/` (Kunden-Logos der Beratungsseite in `static/img/referenzen/`). Fotos und größere Bilder werden als verkleinerte WebP-Fassung eingebunden, nicht als große PNG- oder JPG-Datei; die Auszeichnungs-Logos der Indexseite sind höchstens 520 px hoch (Anzeige: 130 px). Hochgeladene Bilder liegen nicht hier, sondern in `data/uploads`.

**Überschriften:** Die h1 von Index-, Beratungs-, Akademie- und Kontaktseite hat dieselbe Größe wie die h2 der Sektionen (`display-5`).

**Schriftgrößen:** Auf den öffentlichen Seiten gibt es außer Überschriften den Einleitungssatz (`fs-4`, 24 px), Fließtext und Buttons (16 px; Einleitung neben dem Foto auf Index- und Beratungsseite ab 1200 px: 20 px), Kleintext (14 px) sowie Kicker und Tabellentitel (12,8 px). Die verbindlichen Regeln samt Ausnahmen stehen in `CLAUDE.md`, Abschnitt „Schriftgrößen“; `test_font_sizes_follow_rules` prüft sie.

**Kacheln auf gleicher Höhe:** `.aligned-tiles` (`custom.css`, CSS-Subgrid) stellt ab 992 px zwei Kacheln so nebeneinander, dass Foto, Titel, Text, Button und Zitat jeweils auf gleicher Höhe beginnen, auch wenn nur ein Titel umbricht (Akademie, „Dein Booster“). Jede Kachel braucht dafür genau diese fünf Elemente als direkte Kinder.

**Kapitelstruktur:** Text, der nur wie eine Überschrift aussehen soll (Fazit „… ist der Lösungsweg …“ auf der Indexseite), ist ein `<p>` mit Bootstraps Klassen `h4` bis `h6`, kein `<h2>`/`<h3>`.

**Inhalt vs. Code:** Feste Texte der Seiten stehen in den Templates. Im Ordner `docs/` liegen diese Dokumentation (`Dokumentation.md`), die Bedienungsanleitung für Mitarbeiterinnen (`Bedienungsanleitung.md`), die Anleitung für Community-Mitglieder (`Anleitung-Community.md`) und eine Sicherung der Erfolgsgeschichten-Texte (`erfolgsgeschichten-backup.md`).

**Nicht Teil des CMS:** `equipe-pq/` und `mensch-pflege/` sind eigenständige statische Seiten im selben Repository, die Nginx direkt ausliefert (`nginx/*.conf`).

## B5 Konventionen und Arbeitsweise

Code-Bezeichner sind englisch, alles Sichtbare ist deutsch; geändert wird nur nach Prüfung und committet nur nach ausdrücklicher Freigabe.

- **Namen:** Template-Dateien, View-Funktionen, URL-Routen und Modellfelder englisch (`/consulting`, `academy.html`, `on_stories`). Seitentexte, UI-Labels und Code-Kommentare deutsch. Neue Seiten und Felder gleich englisch anlegen.
- **Bilder** in `static/img/` heißen kurz nach dem Titel, unter dem sie auf der Seite stehen (`kunden-begleiten.webp` für „Du begleitest deine Kunden …“): Kleinbuchstaben, Bindestriche statt Leerzeichen, `ae`/`oe`/`ue`/`ss` statt Umlauten und ß. Standbilder der Videos beginnen mit `video-`. Ein Test prüft Schreibweise und Vorhandensein.
- **Umbenennen** von Template-Dateien nur mit `git mv`, damit die Historie erhalten bleibt.
- **Commits** nur nach ausdrücklicher Freigabe der Nutzerin, für jede einzelne Änderung. Commit-Messages deutsch, mit kurzer Begründung im Text, ohne „Co-Authored-By“-Zeilen oder andere Signaturen. Veröffentlichen (`git push` nach `git@github.com:hbetter/mdad-cms.git`, Branch `main`) erfolgt vom eigenen Terminal.
- **Sicher bearbeiten:** Datei vor jeder Änderung frisch einlesen (sie wird oft zwischendurch von Hand geändert), Ersetzungen nur an eindeutigen Textstellen.
- **Neue POST-Formulare** brauchen das CSRF-Feld; neue Admin-Routen den Decorator `@admin_required`, neue Routen für alle Konten `@login_required`, Routen nur für Mitglieder `@member_required`.
- **Text von Mitgliedern**, der mit `|safe` ausgegeben wird, immer durch `richtext.clean()` schicken.
- **Zustände der Artikel** nur über `submissions.change_status()` wechseln, damit Korrespondenz und E-Mail nicht fehlen.
- **Neue Sichtbarkeitsregeln** nur in `visible_fields()` ergänzen, damit es eine einzige Quelle gibt.
- **Tests mitziehen:** Jede neue Funktion und jede Fehlerbehebung bekommt einen Test in `tests/`; vor dem Commit laufen alle Tests (`docker compose exec web pytest -q`).
- **Sitemap mitziehen:** Ändert sich der Aufbau der Website (öffentliche Seite neu, entfernt oder umbenannt), jedes Mal `sitemap()` in `cms/views.py` und den Test dazu anpassen. Leere oder nicht verlinkte Seiten gehören nicht hinein.
- **Dokumentation mitziehen:** Jede Code-Änderung in dieser Datei nachtragen. Ändert sich etwas, das Mitarbeiterinnen sehen oder bedienen (Beschriftungen, Felder, Buttons, Abläufe, Slots und feste Abschnitte der Seiten, Terminkategorien, Nutzerverwaltung), zusätzlich `docs/Bedienungsanleitung.md` anpassen – in einfacher Sprache, mit den Wörtern der Oberfläche, ohne Dateinamen oder Code – und dort das Datum „Stand“ aktualisieren. Betrifft es Mitglieder (Profil, Artikel, Einreichen), ebenso `docs/Anleitung-Community.md`.

### Arbeiten mit Claude

- `CLAUDE.md` enthält die wichtigsten Arbeitsregeln in Kurzform; Claude Code liest die Datei beim Start. Ändert sich eine Regel in diesem Abschnitt B5, dort nachziehen.
- `.claude/settings.json` schaltet die Signaturen in Commits und Pull Requests ab (`attribution`) und verbietet Claude Code, `.env` und `data/` zu lesen oder zu ändern sowie `git push` auszuführen.
- Persönliche Abweichungen gehören in `.claude/settings.local.json` bzw. `CLAUDE.local.md`; beide sind per `.gitignore` ausgeschlossen, ebenso Export-ZIPs, `*.tgz` und `dump.sql`. Ausnahme: `import-mensch-denk-an-dich-de.zip` (A6) ist bewusst versioniert (mit `git add -f` aufgenommen).

### Tests

Die automatisierten Tests (pytest) liegen in `tests/`:

| Datei | Prüft |
| --- | --- |
| `conftest.py` | gemeinsame Hilfen: Test-Datenbank, Upload-Ordner, Mail-Ersatz, angemeldete Test-Clients (Admin, Mitglied), Testdaten |
| `test_public.py` | öffentliche Seiten, Zuordnung der Beiträge zu den Seiten, Banner, Sektionen in Slots, kommende Termine, Uploads, Sitemap, Lexikon-Vorschau, Lexikon-Verweise in den Seitentexten, Kontaktseite, Formulartitel aus ActiveCampaign |
| `test_auth.py` | Anmelden/Abmelden, gesperrte Konten, Zugriffsrechte (Gast → Login, Mitglied → 403), CSRF-Schutz, Rate-Limiter, Passwort-Richtlinie |
| `test_articles.py` | Beiträge anlegen, bearbeiten, löschen, Banner-Regel, Bilder und `image_fit`, fremde Beiträge, zu große Uploads |
| `test_sections.py` | Sektionen anlegen, bearbeiten, löschen, Slot-Platzierung und -Nummerierung, Hoch-/Querformat-Zuschnitt |
| `test_events.py` | Termine anlegen, bearbeiten, löschen, vergangene löschen, Umrechnung Berliner Zeit ↔ UTC (Sommer-/Winterzeit), Datums-Filter |
| `test_members.py` | eigenes Profil, Profilfoto, Passwort ändern, Konto löschen, Einladung annehmen, Passwort vergessen, Community und Sichtbarkeit der Felder |
| `test_admin.py` | Nutzerverwaltung, Fotos und Löschen durch den Admin, Einladungen, Portalkonfiguration (SMTP, Passwort-Richtlinie), Testmail |
| `test_mailer.py` | SMTP-Versand (STARTTLS, SSL, ohne), Fehlermeldungen, Verschlüsselung des SMTP-Passworts |
| `test_images.py` | Dateinamen aus dem Titel, Logo-/Foto-Erkennung, Wahl von `image_fit`, Beschneiden von Rändern, Zuschnitt |
| `test_import_export.py` | Export als ZIP, Rundlauf Export → Import, Ordner-Upload, Prüfungen der CSV-Zeilen, Slugs, Ordner `files/`, HTML-Bereinigung, Kommandozeile |
| `test_stories.py` | Slugs (Erzeugung, Eindeutigkeit, bleibt bei neuem Titel), Seite eines Beitrags, Kacheln verlinken dorthin, Sitemap, Umleitung alter Adressen, `/journal`, Bearbeiten-Stift (wer ihn sieht, Ziele, Rückkehr zur Ausgangsseite, keine fremden Adressen) |
| `test_files.py` | Bereich „Dateien“: Zugriff, Hochladen (PDF, Bild → WebP), Fehler, Liste mit Verwendung, Löschen, Auslieferung, Bildzeilen auf Seite, Kachel und im Fenster, Maskieren |
| `test_lexicon.py` | Einlesen von `content/lexicon.md`, Warnungen, Sortierung; die echte Datei muss warnungsfrei sein |
| `test_view_as.py` | Ansicht als Mitglied: Mitglieder-Seiten sichtbar, Administration gesperrt, Speichern/Einreichen/Löschen abgewiesen, Beenden, Abmelden, nur Admins, nicht für Admins/gesperrte/fehlende Konten, Ende bei Sperre, Knopf nur bei aktiven Mitgliedern |
| `test_submissions.py` | Artikel aus der Community: `richtext.clean`, Zugriff (nur eigene, keine Entwürfe für Admins), Entwurf, Einreichen, Zurückziehen, Ablehnen, erneut Einreichen, Veröffentlichen (nur mit Seite), Inhaltssperre veröffentlichter Artikel, Zurücknehmen, Korrespondenz, „bearbeitet“-Vermerk, E-Mails, Autorenzeile, öffentliche Seiten nur `published`, Konto löschen, Export, Mitglieder-Anleitung |
| `test_manual.py` | Bedienungsanleitung: Seite und Menüeintrag, Zugriff nur für Admins, alle Inhaltsverzeichnis-Links treffen einen Anker, Markdown-Umwandlung, Maskieren von HTML und unsicheren Links |
| `test_startup.py` | Start ohne `SECRET_KEY` bricht in Produktion ab, Entwicklungs-Schlüssel, `app.py`, Uploads/`static/`/`templates/` liegen im Projektordner |

```bash
docker compose exec web pytest -q                 # alle Tests
docker compose exec web pytest tests/test_events.py -x -k summer   # Auswahl
docker compose exec web pytest --cov              # mit Testabdeckung, Bericht in htmlcov/index.html
```

**Wie die Tests laufen:** Die App entsteht beim Import von `views.py` (es gibt keine App-Factory). `tests/conftest.py` setzt deshalb vor dem Import `DATABASE_URL` auf eine SQLite-Datei in einem temporären Ordner und `SECRET_KEY` auf einen Testwert; ein Sicherheitsriegel bricht ab, falls doch eine andere Datenbank eingestellt ist. Vor jedem Test werden alle Tabellen gelöscht und neu angelegt, jeder Test beginnt also leer. Hochgeladene Bilder landen in einem temporären Ordner je Test, Mails werden statt per SMTP in einer Liste gesammelt (Fixture `outbox`). CSRF-Schutz und Rate-Limiter sind abgeschaltet und werden in `test_auth.py` gezielt eingeschaltet geprüft. Veraltete SQLAlchemy-Aufrufe (`LegacyAPIWarning`, z. B. `Model.query.get()`) und SQLAlchemy-Warnungen lassen die Tests scheitern (`pytest.ini`); für „Datensatz oder 404“ deshalb `db.get_or_404(Model, id)` verwenden. bcrypt rechnet in den Tests mit 4 statt 12 Runden. Während eines Requests darf kein App-Kontext des Tests offen sein (Flask-Login würde sich sonst den angemeldeten Nutzer über Requests hinweg merken); Tests öffnen für Datenbankzugriffe deshalb kurz `with app.app_context():`.

**Testabdeckung** (`.coveragerc`, mit Zweigabdeckung): gemessen wird nur der Anwendungscode in `cms/`. Templates und JavaScript misst coverage nicht; Templates werden indirekt über die aufgerufenen Seiten geprüft. Stand 30.12.2026: 413 Tests, Abdeckung 99 %.

### Weitere Prüfungen nach Änderungen

```bash
docker compose exec web python -c "from jinja2 import Environment; import glob; [Environment().parse(open(f).read()) for f in glob.glob('templates/**/*.html', recursive=True)]"
docker compose exec web python -m cms.lexicon_data
```

Danach die geänderten Seiten unter http://127.0.0.1:5001 ansehen, auch in schmaler Fensterbreite. Zum Testen mit `admin`/`pw` anmelden, am Ende abmelden und Teständerungen zurücknehmen. Wenn der Browser alte HTML-Seiten zeigt, `?nocache=1` an die Adresse hängen.

## Offene Punkte vor dem Livegang

- [x] Nutzerbereich committen (`38b402c`, `5e22e74`).
- [x] CSV-Export/-Import für Nutzer mit Profil committen (Commit 730bc4f).
- [x] Produktionsdatenbank neu aufbauen bzw. migrieren: neue Spalten in `User` und `PortalSettings` entstehen nicht durch `db.create_all()` (siehe B2).
- [ ] Passwort-Richtlinie in der Portalkonfiguration festlegen.
- [ ] Standardpasswort `pw` des Nutzers `admin` ändern.
- [x] Datenbankpasswort aus `docker-compose.yml` in die `.env` verlegen.
- [ ] Datenbankpasswort auf dem Server ändern, falls dort noch `flaskpass` gilt (siehe README, „Gut zu wissen“).
- [ ] Datenschutzerklärung um den Community-Bereich ergänzen: Profile, Fotos, Einladungs- und Passwortmails, Artikel von Mitgliedern mit Namensnennung und Korrespondenz.
- [ ] Mailversand in der Portalkonfiguration einrichten und per Testmail prüfen.
- [ ] Flask im Produktionsmodus (gunicorn) statt Debug-Modus betreiben, sobald der Server fertig ist.
- [ ] Bei mehr als einem gunicorn-Worker den Rate-Limit-Speicher von `memory://` auf Redis umstellen.
- [ ] Regelmäßige Sicherung von Datenbank-Dump **und** `data/uploads` einrichten; Export-ZIPs wegen der Passwort-Hashes geschützt ablegen.
- [ ] Alle sichtbaren TODO-Hinweise (`m.todo(` in den Templates) durch echte Inhalte ersetzen oder entfernen. Die Akademie-Seite enthält seit Dezember 2026 keine mehr.
- [ ] Automatisierte Tests für Login, Einladung, Passwort-Richtlinie, Sichtbarkeit und Slot-Logik ergänzen.

TLS übernimmt Nginx; die App selbst spricht nur HTTP.
