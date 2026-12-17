"""1.34: Nachweise, Suche/Filter, Datenexport und Designs."""
import io
import json
import zipfile

import models
import tenancy


def _einsatz(client, nummer, ort, art="Brand", alarmierung="B2", start="2026-03-01T10:00", agt=False):
    data = {"nummer": nummer, "start": start, "ende": start[:11] + "23:00", "ort": ort,
            "art": art, "funktion": "AGT" if agt else "MA", "alarmierung": alarmierung, "eingesetzt": "on"}
    if agt:
        data.update({"angeschnauft": "on", "agt": "PA"})
    assert client.post("/einsaetze/new", data=data).status_code == 303


def _uebung(client, thema, start="2026-03-03T19:00"):
    r = client.post("/uebungen/new", data={
        "thema": thema, "start": start, "ende": start[:11] + "21:00", "art": "uebungsdienst",
    })
    assert r.status_code == 303, r.text


# ------------------------------------------------------------- Nachweise

def _atemschutz_eintrag(client, **files):
    r = client.post("/personalakte/atemschutz/new",
                    data={"art": "g26", "datum": "2026-01-10", "gueltig_bis": "2029-01-10"},
                    files=files or None)
    assert r.status_code == 303, r.text
    db = tenancy.tenant_session(client.tenant_id)
    try:
        return db.query(models.AtemschutzEintrag).order_by(models.AtemschutzEintrag.id.desc()).first().id
    finally:
        db.close()


def test_g26_mit_nachweis(logged_in):
    eid = _atemschutz_eintrag(logged_in, nachweis=("g26.pdf", b"%PDF-1.4 test", "application/pdf"))
    r = logged_in.get(f"/personalakte/atemschutz/{eid}/nachweis")
    assert r.status_code == 200 and r.content == b"%PDF-1.4 test"
    assert f"/personalakte/atemschutz/{eid}/nachweis" in logged_in.get("/atemschutz").text


def test_nachweis_nachtraeglich_ersetzen_und_entfernen(logged_in):
    eid = _atemschutz_eintrag(logged_in)
    url = f"/personalakte/atemschutz/{eid}/nachweis"
    assert logged_in.get(url).status_code == 404
    # falscher Dateityp
    r = logged_in.post(url, files={"nachweis": ("x.exe", b"MZ", "application/octet-stream")})
    assert "nachweis_typ_nur" in r.headers["location"]
    # zweimal derselbe Dateiname: der zweite ersetzt den ersten und bleibt erhalten
    logged_in.post(url, files={"nachweis": ("scan.jpg", b"eins", "image/jpeg")})
    logged_in.post(url, files={"nachweis": ("scan.jpg", b"zwei", "image/jpeg")})
    assert logged_in.get(url).content == b"zwei"
    r = logged_in.post(url + "/delete")
    assert "nachweis_deleted" in r.headers["location"]
    assert logged_in.get(url).status_code == 404


def test_nachweis_fuer_lehrgang_nachtraeglich(logged_in):
    r = logged_in.post("/personalakte/eintraege/new", data={"bereich": "lehrgang", "titel": "Maschinist"})
    assert r.status_code == 303
    db = tenancy.tenant_session(logged_in.tenant_id)
    eid = db.query(models.AkteEintrag).filter(models.AkteEintrag.titel == "Maschinist").one().id
    db.close()
    url = f"/personalakte/eintraege/{eid}/nachweis"
    logged_in.post(url, files={"nachweis": ("urkunde.pdf", b"%PDF urkunde", "application/pdf")})
    assert logged_in.get(url).content == b"%PDF urkunde"
    assert "Nachweis entfernen" in logged_in.get("/personalakte").text


def test_nachweis_anderer_mandant(client, make_tenant):
    from conftest import login

    _, a_user, a_pw = make_tenant()
    _, b_user, b_pw = make_tenant()
    login(client, a_user, a_pw)
    r = client.post("/personalakte/atemschutz/new",
                    data={"art": "uvv", "datum": "2026-02-01"},
                    files={"nachweis": ("uvv.pdf", b"%PDF geheim", "application/pdf")})
    assert r.status_code == 303
    db = tenancy.system_session()
    eid = db.query(models.AtemschutzEintrag).order_by(models.AtemschutzEintrag.id.desc()).first().id
    db.close()
    client.get("/logout")
    login(client, b_user, b_pw)
    assert client.get(f"/personalakte/atemschutz/{eid}/nachweis").status_code == 404
    assert client.post(f"/personalakte/atemschutz/{eid}/nachweis/delete").status_code == 404


# ------------------------------------------------------------ Suche

