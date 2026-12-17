import csv
import io
from datetime import datetime

from sqlalchemy.exc import IntegrityError

import crud
import models

EXPECTED_HEADER = [
    "nummer", "start", "ende", "ort", "art", "funktion", "eingesetzt",
    "alarmierung", "bemerkungen", "einsatzmittel", "angeschnauft", "agt",
]
# Seit 1.16 (Atemschutzpass, #32) zusätzlich die Zeit unter Atemschutz in
# Minuten. Dateien ohne diese Spalte werden weiter angenommen.
EXPORT_HEADER_116 = EXPECTED_HEADER + ["agt_dauer_min"]
# Seit 1.17 (Karte, #35) zusätzlich Adresse und Position der Einsatzstelle.
EXPORT_HEADER = EXPORT_HEADER_116 + ["adresse", "lat", "lon"]


class CsvImportError(ValueError):
    pass


def _parse_bool(value, field, row_num):
    value = (value or "").strip().lower()
    if value == "true":
        return True
    if value == "false":
        return False
    raise CsvImportError(f'Zeile {row_num}: Feld "{field}" muss "true" oder "false" sein, nicht "{value}".')


def _parse_optional_bool(value, field, row_num):
    value = (value or "").strip()
    if value == "":
        return None
    return _parse_bool(value, field, row_num)


def _parse_enum(value, enum_cls, field, row_num):
    value = (value or "").strip()
    try:
        return enum_cls(value)
    except ValueError:
        allowed = ", ".join(e.value for e in enum_cls)
        raise CsvImportError(
            f'Zeile {row_num}: Feld "{field}" hat ungültigen Wert "{value}" (erlaubt: {allowed}).'
        )


def _parse_optional_enum(value, enum_cls, field, row_num):
    value = (value or "").strip()
    if value == "":
        return None
    return _parse_enum(value, enum_cls, field, row_num)


def _parse_datetime(value, field, row_num):
    value = (value or "").strip()
    try:
        dt = datetime.fromisoformat(value)
    except ValueError:
        raise CsvImportError(f'Zeile {row_num}: Feld "{field}" ist kein gültiger Zeitstempel: "{value}".')
    if dt.tzinfo is None:
        raise CsvImportError(f'Zeile {row_num}: Feld "{field}" hat keine Zeitzone: "{value}".')
    return dt


def _parse_int(value, field, row_num):
    value = (value or "").strip()
    try:
        return int(value)
    except ValueError:
        raise CsvImportError(f'Zeile {row_num}: Feld "{field}" ist keine gültige Zahl: "{value}".')


