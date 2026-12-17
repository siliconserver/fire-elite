"""CSV-/Excel-Import für Übungen (Issue #42).

Zweistufig: erst wird die Datei gelesen und jede Zeile geprüft (Vorschau),
dann übernimmt der Benutzer die korrigierten Zeilen. Erkannt werden

- der eigene CSV-Export von Elite (start, ende, thema, art, ort, ...),
- deutsche Spaltennamen (Thema, Beginn, Ende, Art, Ort, Bemerkungen),
- der Teilnehmer-Export aus Arigon Plus (Thema, Beginn Datum, Beginn Uhr,
  Ende Datum, Ende Uhr, Status, Anmerkung, PA, Dauer PA), als .csv oder .xlsx.
"""
import csv
import io
import re
from datetime import date, datetime, time

import crud
import models

BERLIN = crud.BERLIN
MAX_ROWS = 2000


class UebungImportError(ValueError):
    pass


def _norm(name) -> str:
    s = str(name or "").strip().lower()
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        s = s.replace(a, b)
    return re.sub(r"[^a-z0-9]+", "_", s).strip("_")


# Zielfeld -> erkannte Spaltennamen (normalisiert)
ALIASES = {
    "thema": ["thema", "titel", "bezeichnung", "betreff"],
    "start": ["start", "beginn", "von", "start_datum_uhrzeit", "beginn_datum_uhrzeit"],
    "start_datum": ["beginn_datum", "start_datum", "datum"],
    "start_zeit": ["beginn_uhr", "beginn_uhrzeit", "beginn_zeit", "start_uhr", "start_uhrzeit", "uhrzeit"],
    "ende": ["ende", "bis", "ende_datum_uhrzeit"],
    "ende_datum": ["ende_datum"],
    "ende_zeit": ["ende_uhr", "ende_uhrzeit", "ende_zeit"],
    "art": ["art", "uebungsart", "dienstart", "typ"],
    "ort": ["ort", "uebungsort", "ortlichkeit", "oertlichkeit"],
    "bemerkung": ["bemerkung", "bemerkungen", "anmerkung", "notiz", "notizen"],
    "funktion": ["funktion"],
    "angeschnauft": ["angeschnauft"],
    "agt": ["agt"],
    "agt_dauer_min": ["agt_dauer_min", "dauer_pa"],
    "pa": ["pa"],
    "status": ["status"],
}


