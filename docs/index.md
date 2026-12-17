# Fire Elite

**Fire Elite** (Feuerwehr Einsatz-Logbuch für Individuelle Tätigkeits- und Erfassung)
ist ein persönliches Einsatzbuch für Feuerwehrleute. Du trägst Einsätze und Übungen im
Browser ein, am PC oder auf dem Handy, und bekommst Statistiken, Karte, Atemschutzpass,
Personalakte und Jahresrückblick. Alles läuft auf einem eigenen Server, die Daten bleiben
bei dir.

Diese Doku hat drei Teile, je nachdem, wer du bist:

| Teil | Für wen | Worum es geht |
|---|---|---|
| [Benutzer](benutzer/index.md) | alle, die Einsätze eintragen | Einsätze, Übungen, Statistiken, Personalakte, Atemschutzpass, Profil; dazu die Einstellungen für Admins eines Mandanten |
| [Elite-Admin](elite-admin/index.md) | wer den Server für mehrere Personen verwaltet | Mandanten anlegen, E-Mail-Server, Backups, Impressum und Datenschutz |
| [Server-Betrieb](sysadmin/index.md) | wer den Docker-Container betreibt | Installation, `.env`, Reverse-Proxy, Updates, Daten, Telegram und Signal |

!!! tip "Hilfe direkt aus der App"
    Unten auf jeder Seite von Fire Elite steht **Hilfe**. Der Link führt genau zu dem
    Abschnitt dieser Doku, der zur gerade geöffneten Seite passt. Die ganze Doku und die
    Knöpfe zum Melden von Fehlern und Wünschen findest du unter [Hilfe](benutzer/hilfe.md).

## Rollen auf einen Blick

- **Viewer**: sieht alle Daten seines Mandanten, darf aber nichts ändern.
- **Admin** (eines Mandanten): trägt Einsätze, Übungen und Personalakte ein und verwaltet
  unter [Einstellungen](benutzer/einstellungen.md) Benutzer, Wochenreport und Bundesland.
- **Elite-Admin**: verwaltet den ganzen Server, also Mandanten, Backups, E-Mail-Server und
  Footer. Er sieht **keine** Einsätze oder andere Daten der Mandanten.
- **SysAdmin**: betreibt den Container auf dem Server. Das ist keine Rolle in der App,
  sondern wer Zugriff auf `docker compose` und die `.env` hat.

Fire Elite ist Open Source (MIT-Lizenz). Quellcode, Fehlermeldungen und Wünsche:
[github.com/siliconserver/fire-elite](https://github.com/siliconserver/fire-elite).
