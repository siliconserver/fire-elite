<p align="center">
  <img src="app/static/logo.png" width="180" height="180" alt="Fire-Elite-Logo">
</p>

<h1 align="center">Fire Elite</h1>

<p align="center">
  <strong>Dein persönliches Einsatzbuch für die Feuerwehr.</strong><br>
  Einsätze, Übungen, Personalakte und Atemschutzpass an einem Ort, mit Statistiken, die sich von allein rechnen.<br>
  Selbst gehostet, im Browser am PC wie am Handy, Open Source.
</p>

<p align="center">
  <a href="https://github.com/siliconserver/fire-elite/releases/latest"><strong>Neueste Version</strong></a> ·
  <a href="#auf-dem-eigenen-server-starten">Installation</a> ·
  <a href="docs/index.md">Dokumentation</a> ·
  <a href="CHANGELOG.md">Changelog</a> ·
  <a href="https://github.com/siliconserver/fire-elite/issues">Wünsche &amp; Fehler</a> ·
  <a href="#wer-steckt-hinter-fire-elite">Über mich</a>
</p>

<p align="center"><sub><b>F</b>euerwehr <b>E</b>insatz-<b>L</b>ogbuch für <b>I</b>ndividuelle <b>T</b>ätigkeits- und <b>E</b>rfassung</sub></p>

![Dashboard von Fire Elite mit Einsatzzeit, Einsatzarten, Funktionen und Fahrzeugen](bilder/dashboard.webp)

## Warum Fire Elite?

Den Einsatzbericht schreibt die Wehr, aber deine eigene Bilanz führt niemand für dich. Wie oft wurdest du dieses Jahr alarmiert? Wie viele Stunden warst du im Einsatz und bei Übungen? Wann warst du zuletzt unter Atemschutz, und wann läuft die G26 ab? Fire Elite beantwortet das auf einen Blick: Du trägst Einsätze und Übungen ein, pflegst Personalakte und Atemschutzpass, und die Auswertungen kommen von allein. Fire Elite läuft im Browser, am PC wie am Handy, lässt sich als App auf den Startbildschirm legen und läuft auf deinem eigenen Server. Die Daten bleiben bei dir.

## Funktionen

| | |
|---|---|
| **Einsätze erfassen** | Nummer, Beginn und Ende, Ort und Adresse, Einsatzart (TH, Brand, Dienstleistung, Gefahrstoffe), Funktion (TM, AGT, MA, FEZ, GF, EL), Fahrzeug, Stichwort, Atemschutz (PA, Filter, CSA) und Bemerkungen. Wer nicht eingesetzt war, wird als „In Bereitstellung“ geführt. Wird eine vergebene Nummer nachgetragen, rücken alle folgenden automatisch eins weiter. |
| **Dashboard & Statistiken** | Einsatzzeit gesamt und im Schnitt, Einsatzarten, Funktionen, Fahrzeuge, Orte und Stichworte. Dazu Wochentage, Monate, Uhrzeiten, ein Kalender der Einsatztage, Einsatzdauer, Nacht- und Wochenendanteil, längste Serie und Pause. Der Zeitraum ist frei wählbar. |
| **Übungen** | Eigene Liste mit Thema, Art, Dauer und Fotos. Dienststunden für Einsätze, Übungen und gesamt, AGT-Übungen zählen im Atemschutzpass. |
| **Jahresrückblick** | Seite und PDF je Jahr mit Vergleich zum Vorjahr, kommt im Januar automatisch per Telegram, Signal oder E-Mail. |
| **Einsatzkarte** | Adresse über OpenStreetMap suchen, Stecknadel verschieben, Karte im Einsatzdetail und im PDF. Das Menü „Karte“ zeigt alle Einsätze auf einen Blick. |
| **Personalakte** | Foto, Lehrgänge und G26-Bescheinigungen mit Nachweis als Foto oder PDF, Führerscheine mit Ablauf-Erinnerung, Beförderungen, Funktionen und Ehrungen. Dienstgrade, Funktionen und Ehrenzeichen für alle 16 Bundesländer vorbelegt. |
| **Atemschutzpass** | Tauglichkeit als Ampel aus Lehrgang, G26, Belastungsübung, UVV und Einsatz oder Übung. Realeinsätze kommen automatisch aus den Einsätzen, Erinnerungen vor Ablauf, Export als PDF. |
| **Erinnerungsbilder** | Beliebig viele Fotos pro Einsatz und Übung, unverändert gespeichert und nur nach Anmeldung sichtbar. |
| **Wochenreport & Benachrichtigungen** | Wöchentliche Zusammenfassung per E-Mail, Telegram oder Signal. Tag, Uhrzeit und Text stellst du selbst ein. |
| **Suchen & Filtern** | Einsätze und Übungen nach Ort, Stichwort, Bemerkung, Fahrzeug oder Nummer durchsuchen, nach Jahr, Art, Funktion und Atemschutz filtern. |
| **Export & Import** | Statistiken, Dashboard, Listen und einzelne Einsätze als PDF, Einsätze und Übungen als CSV, alles zusammen mit Bildern und Nachweisen als ZIP. Bestehende Einsätze per CSV übernehmen. |
| **Designs** | Vier Designs (Standard, Leitstelle, Einsatzbuch, Signal), jeweils hell oder dunkel und mit eigener Akzentfarbe. |
| **Mandanten** | Mehrere Personen auf einem Server, jede mit eigenen Einsätzen, Fahrzeugen, Einstellungen, Benutzern und Bildern. Der Elite-Admin verwaltet Mandanten und Backups, sieht aber keine Daten der Mandanten. |
| **Benutzer & Sicherheit** | Admins und Viewer je Mandant, Zwei-Faktor-Anmeldung mit einer Authenticator-App (Google Authenticator, Authy …), Sperre nach Fehlversuchen und Schutz gegen fremde Formulare. |
| **Backups** | Tägliche Sicherung von Datenbank und Bildern, dazu manuelle Sicherung, Download und Wiederherstellung in der Weboberfläche. |
| **Updates** | „Über Elite“ zeigt alle Versionen mit Commits und meldet, wenn eine neuere Version auf GitHub liegt. |