def _read_csv(raw: bytes):
    for enc in ("utf-8-sig", "cp1252"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    first = text.split("\n", 1)[0]
    delim = max((";", ",", "\t"), key=first.count)
    rows = list(csv.reader(io.StringIO(text), delimiter=delim))
    if not rows:
        raise UebungImportError("Die Datei ist leer.")
    return rows[0], rows[1:]


def _read_xlsx(raw: bytes):
    try:
        import openpyxl
    except ImportError:  # pragma: no cover
        raise UebungImportError("Excel-Dateien werden auf diesem Server nicht unterstützt, bitte als CSV speichern.")
    try:
        wb = openpyxl.load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
    except Exception:
        raise UebungImportError("Die Excel-Datei konnte nicht gelesen werden.")
    best = None
    for ws in wb.worksheets:
        rows = [list(r) for r in ws.iter_rows(values_only=True)]
        if not rows:
            continue
        keys = {_norm(h) for h in rows[0]}
        score = ("thema" in keys) + bool(keys & {"start", "beginn", "beginn_datum"})
        if best is None or score > best[0]:
            best = (score, rows)
    if not best:
        raise UebungImportError("Die Excel-Datei enthält keine Tabelle.")
    rows = best[1]
    return rows[0], rows[1:]


def read_table(filename: str, raw: bytes):
    if raw[:2] == b"PK" or (filename or "").lower().endswith((".xlsx", ".xlsm")):
        header, rows = _read_xlsx(raw)
    else:
        header, rows = _read_csv(raw)
    rows = [r for r in rows if any(str(v).strip() for v in r if v is not None)]
    if len(rows) > MAX_ROWS:
        raise UebungImportError(f"Zu viele Zeilen ({len(rows)}), höchstens {MAX_ROWS} auf einmal.")
    return header, rows


def map_columns(header):
    """Zielfeld -> Spaltenindex für alle erkannten Spalten."""
    index = {}
    normed = [_norm(h) for h in header]
    for field, names in ALIASES.items():
        for name in names:
            if name in normed:
                index[field] = normed.index(name)
                break
    has_start = "start" in index or "start_datum" in index
    if "thema" not in index or not has_start:
        raise UebungImportError(
            "Spalten nicht erkannt. Nötig sind mindestens „Thema“ und „Beginn“ "
            "(oder „Beginn Datum“ und „Beginn Uhr“ wie im Arigon-Export)."
        )
    return index


# ------------------------------------------------------------ Werte parsen --

def _parse_date(v):
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    s = str(v or "").strip()
    for fmt in ("%d.%m.%Y", "%d.%m.%y", "%Y-%m-%d"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            pass
    return None


def _parse_time(v):
    if isinstance(v, datetime):
        return v.time()
    if isinstance(v, time):
        return v
    s = str(v or "").strip().replace(".", ":")
    for fmt in ("%H:%M", "%H:%M:%S"):
        try:
            return datetime.strptime(s, fmt).time()
        except ValueError:
            pass
    return None


def _parse_dt(v):
    """Datum mit Uhrzeit in vielen Schreibweisen, ohne Zeitzone = Europe/Berlin."""
    if isinstance(v, datetime):
        dt = v
    else:
        s = str(v or "").strip()
        if not s:
            return None
        dt = None
        try:
            dt = datetime.fromisoformat(s)
        except ValueError:
            for fmt in ("%d.%m.%Y %H:%M", "%d.%m.%Y %H:%M:%S", "%d.%m.%Y, %H:%M", "%d.%m.%y %H:%M"):
                try:
                    dt = datetime.strptime(s, fmt)
                    break
                except ValueError:
                    pass
        if dt is None:
            return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=BERLIN)
    return dt.astimezone(BERLIN)


def _combine(d, t):
    d, t = _parse_date(d), _parse_time(t)
    if d is None or t is None:
        return None
    return datetime.combine(d, t).replace(tzinfo=BERLIN)


def match_art(value):
    """Art-Schlüssel zu Schlüssel oder Bezeichnung, leer = Übungsdienst, unbekannt = None."""
    s = str(value or "").strip()
    if not s:
        return "uebungsdienst"
    n = _norm(s)
    for key, label in models.UEBUNG_ARTEN.items():
        if n in (key, _norm(label)):
            return key
    return None


def _match_funktion(db, value):
    """Name einer eingestellten Funktion (Issue #72), unbekannte bleiben leer."""
    f = crud.funktion_by_name(db, str(value or ""))
    return f.name if f and not f.is_bereitstellung else ""


def _match_agt(value):
    s = str(value or "").strip().lower()
    for g in models.AgtGeraet:
        if s == g.value.lower():
            return g.value
    return ""


def _truthy(value):
    return str(value or "").strip().lower() in ("1", "true", "ja", "x", "wahr")


def _cell(row, index, field):
    i = index.get(field)
    if i is None or i >= len(row):
        return None
    return row[i]


def _text(v):
    return "" if v is None else str(v).strip()


def _minutes(v):
    s = _text(v).replace(",", ".")
    if not s:
        return ""
    if ":" in s:
        h, _, m = s.partition(":")
        try:
            return str(int(h) * 60 + int(m))
        except ValueError:
            return ""
    try:
        return str(int(float(s)))
    except ValueError:
        return ""


def _local(dt):
    return dt.astimezone(BERLIN).strftime("%Y-%m-%dT%H:%M") if dt else ""


def validate(row: dict, existing: set) -> list:
    """Prüft eine Vorschauzeile (Felder als Formularwerte) und gibt Fehler zurück."""
    errors = []
    if not row["thema"].strip():
        errors.append("Thema fehlt")
    start = ende = None
    try:
        start = datetime.strptime(row["start"], "%Y-%m-%dT%H:%M")
    except ValueError:
        errors.append("Beginn fehlt oder ungültig")
    try:
        ende = datetime.strptime(row["ende"], "%Y-%m-%dT%H:%M")
    except ValueError:
        errors.append("Ende fehlt oder ungültig")
    if start and ende and ende < start:
        errors.append("Ende liegt vor Beginn")
    if row["art"] not in models.UEBUNG_ARTEN:
        errors.append(f"Art „{row.get('art_raw') or row['art']}“ unbekannt")
    if start and (row["start"], row["thema"].strip().lower()) in existing:
        errors.append("gibt es schon")
    return errors


def existing_keys(db) -> set:
    return {(_local(u.start), (u.thema or "").strip().lower())
            for u in db.query(models.Uebung.start, models.Uebung.thema).all()}


def parse_file(db, filename: str, raw: bytes) -> dict:
    """Liest die Datei und liefert Vorschauzeilen mit Fehlern und Hinweisen."""
    header, rows = read_table(filename, raw)
    index = map_columns(header)
    existing = existing_keys(db)
    seen = set()
    result = []
    for n, r in enumerate(rows, start=2):
        if "start" in index:
            start = _parse_dt(_cell(r, index, "start"))
        else:
            start = _combine(_cell(r, index, "start_datum"), _cell(r, index, "start_zeit"))
        if "ende" in index:
            ende = _parse_dt(_cell(r, index, "ende"))
        elif "ende_datum" in index or "ende_zeit" in index:
            ende = _combine(_cell(r, index, "ende_datum") or _cell(r, index, "start_datum"),
                            _cell(r, index, "ende_zeit"))
        else:
            ende = start
        art_raw = _text(_cell(r, index, "art"))
        art = match_art(art_raw)

        funktion = _match_funktion(db, _cell(r, index, "funktion"))
        angeschnauft = _truthy(_cell(r, index, "angeschnauft"))
        agt = _match_agt(_cell(r, index, "agt"))
        dauer = _minutes(_cell(r, index, "agt_dauer_min"))
        if "pa" in index and _truthy(_cell(r, index, "pa")):  # Arigon: unter PA
            agt_name = crud.funktion_by_kennung(db, models.FUNKTION_AGT).name
            angeschnauft, agt, funktion = True, agt or "PA", funktion or agt_name

        row = {
            "zeile": n,
            "thema": _text(_cell(r, index, "thema"))[:255],
            "start": _local(start),
            "ende": _local(ende),
            "art": art or "",
            "art_raw": art_raw,
            "ort": _text(_cell(r, index, "ort"))[:255],
            "bemerkung": _text(_cell(r, index, "bemerkung")),
            "funktion": funktion,
            "angeschnauft": angeschnauft,
            "agt": agt if angeschnauft else "",
            "agt_dauer_min": dauer if angeschnauft else "",
            "hinweis": "",
        }
        row["errors"] = validate(row, existing)
        key = (row["start"], row["thema"].lower())
        if row["start"] and key in seen:
            row["errors"].append("doppelt in der Datei")
        seen.add(key)
        status = _text(_cell(r, index, "status"))
        if status and _norm(status) != "teilgenommen":
            row["hinweis"] = f"Status „{status}“"
        # Vorhandene, doppelte und nicht teilgenommene Zeilen standardmäßig abwählen
        row["use"] = not row["hinweis"] and not any(
            e in ("gibt es schon", "doppelt in der Datei") for e in row["errors"])
        result.append(row)
    return {"rows": result, "columns": sorted(index)}


def rows_from_form(form) -> list:
    """Vorschauzeilen aus dem abgeschickten Vorschau-Formular (r<i>_<feld>)."""
    count = int(form.get("count") or 0)
    rows = []
    for i in range(min(count, MAX_ROWS)):
        g = lambda f: (form.get(f"r{i}_{f}") or "")  # noqa: E731
        rows.append({
            "zeile": g("zeile"),
            "use": bool(g("use")),
            "thema": g("thema").strip()[:255],
            "start": g("start"),
            "ende": g("ende"),
            "art": g("art"),
            "art_raw": g("art_raw"),
            "ort": g("ort").strip()[:255],
            "bemerkung": g("bemerkung").strip(),
            "funktion": g("funktion"),
            "angeschnauft": bool(g("angeschnauft")),
            "agt": g("agt"),
            "agt_dauer_min": g("agt_dauer_min"),
            "hinweis": g("hinweis"),
        })
    return rows


def import_rows(db, rows: list) -> int:
    """Prüft alle ausgewählten Zeilen erneut und legt sie in einer Transaktion an.
    Gibt die Anzahl zurück oder wirft UebungImportError, wenn noch Fehler offen sind."""
    existing = existing_keys(db)
    seen = set()
    ok = True
    for row in rows:
        row["errors"] = validate(row, existing) if row["use"] else []
        key = (row["start"], row["thema"].lower())
        if row["use"]:
            if key in seen:
                row["errors"].append("doppelt in der Datei")
            seen.add(key)
        ok = ok and not row["errors"]
    if not ok:
        raise UebungImportError("Einige ausgewählte Zeilen haben noch Fehler. Bitte korrigieren oder abwählen.")

    count = 0
    for row in rows:
        if not row["use"]:
            continue
        start = datetime.strptime(row["start"], "%Y-%m-%dT%H:%M").replace(tzinfo=BERLIN)
        ende = datetime.strptime(row["ende"], "%Y-%m-%dT%H:%M").replace(tzinfo=BERLIN)
        funktion = crud.funktion_by_name(db, row["funktion"])
        if funktion and funktion.is_bereitstellung:
            funktion = None
        angeschnauft = row["angeschnauft"]
        dauer = None
        if angeschnauft and row["agt_dauer_min"].isdigit():
            dauer = int(row["agt_dauer_min"]) if 0 < int(row["agt_dauer_min"]) < 24 * 60 else None
        db.add(models.Uebung(
            start=start,
            ende=ende,
            thema=row["thema"] or "Übung",
            art=row["art"],
            ort=row["ort"] or None,
            funktion=funktion,
            angeschnauft=angeschnauft,
            agt=models.AgtGeraet(row["agt"]) if angeschnauft and row["agt"] in {g.value for g in models.AgtGeraet} else None,
            agt_dauer_min=dauer,
            bemerkung=row["bemerkung"] or None,
        ))
        count += 1
    db.commit()
    return count
