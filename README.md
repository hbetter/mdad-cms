# MENSCH DENK AN DICH® – Playful Future (mdad-cms)

Flask-Website für MENSCH DENK AN DICH® mit Administration zur Pflege von Beiträgen, Terminen und Sektionen. Die Inhalte der öffentlichen Seiten sind teils fest in den Templates, teils werden sie über die Administration aus der Datenbank gespeist.

## Start mit Docker

PostgreSQL-Container (`db`, Postgres 15) und App-Container (`web`). Es gibt zwei Betriebsarten: Entwicklung auf dem eigenen Rechner und Produktion auf dem Server. In beiden ist die App auf dem Rechner selbst unter http://127.0.0.1:5001 erreichbar.

### Entwicklung (eigener Rechner)

Eine `.env` ist nicht nötig, die Vorgaben reichen.

```bash
$ docker compose up -d --build                  # bauen (mit pytest, siehe "Tests") und starten
$ docker compose exec web python init_db.py     # einmalig: Tabellen und Nutzer "admin", Passwort "pw"
```

Der Projektordner ist in den Container eingebunden (`.:/app`), Änderungen an Code und Templates sind daher ohne Neubau sofort wirksam. Nur Änderungen an `requirements*.txt` oder am `Dockerfile` brauchen erneut `docker compose up -d --build`.

### Produktion (Server)

**1. `.env` anlegen** – vor dem ersten Start, denn die Datenbank übernimmt ihr Passwort genau dann:

```bash
$ cp .env.example .env
$ chmod 600 .env
$ openssl rand -hex 32      # zweimal ausführen: je ein Wert für die beiden Zeilen
$ nano .env
```

In der `.env` die beiden Platzhalter ersetzen:

- `SECRET_KEY`: signiert die Sitzungs-Cookies und verschlüsselt das gespeicherte SMTP-Passwort. Ein neuer Schlüssel meldet alle Nutzer ab, und das SMTP-Passwort muss neu eingegeben werden.
- `POSTGRES_PASSWORD`: Passwort der Datenbank. Es muss nie eingetippt werden, Datenbank und App lesen es beide von hier. Nur Buchstaben und Ziffern verwenden (wie von `openssl` erzeugt), weil es Teil einer URL wird.

**2. Container starten:**

```bash
$ docker compose -f docker-compose.yml -f docker-compose.prod.yml up --build -d
```

**3. Datenbank einrichten** (einmalig):

```bash
$ docker compose exec web python init_db.py     # Tabellen und Nutzer "admin", Passwort "pw"
```

**4. Nginx und HTTPS einrichten**, wie oben in `nginx/playfulfuture.de.conf` beschrieben. Von außen ist die Website nur über Nginx erreichbar.

**5. Sofort danach** als `admin` mit dem Passwort `pw` anmelden und das Passwort im Nutzermenü ändern.

Produktion immer mit beiden `-f`-Optionen starten. Ein einfaches `docker compose up` startet den Entwicklungsmodus, mit Debugging und von außen offenem Port.

### Änderungen in Produktion einspielen

In Produktion steckt der Code im Docker-Image. Änderungen wirken erst, wenn das Image neu gebaut ist. Auf dem Server im Projektordner:

```bash
$ git pull
$ docker compose -f docker-compose.yml -f docker-compose.prod.yml up --build -d
```

Die Website ist dabei einige Sekunden nicht erreichbar. Datenbank, hochgeladene Bilder und `.env` bleiben erhalten. `docker compose restart` reicht nicht, es startet nur das alte Image neu.

| Was wurde geändert? | Was ist zu tun? |
|---|---|
| Python-Code, Templates, `content/`, `docs/`, `requirements.txt` | Neubau wie oben |
| CSS, JavaScript und Bilder in `static/` | Neubau wie oben. Nginx liefert die neuen Dateien zwar sofort aus, ohne Neubau zeigen Browser aber bis zu sieben Tage die alte Fassung |
| `.env` | Derselbe Befehl, `--build` ist nicht nötig. Beim Datenbankpasswort zuerst „Gut zu wissen“ lesen |
| Datenbankschema (neue Spalten) | Backup ziehen, Neubau, dann das zugehörige Migrationsskript ausführen, falls vorhanden (siehe „Schemaänderungen“) |
| `equipe-pq/`, `mensch-pflege/` | Nur `git pull`, Nginx liefert sie direkt aus |
| Dateien in `nginx/` | Änderung nach `/etc/nginx/sites-available/` übertragen, dann `sudo nginx -t && sudo systemctl reload nginx`. Die Datei nicht einfach überschreiben: Certbot kann dort SSL-Zeilen ergänzt haben |

