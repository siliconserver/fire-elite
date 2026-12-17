"""Mandanten sehen nur ihre eigenen Daten."""
from conftest import login


def _einsatz_anlegen(client, nummer=1, ort="Musterstadt"):
    r = client.post("/einsaetze/new", data={
        "nummer": nummer,
        "start": "2026-03-01T10:00",
        "ende": "2026-03-01T11:30",
        "ort": ort,
        "art": "Brand",
        "funktion": "AGT",
        "alarmierung": "B2 Zimmerbrand",
        "eingesetzt": "on",
    })
    assert r.status_code == 303, r.text
    return r


def _einsatz_id(tenant_id, nummer):
    import models
    import tenancy

    db = tenancy.tenant_session(tenant_id)
    try:
        return db.query(models.Einsatz).filter(models.Einsatz.nummer == nummer).one().id
    finally:
        db.close()


def test_einsatz_anlegen_und_anzeigen(logged_in):
    _einsatz_anlegen(logged_in, nummer=7, ort="Feuerdorf")
    r = logged_in.get("/einsaetze")
    assert r.status_code == 200
    assert "Feuerdorf" in r.text
    eid = _einsatz_id(logged_in.tenant_id, 7)
    assert logged_in.get(f"/einsaetze/{eid}").status_code == 200


def test_anderer_mandant_sieht_nichts(client, make_tenant):
    a_tenant, a_user, a_pw = make_tenant()
    b_tenant, b_user, b_pw = make_tenant()

    login(client, a_user, a_pw)
    _einsatz_anlegen(client, nummer=1, ort="Geheimort-A")
    eid = _einsatz_id(a_tenant, 1)
    client.get("/logout")

    login(client, b_user, b_pw)
    assert "Geheimort-A" not in client.get("/einsaetze").text
    assert client.get(f"/einsaetze/{eid}").status_code == 404
    r = client.post(f"/einsaetze/{eid}/delete")
    assert r.status_code == 404
    assert "Geheimort-A" not in client.get("/einsaetze/export.csv").text
    client.get("/logout")

    login(client, a_user, a_pw)
    assert "Geheimort-A" in client.get("/einsaetze").text


def test_seiten_laden(logged_in):
    for path in ("/", "/einsaetze", "/uebungen", "/statistiken", "/karte", "/personalakte",
                 "/atemschutz", "/settings/fahrzeuge", "/settings", "/profile", "/about", "/jahresrueckblick"):
        r = logged_in.get(path)
        assert r.status_code == 200, path


def test_ohne_anmeldung_umleitung(client):
    r = client.get("/einsaetze")
    assert r.status_code == 303 and r.headers["location"] == "/login"
