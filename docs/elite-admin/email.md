# E-Mail-Server

Über diesen SMTP-Server verschickt Elite für alle Mandanten Wochenreports, Erinnerungen und
Jahresrückblicke per Mail.

| Feld | Bedeutung |
|---|---|
| Server | z.B. `smtp.beispiel.de` |
| Verschlüsselung | STARTTLS (meist Port 587), SSL/TLS (meist Port 465) oder keine |
| Port | leer = passend zur Verschlüsselung |
| Absendername | Name, der beim Empfänger als Absender erscheint, z. B. „ELITE“; leer = nur die Adresse |
| Absenderadresse | Adresse, von der die Mails kommen; „ELITE <devnull@beispiel.de>“ wird beim Speichern in Name und Adresse zerlegt |
| Benutzer / Passwort | Zugang zum Server; leeres Passwortfeld behält das gespeicherte |

Mit **Testmail schicken** prüfst du die Einstellungen; eine Fehlermeldung des Servers
erscheint oben auf der Seite.

Solange hier kein Server eingetragen ist, gelten die `SMTP_*`-Werte aus der `.env`
(siehe [Konfiguration](../sysadmin/konfiguration.md)). Ein Eintrag hier hat Vorrang.

!!! warning
    Das SMTP-Passwort liegt in der Datenbank und damit auch in jedem Backup. Nutze möglichst
    ein eigenes Postfach oder App-Passwort nur für Elite.