Hell- und Dunkelmodus, eine eigene Akzentfarbe je Benutzer und die Installation als App auf dem Handy sind selbstverständlich.

<p align="center">
  <img src="bilder/statistiken-dunkel.webp" width="49%" alt="Statistiken in dunkler Darstellung mit Dienststunden je Monat">
  <img src="bilder/jahresrueckblick-dunkel.webp" width="49%" alt="Jahresrückblick 2026 mit Einsätzen, Übungen und Nachtalarmen">
</p>
<p align="center">
  <img src="bilder/einsaetze.webp" width="49%" alt="Einsatzliste mit Nummer, Zeit, Ort, Art, Funktion und Fahrzeug">
  <img src="bilder/uebungen-dunkel.webp" width="49%" alt="Liste der Übungen in dunkler Darstellung">
</p>
<p align="center">
  <img src="bilder/personalakte.webp" width="49%" alt="Personalakte mit Lehrgängen, Führerscheinen und Laufbahn">
  <img src="bilder/atemschutzpass.webp" width="49%" alt="Atemschutzpass mit Ampel für Lehrgang, G26, Belastungsübung und UVV">
</p>
<p align="center">
  <img src="bilder/handy-dashboard.webp" width="24%" alt="Dashboard auf dem Handy">
  <img src="bilder/handy-atemschutz.webp" width="24%" alt="Atemschutzpass auf dem Handy">
</p>

<p align="center"><sub>Alle Screenshots zeigen erfundene Demodaten.</sub></p>

## Dokumentation

Die ausführliche Anleitung liegt in [`docs/`](docs/index.md) und ist in jeder Installation unter `/docs` erreichbar. Unten auf jeder Seite der App führt „Hilfe zu dieser Seite“ direkt zum passenden Abschnitt.

- [Benutzer](docs/benutzer/index.md): Einsätze, Übungen, Statistiken, Personalakte, Atemschutzpass und Profil
- [Elite-Admin](docs/elite-admin/index.md): Mandanten, E-Mail-Server, Backups, Impressum und Datenschutz
- [Server-Betrieb](docs/sysadmin/index.md): Installation, `.env`, Reverse-Proxy, Updates, Daten, Telegram und Signal

## Auf dem eigenen Server starten

