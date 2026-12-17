# Konfiguration (.env)

Alle Einstellungen des Servers stehen in der Datei `.env` neben der `docker-compose.yml`.
Nach jeder Änderung: `docker compose up -d`.

## Datenbank

| Variable | Bedeutung |
|---|---|
| `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` | Zugang der PostgreSQL-Datenbank |
| `DATABASE_URL` | Verbindung der App, z.B. `postgresql://fireelite:<passwort>@fire-elite-db:5432/fireelite` |

!!! warning "Host `fire-elite-db`, nicht `db`"
    Hängt der Stack in einem Docker-Netz mit anderen Stacks (z.B. zusammen mit dem
    Reverse-Proxy), kann `db` auf eine fremde Datenbank zeigen. Dann scheitern Anmeldungen
    zufällig am Passwort. Lass den Host auf `fire-elite-db`.

## App

| Variable | Bedeutung |
|---|---|
| `ELITE_TAG` | Image-Version: `latest` (neuestes Release), `main` (Entwicklungsstand) oder fest, z.B. `1.22` |
| `COMPOSE_PROFILES` | Optionale Container: `updater` (Updates aus der App, siehe [Aktualisieren](aktualisieren.md)), `signal`, oder beide: `updater,signal` |
| `SECRET_KEY` | langer Zufallswert für die Sitzungs-Cookies, mindestens 32 Zeichen, z.B. `openssl rand -hex 32`. Wird er geändert, sind alle abgemeldet. Fehlt er, ist er zu kurz oder noch der Platzhalter aus der Vorlage, nimmt Elite bis zum nächsten Neustart einen zufälligen Schlüssel und warnt im Log und beim Elite-Admin. |
| `COOKIE_SECURE` | `true` = Sitzungs-Cookie nur über HTTPS. Hinter einem Reverse-Proxy mit HTTPS unbedingt setzen; ohne HTTPS (nur im Heimnetz) leer lassen, sonst klappt die Anmeldung nicht. |
| `FORWARDED_ALLOW_IPS` | Adressen des Reverse-Proxys, denen Elite die echte Besucher-IP aus `X-Forwarded-For` glaubt, z.B. `*` wenn Port 8086 nur für den Proxy erreichbar ist. Ohne Angabe steht im Log bei Fehlversuchen die Adresse des Proxys. |
| `ADMIN_USERNAME`, `ADMIN_PASSWORD` | erster Admin des ersten Mandanten, nur bei einer Neuinstallation |
| `ELITE_ADMIN_USERNAME`, `ELITE_ADMIN_PASSWORD` | Elite-Admin; ohne Passwort erzeugt Elite eins und schreibt es einmal ins Log |
| `ADMIN_EMAIL` | Vorbelegung für den Empfänger des Wochenreports |

## Schutz bei der Anmeldung

Nach fünf falschen Passwörtern innerhalb von 15 Minuten ist ein Benutzername für 15 Minuten
gesperrt, beim Code der Zwei-Faktor-Anmeldung genauso. Jeder Fehlversuch steht mit
Benutzername und Adresse im Log (`docker compose logs app | grep Anmeldung`), z.B. für
fail2ban. Ein Neustart des Containers hebt alle Sperren auf.

Formulare nimmt Elite nur an, wenn der Browser sie von Elite selbst schickt. Eine fremde
Website kann so nichts in deinem Namen speichern oder löschen.

## E-Mail

| Variable | Bedeutung |
|---|---|
| `SMTP_HOST`, `SMTP_PORT` | Mailserver |
| `SMTP_USER`, `SMTP_PASSWORD` | Zugang |
| `SMTP_FROM` | Absenderadresse; auch als `Name <adresse>` möglich |
| `SMTP_FROM_NAME` | Anzeigename des Absenders, z. B. `Fire Elite` (optional, hat Vorrang vor dem Namen in `SMTP_FROM`) |
| `SMTP_USE_TLS` | `true` = STARTTLS |

Der Elite-Admin kann den Mailserver auch in der App unter
[E-Mail](../elite-admin/email.md) eintragen; das hat Vorrang vor der `.env`.

## Benachrichtigungen

| Variable | Bedeutung |
|---|---|
| `TELEGRAM_BOT_TOKEN` | Token des eigenen Telegram-Bots |
| `SIGNAL_API_URL`, `SIGNAL_NUMBER` | signal-cli-rest-api und Absendernummer |
| `DEFAULT_COUNTRY_CODE` | Ländervorwahl für Nummern, die mit `0` beginnen (Standard `49`) |

Leer = Kanal ausgeschaltet. Einrichtung unter [Telegram und Signal](benachrichtigungen.md).

## Port

Die App lauscht im Container auf Port 8000; die `docker-compose.yml` gibt ihn als `8086` nach
außen. Einen anderen Port stellst du in der `docker-compose.yml` unter `ports` ein. Hinter einem
Reverse-Proxy auf demselben Server reicht `127.0.0.1:8086:8000`.