Inhalte aus der Administration sind sofort sichtbar.

### Gut zu wissen

- **Drei verschiedene Geheimnisse:** Das Passwort von `admin` dient der Anmeldung auf der Website und hat nichts mit `POSTGRES_PASSWORD` oder `SECRET_KEY` zu tun. `docker compose exec web python change_pw.py` setzt es auf `pw` zurück; danach sofort wieder ändern.
- **Datenbankpasswort später ändern:** Nur die `.env` zu ändern reicht nicht, die App käme dann nicht mehr in die Datenbank. Zuerst in der Datenbank ändern, dann dasselbe Passwort in die `.env` eintragen und Schritt 2 wiederholen:

  ```bash
  $ docker compose exec db psql -U flaskuser -d flaskdb -c '\password'
  ```

- **Ohne `POSTGRES_PASSWORD`** in der `.env` gilt das öffentlich bekannte Standardpasswort `flaskpass`. So laufen auch ältere Installationen unverändert weiter.
- **`Connection refused` bei `init_db.py`:** Beim allerersten Start braucht die Datenbank etwas Zeit. Kurz warten, mit `docker compose logs db` prüfen und den Befehl wiederholen. Ein zweiter Aufruf nach Erfolg scheitert, weil es den Nutzer `admin` dann schon gibt.
- **Daten:** Die Datenbank liegt in `data/postgres`, hochgeladene Bilder in `data/uploads` (ausgeliefert unter `/uploads/<pfad>`): Beitragsbilder in `articles/`, Sektionsbilder in `sections/`, Profilfotos in `avatars/`, PDFs und Bilder für Beitragstexte in `files/` (unter `/files/<name>`). Einzelheiten: `docs/Dokumentation.md`, „Ablage der Uploads“. Beide Ordner sind nicht im Git-Repository und nicht im Docker-Image; im Produktionsmodus ist `data/uploads` als Volume eingebunden, damit Bilder Neustarts überstehen und Nginx sie direkt ausliefern kann.
- **Ohne Docker** (`FLASK_DEBUG=1 python app.py`) und ohne `DATABASE_URL` verwendet die App eine lokale SQLite-Datei `app.db`. Ohne `SECRET_KEY` startet sie nur im Debug-Modus.

### Datenbank sichern und wiederherstellen

```bash
$ docker compose exec db pg_dump --clean --if-exists -U flaskuser -d flaskdb > dump.sql
$ cat dump.sql | docker compose exec -T db psql -U flaskuser -d flaskdb
```

## Schemaänderungen

Flask-Migrate ist installiert und eingebunden, ein Ordner `migrations/` existiert aber noch nicht. Bisher liefen Schemaänderungen über einmalige Skripte im `web`-Container oder über einen kompletten Neuaufbau der Datenbank (Datenbank löschen, `init_db.py` ausführen). `db.create_all()` legt nur fehlende Tabellen an und verändert keine bestehenden.

Für eine echte Migration:

```bash
$ docker compose exec web flask db init
$ docker compose exec web flask db migrate -m "xyz"
$ docker compose exec web flask db upgrade
```

Vor jeder Schemaänderung ein Backup ziehen (siehe oben).

## Aufbau

Der Anwendungscode liegt im Python-Paket `cms/`. Module daraus werden auf der Kommandozeile mit `python -m cms.<modul>` gestartet.

