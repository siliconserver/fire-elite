# Einsätze

Unter **Einsätze** steht die Liste aller Einsätze, neueste zuerst. Ein Klick öffnet den
Einsatz mit allen Angaben, Karte und Bildern.

## Suchen und filtern

Das Suchfeld über der Liste findet Einsätze nach Ort, Adresse, Stichwort, Bemerkung,
Einsatzmittel oder Einsatznummer. Mehrere Wörter müssen alle vorkommen, z.B. `B2 Nordstadt`.
Daneben filterst du nach Jahr, Art, Funktion, Einsatzmittel, Position (mit oder ohne
Kartenposition) und „nur unter Atemschutz“. Kommst du von der [Karte](karte.md), ist
zusätzlich deren Zeitraum gesetzt; er steht als „Zeitraum: …“ in der Filterleiste und
lässt sich mit dem × entfernen.
Über dem Ergebnis steht, wie viele Einsätze von allen passen; **Zurücksetzen** zeigt wieder
alle. Die Adresse der gefilterten Liste kannst du als Lesezeichen speichern.

## Neuer Einsatz

**+ Neuer Einsatz** öffnet das Formular:

| Feld | Bedeutung |
|---|---|
| Nummer | laufende Einsatznummer, wird vorgeschlagen |
| Start / Ende | Alarmierung und Einsatzende |
| Ort | Gemeinde oder Ortsteil |
| Adresse | optional, für die [Karte](karte.md) |
| Art | TH, Brand, Dienstleistung oder Gefahrstoffe |
| Funktion | z. B. TM, AGT, MA, FEZ, GF oder EL; die Liste pflegst du unter [Einstellungen → Funktionen](einstellungen.md#funktionen) |
| Alarmierung | das Einsatzstichwort aus der Alarmierung |
| Einsatzmittel | das Fahrzeug, mit dem du ausgerückt bist (Liste unter [Fahrzeuge](fahrzeuge.md)) |
| Atemschutz | angeschnauft ja/nein, Gerät (PA, Filter, CSA) und Zeit unter Atemschutz in Minuten |
| Bemerkungen | freier Text |

Warst du alarmiert, aber nicht eingesetzt, wird der Einsatz automatisch als
**In Bereitstellung** geführt.

!!! tip "Einsätze nachtragen"
    Trägst du eine Nummer ein, die schon vergeben ist, rücken alle folgenden Einsätze
    automatisch eine Nummer weiter. So lassen sich vergessene Einsätze an der richtigen
    Stelle nachtragen.

## Adresse und Karte

Trage die Adresse ein und klicke **Auf Karte suchen**. Elite fragt OpenStreetMap
(Nominatim) einmal ab und setzt eine Stecknadel, die du mit der Maus oder dem Finger
verschieben kannst. Der Adresstext bleibt so, wie du ihn eingegeben hast. Ohne Suche oder
Stecknadel zeigt der Einsatz keine Karte. Die Karte erscheint auch im PDF.

## Erinnerungsbilder

Im Einsatz kannst du beliebig viele Fotos hochladen (JPG, PNG, GIF, WebP, HEIC). Sie werden
unverändert gespeichert und sind nur nach Anmeldung sichtbar. Wird die Einsatznummer
verschoben, zieht der Bildordner mit um.

## Export

- **Als CSV exportieren**: alle Einsätze im Format des [CSV-Imports](csv-import.md), z.B. als
  eigene Sicherung oder für eine Tabellenkalkulation. Ist ein Filter gesetzt, heißt der Knopf
  **Auswahl exportieren** und nimmt nur die gefilterten Einsätze.
- **Als PDF herunterladen**: die Liste oder ein einzelner Einsatz als fertige PDF.
