# Telegram und Signal

Zusätzlich zur E-Mail kann jede Person Wochenreport, Erinnerungen und Jahresrückblick per
Telegram oder Signal bekommen. Ein Kanal, für den in der `.env` nichts eingetragen ist, ist
ausgeschaltet und erscheint im Profil ausgegraut. Nach jeder Änderung: `docker compose up -d`.

## Telegram

1. In Telegram den [@BotFather](https://t.me/BotFather) öffnen, `/newbot` schicken und Name und
   Benutzername für den Bot vergeben.
2. Den Token in die `.env` eintragen:
   ```
   TELEGRAM_BOT_TOKEN=123456789:ABC...
   ```
3. Jede Person verbindet sich im [Profil](../benutzer/profil.md#benachrichtigungen).

## Signal

Signal hat keine offizielle Schnittstelle. Elite nutzt dafür
[signal-cli-rest-api](https://github.com/bbernhard/signal-cli-rest-api); der Container ist in
der `docker-compose.yml` vorbereitet und startet nur mit dem Profil `signal`.

1. Datenordner anlegen, dem Container-Benutzer (uid 1000) geben und den Signal-Container
   starten:
   ```bash
   mkdir -p data/signal && sudo chown -R 1000:1000 data/signal
   docker compose --profile signal up -d
   ```
   Ohne `chown` legt Docker den Ordner als root an und der Container startet ständig neu
   (siehe [Fehlersuche](#fehlersuche)).
2. Ein Signal-Konto als Absender verknüpfen: auf dem Server
   `http://localhost:8087/v1/qrcodelink?device_name=fire-elite` öffnen (oder per SSH-Tunnel,
   der Port ist nur lokal erreichbar) und den QR-Code in der Signal-App unter
   **Einstellungen → Verknüpfte Geräte** scannen. Die Nachrichten kommen dann von dieser
   Nummer. Am besten bekommt Elite eine eigene Nummer (Zweithandy oder Zweit-SIM). Wer die
   eigene Nummer verknüpft, bekommt Nachrichten an sich selbst nur in „Notiz an mich“ und
   **ohne Push-Benachrichtigung**; alle anderen bekommen sie ganz normal.
3. In der `.env` eintragen und neu starten:
   ```
   SIGNAL_API_URL=http://signal:8080
   SIGNAL_NUMBER=+491701234567
   ```
   ```bash
   docker compose --profile signal up -d
   ```
   `--profile signal` gehört ab jetzt auch zu jedem Update.
4. Jede Person trägt im Profil ihre Handynummer ein und schaltet Signal ein.

## Fehlersuche

### Signal-Container startet ständig neu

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

### „Name or service not known“ beim Versand

Symptom: Der Testversand im Profil oder das Log der App (`docker compose logs app`) meldet
`[Errno -2] Name or service not known`.

Ursache: `app` und `signal` hängen nicht im selben Docker-Netz, deshalb findet die App den
Namen `signal` nicht. Das passiert z. B., wenn `app` nur in einem externen Netz des
Reverse-Proxys hängt (etwa `proxy`) und `signal` nur im Standardnetz `fire-elite_default`.

Prüfen:
```bash
docker compose --profile signal exec app getent hosts signal
```
Kommt keine IP-Adresse zurück, den Dienst `signal` zusätzlich in das Netz der App hängen, z. B.
in einer `docker-compose.override.yml`:
```yaml
services:
  signal:
    networks:
      - default
      - proxy
```
Danach `docker compose --profile signal up -d`. Achtung: `docker compose config` zeigt den
Dienst `signal` nur mit `--profile signal` an.

### HTTP 429 „rate limit“ mit `challenge_tokens`

Symptom: Der Versand scheitert mit Status 429 und einer Meldung, die `challenge_tokens`
enthält. Signal verlangt dann ein Captcha für die Absendernummer.

Lösung mit dem Skript [`scripts/signal-captcha.sh`](https://github.com/siliconserver/fire-elite/blob/main/scripts/signal-captcha.sh):

1. Den Token aus der Fehlermeldung kopieren (die Zeichenkette in `challenge_tokens`).
2. <https://signalcaptchas.org/challenge/generate.html> öffnen, das Captcha lösen und den Link
   hinter „Open Signal“ kopieren (Rechtsklick → Link kopieren, beginnt mit `signalcaptcha://`).
3. Im Projektordner aufrufen und beides einfügen:
   ```bash
   ./scripts/signal-captcha.sh
   ```
   Das Skript liest die Nummer aus `SIGNAL_NUMBER` in der `.env`, entfernt Leerzeichen und
   Umbrüche und schickt beides an `http://127.0.0.1:8087/v1/accounts/<nummer>/rate-limit-challenge`.
   Einen anderen Port setzt du mit `SIGNAL_PORT=… ./scripts/signal-captcha.sh`.

Kommt danach weiter HTTP 428 zurück: Am Handy mit dieser Nummer in der Signal-App eine
Nachricht senden und die Verifizierung lösen, die Signal dort anzeigt. Danach klappt der
Versand wieder. Alternativ bis zu 24 Stunden ohne weitere Versuche warten.