- `app.py`: Startpunkt, importiert die App aus `cms/views.py`.
- `cms/views.py`: Konfiguration, öffentliche Seiten und Administrations-Routen, Bild-Upload und -Zuschnitt, Jinja-Filter sowie die Konstanten für Seiten-Tickboxen, Terminkategorien, Icons und Formular-Modals.
- `cms/members.py`: Blueprint für den Nutzerbereich – eigenes Profil, Profilfoto, Passwort, Einladung annehmen, Passwort vergessen und den öffentlichen Community-Bereich.
- `cms/admin.py`: Blueprint für den Admin-Bereich – Nutzerverwaltung, Einladungen, Portalkonfiguration (SMTP).
- `cms/auth.py`: `admin_required` und Passwortregeln. `cms/extensions.py`: CSRF-Schutz und Rate-Limit. `cms/mailer.py`: Mailversand und Verschlüsselung des SMTP-Passworts.
- `cms/models.py`: SQLAlchemy-Modelle `User`, `Profile`, `Invitation`, `PortalSettings`, `Article`, `Section`, `Event`.
- `cms/images.py`: Verarbeitung der Beitragsbilder (Verkleinern ohne Zuschnitt, Logo-Erkennung, Wahl der Darstellung) – genutzt von der Administration und vom CSV-Import.
- `cms/csv_transfer.py`: CSV-Import und -Export für Beiträge, Termine, Sektionen und Nutzer mit Profil (siehe unten), auch als Kommandozeilenwerkzeug.
- `cms/files.py`: Bereich „Dateien“ (PDFs und Bilder für Beitragstexte) und die Bildzeilen `[[bild: …]]`.
- `templates/`: Jinja-Templates. `base.html` enthält Navbar, Footer und die zentralen ActiveCampaign-Formular-Modals; `_user_menu.html` das Nutzermenü rechts in der Navbar (Avatar mit Dropdown: Mein Profil, Öffentliche Ansicht, Passwort ändern, Administration für Admins, Abmelden; auf dem Handy als Block im aufgeklappten Menü). Der Button „Kostenlos mitspielen“ erscheint nur für nicht angemeldete Besucher, „Anmelden“ steht im Footer; `_articles_list.html` und `_sections_list.html` sind die wiederverwendeten Listen-Partials.
- `static/`: `bootstrap.min.css`, `custom.css`, `ac-formulare.css`/`ac-formulare.js` (Styling und Skript der AC-Formulare), Bilder und Favicon. Bilder aus der Administration liegen nicht hier, sondern in `data/uploads`. Bootstrap Icons und die Schrift Open Sans werden aus dem Internet geladen.
- `docs/`: `Dokumentation.md` (CMS-Dokumentation für Anwender und Entwickler) und `erfolgsgeschichten-backup.md` (Sicherung der Erfolgsgeschichten-Texte).
- `equipe-pq/`: eigenständige statische Landingpage für equipe-pq.playfulfuture.de (siehe unten).
- `mensch-pflege/`: eigenständige statische Landingpage für das Projekt MENSCH PFLEGE! auf mensch-pflege.playfulfuture.de (siehe unten).
- `nginx/`: Nginx-Konfigurationen für die statischen Seiten und playfulfuture.de.
- `logos_download/`: Hilfsskripte zum Herunterladen der „Bekannt aus"-Logos und zum Erzeugen des Logo-Banners.

### Namenskonvention

Code-Bezeichner sind englisch, sichtbare Inhalte deutsch. Template-Dateinamen, View-Funktionen, URL-Routen und Modellfelder werden englisch benannt (`/consulting`, `academy.html`, `on_stories`). Seitentexte, UI-Labels und Code-Kommentare bleiben deutsch. Neue Seiten und Felder gleich englisch anlegen. Template-Dateien nur mit `git mv` umbenennen, damit die Historie erhalten bleibt.

## Datenmodell

