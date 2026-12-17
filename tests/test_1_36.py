"""1.36: Funktionen einstellbar (Issue #72), Fahrzeuge umbenennen (Issue #73)."""
from sqlalchemy import text

import atemschutz
import models
import tenancy

from test_migrationen import leere_db  # noqa: F401  (Fixture)


def _einsatz(client, nummer, funktion, **extra):
    data = {"nummer": nummer, "start": "2026-05-01T10:00", "ende": "2026-05-01T11:00", "ort": "Testort",
            "art": "Brand", "funktion": funktion, "alarmierung": "B2", "eingesetzt": "on", **extra}
    assert client.post("/einsaetze/new", data=data).status_code == 303


def _funktionen(client):
    db = tenancy.tenant_session(client.tenant_id)
    try:
        return {f.name: f for f in db.query(models.Funktion).all()}
    finally:
        db.close()


def test_standardfunktionen_und_eigene(logged_in):
    f = _funktionen(logged_in)
    assert set(f) == {"TM", "AGT", "MA", "FEZ", "GF", "EL", "In Bereitstellung"}
    assert f["AGT"].kennung == "agt" and f["In Bereitstellung"].kennung == "bereitstellung"

    r = logged_in.post("/settings/funktionen/new", data={"name": "Melder"})
    assert r.status_code == 303 and "funktion_created" in r.headers["location"]
    # doppelt, auch in anderer Schreibweise
    logged_in.post("/settings/funktionen/new", data={"name": "melder"})
    assert list(_funktionen(logged_in)).count("melder") == 0

    _einsatz(logged_in, "1", "Melder")
    r = logged_in.get("/einsaetze/new")
    assert ">Melder</option>" in r.text
    assert "Melder" in logged_in.get("/einsaetze").text
    assert "Melder" in logged_in.get("/settings/funktionen").text


def test_umbenennen_behaelt_zuordnung(logged_in):
    _einsatz(logged_in, "1", "AGT", angeschnauft="on", agt="PA", agt_dauer_min="20")
    agt = _funktionen(logged_in)["AGT"]
    r = logged_in.post(f"/settings/funktionen/{agt.id}/rename", data={"name": "Atemschutz"})
    assert "funktion_renamed" in r.headers["location"]
    assert "AGT" not in _funktionen(logged_in)

    db = tenancy.tenant_session(logged_in.tenant_id)
    try:
        e = db.query(models.Einsatz).one()
        assert e.funktion.name == "Atemschutz" and e.funktion.is_agt and e.angeschnauft
        # Atemschutzpass hängt an der Kennung, nicht am Namen
        assert atemschutz.zeit_statistik(db)["minuten"] == 20
    finally:
        db.close()
    # Filter nach dem neuen Namen
    assert "Testort" in logged_in.get("/einsaetze?funktion=Atemschutz").text


def test_loeschen_nur_ohne_einsatz_und_uebung(logged_in):
    logged_in.post("/settings/funktionen/new", data={"name": "Melder"})
    melder = _funktionen(logged_in)["Melder"]
    r = logged_in.post("/uebungen/new", data={
        "thema": "Funk", "start": "2026-03-03T19:00", "ende": "2026-03-03T21:00",
        "art": "uebungsdienst", "funktion": "Melder"})
    assert r.status_code == 303

    logged_in.post(f"/settings/funktionen/{melder.id}/delete")
    assert "Melder" in _funktionen(logged_in)  # in einer Übung verwendet

    # reservierte Funktionen lassen sich nie löschen
    for name in ("AGT", "In Bereitstellung"):
        logged_in.post(f"/settings/funktionen/{_funktionen(logged_in)[name].id}/delete")
        assert name in _funktionen(logged_in)

    fez = _funktionen(logged_in)["FEZ"]
    r = logged_in.post(f"/settings/funktionen/{fez.id}/delete")
    assert "funktion_deleted" in r.headers["location"]
    assert "FEZ" not in _funktionen(logged_in)


def test_nicht_eingesetzt_bekommt_bereitstellung(logged_in):
    data = {"nummer": "1", "start": "2026-05-01T10:00", "ende": "2026-05-01T11:00", "ort": "X",
            "art": "TH", "funktion": "AGT", "alarmierung": "TH1"}
    assert logged_in.post("/einsaetze/new", data=data).status_code == 303
    db = tenancy.tenant_session(logged_in.tenant_id)
    try:
        assert db.query(models.Einsatz).one().funktion.is_bereitstellung
    finally:
        db.close()


def test_fahrzeug_umbenennen(logged_in):
    logged_in.post("/fahrzeuge/new", data={"name": "HLF 20"})
    logged_in.post("/fahrzeuge/new", data={"name": "DLK"})
    db = tenancy.tenant_session(logged_in.tenant_id)
    em = {e.name: e.id for e in db.query(models.Einsatzmittel).all()}
    db.close()
    _einsatz(logged_in, "1", "MA", einsatzmittel_id=str(em["HLF 20"]))

    r = logged_in.post(f"/fahrzeuge/{em['HLF 20']}/rename", data={"name": "HLF 20/1"})
    assert "fahrzeug_renamed" in r.headers["location"]
    assert "HLF 20/1" in logged_in.get(f"/einsaetze?fahrzeug={em['HLF 20']}").text

    # Name schon vergeben, reservierter Name, reserviertes Fahrzeug: alles bleibt
    logged_in.post(f"/fahrzeuge/{em['DLK']}/rename", data={"name": "HLF 20/1"})
    logged_in.post(f"/fahrzeuge/{em['DLK']}/rename", data={"name": models.BEREITSTELLUNG_EINSATZMITTEL})
    logged_in.post(f"/fahrzeuge/{em[models.BEREITSTELLUNG_EINSATZMITTEL]}/rename", data={"name": "Weg"})
    db = tenancy.tenant_session(logged_in.tenant_id)
    try:
        assert {e.name for e in db.query(models.Einsatzmittel).all()} == {
            "HLF 20/1", "DLK", models.BEREITSTELLUNG_EINSATZMITTEL}
    finally:
        db.close()
    # verwendetes Fahrzeug lässt sich nicht löschen
    logged_in.post(f"/fahrzeuge/{em['HLF 20']}/delete")
    assert "HLF 20/1" in logged_in.get("/settings/fahrzeuge").text