def import_csv(db, raw_bytes: bytes) -> dict:
    """Importiert Einsätze aus einer hochgeladenen CSV-Datei. Läuft in einer
    Transaktion: jeder Fehler bricht den gesamten Import ab (kein Teil-Import)."""
    try:
        text = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise CsvImportError("Datei konnte nicht als UTF-8 gelesen werden.")

    reader = csv.DictReader(io.StringIO(text))
    if reader.fieldnames is None or list(reader.fieldnames) not in (EXPECTED_HEADER, EXPORT_HEADER_116, EXPORT_HEADER):
        raise CsvImportError(
            "Spaltenüberschriften stimmen nicht mit dem erwarteten Schema überein. "
            f"Erwartet: {', '.join(EXPECTED_HEADER)}"
        )

    existing_names = {em.name for em in db.query(models.Einsatzmittel.name).all()}
    created_vehicle_names = set()
    created_funktion_names = set()
    seen_nummern = set()
    imported = 0

    try:
        for i, row in enumerate(reader, start=2):  # Zeile 1 ist der Header
            nummer = _parse_int(row["nummer"], "nummer", i)
            if nummer in seen_nummern:
                raise CsvImportError(f"Zeile {i}: Einsatznummer {nummer} kommt mehrfach in der Datei vor.")
            if db.query(models.Einsatz).filter(models.Einsatz.nummer == nummer).first():
                raise CsvImportError(f"Zeile {i}: Einsatznummer {nummer} existiert bereits in der Datenbank.")
            seen_nummern.add(nummer)

            start = _parse_datetime(row["start"], "start", i)
            ende = _parse_datetime(row["ende"], "ende", i)
            if ende < start:
                raise CsvImportError(f"Zeile {i}: „ende“ liegt vor „start“.")

            ort = (row["ort"] or "").strip()
            if not ort:
                raise CsvImportError(f'Zeile {i}: Feld "ort" darf nicht leer sein.')

            art = _parse_enum(row["art"], models.Art, "art", i)
            eingesetzt = _parse_bool(row["eingesetzt"], "eingesetzt", i)
            funktion_name = (row["funktion"] or "").strip()
            if not funktion_name:
                raise CsvImportError(f'Zeile {i}: Feld "funktion" darf nicht leer sein.')
            # unbekannte Funktionen werden wie Fahrzeuge angelegt (Issue #72)
            funktion = crud.funktion_by_name(db, funktion_name)
            if funktion is None:
                funktion = crud.get_or_create_funktion(db, funktion_name)
                created_funktion_names.add(funktion.name)

            alarmierung = (row["alarmierung"] or "").strip()
            if not alarmierung:
                raise CsvImportError(f'Zeile {i}: Feld "alarmierung" darf nicht leer sein.')

            bemerkungen = (row["bemerkungen"] or "").strip() or None
            angeschnauft = _parse_optional_bool(row["angeschnauft"], "angeschnauft", i)
            agt = _parse_optional_enum(row["agt"], models.AgtGeraet, "agt", i)
            agt_dauer_min = None
            if (row.get("agt_dauer_min") or "").strip():
                agt_dauer_min = _parse_int(row["agt_dauer_min"], "agt_dauer_min", i)
            adresse = (row.get("adresse") or "").strip() or None
            lat = lon = None
            if (row.get("lat") or "").strip() and (row.get("lon") or "").strip():
                try:
                    lat, lon = float(row["lat"]), float(row["lon"])
                except ValueError:
                    raise CsvImportError(f'Zeile {i}: "lat"/"lon" sind keine gültigen Koordinaten.')

            einsatzmittel_name = (row["einsatzmittel"] or "").strip()
            if not eingesetzt:
                einsatzmittel_name = models.BEREITSTELLUNG_EINSATZMITTEL
            if einsatzmittel_name and einsatzmittel_name not in existing_names:
                created_vehicle_names.add(einsatzmittel_name)
                existing_names.add(einsatzmittel_name)
            einsatzmittel = crud.get_or_create_einsatzmittel(db, einsatzmittel_name)

            funktion, angeschnauft, agt = crud.normalize_einsatz_fields(
                db, funktion, eingesetzt, angeschnauft, agt
            )

            db.add(
                models.Einsatz(
                    nummer=nummer,
                    start=start,
                    ende=ende,
                    ort=ort,
                    art=art,
                    funktion=funktion,
                    eingesetzt=eingesetzt,
                    alarmierung=alarmierung,
                    bemerkungen=bemerkungen,
                    einsatzmittel_id=einsatzmittel.id if einsatzmittel else None,
                    angeschnauft=angeschnauft,
                    agt=agt,
                    agt_dauer_min=agt_dauer_min if angeschnauft else None,
                    adresse=adresse,
                    lat=lat,
                    lon=lon,
                )
            )
            db.flush()
            imported += 1
    except (CsvImportError, IntegrityError):
        db.rollback()
        raise

    db.commit()
    return {"imported": imported, "created_einsatzmittel": sorted(created_vehicle_names),
            "created_funktionen": sorted(created_funktion_names)}


def export_csv(rows) -> str:
    """Alle Einsätze im selben Format, das der CSV-Import erwartet (Rundreise
    Export → Import möglich). Zeitstempel in Ortszeit mit Zeitzone."""
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(EXPORT_HEADER)

    def b(value):
        return "" if value is None else ("true" if value else "false")

    for r in rows:
        writer.writerow([
            r.nummer,
            r.start.astimezone(crud.BERLIN).isoformat(),
            r.ende.astimezone(crud.BERLIN).isoformat(),
            r.ort,
            r.art.value,
            r.funktion.name,
            b(r.eingesetzt),
            r.alarmierung,
            r.bemerkungen or "",
            r.einsatzmittel.name if r.einsatzmittel else "",
            b(r.angeschnauft),
            r.agt.value if r.agt else "",
            r.agt_dauer_min or "",
            r.adresse or "",
            "" if r.lat is None else r.lat,
            "" if r.lon is None else r.lon,
        ])
    # BOM, damit Excel Umlaute richtig erkennt; der Import liest utf-8-sig
    return "\ufeff" + out.getvalue()


UEBUNGEN_HEADER = ["start", "ende", "thema", "art", "ort", "funktion", "angeschnauft",
                   "agt", "agt_dauer_min", "bemerkung"]


def export_uebungen_csv(rows) -> str:
    """Alle Übungen (Issue #42) als CSV, Zeitstempel in Ortszeit mit Zeitzone."""
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(UEBUNGEN_HEADER)
    for r in rows:
        writer.writerow([
            r.start.astimezone(crud.BERLIN).isoformat(),
            r.ende.astimezone(crud.BERLIN).isoformat(),
            r.thema,
            r.art_label,
            r.ort or "",
            r.funktion.name if r.funktion else "",
            "true" if r.angeschnauft else "false",
            r.agt.value if r.agt else "",
            r.agt_dauer_min or "",
            r.bemerkung or "",
        ])
    return "﻿" + out.getvalue()
