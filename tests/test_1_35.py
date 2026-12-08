"""1.35: Gesamtzeit unter Atemschutz in den Statistiken, filterbar nach Gerät."""
import atemschutz
import tenancy


def _einsatz(client, nummer, start, geraet, minuten):
    data = {"nummer": nummer, "start": start, "ende": start[:11] + "23:00", "ort": "Testort",
            "art": "Brand", "funktion": "AGT", "alarmierung": "B2", "eingesetzt": "on",
            "angeschnauft": "on", "agt": geraet, "agt_dauer_min": str(minuten)}
    assert client.post("/einsaetze/new", data=data).status_code == 303


def _uebung(client, start, geraet, minuten):
    r = client.post("/uebungen/new", data={
        "thema": "Atemschutz", "start": start, "ende": start[:11] + "21:00", "art": "atemschutzuebung",
        "funktion": "AGT", "angeschnauft": "on", "agt": geraet, "agt_dauer_min": str(minuten),
    })
    assert r.status_code == 303, r.text


def _eintrag(client, datum, geraet, minuten):
    r = client.post("/personalakte/atemschutz/new", data={
        "art": "belastungsuebung", "datum": datum, "geraet": geraet, "dauer_min": str(minuten)})
    assert r.status_code == 303, r.text


def test_gesamtzeit_und_filter(logged_in):
    _einsatz(logged_in, "1", "2025-05-01T10:00", "PA", 25)
    _einsatz(logged_in, "2", "2026-03-01T10:00", "CSA", 40)
    _uebung(logged_in, "2026-03-03T19:00", "PA", 20)
    _eintrag(logged_in, "2026-02-10", "PA", 15)
    _eintrag(logged_in, "2026-02-11", "Filter", 0)  # ohne Minuten

    db = tenancy.tenant_session(logged_in.tenant_id)
    try:
        alle = atemschutz.zeit_statistik(db)
        assert alle["minuten"] == 100 and alle["count"] == 4
        assert {g["key"]: g["minuten"] for g in alle["by_geraet"]} == {"PA": 60, "Filter": 0, "CSA": 40}
        assert alle["ohne_minuten"] == 1
        assert [y["label"] for y in alle["by_year"]] == ["2025", "2026"]

        pa = atemschutz.zeit_statistik(db, geraet="PA")
        assert pa["minuten"] == 60 and pa["count"] == 3
        assert {a["label"]: a["minuten"] for a in pa["by_art"]} == {
            "Realeinsatz": 25, "Einsatzübung": 20, "Belastungsübung": 15}
        assert [s["key"] for s in pa["serien"]] == ["PA"]
    finally:
        db.close()

    r = logged_in.get("/statistiken?preset=custom&from=2026-01-01&to=2026-12-31&geraet=PA")
    assert r.status_code == 200
    assert "Zeit unter Atemschutz" in r.text and "35 min" in r.text  # 20 + 15 in 2026
    r = logged_in.get("/statistiken?geraet=CSA")
    assert "40 min" in r.text
    # unbekannter Filter wird ignoriert
    assert logged_in.get("/statistiken?geraet=xyz").status_code == 200


def test_ohne_atemschutz(logged_in):
    r = logged_in.get("/statistiken")
    assert r.status_code == 200 and "Keine Zeit unter Atemschutz" in r.text
