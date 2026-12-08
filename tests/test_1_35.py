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


# ------------------------------------------------------- Einträge bearbeiten

def _letzter(model, tenant_id):
    db = tenancy.tenant_session(tenant_id)
    try:
        return db.query(model).order_by(model.id.desc()).first()
    finally:
        db.close()


def test_atemschutz_nachweis_bearbeiten(logged_in):
    import models

    _eintrag(logged_in, "2026-02-10", "PA", 15)
    e = _letzter(models.AtemschutzEintrag, logged_in.tenant_id)
    assert f"edit-as-{e.id}" in logged_in.get("/personalakte").text
    r = logged_in.post(f"/personalakte/atemschutz/{e.id}/edit", data={
        "art": "belastungsuebung", "datum": "2026-02-12", "ort": "Strecke", "geraet": "CSA",
        "dauer_min": "30", "bemerkung": "korrigiert"})
    assert "eintrag_updated" in r.headers["location"]
    e = _letzter(models.AtemschutzEintrag, logged_in.tenant_id)
    assert (str(e.datum), e.geraet.value, e.dauer_min, e.ort, e.bemerkung) == (
        "2026-02-12", "CSA", 30, "Strecke", "korrigiert")
    # G26 ohne Ablaufdatum ist ungültig und ändert nichts
    r = logged_in.post(f"/personalakte/atemschutz/{e.id}/edit", data={"art": "g26", "datum": "2026-02-12"})
    assert "eintrag_invalid" in r.headers["location"]
    assert _letzter(models.AtemschutzEintrag, logged_in.tenant_id).art == "belastungsuebung"
    # im Pass führt „Bearbeiten“ zur Akte
    assert f"/personalakte?edit=edit-as-{e.id}" in logged_in.get("/atemschutz").text


def test_akte_eintrag_bearbeiten(logged_in):
    import models

    logged_in.post("/personalakte/eintraege/new", data={"bereich": "befoerderung", "titel": "Feuerwehrman"})
    e = _letzter(models.AkteEintrag, logged_in.tenant_id)
    r = logged_in.post(f"/personalakte/eintraege/{e.id}/edit", data={
        "bereich": "bestellung", "titel": "Gruppenführer", "datum": "2024-01-01", "bis": "2028-12-31"})
    assert "eintrag_updated" in r.headers["location"]
    e = _letzter(models.AkteEintrag, logged_in.tenant_id)
    assert (e.bereich, e.titel, str(e.bis)) == ("bestellung", "Gruppenführer", "2028-12-31")
    # Laufbahn-Einträge können nicht zu Lehrgängen werden, leerer Titel geht nicht
    logged_in.post(f"/personalakte/eintraege/{e.id}/edit", data={"bereich": "lehrgang", "titel": "X"})
    assert _letzter(models.AkteEintrag, logged_in.tenant_id).bereich == "bestellung"
    r = logged_in.post(f"/personalakte/eintraege/{e.id}/edit", data={"titel": " "})
    assert "akte_eintrag_invalid" in r.headers["location"]


def test_pass_zeigt_gesamtzeit(logged_in):
    _eintrag(logged_in, "2026-02-10", "Filter", 75)
    r = logged_in.get("/atemschutz")
    assert "Zeit unter Atemschutz" in r.text and "1 h 15 min" in r.text


# ----------------------------------------------------------- PDF-Download

def _weasyprint_da():
    try:
        import weasyprint  # noqa: F401
        return True
    except (ImportError, OSError):
        return False


def test_pdf_download(logged_in):
    import pytest

    if not _weasyprint_da():
        pytest.skip("WeasyPrint/Pango fehlt")
    html = ('<!DOCTYPE html><html data-theme="dark"><head><link rel="stylesheet" href="/static/style.css"></head>'
            '<body><h1>Statistiken</h1><img src="data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAf'
            'FcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="></body></html>')
    r = logged_in.post("/pdf", json={"html": html, "title": "Fire Elite Statistiken – Einsätze"})
    assert r.status_code == 200 and r.content.startswith(b"%PDF")
    assert r.headers["content-disposition"].startswith("attachment;")
    assert "Eins%C3%A4tze" in r.headers["content-disposition"]
    assert logged_in.post("/pdf", content=b"kein json").status_code == 400


def test_pdf_ohne_anmeldung(client):
    assert client.post("/pdf", json={"html": "<p>x</p>"}).status_code == 401


def test_pdf_laedt_nur_static_und_data():
    import pytest

    if not _weasyprint_da():
        pytest.skip("WeasyPrint/Pango fehlt")
    import pdf_export

    f = pdf_export._fetcher()
    assert f.fetch(pdf_export.BASE_URL + "static/style.css") is not None
    for url in ("http://example.com/x.png", "file:///etc/passwd",
                pdf_export.BASE_URL + "static/../main.py", pdf_export.BASE_URL + "einsaetze/1/bilder/a.jpg"):
        with pytest.raises(Exception):
            f.fetch(url)
