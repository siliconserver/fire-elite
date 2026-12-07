# Footer: Impressum, Datenschutz, Freitext

Wer Fire Elite öffentlich erreichbar betreibt, braucht in Deutschland in der Regel ein
Impressum und eine Datenschutzerklärung. Beides pflegst du unter **Footer**. Die Links
erscheinen unten auf jeder Seite, für alle Mandanten und auch auf der Anmeldeseite.

## Text oder Link

Jedes der Felder **Impressum** und **Datenschutzerklärung** kann zwei Dinge enthalten:

- **Nur eine Webadresse**, z.B. `https://feuerwehr-beispiel.de/impressum`: Der Footer
  verlinkt direkt dorthin. Praktisch, wenn es die Texte schon auf einer anderen Website gibt.
- **Einen Text**: Elite zeigt ihn als eigene Seite unter `/impressum` bzw. `/datenschutz`.
  Diese Seiten sind ohne Anmeldung erreichbar.

Ein leeres Feld blendet den Link aus.

## Format der Texte

```
# Angaben gemäß § 5 DDG
Max Mustermann
Musterstraße 1
12345 Musterstadt

# Kontakt
E-Mail: max@beispiel.de

- Aufzählungen mit Bindestrich
- **fett** mit zwei Sternchen
- [Unsere Website](https://feuerwehr-beispiel.de)
- ![Wappen](https://feuerwehr-beispiel.de/wappen.png)
```

- Leerzeile = neuer Absatz, einfacher Zeilenumbruch bleibt erhalten.
- `#` oder `##` am Zeilenanfang = Überschrift.
- Web- und E-Mail-Adressen werden automatisch zu Links.
- `[Linktext](Adresse)` ist ein Link mit eigenem Text, z.B. `[Kontakt](mailto:info@beispiel.de)`
  oder `[Über Elite](/about)`.
- `![Beschreibung](Adresse)` zeigt ein Bild, z.B. ein Wappen oder Logo. Die Beschreibung
  erscheint, wenn das Bild nicht lädt, und wird von Screenreadern vorgelesen.
- Erlaubt sind Adressen mit `https://` oder `http://`, Pfade auf diesem Server (beginnen mit `/`)
  und bei Links `mailto:`. Andere Ziele (z.B. `javascript:` oder `data:`) werden nicht
  verlinkt, der Text bleibt dann so stehen, wie du ihn eingegeben hast.
- HTML wird nicht übernommen, sondern als Text angezeigt.

## Freitext

Ein kurzer Text, der direkt im Footer steht, z.B. „Betrieben von der Feuerwehr
Musterstadt“ oder ein Kontakt bei Problemen. Das Format ist dasselbe wie oben, also gehen
auch hier **fett**, Markdown-Links und Bilder, z.B.
`![Wappen](https://feuerwehr-beispiel.de/wappen.png) Betrieben von der [Feuerwehr Musterstadt](https://feuerwehr-beispiel.de)`.
Bilder im Footer werden auf Zeilenhöhe verkleinert (höchstens 2,5 rem hoch).

!!! note "Was in die Datenschutzerklärung gehört"
    Elite speichert Benutzerkonten, Einsatzdaten, Bilder und, je nach Einrichtung, Mail-Adressen
    und Handynummern für Benachrichtigungen. Fremde Dienste sind nur beteiligt, wenn sie genutzt
    werden: OpenStreetMap (Kartenkacheln im Browser, Adresssuche über Nominatim vom Server),
    GitHub (Update-Prüfung vom Server), Telegram oder Signal (Benachrichtigungen) und dein
    E-Mail-Server. Die Doku selbst lädt keine fremden Schriften oder Skripte.
