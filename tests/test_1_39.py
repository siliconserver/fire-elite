"""1.39: Kopfzeile mit Logout-Symbol (#78), Karte verlinkt die Liste (#79), Hilfe-Seite (#81)."""
import re

from conftest import login


def _einsatz(client, nummer, ort, start="2026-03-01T10:00", lat="", lon=""):
    data = {"nummer": nummer, "start": start, "ende": start[:11] + "23:00", "ort": ort,
            "art": "Brand", "funktion": "MA", "alarmierung": "B2", "eingesetzt": "on",
            "lat": lat, "lon": lon}
    assert client.post("/einsaetze/new", data=data).status_code == 303


def _nummern(html):
    return sorted(int(n) for n in re.findall(r'<a href="/einsaetze/\d+">(\d+)</a>', html))


# ---------------------------------------------------------------- #78

def test_kopfzeile_name_fuehrt_zum_profil(logged_in):
    r = logged_in.get("/")
    assert 'href="/profile" class="nav-user-name"' in r.text
    assert "nav-dropdown" not in r.text
    assert 'class="logout" title="Abmelden"' in r.text
    assert ">Logout<" not in r.text


# ---------------------------------------------------------------- #79

def test_filter_position(logged_in):
    _einsatz(logged_in, 1, "Mit", lat="49.5", lon="8.4")
    _einsatz(logged_in, 2, "Ohne")
    _einsatz(logged_in, 3, "Auch ohne", start="2025-06-01T10:00")
    assert _nummern(logged_in.get("/einsaetze?position=mit").text) == [1]
    assert _nummern(logged_in.get("/einsaetze?position=ohne").text) == [2, 3]
    # unbekannter Wert wird ignoriert
    assert _nummern(logged_in.get("/einsaetze?position=quatsch").text) == [1, 2, 3]
    # Zeitraum wie auf der Karte
    r = logged_in.get("/einsaetze?position=ohne&preset=custom&from=2026-01-01&to=2026-12-31")
    assert _nummern(r.text) == [2]
    assert "Zeitraum: 01.01.2026 bis 31.12.2026" in r.text
    assert 'href="/einsaetze?position=ohne" title="Zeitraum entfernen"' in r.text
    # CSV-Export nimmt dieselbe Auswahl
    csv = logged_in.get("/einsaetze/export.csv?position=ohne&preset=custom&from=2026-01-01").text
    assert "Ohne" in csv and "Auch ohne" not in csv
    # „Alle Daten“ ist kein Filter
    r = logged_in.get("/einsaetze?preset=all")
    assert "Zeitraum:" not in r.text, r.text[r.text.find("filter-bar"):r.text.find("filter-bar")+3000]
    assert "Zurücksetzen" not in r.text


def test_karte_verlinkt_liste(logged_in):
    _einsatz(logged_in, 1, "Mit", lat="49.5", lon="8.4")
    _einsatz(logged_in, 2, "Ohne")
    r = logged_in.get("/karte?preset=custom&from=2026-01-01&to=2026-12-31")
    assert '<a href="/einsaetze?position=mit&amp;preset=custom&amp;from=2026-01-01&amp;to=2026-12-31">1 Einsatz mit Position</a>' in r.text
    assert '<a href="/einsaetze?position=ohne&amp;preset=custom&amp;from=2026-01-01&amp;to=2026-12-31">1 Einsatz im Zeitraum ohne Position</a>' in r.text


# ---------------------------------------------------------------- #81

def test_footer_hilfe(logged_in):
    r = logged_in.get("/einsaetze")
    assert 'href="/docs/benutzer/einsaetze/" target="_blank" rel="noopener" title="Hilfe zu dieser Seite">Hilfe</a>' in r.text
    assert ">Dokumentation</a>" not in r.text


def test_hilfe_in_einstellungen(logged_in):
    r = logged_in.get("/settings/hilfe")
    assert r.status_code == 200
    assert 'href="/settings/hilfe" class="active"' in r.text
    assert "issues/new?template=fehler.yml" in r.text
    assert "issues/new?template=funktionswunsch.yml" in r.text
    assert 'href="/docs/benutzer/"' in r.text
    assert 'href="/docs/benutzer/hilfe/"' in r.text  # Footer-Link „Hilfe“ dieser Seite


def test_hilfe_nur_fuer_admins(client, make_tenant):
    _, username, password = make_tenant(role="viewer")
    login(client, username, password)
    assert client.get("/settings/hilfe").status_code == 403


def test_hilfe_fuer_elite_admin(client):
    login(client, "elite", "elite-passwort")
    r = client.get("/admin/hilfe")
    assert r.status_code == 200
    assert '<a href="/admin/hilfe">Hilfe</a>' in r.text
    assert "issues/new?template=fehler.yml" in r.text
    assert 'href="/docs/elite-admin/"' in r.text
