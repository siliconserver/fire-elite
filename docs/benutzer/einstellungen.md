# Einstellungen

Die Einstellungen sieht nur ein **Admin** des Mandanten. Sie gelten für den ganzen Mandanten.

## Bundesland

Bestimmt, welche Dienstgrade, Funktionen und Ehrenzeichen die [Personalakte](personalakte.md#laufbahn)
vorschlägt. Alle 16 Bundesländer sind wählbar. Ohne Auswahl gibt es die Vorschläge aller
Länder.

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

## Datensicherung

Der Server sichert alle Daten täglich; darum kümmert sich der Elite-Admin. Für eine eigene
Kopie lädst du hier **Einsätze als CSV** und **Alle Bilder als tar.gz** herunter. Die
CSV-Datei lässt sich über den [CSV-Import](csv-import.md) wieder einspielen.
