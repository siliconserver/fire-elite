# Übungen

Übungsdienste stehen in einer eigenen Liste, getrennt von den Einsätzen. Eine Übung hat
Thema, Beginn, Ende, Art, Ort, Funktion, Atemschutz und Bemerkung.

Arten: Übungsdienst, Atemschutzübung, Einsatzübung, Sonderdienst, Sonstiges.

- Fotos lädst du wie beim Einsatz direkt an der Übung hoch.
- Eine Übung mit Funktion **AGT** und **angeschnauft** zählt im
  [Atemschutzpass](atemschutzpass.md) automatisch als Einsatzübung.
- Die Liste lässt sich als CSV exportieren und als PDF herunterladen.
- Über der Liste suchst du nach Thema, Ort und Bemerkung und filterst nach Jahr, Art,
  Funktion und „nur unter Atemschutz“. Der CSV-Export nimmt dann nur die gefilterten Übungen.
- In den [Statistiken](statistiken.md) schaltest du zwischen Einsätzen, Übungen und beidem um.

## Übungen importieren

Unter **Übungen → CSV/Excel importieren** übernimmst du viele Übungen auf einmal, etwa aus
einer alten Tabelle oder aus **Arigon Plus**.

1. CSV- oder Excel-Datei (.xlsx) auswählen und **Vorschau anzeigen** klicken.
2. In der Vorschau Fehler korrigieren (rot markiert) oder die Zeile abwählen. Art und Ort
   kannst du oben für alle ausgewählten Zeilen auf einmal setzen.
3. **Ausgewählte importieren** legt die Übungen an. Solange eine ausgewählte Zeile noch einen
   Fehler hat, wird nichts importiert.

Erkannte Spalten: `Thema`, `Beginn`, `Ende`, `Art`, `Ort`, `Bemerkungen` (oder `Anmerkung`).
Datum und Uhrzeit dürfen auch getrennt stehen (`Beginn Datum` und `Beginn Uhr`), wie im
Arigon-Export. Fehlt die Art, gilt „Übungsdienst“.

- Übungen, die es mit gleichem Beginn und Thema schon gibt, sind vorab abgewählt. Du kannst
  dieselbe Datei also später noch einmal importieren, ohne Doppelte anzulegen.
- Arigon-Zeilen mit Status „nicht teilgenommen“ oder „geplant“ sind ebenfalls abgewählt.
- Der CSV-Export der Übungsliste lässt sich wieder importieren.
