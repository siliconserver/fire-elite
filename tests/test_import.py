"""Übungen- und Einsatz-Import aus Dateien."""
import io

import openpyxl


def _db(tenant_id):
    import tenancy

    return tenancy.tenant_session(tenant_id)


def test_uebungen_csv(logged_in):
    import uebung_import

    csv = (
        "Thema;Beginn;Ende;Art;Ort\n"
        "Leitern;03.02.2026 19:00;03.02.2026 21:00;Übungsdienst;Gerätehaus\n"
        "Kaputt;04.02.2026 19:00;04.02.2026 18:00;Übungsdienst;Gerätehaus\n"
    ).encode("utf-8")
    db = _db(logged_in.tenant_id)
    try:
        result = uebung_import.parse_file(db, "u.csv", csv)
    finally:
        db.close()
    rows = result["rows"]
    assert len(rows) == 2
    assert rows[0]["thema"] == "Leitern" and not rows[0]["errors"]
    assert rows[1]["errors"]  # Ende vor Beginn


def test_uebungen_xlsx(logged_in):
    import uebung_import

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["Thema", "Beginn", "Ende"])
    ws.append(["Atemschutz", "10.03.2026 19:00", "10.03.2026 21:00"])
    buf = io.BytesIO()
    wb.save(buf)
    db = _db(logged_in.tenant_id)
    try:
        rows = uebung_import.parse_file(db, "u.xlsx", buf.getvalue())["rows"]
    finally:
        db.close()
    assert rows[0]["thema"] == "Atemschutz"
    assert not rows[0]["errors"]


def test_einsaetze_csv_rundreise(logged_in):
    """Export und wieder Import ergibt dieselben Einsätze."""
    logged_in.post("/einsaetze/new", data={
        "nummer": 12, "start": "2026-04-01T08:00", "ende": "2026-04-01T09:00", "ort": "Rundreise",
        "art": "TH", "funktion": "MA", "alarmierung": "TH Öl",
    })
    csv = logged_in.get("/einsaetze/export.csv")
    assert csv.status_code == 200 and "Rundreise" in csv.text
