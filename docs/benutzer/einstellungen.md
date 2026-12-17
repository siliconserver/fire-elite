# Einstellungen

Die Einstellungen sieht nur ein **Admin** des Mandanten. Sie gelten für den ganzen Mandanten.
Oben wählst du den Bereich: **Allgemein** (Bundesland, Zeitplan, E-Mail-Texte), **Funktionen**,
**Fahrzeuge** (siehe [Fahrzeuge](fahrzeuge.md)), **Benutzer**, **Datensicherung & Export** und [Hilfe](hilfe.md).

## Bundesland

Bestimmt, welche Dienstgrade, Funktionen und Ehrenzeichen die [Personalakte](personalakte.md#laufbahn)
vorschlägt. Alle 16 Bundesländer sind wählbar. Ohne Auswahl gibt es die Vorschläge aller
Länder.

## Funktionen

Die Auswahl **Funktion** bei Einsätzen und Übungen. Neu sind TM, AGT, MA, FEZ, GF, EL und
„In Bereitstellung“ angelegt.

- **Neue Funktion**: Namen eintragen, z. B. `Melder` oder `Maschinist`.
- **Umbenennen**: bei der Funktion auf **Umbenennen** klicken. Einsätze und Übungen behalten ihre
  Funktion und zeigen den neuen Namen.
- **Löschen**: nur solange kein Einsatz und keine Übung die Funktion hat. Die Tabelle zeigt, wie oft
  jede Funktion vorkommt.
- **AGT** und **In Bereitstellung** braucht Elite: AGT für den [Atemschutzpass](atemschutzpass.md)
  und die Zeit unter Atemschutz, „In Bereitstellung“ für Einsätze ohne „eingesetzt“. Beide lassen
  sich umbenennen, aber nicht löschen; der Atemschutzpass zählt auch nach dem Umbenennen richtig.

## Zeitplan und Wochenreport

Wochentag und Uhrzeit des Wochenreports. Der Report fasst die letzten sieben Tage zusammen.

## E-Mail-Texte und Empfänger

Empfänger des Wochenreports per Mail sowie Betreff und Einleitungstext. **Wochenreport jetzt zum Testen
versenden** schickt ihn sofort. Damit Mails rausgehen, muss der Elite-Admin einen
[E-Mail-Server](../elite-admin/email.md) eingerichtet haben.

## Benutzerverwaltung

- **Neuen Benutzer anlegen** mit Benutzername, Passwort, optional Handynummer und Rolle
  **Admin** (darf alles) oder **Viewer** (nur lesen).
- Rolle ändern, Handynummer eintragen, Benutzer löschen.
- **umbenennen** unter dem Benutzernamen ändert den Anmeldenamen. Der neue Name muss auf dem
  ganzen Server eindeutig sein (ohne Groß-/Kleinschreibung) und darf keine Leerzeichen enthalten;
  ist er vergeben, sagt Elite das. Das gilt auch beim Anlegen.
- **2FA abschalten**, wenn jemand sein Handy verloren hat.

## Datensicherung und Export

Der Server sichert alle Daten täglich; darum kümmert sich der Elite-Admin. Für eine eigene
Kopie, oder wenn du mit deinen Daten umziehen willst, lädst du mit **Alles als ZIP
herunterladen** alles auf einmal herunter:

| Datei | Inhalt |
|---|---|
| `einsaetze.csv` | alle Einsätze, wieder einspielbar über den [CSV-Import](csv-import.md) |
| `uebungen.csv` | alle Übungen, wieder einspielbar über den [Übungen-Import](uebungen.md#ubungen-importieren) |
| `daten.json` | alle Daten deines Mandanten als JSON: Einsätze, Übungen, Fahrzeuge, Personalakte, Atemschutz, Einstellungen und Benutzer |
| `dateien/` | Bilder zu Einsätzen und Übungen, Foto und Nachweise der Personalakte |
| `LIESMICH.txt` | kurze Erklärung |

Passwörter, 2FA-Schlüssel und Zugangsdaten zum Mailserver sind nicht im Export. Einzeln gibt
es weiterhin **Nur Einsätze als CSV** und **Nur Bilder als tar.gz**.