def test_csv_import_legt_funktion_an(logged_in):
    csv = ("nummer,start,ende,ort,art,funktion,eingesetzt,alarmierung,bemerkungen,einsatzmittel,angeschnauft,agt\n"
           "7,2026-01-01T10:00:00+01:00,2026-01-01T11:00:00+01:00,Ort,TH,Maschinist,true,TH1,,,,\n"
           "8,2026-01-02T10:00:00+01:00,2026-01-02T11:00:00+01:00,Ort,TH,agt,true,TH1,,,true,PA\n")
    r = logged_in.post("/einsaetze/import", files={"file": ("e.csv", csv.encode(), "text/csv")})
    assert r.status_code == 303, r.text
    f = _funktionen(logged_in)
    assert "Maschinist" in f
    db = tenancy.tenant_session(logged_in.tenant_id)
    try:
        e8 = db.query(models.Einsatz).filter(models.Einsatz.nummer == 8).one()
        assert e8.funktion.is_agt and e8.angeschnauft
    finally:
        db.close()


def test_migration_aus_festem_enum(leere_db):  # noqa: F811
    """Datenbank aus 1.35: Spalte funktion als Enum wird zu funktion_id."""
    import schema

    schema.upgrade_database(leere_db)
    with leere_db.begin() as conn:
        # Stand 1.35 nachbauen
        conn.execute(text("ALTER TABLE einsaetze DROP COLUMN funktion_id"))
        conn.execute(text("ALTER TABLE uebungen DROP COLUMN funktion_id"))
        conn.execute(text("DROP TABLE funktionen"))
        conn.execute(text("CREATE TYPE funktion AS ENUM ('tm','agt','ma','fez','gf','el','in_bereitstellung')"))
        conn.execute(text("ALTER TABLE einsaetze ADD COLUMN funktion funktion NOT NULL"))
        conn.execute(text("ALTER TABLE uebungen ADD COLUMN funktion funktion"))
        conn.execute(text("UPDATE alembic_version SET version_num = '0002'"))
        t = conn.execute(text("INSERT INTO tenants (name) VALUES ('A') RETURNING id")).scalar()
        conn.execute(text(
            "INSERT INTO einsaetze (tenant_id, nummer, start, ende, ort, art, funktion, eingesetzt, alarmierung)"
            " VALUES (:t, 1, now(), now(), 'O', 'th', 'agt', true, 'X'),"
            "        (:t, 2, now(), now(), 'O', 'th', 'in_bereitstellung', false, 'X')"), {"t": t})
        conn.execute(text(
            "INSERT INTO uebungen (tenant_id, start, ende, thema, art, funktion, angeschnauft)"
            " VALUES (:t, now(), now(), 'U', 'sonstiges', 'gf', false),"
            "        (:t, now(), now(), 'V', 'sonstiges', NULL, false)"), {"t": t})

    schema.upgrade_database(leere_db)
    with leere_db.connect() as conn:
        rows = conn.execute(text(
            "SELECT e.nummer, f.name, f.kennung FROM einsaetze e JOIN funktionen f ON f.id = e.funktion_id"
            " ORDER BY e.nummer")).all()
        assert [tuple(r) for r in rows] == [(1, "AGT", "agt"), (2, "In Bereitstellung", "bereitstellung")]
        rows = conn.execute(text(
            "SELECT u.thema, f.name FROM uebungen u LEFT JOIN funktionen f ON f.id = u.funktion_id"
            " ORDER BY u.thema")).all()
        assert [tuple(r) for r in rows] == [("U", "GF"), ("V", None)]
        assert conn.execute(text("SELECT count(*) FROM funktionen")).scalar() == 7
        assert conn.execute(text("SELECT count(*) FROM pg_type WHERE typname = 'funktion'")).scalar() == 0


def test_einstellungen_unterseiten(logged_in):
    for pfad, text in (("/settings", "Bundesland"), ("/settings/funktionen", "Neue Funktion"),
                       ("/settings/fahrzeuge", "Neues Einsatzmittel"), ("/settings/benutzer", "Neuen Benutzer"),
                       ("/settings/sicherung", "Alles als ZIP")):
        r = logged_in.get(pfad)
        assert r.status_code == 200 and text in r.text, pfad
    r = logged_in.get("/fahrzeuge", follow_redirects=False)
    assert r.headers["location"] == "/settings/fahrzeuge"
    r = logged_in.post("/fahrzeuge/new", data={"name": "ELW"}, follow_redirects=False)
    assert r.headers["location"].startswith("/settings/fahrzeuge")