Du brauchst einen Server (oder Raspberry Pi, NAS …) mit
[Docker](https://docs.docker.com/engine/install/) und Docker Compose.

1. **Herunterladen**: Die aktuelle Version unter
   [Releases](https://github.com/siliconserver/fire-elite/releases/latest) als ZIP
   oder tar.gz laden und auf dem Server entpacken. Gebraucht werden daraus nur
   `docker-compose.yml` und `.env.example`.

2. **Einstellungen anlegen**:
   ```bash
   cp .env.example .env
   ```
   In der `.env` mindestens diese Werte ändern:
   - `POSTGRES_PASSWORD` (und dasselbe Passwort in `DATABASE_URL`). Als Host in
     `DATABASE_URL` steht `fire-elite-db`. Bitte so lassen und nicht `db` nehmen: Hängt
     der Stack in einem Netz mit anderen Stacks, kann `db` auf deren Datenbank zeigen.
   - `SECRET_KEY`: ein langer Zufallswert, z. B. aus `openssl rand -hex 32`
   - `ADMIN_USERNAME` / `ADMIN_PASSWORD`: dein Login (Admin des ersten Mandanten)
   - `ELITE_ADMIN_USERNAME` / `ELITE_ADMIN_PASSWORD`: Login für die Verwaltung von Mandanten und Backups
   - `SMTP_*` und `ADMIN_EMAIL`, falls du Mails willst (den SMTP-Server kann der Elite-Admin
     seit 1.21 auch in der Oberfläche unter „E-Mail“ eintragen, das hat dann Vorrang)
   - `TELEGRAM_BOT_TOKEN` bzw. `SIGNAL_*`, falls du den Report per Messenger willst
     (siehe [Benachrichtigungen per Telegram, Signal und E-Mail](#benachrichtigungen-per-telegram-signal-und-e-mail))

3. **Starten**:
   ```bash
   docker compose pull
   docker compose up -d
   ```

4. **Öffnen**: Im Browser `http://<server>:8086` aufrufen und mit dem Admin-Login
   aus der `.env` anmelden. Der Admin wird beim ersten Start automatisch angelegt.

### Aktualisieren

Im Ordner mit der `docker-compose.yml`:

```bash
docker compose pull && docker compose up -d
```

Standardmäßig läuft immer die neueste Version. Wer bei einer festen Version
bleiben will, trägt sie in der `.env` bei `ELITE_TAG` ein (z. B. `ELITE_TAG=1.4`).
Was sich in einer Version geändert hat, steht im [Changelog](CHANGELOG.md) und in
der App unter „Über Elite“.

### Wo liegen meine Daten?

Alles liegt im Ordner `data/` neben der `docker-compose.yml`:

```
data/
  postgres/   # die Datenbank
  backups/    # tägliche und manuelle Backups (.tar mit Datenbank und Bildern)
  pictures/   # Erinnerungsbilder, je Mandant unter mandant-<id>/Jahr/Monat/Tag/Nummer-Stichwort
  signal/     # nur bei Signal: das verknüpfte Signal-Konto
```

Für einen Umzug auf einen anderen Server kopierst du den ganzen Ordner
(inklusive `data/` und `.env`) und startest dort mit `docker compose up -d`.

## Benachrichtigungen per Telegram, Signal und E-Mail

Zusätzlich zur E-Mail an den Admin kann jede Person Wochenreport, Erinnerungen und
Jahresrückblick per Telegram, Signal oder E-Mail bekommen. Alle drei sind kostenlos;
für E-Mail braucht es nur einen SMTP-Server (beim Elite-Admin unter „E-Mail“ oder in der `.env`). Ein Kanal, für den in der
`.env` nichts eingetragen ist, ist ausgeschaltet und erscheint im Profil
ausgegraut. Nach jeder Änderung an der `.env`: `docker compose up -d`.

Jede Person schaltet die Kanäle selbst im **Profil** unter „Benachrichtigungen“
ein und kann dort mit „Wochenreport testweise an mich schicken“ prüfen, ob es
klappt. Die Handynummer kann auch ein Admin unter **Einstellungen →
Benutzerverwaltung** eintragen. Nummern dürfen mit `0` (Deutschland, andere
Länder über `DEFAULT_COUNTRY_CODE`), `0049` oder `+49` eingegeben werden.

### Telegram

1. In Telegram den [@BotFather](https://t.me/BotFather) öffnen, `/newbot`
   schicken und Namen und Benutzernamen für den Bot vergeben (z. B. `MeineWacheEliteBot`).
2. Den Token, den der BotFather schickt, in die `.env` eintragen:
   ```
   TELEGRAM_BOT_TOKEN=123456789:ABC...
   ```
3. Jede Person öffnet im Profil den Link „Bot in Telegram öffnen“, tippt dort
   auf „Start“ und klickt danach in Elite auf „Telegram verbinden“.
   Ein Bot kann niemanden über die Handynummer anschreiben, deshalb ist dieser
   Schritt nötig. Die „Start“-Nachricht muss innerhalb von 24 Stunden verbunden werden.

### Signal

Signal hat keine offizielle Schnittstelle. Elite nutzt dafür den Container
[signal-cli-rest-api](https://github.com/bbernhard/signal-cli-rest-api), der in
der `docker-compose.yml` schon vorbereitet ist und nur bei Bedarf startet.

1. Datenordner anlegen und dem Container-Benutzer (uid 1000) geben, dann den
   Signal-Container starten:
   ```bash
   mkdir -p data/signal && sudo chown -R 1000:1000 data/signal
   docker compose --profile signal up -d
   ```
   Ohne diesen Schritt legt Docker den Ordner als root an und der Container startet
   ständig neu (siehe [Fehlersuche](#fehlersuche-signal)).
2. Ein Signal-Konto als Absender verknüpfen: Auf dem Server
   `http://localhost:8087/v1/qrcodelink?device_name=fire-elite` im Browser öffnen
   (oder per SSH-Tunnel, der Port ist nur lokal erreichbar) und den QR-Code in
   der Signal-App unter **Einstellungen → Verknüpfte Geräte** scannen.
   Die Nachrichten kommen dann von dieser Nummer. Am besten bekommt Elite eine
   eigene Nummer (Zweithandy oder Zweit-SIM). Verknüpfst du deine eigene Nummer,
   landen Nachrichten an dich selbst nur in „Notiz an mich“, und zwar **ohne
   Push-Benachrichtigung**; alle anderen bekommen sie ganz normal.
3. In der `.env` eintragen und neu starten:
   ```
   SIGNAL_API_URL=http://signal:8080
   SIGNAL_NUMBER=+491701234567
   ```
   ```bash
   docker compose --profile signal up -d
   ```
   Das `--profile signal` muss ab jetzt auch beim Aktualisieren mit angegeben werden.
4. Jede Person trägt im Profil ihre Handynummer ein und hakt „Wochenreport per Signal“ an.

<a id="fehlersuche-signal"></a>
#### Fehlersuche: Signal-Container startet ständig neu

Symptom: `http://localhost:8087/...` antwortet mit „Connection reset“ (z. B. `curl: (56) Recv failure: Connection reset by peer`),
`docker compose ps` zeigt den Dienst `signal` als „Restarting“ und `docker compose logs signal`
enthält `Couldn't persist jsonrpc2.yaml` mit `permission denied`.

Ursache: Fehlt `data/signal` beim ersten Start, legt Docker den Ordner als `root` an. Der
Container läuft aber als Benutzer mit der uid 1000 und darf dort nichts schreiben.

Lösung:
```bash
mkdir -p data/signal && sudo chown -R 1000:1000 data/signal
docker compose --profile signal restart signal
```
Danach den QR-Code-Link aus Schritt 2 erneut öffnen.

#### Fehlersuche: „Name or service not known“

`app` und `signal` hängen nicht im selben Docker-Netz. Prüfen mit
`docker compose --profile signal exec app getent hosts signal`; kommt keine IP zurück, `signal`
zusätzlich in das Netz der App hängen (z. B. `networks: [default, proxy]`). Details in der
[Server-Doku](docs/sysadmin/benachrichtigungen.md#name-or-service-not-known-beim-versand).

#### Fehlersuche: HTTP 429 mit `challenge_tokens`

Signal verlangt ein Captcha. Token aus der Fehlermeldung kopieren, auf
<https://signalcaptchas.org/challenge/generate.html> das Captcha lösen, den Link hinter
„Open Signal“ kopieren und im Projektordner `./scripts/signal-captcha.sh` aufrufen. Das Skript
fragt beides ab und nimmt die Nummer aus der `.env`. Kommt weiter HTTP 428, am Handy mit dieser
Nummer in Signal eine Nachricht senden und die dort angezeigte Verifizierung lösen, oder bis zu
24 Stunden warten.

Weitere Kanäle lassen sich im Code in `app/notifier.py` ergänzen (eine Klasse je Kanal).

## CSV-Import

Über den Menüpunkt **CSV-Import** lädst du eine CSV-Datei hoch. Die erste Zeile muss
genau so lauten:

```
nummer,start,ende,ort,art,funktion,eingesetzt,alarmierung,bemerkungen,einsatzmittel,angeschnauft,agt
```

- `start` / `ende` mit Zeitzone, z. B. `2021-05-22 13:05:00+02`
- `eingesetzt` / `angeschnauft`: `true` oder `false` (`angeschnauft` darf leer sein)
- Fahrzeuge, die es noch nicht gibt, werden automatisch angelegt.
- Bei einem Fehler wird nichts importiert, und du siehst, in welcher Zeile das
  Problem liegt. Auch schon vorhandene Einsatznummern brechen den Import ab.

## Entwicklung und Tests

Die Tests laufen mit pytest gegen ein echtes PostgreSQL und bei jedem Pull Request
automatisch auf GitHub. Lokal:

```bash
pip install -r requirements-dev.txt
# Benutzer mit dem Recht CREATEDB; die Datenbank fe_test wird bei jedem Lauf neu angelegt
export TEST_DATABASE_URL=postgresql://fe:fe@localhost:5432/fe_test
pytest
```

Änderungen am Datenbankschema kommen als Alembic-Revision, siehe
[app/migrations/README.md](app/migrations/README.md). Updates der Abhängigkeiten schlägt
Dependabot wöchentlich als Pull Request vor.

## Wer steckt hinter Fire Elite?

<img src="bilder/christian.webp" width="140" align="right" alt="Porträt von Christian">

Ich bin Christian und seit acht Jahren aktiv in der Freiwilligen Feuerwehr. Dort bin ich unter anderem Truppführer, Web- und Postmaster, Ansprechpartner für den Atemschutz und Teil der Leitung der Facheinheit Drohne.

Beruflich bin ich IT-Führungskraft bei einem großen E-Mail- und Nachrichtenanbieter und blicke auf fast 20 Jahre Erfahrung in IT-Security und IT-Operations zurück. Dazu gehört der Betrieb von Systemen, die der BSI-KritisV unterliegen und nach ISO/IEC 27001 auditiert und zertifiziert sind. Hochverfügbarkeit, Datensouveränität, Linux, Docker und Kubernetes sowie Automatisierung mit Puppet, Ansible und Terraform sind mein tägliches Brot.

Fire Elite hat eine längere Vorgeschichte. Als ich meinen Melder bekam und die ersten Einsätze gefahren war, wollte ich wissen, was da eigentlich zusammenkommt: wie oft, wie lange, zu welcher Uhrzeit und in welcher Funktion. Angefangen hat das ganz banal mit einer Tabelle in einer Tabellenkalkulation.

Schnell wollte ich mehr, also zog alles in eine MariaDB mit Grafana für die Dashboards. Auch die MariaDB stieß bald an ihre Grenzen, deshalb bin ich auf PostgreSQL umgestiegen. Vor allem das Rechnen mit Zeiten ist dort viel einfacher: Zeitstempel mit Zeitzone, Intervalle als eigener Datentyp, `date_trunc` und `generate_series` für Auswertungen je Tag, Woche oder Monat, und die Umstellung auf Sommerzeit bringt keine Einsatzdauer mehr durcheinander. Mit Window Functions lassen sich außerdem Serien und Pausen zwischen Einsätzen direkt in SQL ausrechnen.

Richtig rund war das aber nicht. Neue Einsätze kamen über selbst geschriebene Shellskripte in die Datenbank, die Dashboards musste ich immer wieder von Hand anpassen, und jede neue Auswertung war Bastelei. Veröffentlicht habe ich diesen Stand trotzdem, als [einsatzstatistik](https://github.com/siliconserver/einsatzstatistik) hier auf GitHub.

2026 habe ich einen neuen Anlauf genommen. PostgreSQL ist geblieben, weil sie für diesen Zweck immer noch meine Go-to-Datenbank ist. Reporting und Dashboards mit Grafana und das Pflegen per Skript waren mir aber zu umständlich. Also habe ich etwas Eigenes auf die Beine gestellt: Python mit FastAPI, HTML und CSS, und das Ganze natürlich als Docker-Container, wir leben schließlich im Jahr 2026. Und wie schon beim Vorgänger gilt der Open-Source-Gedanke.

Deshalb baue ich Fire Elite so, wie ich es als Feuerwehrmann selbst brauche:

- **Aus der Praxis, von Nerds für Nerds :)** Jede Funktion ist entstanden, weil ich sie nach einem Einsatz oder einer Übung selbst vermisst habe.
- **Feuerwehrtauglich:** intuitiv und einfach, ob am PC nach dem Einsatz oder am Handy im Gerätehaus.
- **Erweiterbar:** Stellt mir gerne Feature-Wünsche [hier auf GitHub](https://github.com/siliconserver/fire-elite/issues) ein, ich höre zu.
- **Datenschutz ohne Wenn und Aber:** selbst gehostet, Zwei-Faktor-Anmeldung und ein modernes Framework. Deine Daten liegen bei dir und nicht in irgendeiner Cloud.

## Lizenz

MIT-Lizenz, siehe [LICENSE](LICENSE).