- `User`: Login (Nutzername bzw. E-Mail-Adresse), Passwort-Hash (bcrypt), Rolle (`admin` oder `member`), aktiv/gesperrt, letzter Login.
- Profil (`Profile`, 1:1 zum `User`): Vor- und Nachname, Ort (Pflicht), Anzeigename, Organisation, Position, Funktion (Mehrfachauswahl, Optionen in `PROFILE_FUNCTIONS` in `models.py`), Telefon, Bio, Website, Foto sowie die Sichtbarkeit von E-Mail, Telefon und Bio (`public` = alle Besucher, `members` = nur eingeloggte Mitglieder, Standard `members`).
- Einladung (`Invitation`): E-Mail-Adresse, Hash des Einladungstokens, Ablaufdatum (14 Tage), Zeitpunkt der Annahme.
- Portalkonfiguration (`PortalSettings`, genau ein Datensatz): SMTP-Zugangsdaten (das Passwort verschlüsselt, abgeleitet vom `SECRET_KEY`) und die Passwort-Richtlinie (`password_min_length`, `password_require_*`).
- Beitrag (`Article`): Titel, Text, Beschreibung, optional ein Bild, Reihenfolge (`order_number`) und Spaltenbreite (`col_size`). Unabhängige Tickboxen `on_index`, `on_consulting`, `on_academy`, `on_stories` – ein Beitrag kann auf mehreren Seiten erscheinen. `is_banner` markiert höchstens einen Beitrag als Banner. `slug` ist die Adresse der eigenen Seite `/stories/<slug>`; er entsteht beim Anlegen aus dem Titel und bleibt danach fest.
- Sektion (`Section`): wie ein Beitrag, zusätzlich mit Kicker und Bildposition (links/rechts), aber ohne Banner, Erfolgsgeschichten und Spaltenbreite. Sektionen werden je Seite in nummerierte Plätze („Slots") zwischen den festen Inhalten eingefügt (Indexseite 8, Beratung 5, Akademie 11).
- Termin (`Event`): Titel, Untertitel, Kategorie, Ort, Start und Ende (mit Uhrzeit oder ganztägig).

**Beitragsbilder** werden nicht zugeschnitten, sondern nur auf höchstens 1600 px verkleinert und als WebP gespeichert (Transparenz bleibt erhalten). Wie ein Bild in der Kachel erscheint, legt das Feld `image_fit` fest – im Formular „Bilddarstellung“, jederzeit änderbar:

- `cover` – Foto füllt die Kachel; der Ausschnitt sitzt leicht oberhalb der Mitte, wo meist Gesichter sind.
- `contain` – Bild vollständig mit Rand, für Logos und Grafiken. Einfarbige oder transparente Ränder werden dabei entfernt, damit das Logo nicht zu klein wirkt.
- `blur` – Foto vollständig vor einem unscharfen Hintergrund aus demselben Bild, für Hochkant- oder quadratische Fotos.
- „Automatisch“ (Standard) wählt beim Speichern: Logo/Grafik (Transparenz, einfarbiger Rand, wenige Farben oder Dateiname mit „logo“, „award“, „preis“ …) → `contain`; Foto, das beim Zuschneiden mehr als 40 % verlieren würde → `blur`; sonst `cover`.

**Sektionsbilder** werden weiterhin beim Upload zugeschnitten (Querformat 1280 × 715 oder Hochformat 900 × 1200). Erlaubt sind PNG, JPG, GIF und WebP bis 16 MB.

## Öffentliche Seiten

- `/` – Indexseite mit Beiträgen, Terminen und Sektionen
- `/consulting` (Beratung) und `/academy` (Akademie) – Hero, statische Platzhaltersektionen und die jeweils markierten Beiträge und Sektionen
- `/stories` – Erfolgsgeschichten (Beiträge); Kacheln führen zur Seite des Beitrags `/stories/<slug>` (jeder veröffentlichte Beitrag). Alte WordPress-Adressen `/<slug>/` und `/journal/` leiten dorthin bzw. auf `/stories` um (301).
- `/files/<name>` – PDFs und Bilder aus dem Bereich „Dateien“ (für Beitragstexte)
- `/community` – Kacheln aller Mitglieder mit Profilfoto; ein Klick öffnet das Profil als Modal, `/community/<id>` ist die eigene Detailseite. Profile ohne Foto und gesperrte Konten erscheinen nicht.
- `/contact` – Kontakt mit je einer Sektion pro Formular; das Newsletter-Formular steht direkt auf der Seite
- `/imprint`, `/privacy` – Impressum, Datenschutz
- `/sitemap.xml`, `/robots.txt` – für Suchmaschinen

## Rollen und Nutzerbereich

Zwei Rollen: **Admin** pflegt die Website (Administration: Inhalte, Nutzer, Einladungen, Portalkonfiguration), **Mitglied** sieht nur das eigene Profil. Alle Routen der Administration sind mit `@admin_required` geschützt; Mitglieder bekommen dort 403. Login unter `/login` mit E-Mail-Adresse (Mitglieder) oder Nutzername (Admin); danach landen Admins in der Administration, Mitglieder unter `/account/profile`.

- **Zugang nur per Einladung:** Unter Administration → Einladungen verschickt der Admin einen Link (14 Tage gültig, einmal nutzbar). Darüber legt das Mitglied Konto, Pflichtfelder und Passwort an. Einladungen und „Passwort vergessen“ brauchen den Mailversand, der unter Administration → Portalkonfiguration eingerichtet und per Testmail geprüft wird.
- **Profilfoto als Schalter:** Erst mit Foto erscheint ein Profil im Community-Bereich; Foto entfernen blendet es wieder aus. Fotos werden quadratisch auf 600 × 600 px zugeschnitten, EXIF-Daten entfernt, und als WebP in `data/uploads/avatars/` gespeichert.
- **Nutzer direkt anlegen:** Alternativ zur Einladung legt der Admin unter Administration → Nutzer → „Nutzer anlegen“ ein Konto mit Rolle und Profil an – entweder mit selbst festgelegtem Startpasswort oder mit einem Link zum Passwortsetzen per Mail (14 Tage gültig).
- **Mitglieder** ändern unter `/account/...` Profil, Foto und Passwort und können ihr Konto löschen. **Admins** sehen unter Administration → Nutzer eine nach jeder Spalte sortierbare Tabelle (Klick auf die Spaltenüberschrift, Name nach vollem Namen) mit Textfilter (jedes Wort muss in der Zeile vorkommen); ein Klick auf eine Zeile öffnet das Konto und können jedes Konto bearbeiten; im Community-Modal und auf der Detailseite führt ein Stift unten rechts direkt dorthin. Bearbeitbar sind: Login-E-Mail, Rolle, Sperre, Profil, neues Passwort setzen oder per Mail einen Link schicken, Konto löschen. Das eigene Konto lässt sich nicht sperren, herabstufen oder löschen; Konten, die Beiträge, Sektionen oder Termine verfasst haben, nur sperren.
- **Sicherheit:** CSRF-Schutz für alle Formulare (Flask-WTF; jedes POST-Formular braucht `<input type="hidden" name="csrf_token" value="{{ csrf_token() }}">`), Logout nur per POST, Rate-Limit für Login, Einladung und Passwort-Links (Flask-Limiter, im Arbeitsspeicher – passend zu einem gunicorn-Worker), Passwort-Richtlinie (Mindestlänge frei wählbar, Standard 10, optional Klein-/Großbuchstabe, Ziffer, Sonderzeichen) einstellbar in der Portalkonfiguration und gültig für jedes neu gesetzte Passwort, Sitzungs-Cookie in Produktion nur über HTTPS.

## Administration

Login unter `/login`, danach `/dashboard`. Die Administration hat oben die Reiter Inhalte, Dateien, Einreichungen, Nutzer, Einladungen, Portalkonfiguration und Bedienungsanleitung. Unter Dateien liegen PDFs und Bilder für Beitragstexte (`data/uploads/files/`); ein Bild steht im Text als eigene Zeile `[[bild: name.webp | Bildunterschrift]]`. Unter Inhalte gibt es drei Reiter – Beiträge, Termine und Sektionen –, jeweils mit eigenem Button zum Hinzufügen; Export und Import stehen daneben. Der zuletzt gewählte Reiter wird gemerkt und lässt sich auch direkt verlinken (`/dashboard#articles`, `#events`, `#sections`). Ein Klick auf eine Kachel öffnet ein Schnellbearbeitungs-Modal für die Platzierung auf den öffentlichen Seiten.

Begriffe: Beiträge, Termine und Sektionen entsprechen im Code den Modellen `Article`, `Event` und `Section` und in den CSV-Dateien `articles.csv`, `events.csv` und `sections.csv`. In Code-Kommentaren heißen Beiträge „Beitragkarten“.

Terminkategorien: Webinar, Probe Spielraum, Spiele Coach Zertifizierung, Spiele Event. Jede Kategorie hat in der Anzeige eines Termins ein dezentes Hintergrund-Icon. Beim Anlegen eines Termins wird der Titel mit der Kategorie vorbelegt, sofern noch kein eigener Titel eingetragen ist.

## ActiveCampaign-Formulare

Sechs AC-Formulare sind als Bootstrap-Modals in `base.html` eingebunden und von jeder Seite aus aufrufbar: Spielraum (Formular 16), Spiele Coach (8), Spiele Event (11), Newsletter (14), Webinar (22) und Inhouse Qualifizierung (24). Titel und Einleitung kommen aus dem Formular in ActiveCampaign. Der Button „Platz sichern" bei einem Termin öffnet je nach Kategorie das passende Formular. Für Kategorien ohne eigenes Formular springt er zum Kontaktbereich.

`templates/alle_ac_formulare.html` ist eine Sammelseite ohne Route, die direkt als Datei im Browser geöffnet wird. Sie bindet CSS und JS deshalb mit relativen Pfaden statt mit `url_for()` ein.

## CSV-Import und -Export

Beiträge, Termine, Sektionen und Nutzer mit Profil lassen sich als CSV-Dateien exportieren und wieder importieren, etwa um Inhalte vor einem Neuaufbau der Datenbank zu sichern oder zwischen Entwicklung und Produktion zu übertragen. Die Logik steckt in `cms/csv_transfer.py`.

Ein Export-/Importordner enthält `articles.csv`, `sections.csv`, `events.csv` und `users.csv` sowie alle Bilder und Profilfotos, auf die die Spalten `image_filename` bzw. `photo_filename` verweisen. Der Export legt sie in dieselben Unterordner wie `data/uploads`: `articles/`, `sections/`, `avatars/` und `files/` (Bereich „Dateien“); in den Spalten steht der Name mit Unterordner. Beim Import dürfen Bilder auch direkt neben den CSV-Dateien liegen, dann steht dort nur der Dateiname. Format wie in flask-crm: Semikolon als Trennzeichen, UTF-8 (mit BOM, damit Excel Umlaute korrekt zeigt). Ja/Nein-Felder als `1`/`0`, Datum und Uhrzeit in deutscher Ortszeit als `JJJJ-MM-TT HH:MM`.

In der Administration:

- **Export** zeigt zuerst eine Rückfrage mit der Anzahl der Beiträge, Termine, Sektionen und Nutzer und lädt nach Bestätigung ein ZIP mit allen vier CSV-Dateien, den Bildern und den Profilfotos herunter. Das ZIP enthält personenbezogene Daten und die Passwort-Hashes – sicher aufbewahren. Fehlt ein Bild in `data/uploads`, steht das in `export_hinweise.txt` im ZIP.
- **Import** öffnet ein Fenster, in dem ein ganzer Ordner (CSV-Dateien und Bilder) oder ein Export-ZIP ausgewählt wird. Schlägt der Import fehl, öffnet sich das Fenster erneut mit den Fehlermeldungen. Uploads sind auf insgesamt 16 MB begrenzt.

Auf der Kommandozeile (ohne Größenbegrenzung):

```bash
$ docker compose exec web python -m cms.csv_transfer export export-ordner
$ docker compose exec web python -m cms.csv_transfer import export-ordner [--user admin]
```

Regeln beim Import:

- Beiträge, Sektionen und Termine werden immer neu angelegt, bestehende bleiben unverändert. Ein wiederholter Import erzeugt bei Sektionen und Terminen Duplikate; bei Beiträgen scheitert er an den schon vorhandenen Slugs. Die Spalte `id` dient nur zur Orientierung und wird ignoriert.
- Alles oder nichts: Enthält eine Zeile einen Fehler, wird nichts gespeichert; die Fehlermeldungen nennen Datei und Zeile.
- Pflichtspalten: `title` und `body` bei Beiträgen und Sektionen; `title`, `category`, `starts_at`, `ends_at` und `location` bei Terminen. Alle übrigen Spalten dürfen fehlen. Fehlt eine der drei Dateien, wird sie übersprungen.
- `category` ist einer der internen Werte `webinar`, `inhouse`, `certification`, `trial`.
- Reihenfolgenummern von Beiträgen werden in 10er-Schritten neu vergeben (10, 20, 30, …), damit dazwischen Platz für spätere Beiträge bleibt. Die Reihenfolge folgt der `order_number` in der CSV (bei Gleichstand der Zeilenreihenfolge); importierte Beiträge werden hinter die vorhandenen gestellt.
- Höchstens ein Beitrag darf `is_banner = 1` haben, und nur wenn noch kein Banner existiert; nur bei veröffentlichten Beiträgen.
- Beiträge: `status` (`draft`, `submitted`, `rejected`, `published`; leer = `published`), `submitted_at` und `published_at` wie im Modell. `author` ist der Nutzername der Verfasserin; das Konto muss existieren oder in derselben `users.csv` stehen. Leer = importierende Person. Der Export enthält Beiträge in jedem Zustand; die Korrespondenz wird nicht übertragen. `slug`: leer = aus dem Titel erzeugen; ungültige, in der Datei doppelte oder schon vorhandene Slugs sind ein Fehler.
- Dateien: `files/` wird in den Bereich „Dateien“ kopiert; gleiche Datei unter gleichem Namen wird übersprungen, eine andere Datei unter vorhandenem Namen ist ein Fehler.
- Sektionen werden über `slot_index_*`/`slot_position_*` in die Slots eingereiht. Sektionen, die schon im selben Slot stehen, bleiben davor.
- Texte werden bereinigt: Im Inhalt (`body`) werden `<p>`, `<br>`, `<div>`, Überschriften und Listen durch Zeilenumbrüche ersetzt (Listenpunkte als „•“), alle übrigen Tags entfernt. Erhalten bleiben nur Fett (`<strong>`), Kursiv (`<em>`) und Links (`<a href>`). Titel, Untertitel, Kicker, Beschreibung und Ort werden zu reinem Text. Das `##` für den Anreißer steht danach in einer eigenen Zeile.
- Bilder werden nach `data/uploads/articles/` bzw. `data/uploads/sections/` übernommen und nach dem Titel neu benannt. Bei Beiträgen steuert die Spalte `image_fit` (`auto` bzw. leer, `cover`, `contain`, `blur`) die Darstellung wie im Formular; Bei Sektionen schneidet die optionale Spalte `image_orientation` (`landscape` oder `portrait`) das Bild wie beim Upload in der Administration zu; leer lassen, um es unverändert zu übernehmen (so beim Export). Bei Beiträgen wird `image_orientation` ignoriert.
- Autor der importierten Einträge ist der angemeldete Nutzer (Kommandozeile: `--user`, Standard `admin`), bei Beiträgen nur, wenn `author` leer ist.
- Nutzer (`users.csv`, eine Zeile je Konto mit Profil): Pflichtspalten `username` und `email` (Mitglieder brauchen eine E-Mail-Adresse). Neue Konten werden mit `role`, `is_active` und `password_hash` (bcrypt) aus der CSV angelegt, die Passwörter gelten also weiter; ist `password_hash` leer, setzt die Person ihr Passwort über „Passwort vergessen“. Gibt es ein Konto mit gleichem Nutzernamen oder gleicher E-Mail-Adresse schon (z. B. `admin` nach `init_db.py`), bleiben Rolle, Sperre und Passwort unverändert und nur das Profil wird übernommen. Profilspalten sind optional; wenn ausgefüllt, sind `first_name`, `last_name` und `city` Pflicht. `functions` = Schlüssel mit Komma getrennt (`coach,smeo_staff`), `*_visibility` = `public` oder `members`. Profilfotos werden wie beim Upload quadratisch zugeschnitten und nach `data/uploads/avatars/` übernommen. Ein wiederholter Import legt keine doppelten Konten an.

## equipe-pq

Der Ordner `equipe-pq/` enthält eine eigenständige statische Seite für equipe-pq.playfulfuture.de. Sie wird nicht von Flask, sondern direkt von Nginx ausgeliefert. Einrichtung, Rechte und HTTPS sind als Kommentar in `nginx/equipe-pq.playfulfuture.de.conf` beschrieben. Nginx gibt nur diesen Unterordner frei, der Rest des Repositorys bleibt unerreichbar.

## mensch-pflege

Der Ordner `mensch-pflege/` enthält die statische Landingpage für MENSCH PFLEGE!, ein Modellvorhaben der BARMER und der SMEO GmbH in der stationären Pflege (Laufzeit Oktober 2024 bis September 2027). Die Seite ist ursprünglich eine Kopie von `equipe-pq/`, hat inzwischen aber eigene Inhalte, ein eigenes Logo-Set und eine eigene `custom.css`. Wie equipe-pq wird sie nicht von Flask, sondern direkt von Nginx ausgeliefert; Einrichtung, Rechte und HTTPS stehen als Kommentar in `nginx/mensch-pflege.playfulfuture.de.conf`. Nginx gibt nur diesen Unterordner frei.

- Seiten: `index.html` (One-Pager), `impressum.html`, `datenschutz.html`. Navbar und Footer sind in allen drei Dateien gleich und müssen bei Änderungen in allen drei nachgezogen werden.
- Navbar: SMEO-Logo links, rundes MENSCH-PFLEGE!-Logo mittig (ragt etwa zu einem Drittel über den unteren Rand), BARMER-Logo rechts.
- Sektionen der Startseite: Hero (Überschrift „MENSCH PFLEGE!“, Fotos, Zitat Christine Witte/BARMER, Kontakt-Button an mensch.pflege@smeo-now.de), „Feedback aus den Einrichtungen“ (Kicker „Die 3 Häuser der stationären Pflege“; je Haus eine Karte mit Träger und Ort, ein Klick öffnet ein Modal mit Zitaten von Einrichtungsleitungen und Qualitätsbeauftragten), „Die Intervention“, „Eindrücke der BGM-Expertinnen“, „Die Evaluation“, „Kooperationspartnerinnen“. Jede Sektion hat darüber einen HTML-Kommentar mit Name und Aufbau.
- Bilder: Eingebunden werden nur verkleinerte Webfassungen (`*-web.jpg`, `*-web.webp`, bereinigte SVGs wie `hand-in-hand.svg`, `mp-schriftzug-claim.svg`). Große Originale (Fotos, PNGs, Inkscape-SVGs) werden nicht committet, da alles im Ordner öffentlich abrufbar ist.
- CSS-Klassen für Fotos richten sich nach dem Format: `hero-photo-portrait` (Hochformat) und `hero-photo-landscape` (Querformat); freigestellte Figuren nutzen `hero-figure`.
- Barrierefreiheit: geprüft nach WCAG 2.2 AA mit axe-core (keine Verstöße). Skip-Link, `<main>` auf allen Seiten, sichtbarer Tastaturfokus, Kontraste ≥ 4,5:1, Ankündigung neuer Fenster, `prefers-reduced-motion`. Bei Änderungen erhalten.
- Kein Build-Schritt: Bootstrap 5 und Bootstrap Icons kommen per CDN, Änderungen an HTML/CSS sind sofort wirksam.

## Datensicherung und Grenzen

Regelmäßig sichern: den Datenbank-Dump (siehe oben) und den Ordner `data/uploads`. Der Dump enthält nur die Dateinamen der Bilder, nicht die Bilder selbst. Der CSV-Export enthält Inhalte, Bilder, Nutzer, Profile und Profilfotos, aber keine Einladungen und keine Portalkonfiguration (SMTP-Daten, Passwort-Richtlinie) und ersetzt daher kein vollständiges Backup.

Vor einem öffentlichen Betrieb zu beachten:

- Das Standardpasswort `pw` aus `init_db.py` vor dem Livegang ändern.
- Prüfen, dass in der `.env` eigene Werte für `POSTGRES_PASSWORD` und `SECRET_KEY` stehen, nicht die Platzhalter.
- Die Datenschutzerklärung muss den Community-Bereich (Profile, Fotos, Einladungsmails) beschreiben.
- TLS übernimmt der vorgeschaltete Webserver; die App selbst spricht nur HTTP.

## Prüfung

### Tests

Automatisierte Tests (pytest) liegen in `tests/`, eine Datei je Bereich. Sie laufen im `web`-Container gegen eine temporäre SQLite-Datenbank und einen temporären Upload-Ordner; die Postgres-Datenbank und `data/uploads` bleiben unberührt, Mails werden nicht verschickt.

```bash
$ docker compose up -d --build                  # einmalig: Entwicklungs-Image mit pytest bauen
$ docker compose exec web pytest -q             # alle Tests
$ docker compose exec web pytest tests/test_events.py -x   # eine Datei, beim ersten Fehler anhalten
$ docker compose exec web pytest --cov          # mit Testabdeckung
```

Die Testabdeckung erscheint im Terminal (Spalte „Missing“ = nicht ausgeführte Zeilen) und als HTML-Bericht in `htmlcov/index.html`. Einstellungen in `.coveragerc` (mit Zweigabdeckung), pytest-Einstellungen in `pytest.ini`. pytest und pytest-cov stehen in `requirements-dev.txt` und werden nur in das Entwicklungs-Image installiert (`INSTALL_DEV=1` in `docker-compose.override.yml`), nicht in das Produktions-Image.

### Weitere Prüfungen

```bash
$ docker compose exec web python -c "from jinja2 import Environment; import glob; [Environment().parse(open(f).read()) for f in glob.glob('templates/**/*.html', recursive=True)]"
$ docker compose exec web python -m cms.lexicon_data
```

Anschließend die geänderten Seiten im Browser unter http://127.0.0.1:5001 ansehen, auch in schmaler Fensterbreite für die Mobilansicht.
