# Changelog

Alle relevanten Änderungen an Elite. Neueste Version oben.
Diese Datei wird auch auf der Seite „Über Elite“ angezeigt; die oberste Version ist die App-Version.

## 1.41 (2026-12-17)
- Einsatzliste und Übungsliste nutzen die ganze Bildschirmbreite statt höchstens 1200 px; lange Angaben (Ort, Alarmierung, Funktion, Einsatzmittel) brechen um, statt die Tabelle zur Seite scrollen zu lassen. Wird es eng (z. B. neben der Seitenleiste im Design „Wache“), fallen erst „Ende“ und dann „AGT“ weg (Issue #85)
- Personalakte: Bearbeiten, Löschen, Nachweis öffnen/ändern/hochladen/entfernen und Foto entfernen sind jetzt einheitliche Knöpfe statt Textlinks, Löschen und Entfernen in Rot (Issue #86)
- Atemschutzpass: „Öffnen“ und „Bearbeiten“ in der Tabelle ebenfalls als Knöpfe; Personalakte- und Pass-Tabellen brechen Text um und blenden auf schmalen Bildschirmen Ort, Gerät, Dauer und Bemerkung aus

## 1.40 (2026-12-17)
- Kopfzeile: Die Rollen-Kennzeichnung (ADMIN, ELITE-ADMIN) neben dem Namen entfällt, damit Name und Abmelden-Symbol im Design „Wache“ in einer Zeile stehen; die Rolle steht jetzt im Tooltip („angemeldet als ADMIN …“). Lange Namen werden mit „…“ gekürzt (Issue #83)

## 1.39 (2026-12-17)
- Kopfzeile: Ein Klick auf den eigenen Namen öffnet direkt das Profil, das Untermenü entfällt; statt „Logout“ steht ein Tür-Symbol zum Abmelden (Issue #78)
- Karte: Die Angaben „… Einsätze mit Position“ und „… ohne Position“ unter der Karte sind Links auf die Einsatzliste, gefiltert auf genau diese Einsätze im selben Zeitraum (Issue #79)
- Einsatzliste: neuer Filter „Mit/Ohne Position“; ein von der Karte übernommener Zeitraum steht in der Filterleiste und lässt sich mit × entfernen
- Footer: „Hilfe zu dieser Seite“ heißt jetzt „Hilfe“, der Link „Dokumentation“ ist auf die neue Seite Hilfe umgezogen (Issue #81)
- Neue Seite Hilfe unter Einstellungen › Hilfe und für den Elite-Admin als Menüpunkt „Hilfe“: Links zur Doku sowie „Fehler melden“ und „Wunsch äußern“ direkt mit den GitHub-Vorlagen

## 1.38 (2026-12-17)
- Über Fire Elite: Der Elite-Admin kann mit „Auf Updates prüfen“ sofort bei GitHub nachsehen; gibt es eine neue Version, wird daraus „Update installieren“ (Issue #77)
- Update installieren lädt das neue Image und startet Elite neu (docker compose pull && docker compose up -d), die Seite lädt danach von selbst und zeigt bei Fehlern die Ausgabe
- Dafür gibt es den optionalen Container „updater“ (in der .env COMPOSE_PROFILES=updater); nur er hat Zugriff auf Docker, die App legt bloß eine Anforderung in ./data/update ab. Ohne ihn zeigt die Seite wie bisher den Befehl
- Andere Benutzer sehen weiterhin nur den Hinweis „Update verfügbar“, Prüfen und Installieren gehen nur als Elite-Admin
- Hinweis auf der Seite, wenn in der .env eine feste Version (ELITE_TAG) steht
- Elite-Verwaltung in Unterseiten aufgeteilt wie die Einstellungen: Mandanten, E-Mail, Backups und Footer sind eigene Seiten statt einer langen Seite mit Sprungmarken; alte Lesezeichen wie /admin#email führen weiter
- Menü des Elite-Admins: neuer Punkt „Über Fire Elite“

## 1.37 (2026-12-17)
- Neues Design „Wache“ (Profil → Darstellung), angelehnt an das gleichnamige Glutnest-Theme: Menü als Seitenleiste links in der abgedunkelten Akzentfarbe, Inhalt neutral mit weißen Karten; auf dem Handy farbige Kopfzeile mit wischbarem Menü
- Der aktuelle Menüpunkt wird markiert (aria-current), das Design „Wache“ hebt ihn hervor

## 1.36 (2026-12-17)
- Einstellungen: Neuer Bereich „Funktionen“ (Issue #72); eigene Funktionen für Einsätze und Übungen anlegen, z. B. Melder oder Maschinist, und vorhandene umbenennen (Knopf „Umbenennen“ vor „Löschen“)
- Funktionen lassen sich nur löschen, solange kein Einsatz und keine Übung sie hat; die Tabelle zeigt, wie oft jede Funktion vorkommt
- AGT und „In Bereitstellung“ lassen sich umbenennen, aber nicht löschen; Atemschutzpass und Zeit unter Atemschutz zählen auch nach dem Umbenennen richtig
- CSV-Import der Einsätze legt unbekannte Funktionen an, der Übungen-Import erkennt eigene Funktionen
- Fahrzeuge: Einsatzmittel lassen sich mit dem Knopf „Umbenennen“ vor „Löschen“ umbenennen (Issue #73), alle Einsätze zeigen danach den neuen Namen; Löschen geht wie bisher nur ohne Einsätze, der Knopf erscheint auch nur dann
- Einstellungen in Unterseiten aufgeteilt: Allgemein (Bundesland, Zeitplan, E-Mail-Texte), Funktionen, Fahrzeuge, Benutzer sowie Datensicherung & Export
- Fahrzeuge stehen jetzt unter Einstellungen → Fahrzeuge statt in der Hauptnavigation; alte Lesezeichen auf /fahrzeuge leiten dorthin weiter
- Datenbank: Revision 0003 übernimmt die bisherigen festen Funktionen in die neue Tabelle, an Einsätzen und Übungen ändert sich nichts

## 1.35 (2026-12-08)
- Statistiken: Neuer Abschnitt „Zeit unter Atemschutz“ mit der Gesamtzeit im gewählten Zeitraum, Anzahl, Durchschnitt und dem längsten Einsatz unter Atemschutz
- Filter nach Gerät: Alle, PA (Pressluftatmer), Filter und CSA (Chemikalienschutzanzug), jeweils mit der Zeit des Geräts; der Filter bleibt beim Wechsel von Zeitraum und Auswertung erhalten
- Grundlage sind dieselben Einträge wie im Atemschutzpass: Einsätze und Übungen mit Funktion AGT und „angeschnauft“ sowie Belastungsübungen, Fortbildungen usw. aus der Personalakte
- Diagramm „Minuten je Jahr“ nach Gerät und Aufteilung nach Herkunft (Realeinsatz, Einsatzübung, Belastungsübung …); Einträge ohne Minuten werden als Hinweis gezählt
- Atemschutzpass: Neuer Bereich „Zeit unter Atemschutz“ mit der Gesamtzeit und der Zeit unter PA, Filter und CSA über alle Jahre
- Personalakte: Atemschutz-Nachweise lassen sich mit „Bearbeiten“ nachträglich ändern (Art, Datum, gültig bis, Ort, Gerät, Dauer, Bemerkung), damit Tippfehler nicht stehen bleiben
- Personalakte: Lehrgänge, Führerscheine und Laufbahn-Einträge haben ebenfalls „Bearbeiten“; bei der Laufbahn lässt sich auch die Art wechseln
- Atemschutzpass: „Bearbeiten“ bei jedem Eintrag führt zum Nachweis in der Personalakte bzw. zum Einsatz oder zur Übung
- PDF: „Als PDF herunterladen“ erzeugt die PDF jetzt auf dem Server (WeasyPrint) und lädt sie direkt herunter, statt den Druckdialog zu öffnen; auf allen Seiten mit PDF-Knopf
- PDF: Diagramme, Karte und Bilder kommen mit, das Layout bleibt hell mit Seitenzahlen, zugeklappte Bereiche bleiben zu; große Fotos werden für die PDF verkleinert
- PDF: Beim Erzeugen lädt der Server nur eigene Stildateien nach, nichts aus dem Netz; klappt die PDF nicht, öffnet sich wie bisher der Druckdialog

## 1.34 (2026-12-08)
- Personalakte: Atemschutz-Nachweise (G26, UVV, Belastungsübung …) bekommen wie Lehrgänge eine Datei, z. B. die G26-Bescheinigung als Foto oder PDF; der Atemschutzpass verlinkt sie
- Personalakte: Nachweise lassen sich bei jedem Eintrag nachträglich hochladen, ersetzen und entfernen („+ hochladen“ bzw. „ändern“)
- Einsätze: Suchfeld über der Liste (Ort, Adresse, Stichwort, Bemerkung, Einsatzmittel, Nummer) und Filter nach Jahr, Art, Funktion, Einsatzmittel und „nur unter Atemschutz“
- Übungen: Suche nach Thema, Ort und Bemerkung, Filter nach Jahr, Art, Funktion und Atemschutz
- Die Zahl über der Liste zeigt „x von y“, der CSV-Export nimmt nur die gefilterte Auswahl, die gefilterte Liste lässt sich als Lesezeichen speichern
- Einstellungen → Datensicherung: „Alles als ZIP herunterladen“ mit Einsätzen und Übungen als CSV (wieder einspielbar), allen Daten als JSON und allen Bildern, Foto und Nachweisen; ohne Passwörter und 2FA-Schlüssel
- Profil → Darstellung: Neue Auswahl „Design“ mit Vorschau: Standard, Leitstelle (kompakt, eckig, dichte Tabellen), Einsatzbuch (Papierton, Serifen, linierte Tabellen) und Signal (große Schrift und Knöpfe, starker Kontrast, Warnstreifen)
- Jedes Design gibt es hell und dunkel und mit jeder Akzentfarbe; Ausdrucke und PDFs bleiben schlicht auf weißem Papier
- Datenbank: erste Alembic-Revision nach der Basis (0002) für die neuen Spalten

## 1.33 (2026-12-08)
- Anmelden: Nach fünf falschen Passwörtern in 15 Minuten ist der Benutzername 15 Minuten gesperrt, beim 2FA-Code genauso; danach geht es wieder beim Passwort los
- Anmelden: Fehlversuche stehen mit Benutzername und Adresse im Log (z. B. für fail2ban), unbekannte Namen dauern gleich lang wie bekannte
- SECRET_KEY: Fehlt er, ist er kürzer als 32 Zeichen oder noch der Platzhalter aus der Vorlage, nimmt Elite einen zufälligen Schlüssel bis zum nächsten Neustart und warnt im Log und beim Elite-Admin
- Neue Einstellung COOKIE_SECURE=true: Sitzungs-Cookie nur über HTTPS; FORWARDED_ALLOW_IPS für die echte Besucher-IP hinter dem Reverse-Proxy
- Schutz gegen fremde Formulare (CSRF): Speichern, Löschen und Anmelden klappen nur noch von Elite selbst aus, geprüft über die Kopfzeilen Sec-Fetch-Site bzw. Origin
- Sicherheits-Kopfzeilen für alle Seiten (nosniff, kein Einbetten in fremde Seiten, Referrer nur an Elite selbst)
- Abhängigkeiten aktualisiert: FastAPI 0.165, Starlette 1.10, SQLAlchemy 2.1, Uvicorn 0.56, Jinja2 3.1.6, python-multipart 0.0.34 und weitere; damit sind bekannte Sicherheitslücken geschlossen
- Datenbanktreiber jetzt psycopg 3 statt psycopg2, die DATABASE_URL bleibt wie sie ist
- Passwörter direkt mit bcrypt statt über das nicht mehr gepflegte passlib; vorhandene Passwörter gelten weiter
- Dependabot schlägt Updates für Python-Pakete, Docker-Images und GitHub Actions automatisch als Pull Request vor
- Datenbank-Migrationen mit Alembic: Elite spielt Änderungen beim Start und nach jedem Restore selbst ein, auch ein Backup aus 1.32 oder älter kommt wieder auf den neuesten Stand
- Automatische Tests mit pytest gegen PostgreSQL (Anmeldung, Sperre, 2FA, CSRF, Mandanten-Trennung, Migrationen, Backup und Restore, Import); sie laufen bei jedem Pull Request zusammen mit einem Probe-Build des Docker-Images

## 1.32 (2026-12-07)
- Übungen importieren (#42): Neuer Knopf „CSV/Excel importieren“ in der Übungsliste, liest .csv und .xlsx
- Erkennt deutsche Spaltennamen (Thema, Beginn, Ende, Art, Ort, Bemerkungen), den eigenen CSV-Export und den Teilnehmer-Export aus Arigon Plus (Beginn Datum/Uhr, Ende Datum/Uhr, Status, Anmerkung, PA)
- Vorschau vor dem Import: Thema, Zeiten, Art, Ort und Bemerkung direkt in der Tabelle korrigieren, Zeilen an- und abwählen, Art und Ort für alle ausgewählten Zeilen auf einmal setzen
- Fehler wie unbekannte Art, fehlende Zeiten oder Ende vor Beginn sind rot markiert; importiert wird erst, wenn alle ausgewählten Zeilen passen
- Schon vorhandene Übungen (gleicher Beginn und Thema), Dubletten in der Datei und Arigon-Zeilen mit Status „nicht teilgenommen“ oder „geplant“ sind vorab abgewählt
- Fehlt die Art, gilt „Übungsdienst“; Zeiten ohne Zeitzone gelten als deutsche Ortszeit

## 1.31 (2026-12-07)
- Kopfzeile: Oben rechts steht jetzt der Vorname aus der Personalakte statt des Benutzernamens („Mustermann, Max“ wird zu „Max“); ohne Namen in der Akte bleibt es der Benutzername
- Benutzername änderbar: selbst im Profil, als Admin in den Einstellungen unter „umbenennen“ und als Elite-Admin bei den Mandanten-Benutzern
- Benutzernamen sind ohne Groß-/Kleinschreibung eindeutig; Anlegen und Umbenennen prüfen das mit verständlicher Meldung, die Datenbank bekommt einen passenden eindeutigen Index
- Anmelden: Groß-/Kleinschreibung beim Benutzernamen spielt keine Rolle mehr
- Nach dem Umbenennen bleibt man angemeldet; Sitzung, 2FA, Telegram und Benachrichtigungen hängen an der Benutzer-ID

## 1.30 (2026-12-07)
- Neues Skript scripts/signal-captcha.sh: fragt Token und Captcha-Link ab und löst damit die Signal-Sperre „429 rate limit“
- Fehlersuche „Name or service not known“: app und signal müssen im selben Docker-Netz hängen (Prüfung mit getent hosts signal)
- Fehlersuche HTTP 429/428: Captcha per Skript, sonst in der Signal-App am Handy verifizieren oder bis zu 24 h warten

## 1.29 (2026-12-07)
- Doku Signal: Vor dem ersten Start `data/signal` anlegen und an uid 1000 geben (`chown -R 1000:1000`), sonst startet der Container ständig neu
- Neue Fehlersuche für „Connection reset“ auf 127.0.0.1:8087 und „Couldn't persist jsonrpc2.yaml … permission denied“
- Hinweis: Mit der eigenen Nummer als verknüpftem Gerät landen Nachrichten an sich selbst nur in „Notiz an mich“ ohne Push; besser eine eigene Nummer für Elite
- Hinweis zu den Ordnerrechten auch als Kommentar in der docker-compose.yml

## 1.28 (2026-12-07)
- Footer: Impressum, Datenschutz und Freitext verstehen Markdown-Links [Text](url) und Markdown-Bilder ![Beschreibung](url) (#51)
- Erlaubt sind nur http(s), Pfade auf dem eigenen Server und mailto-Links; HTML wird weiterhin nicht übernommen
- Admin-Seite und Handbuch erklären das Format

## 1.27 (2026-12-07)
- Kopfzeile: Oben rechts neben dem Benutzernamen erscheint das Foto aus der Personalakte klein und rund; ohne Foto steht dort der Anfangsbuchstabe des Benutzernamens in der Akzentfarbe.

## 1.26 (2026-12-07)
- E-Mail: Neues Feld „Absendername“ beim Elite-Admin unter „E-Mail“ und SMTP_FROM_NAME in der .env, damit Mails z. B. als „ELITE <devnull@beispiel.de>“ ankommen; Umlaute im Namen werden korrekt kodiert
- E-Mail: Ein Absender im Format „Name <adresse>“ funktioniert jetzt sowohl beim Elite-Admin als auch in SMTP_FROM; an den Mailserver geht als Absender nur die reine Adresse

## 1.25 (2026-12-07)
- Personalakte: „Stammdaten und Foto bearbeiten“, „+ Lehrgang eintragen“, „+ Führerschein eintragen“, „+ Nachweis eintragen“ und „+ Verpflichtung, Beförderung, … eintragen“ sind jetzt gefüllte Buttons im Stil von „+ Neuer Einsatz“ statt Textlinks; aufgeklappt wird der Button grau.
- Atemschutzpass: „+ Neuer Eintrag in der Personalakte“ hat dieselbe Buttongröße wie „+ Neuer Einsatz“ und „+ Neue Übung“.

## 1.24 (2026-12-07)
- README neu gestaltet: Logo, Kurzbeschreibung und Links oben, Abschnitt „Warum Fire Elite?“, Funktionen als Übersichtstabelle
- Screenshots von Dashboard, Statistiken, Jahresrückblick, Einsätzen, Übungen, Personalakte und Atemschutzpass, hell, dunkel und auf dem Handy, alle mit erfundenen Demodaten
- Neuer Abschnitt „Wer steckt hinter Fire Elite?“ mit der Geschichte von der Tabelle über MariaDB, Grafana und PostgreSQL bis zu Fire Elite
- README verlinkt die Dokumentation für Benutzer, Elite-Admin und SysAdmin

## 1.23 (2026-12-07)
- Neue Dokumentation unter /docs, gebaut mit MkDocs (Material): Handbuch für Benutzer, für den Elite-Admin und für den Server-Betrieb mit Installation, .env, Reverse-Proxy, Updates und Backups (Issue #50)
- Unten auf jeder Seite führt „Hilfe zu dieser Seite“ direkt zum passenden Kapitel der Doku, daneben steht ein Link zur ganzen Doku
- Die Doku lädt keine Schriften oder Skripte von fremden Servern und ist ohne Anmeldung erreichbar
- Impressum, Datenschutzerklärung und ein Freitext für den Footer, einzustellen vom Elite-Admin unter „Footer“ (Issue #51)
- Impressum und Datenschutz sind entweder ein Link auf eine andere Website oder ein eigener Text, den Elite unter /impressum und /datenschutz auch ohne Anmeldung zeigt; leere Felder blenden den Link aus
- Die Swagger-Seiten der Programmierschnittstelle unter /docs, /redoc und /openapi.json sind abgeschaltet

## 1.22 (2026-12-07)
- Alle 16 Bundesländer in den Einstellungen wählbar: Die Personalakte schlägt Dienstgrade und Funktionen der Freiwilligen Feuerwehr jetzt für jedes Land vor, nicht nur für Rheinland-Pfalz und Baden-Württemberg (Issue #47)
- Dienstgrade nach den Landesverordnungen, jeweils in männlicher und weiblicher Form, z.B. Unterbrandmeister in NRW, Erster Hauptfeuerwehrmann in Brandenburg und Niedersachsen, Gemeindebrandmeister in Mecklenburg-Vorpommern
- Funktionen je Land, z.B. Kommandant (BW, BY), Wehrführer (RP, HE, SL), Ortswehrleiter (SN, ST), Ortsbrandmeister (NI, TH), Leiter der Feuerwehr (NRW)
- Ehrungen je Land: Bei „Auszeichnung / Ehrung“ stehen die Feuerwehr- und Brandschutz-Ehrenzeichen des gewählten Landes oben, darunter die bundesweiten wie Deutsches Feuerwehr-Ehrenkreuz, Leistungsabzeichen und Leistungsspange
- Ohne gewähltes Bundesland gibt es weiter die Vorschläge aller Länder; freier Text geht immer

## 1.21 (2026-12-07)
- Neue Seite „Jahresrückblick“ (über die Statistiken): Einsätze und Übungen, Stunden, Vergleich zum Vorjahr, Arten, Monate, Uhrzeiten, Nachtalarme, längster Einsatz, Atemschutz, Karte des Jahres und neue Einträge aus der Personalakte (Issue #43)
- Den Rückblick gibt es für jedes Jahr als PDF zum Herunterladen, erzeugt auf dem Server mit WeasyPrint; die Karte im PDF ist ein Bild aus OpenStreetMap-Kacheln mit den Einsatzorten
- In der ersten Januarwoche kommt der Rückblick fürs Vorjahr automatisch als PDF über die Kanäle aus dem Profil und per Mail an den Report-Empfänger, je Mandant einmal
- Neuer Benachrichtigungskanal E-Mail: Jeder Benutzer trägt im Profil seine Adresse ein und bekommt Wochenreport, Erinnerungen und Rückblick dann auch per Mail
- Der Elite-Admin stellt den E-Mail-Server (SMTP) jetzt unter „E-Mail“ in seiner Oberfläche ein und kann eine Testmail schicken; ohne Eintrag gelten weiter die SMTP-Werte aus der .env
- Telegram und Signal verschicken Anhänge mit, der Jahresrückblick kommt dort als PDF-Datei
- Im Profil gibt es „Jahresrückblick testweise an mich schicken“

## 1.20 (2026-12-07)
- Neues Menü „Übungen“ mit eigener Liste, getrennt von den Einsätzen: Thema, Beginn, Ende, Art (Übungsdienst, Atemschutzübung, Einsatzübung, Sonderdienst, Sonstiges), Ort, Funktion, Atemschutz und Bemerkung (Issue #42)
- Fotos zur Übung wie beim Einsatz, gespeichert im Bildordner des Mandanten unter uebungen/
- Eine Übung mit Funktion AGT und „angeschnauft“ zählt im Atemschutzpass automatisch als Einsatzübung
- Statistiken: oben Dienststunden für Einsätze, Übungen und gesamt, Zeit unter Atemschutz und ein Diagramm der Stunden je Monat
- Statistiken: Umschalter Einsätze / Übungen / Gesamt für alle Auswertungen darunter
- Übungen lassen sich als CSV und PDF exportieren
- Das Menü „+ Neu“ ist entfallen, weil Einsatz, Übung, CSV-Import und Fahrzeug direkt auf ihren Seiten angelegt werden; die Leiste wird dadurch kürzer

## 1.19 (2026-12-07)
- Neues Menü „Personalakte“ mit Foto, Name, Geburtsdatum, Feuerwehr und Eintritt, Dienstjahre und nächstes Jubiläum (10, 25, 40 Jahre) stehen oben (Issue #41)
- Lehrgänge und Qualifikationen mit Vorschlagsliste, Datum, Ort, Bemerkung und optionalem Nachweis als Foto oder PDF
- Führerscheine mit Klasse, Erwerb und Ablaufdatum; C- und D-Klassen bekommen 5 Jahre vorgeschlagen, Ampel und Erinnerung 3 Monate vorher und beim Ablauf
- Laufbahn: Verpflichtung, Beförderungen, Bestellungen (Funktion von–bis) sowie Auszeichnungen und Ehrungen; aktueller Dienstgrad und laufende Funktionen stehen oben in der Akte
- Bundesland in den Einstellungen wählbar (Rheinland-Pfalz, Baden-Württemberg), danach richten sich die vorgeschlagenen Dienstgrade und Funktionen; freier Text geht immer
- G26, UVV, Belastungsübung, Einsatzübung und Fortbildung werden jetzt in der Personalakte eingetragen, der Atemschutzpass zeigt sie nur noch an und verweist für neue Einträge auf die Akte
- Name, Geburtsdatum, Feuerwehr und die Lehrgänge AGT und CSA wurden automatisch aus dem Atemschutzpass in die Personalakte übernommen; der Pass liest AGT und CSA aus den Lehrgängen
- Foto und Nachweise liegen im Bildordner des Mandanten und sind in der Sicherung und im Bilder-Download enthalten; die Akte lässt sich als PDF exportieren

## 1.18 (2026-12-07)
- Neues Menü „Karte“: alle Einsätze mit Position auf einer OpenStreetMap-Karte, farbig nach Einsatzart, nahe Einsätze werden gruppiert (Issue #40)
- Klick auf einen Punkt zeigt Nummer, Datum, Art und Stichwort mit Link zum Einsatz
- Zeitraum wie auf der Statistikseite wählbar, Einsatzarten lassen sich ein- und ausblenden
- Hinweis, wie viele Einsätze im Zeitraum noch keine Position haben; es wird nichts nachträglich gesucht
- Die Karte lässt sich als PDF exportieren

## 1.17 (2026-12-06)
- Einsatzdetail aufgeräumt: oben Einsatzdauer, Wochentag mit Datum, Uhrzeit der Alarmierung und Stichwort (Issue #35)
- Neues Feld „Adresse“ am Einsatz. „Auf Karte suchen“ findet die Adresse über OpenStreetMap (Nominatim), danach lässt sich die Stecknadel auf die genaue Stelle ziehen oder per Klick setzen, die eingegebene Adresse bleibt dabei stehen
- Hat ein Einsatz eine Position, zeigt das Detail eine OpenStreetMap-Karte, auch im PDF-Export. Ohne Adresse oder Stecknadel gibt es keine Karte
- Die Adresssuche läuft nur auf Knopfdruck über den Server, höchstens einmal pro Sekunde und mit eigener Kennung, wie es die Nutzungsregeln von OpenStreetMap verlangen
- CSV-Export und -Import enthalten jetzt auch Adresse und Position (Spalten adresse, lat, lon), ältere Dateien lassen sich weiter importieren
- „Über Elite“ zeigt die Versionen von GitHub mit allen Commits und Links, nur die installierte und neuere Versionen sind aufgeklappt (Issue #36)
- Update-Prüfung: installierte und neueste Version auf der Seite „Über Elite“, angemeldete Benutzer sehen oben einen Hinweis, wenn ein Update da ist, der Elite-Admin bekommt dazu den Update-Befehl
- GitHub wird höchstens alle 6 Stunden abgefragt, ist es nicht erreichbar, zeigt die Seite den eingebauten Changelog

## 1.16 (2026-12-06)
- Neuer Atemschutzpass unter „Atemschutz“, einer je Mandant (Issue #32)
- Oben die Tauglichkeit als Ampel: Lehrgang, G26, Belastungsübung, UVV-Unterweisung sowie Realeinsatz oder Einsatzübung (ersatzweise eine zweite Belastungsübung). Rot heißt fehlt oder abgelaufen, gelb heißt läuft in den nächsten 3 Monaten ab
- Belastungsübung und UVV gelten bis zum 31.12. des Folgejahres, bei der G26 trägst du Ausstellung und Ablauf aus der Bescheinigung ein
- Realeinsätze kommen automatisch aus den Einsätzen mit Funktion AGT und „angeschnauft“, alle anderen Einträge (Übungen, UVV, G26, Fortbildung, Sonstiges) pflegst du im Pass
- Stammdaten des Geräteträgers: Name, Geburtsdatum, Feuerwehr, AGT-Lehrgang und optional CSA-Lehrgang
- Einsatzformular: neues Feld „Zeit unter Atemschutz (Minuten)“, auch im CSV-Export und -Import (optionale Spalte agt_dauer_min)
- Erinnerungen jeden Morgen um 8 Uhr: 3 Monate vor Ablauf und beim Ablauf, über die Kanäle aus dem Profil und per Mail an den Empfänger des Wochenreports
- Atemschutzpass als PDF exportierbar
- Datenbank heißt im Docker-Netz jetzt zusätzlich „fire-elite-db“. In der .env bei DATABASE_URL „@db:5432“ durch „@fire-elite-db:5432“ ersetzen, sonst kann „db“ in einem geteilten Netz auf eine fremde Datenbank zeigen

## 1.15 (2026-12-06)
- Mandanten: mehrere Personen auf einem Server, jede mit eigenen Einsätzen, Fahrzeugen, Einstellungen, Benutzern, Wochenreport und Bildern (Issue #27)
- Ein Mandant kann mehrere Benutzer haben, Admin und Viewer gelten innerhalb des Mandanten, Benutzernamen sind über alle Mandanten eindeutig
- Neuer Elite-Admin (ELITE_ADMIN_USERNAME und ELITE_ADMIN_PASSWORD in der .env): legt Mandanten an, benennt sie um und löscht sie, setzt das Passwort eines Mandanten-Admins zurück, sieht aber keine Einsätze
- Backups laufen jetzt nur noch beim Elite-Admin und sichern alle Mandanten zusammen, Backup-Uhrzeit und Aufbewahrung stellt er ein
- Mandanten finden in den Einstellungen unter „Datensicherung“ den CSV-Export ihrer Einsätze und alle Bilder als tar.gz
- Einsatznummern und Fahrzeugnamen zählen je Mandant, jeder Mandant beginnt bei Einsatz 1
- Bestehende Benutzer, Einsätze, Fahrzeuge, Einstellungen und Bilder werden beim ersten Start automatisch zu „Mandant 1“, die Bilder liegen danach unter data/pictures/mandant-1
- Ein älteres Backup lässt sich weiter einspielen, seine Daten landen dann ebenfalls beim ersten Mandanten

## 1.14 (2026-12-06)
- Erinnerungsbilder: im Einsatzdetail beliebig viele Fotos hochladen, ansehen, herunterladen und löschen (Issue #29)
- Die Bilder werden unverändert gespeichert unter data/pictures/Jahr/Monat/Tag/Einsatznummer-Stichwort, Stichwort ist der Text aus „Alarmierung“
- Ändern sich Einsatznummer, Datum oder Stichwort, auch durch Verschieben, Einfügen oder Löschen anderer Einsätze, werden die Ordner automatisch umbenannt
- Bilder sind nur nach Anmeldung sichtbar, Hochladen und Löschen dürfen nur Admins, beim Löschen eines Einsatzes werden seine Bilder mit gelöscht
- Backups enthalten jetzt Datenbank und Bilder (.tar), ältere .sql.gz-Backups lassen sich weiter wiederherstellen
- docker-compose.yml: neues Volume ./data/pictures, nach dem Update einmal docker compose up -d ausführen
- Wiederherstellen eines Backups in den Einstellungen hing bisher, weil die eigene Anfrage die Benutzertabelle gesperrt hielt, das ist behoben

## 1.13 (2026-12-06)
- Akzentfarbe wählbar: im Profil unter „Darstellung“ neben Hell/Dunkel gibt es Orange (Standard), Rot, Blau, Grün, Petrol und Lila (Issue #30)
- Jede Farbe ist für Hell und Dunkel getrennt abgestimmt, damit Links und Buttons gut lesbar bleiben
- Kalender-Heatmap, Balkendiagramme und das erste Tortenstück in den Statistiken folgen der gewählten Farbe, auch im PDF-Export

## 1.12 (2026-12-06)
- „Als PDF exportieren“ auf Statistiken, Dashboard, Einsatzliste und Einsatzdetail (Issue #26)
- Der Button öffnet den Druckdialog mit eigenem Druck-Layout: helles Papier, ohne Menü und Buttons, gewählter Zeitraum im Kopf, dort „Als PDF speichern“ wählen
- Einsatzliste: „Als CSV exportieren“ lädt alle Einsätze im Format des CSV-Imports herunter, die Datei lässt sich also wieder einspielen

## 1.11 (2026-12-06)
- Neue Seite „Statistiken“ mit Zeitraumauswahl wie im Dashboard (Issue #26)
- Einsätze nach Wochentag, Monat, Jahr und Uhrzeit der Alarmierung, jeweils mit dem Spitzenreiter
- Übersicht aller Kalendertage: Tage mit den meisten Einsätzen und Tage ohne Einsatz
- Einsatzdauer: Durchschnitt, Median, längster und kürzester Einsatz, Verteilung und Ø Dauer je Einsatzart
- Weitere Kennzahlen: Anteil Nacht- und Wochenendeinsätze, Ø Einsätze pro Monat, längste Serie und längste Pause

## 1.10 (2026-10-30)
- Wochenreport jetzt auch per Telegram und Signal, jede Person schaltet die Kanäle im Profil unter „Benachrichtigungen“ ein
- Handynummer für Benutzer: im eigenen Profil oder durch Admins in der Benutzerverwaltung
- Telegram wird über einen eigenen Bot verbunden, Signal über den optionalen signal-cli-Container (Einrichtung im README)
- Kanäle ohne Zugangsdaten in der .env bleiben ausgeschaltet
- Profil: „Wochenreport testweise an mich schicken“

## 1.9 (2026-10-23)
- „Über Elite“ verlinkt das Projekt auf GitHub: Quellcode, Issues und Changelog (Issue #19)

## 1.8 (2026-10-23)
- Fix: „Hell“ im Profil blieb dunkel, weil der Browser noch das alte Stylesheet aus dem Offline-Cache nutzte (Issue #18)
- Der Offline-Cache wird jetzt bei jeder neuen Version automatisch erneuert

## 1.7 (2026-10-23)
- Dark- und Light-Mode: im Profil unter „Darstellung“ wählbar (Wie Betriebssystem, Hell, Dunkel) (Issue #18)
- Standard ist „Wie Betriebssystem“: die App folgt automatisch der Hell/Dunkel-Einstellung des Geräts
- Diagramme im Dashboard passen ihre Schrift- und Gitterfarben an das Farbschema an

## 1.6 (2026-10-23)
- Fix: Einsatznummer nachträglich ändern führte zu „Internal Server Error“ (Issue #4)
- Beim Verschieben einer Einsatznummer rücken die Einsätze dazwischen in beide Richtungen nach, ohne Lücken oder doppelte Nummern
- Beim Löschen eines Einsatzes rücken die nachfolgenden Einsatznummern eins auf

## 1.5 (2026-10-23)
- README für neue Nutzer neu geschrieben: worum es geht, Funktionen und Start auf dem eigenen Server

## 1.4 (2026-10-23)
- „Über Elite“ zeigt jetzt den Changelog statt nur der Versionsnummer (Issue #9)
- Versionsnummer wird aus dieser Datei gelesen

## 1.3 (2026-10-23)
- Einsatz-Detailseite und Einsatzliste ohne seitliches Scrollen auf dem Handy (Issue #3)

## 1.2 (2026-10-23)
- Fix: „Eingesetzt = nein“ setzt das Fahrzeug auf „In Bereitstellung“ (Issue #2)

## 1.1 (2026-10-23)
- Fix: Zeiten wurden mit -1h/-2h Versatz angezeigt (Issue #5)

## 1.0 (2026-08-25)
- Initialer Release
