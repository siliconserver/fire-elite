# Elite-Admin

Der **Elite-Admin** verwaltet den Server, auf dem mehrere Mandanten (Personen oder Teams)
ihre Einsatzbücher führen. Er ist bewusst kein Super-User:

- Er legt Mandanten an, benennt sie um und löscht sie.
- Er kann das Passwort eines Mandanten-Admins zurücksetzen.
- Er richtet den E-Mail-Server ein, kümmert sich um die Backups und pflegt den Footer mit
  Impressum und Datenschutz.
- Er sieht **keine** Einsätze, Übungen, Personalakten, Bilder oder Einstellungen der Mandanten.

## Anmelden

Der Zugang kommt aus der `.env` (`ELITE_ADMIN_USERNAME` und `ELITE_ADMIN_PASSWORD`) und wird
beim ersten Start angelegt. Ist dort kein Passwort gesetzt, erzeugt Elite eins und schreibt
es einmal ins Log (`docker compose logs app`). Ändere es danach im Profil. Siehe
[Konfiguration](../sysadmin/konfiguration.md).

Nach der Anmeldung zeigt die Menüleiste nur **Mandanten**, **E-Mail**, **Backups**,
**Footer**, **Hilfe** und **Über Fire Elite**. Jeder Bereich ist eine eigene Seite (`/admin`,
`/admin/email`, `/admin/backups`, `/admin/footer`, `/admin/hilfe`). Unter
[Hilfe](../benutzer/hilfe.md) stehen die Links zur Doku und zum Melden von Fehlern und Wünschen. Auf „Über Fire Elite“ prüfst du auf
Updates und installierst sie, siehe [Aktualisieren](../sysadmin/aktualisieren.md). Im Profil gibt es Farbschema, Zwei-Faktor-Anmeldung und Passwort.

!!! tip "Zwei-Faktor-Anmeldung"
    Der Elite-Admin kann Mandanten löschen und Backups zurückspielen. Schalte im Profil die
    Zwei-Faktor-Anmeldung ein.