def test_suche_einsaetze(logged_in):
    _einsatz(logged_in, 1, "Nordstadt", alarmierung="B3 Dachstuhl", start="2025-06-01T10:00")
    _einsatz(logged_in, 2, "Südstadt", art="TH", alarmierung="TH Öl", agt=True)
    _einsatz(logged_in, 3, "Weststadt", alarmierung="B1 Mülleimer 100%")

    def treffer(**params):
        html = logged_in.get("/einsaetze", params=params).text
        return {o for o in ("Nordstadt", "Südstadt", "Weststadt") if o in html}

    assert treffer() == {"Nordstadt", "Südstadt", "Weststadt"}
    assert treffer(q="dachstuhl") == {"Nordstadt"}
    assert treffer(q="stadt öl") == {"Südstadt"}  # alle Wörter müssen passen
    assert treffer(q="100%") == {"Weststadt"}      # % ist kein Platzhalter
    assert treffer(q="2") == {"Südstadt"}           # Einsatznummer
    assert treffer(jahr=2025) == {"Nordstadt"}
    assert treffer(art="TH") == {"Südstadt"}
    assert treffer(agt=1) == {"Südstadt"}
    assert "von 3" in logged_in.get("/einsaetze", params={"art": "TH"}).text
    csv = logged_in.get("/einsaetze/export.csv", params={"art": "TH"}).text
    assert "Südstadt" in csv and "Nordstadt" not in csv


def test_suche_uebungen(logged_in):
    _uebung(logged_in, "Leitern vornehmen")
    _uebung(logged_in, "Atemschutz Hitze", start="2025-02-03T19:00")
    html = logged_in.get("/uebungen", params={"q": "leiter"}).text
    assert "Leitern vornehmen" in html and "Atemschutz Hitze" not in html
    html = logged_in.get("/uebungen", params={"jahr": 2025}).text
    assert "Atemschutz Hitze" in html and "Leitern vornehmen" not in html


# ---------------------------------------------------------- Datenexport

def test_export_zip(logged_in):
    _einsatz(logged_in, 5, "Exportdorf")
    _uebung(logged_in, "Exportübung")
    _atemschutz_eintrag(logged_in, nachweis=("g26.pdf", b"%PDF export", "application/pdf"))
    r = logged_in.get("/settings/export.zip")
    assert r.status_code == 200
    assert r.headers["content-type"] == "application/zip"
    zf = zipfile.ZipFile(io.BytesIO(r.content))
    names = zf.namelist()
    assert {"LIESMICH.txt", "einsaetze.csv", "uebungen.csv", "daten.json"} <= set(names)
    assert "Exportdorf" in zf.read("einsaetze.csv").decode("utf-8-sig")
    assert "Exportübung" in zf.read("uebungen.csv").decode("utf-8-sig")
    daten = json.loads(zf.read("daten.json"))
    assert daten["einsaetze"][0]["ort"] == "Exportdorf"
    assert daten["users"] and all("password_hash" not in u and "totp_secret" not in u for u in daten["users"])
    nachweise = [n for n in names if n.startswith("dateien/personalakte/nachweise/atemschutz/")]
    assert len(nachweise) == 1 and zf.read(nachweise[0]) == b"%PDF export"


def test_export_zip_nur_eigener_mandant(client, make_tenant):
    from conftest import login

    _, a_user, a_pw = make_tenant()
    _, b_user, b_pw = make_tenant()
    login(client, a_user, a_pw)
    _einsatz(client, 1, "Nur-bei-A")
    client.get("/logout")
    login(client, b_user, b_pw)
    zf = zipfile.ZipFile(io.BytesIO(client.get("/settings/export.zip").content))
    assert "Nur-bei-A" not in zf.read("daten.json").decode()
    assert "Nur-bei-A" not in zf.read("einsaetze.csv").decode("utf-8-sig")


def test_export_reimport(logged_in, make_tenant, client):
    """Die einsaetze.csv aus dem ZIP lässt sich in einem anderen Mandanten einspielen."""
    from conftest import login

    _einsatz(logged_in, 9, "Umzugsort")
    data = zipfile.ZipFile(io.BytesIO(logged_in.get("/settings/export.zip").content)).read("einsaetze.csv")
    logged_in.get("/logout")
    _, user, pw = make_tenant()
    login(client, user, pw)
    r = client.post("/einsaetze/import", files={"file": ("einsaetze.csv", data, "text/csv")})
    assert r.status_code in (200, 303)
    assert "Umzugsort" in client.get("/einsaetze").text


# --------------------------------------------------------------- Designs

def test_design_auswahl(logged_in):
    assert "data-design" not in logged_in.get("/").text
    r = logged_in.post("/profile/theme", data={"theme": "dark", "accent": "blau", "design": "leitstelle"})
    assert r.status_code == 303
    html = logged_in.get("/").text
    assert 'data-design="leitstelle"' in html and 'data-theme="dark"' in html
    logged_in.post("/profile/theme", data={"theme": "dark", "accent": "blau", "design": "gibtsnicht"})
    assert 'data-design="leitstelle"' in logged_in.get("/").text
    for design in ("einsatzbuch", "signal", "wache", "standard"):
        logged_in.post("/profile/theme", data={"theme": "system", "accent": "orange", "design": design})
        html = logged_in.get("/profile").text
        assert (f'data-design="{design}"' in html) == (design != "standard")
    assert logged_in.get("/static/designs.css").status_code == 200
