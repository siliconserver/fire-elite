"""1.38: Update aus der App und Elite-Verwaltung in Unterseiten (Issue #77)."""
import time

import pytest

import updates
from conftest import login

PRUEFEN = 'action="/admin/update/check"'
INSTALLIEREN = 'action="/admin/update/install"'


@pytest.fixture
def elite(client):
    r = login(client, "elite", "elite-passwort")
    assert r.status_code == 303, r.text
    return client


@pytest.fixture
def update_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(updates, "UPDATE_DIR", str(tmp_path))
    # GitHub kennt eine neuere Version, ohne echten Abruf
    monkeypatch.setitem(updates._cache, "data", {"versions": [], "unreleased": [], "latest": "999.0"})
    monkeypatch.setitem(updates._cache, "fetched_at", time.time())
    monkeypatch.setitem(updates._cache, "error", None)
    return tmp_path


def test_admin_unterseiten(elite):
    seiten = {
        "/admin": "Mandant anlegen",
        "/admin/email": "E-Mail-Server speichern",
        "/admin/backups": "Jetzt sichern",
        "/admin/footer": "Footer speichern",
    }
    for pfad, inhalt in seiten.items():
        r = elite.get(pfad)
        assert r.status_code == 200, pfad
        assert inhalt in r.text
        # jeweils nur der eigene Bereich
        for anderer, fremd in seiten.items():
            if anderer != pfad:
                assert fremd not in r.text, (pfad, fremd)
        assert f'href="{pfad}" class="active" aria-current="page"' in r.text
    # Menü oben: Unterseiten und „Über Fire Elite“
    r = elite.get("/admin/email")
    assert '<a href="/admin/email">E-Mail</a>' in r.text
    assert '<a href="/about">Über Fire Elite</a>' in r.text


def test_speichern_fuehrt_zur_unterseite(elite):
    r = elite.post("/admin/smtp", data={"smtp_host": "", "smtp_tls": "starttls"})
    assert r.headers["location"] == "/admin/email?msg=smtp_saved"
    r = elite.post("/admin/footer", data={})
    assert r.headers["location"] == "/admin/footer?msg=footer_saved"
    r = elite.post("/admin/backups/nicht-da.tar/delete")
    assert r.headers["location"] == "/admin/backups?msg=backup_deleted"


def test_mandanten_admin_sieht_keine_update_knoepfe(logged_in, update_dir):
    r = logged_in.get("/about")
    assert PRUEFEN not in r.text and INSTALLIEREN not in r.text
    assert logged_in.post("/admin/update/check").status_code == 403
    assert logged_in.post("/admin/update/install").status_code == 403
    assert not (update_dir / "request").exists()


def test_ohne_updater_nur_befehl(elite, update_dir):
    r = elite.get("/about")
    assert "Update verfügbar" in r.text
    assert INSTALLIEREN not in r.text
    assert "docker compose pull &amp;&amp; docker compose up -d" in r.text
    r = elite.post("/admin/update/install")
    assert "update_no_updater" in r.headers["location"]
    assert not (update_dir / "request").exists()


def test_update_installieren(elite, update_dir):
    (update_dir / "alive").write_text(str(int(time.time())))
    r = elite.get("/about")
    assert INSTALLIEREN in r.text and PRUEFEN not in r.text

    r = elite.post("/admin/update/install")
    assert "update_requested" in r.headers["location"]
    assert (update_dir / "request").read_text().split()[1] == "999.0"
    r = elite.get("/about")
    assert "Update läuft" in r.text and 'id="update-laeuft"' in r.text
    assert elite.get("/admin/update/status").json()["state"] == "requested"
    # doppelt klicken startet kein zweites Update
    assert "update_running" in elite.post("/admin/update/install").headers["location"]

    # Updater hat übernommen und ist fertig, aber gescheitert
    (update_dir / "request").unlink()
    (update_dir / "started").write_text(str(int(time.time())))
    assert elite.get("/admin/update/status").json()["state"] == "running"
    (update_dir / "update.log").write_text("pull access denied\n")
    (update_dir / "exitcode").write_text("1\n")
    r = elite.get("/about")
    assert "fehlgeschlagen" in r.text and "pull access denied" in r.text
    # danach lässt es sich erneut anfordern
    assert "update_requested" in elite.post("/admin/update/install").headers["location"]


def test_veralteter_updater_zaehlt_nicht(update_dir):
    (update_dir / "alive").write_text(str(int(time.time()) - 120))
    assert not updates.updater_aktiv()
    assert updates.request_install("1.0") == "update_no_updater"


def test_auf_updates_pruefen(elite, update_dir, monkeypatch):
    aufrufe = []
    monkeypatch.setattr(updates, "refresh", lambda v, force=False: aufrufe.append(force))
    monkeypatch.setitem(updates._cache, "data", {"versions": [], "unreleased": [], "latest": "0.1"})
    r = elite.get("/about")
    assert "Auf dem neuesten Stand" in r.text and PRUEFEN in r.text
    # gerade erst geprüft: höchstens einmal pro Minute
    assert "update_none" in elite.post("/admin/update/check").headers["location"]
    assert aufrufe == []
    monkeypatch.setitem(updates._cache, "fetched_at", 0.0)
    elite.post("/admin/update/check")
    assert aufrufe[:1] == [True]


def test_feste_version_hinweis(elite, update_dir, monkeypatch):
    monkeypatch.setattr(updates, "ELITE_TAG", "1.30")
    assert "ELITE_TAG=1.30" in elite.get("/about").text
    monkeypatch.setattr(updates, "ELITE_TAG", "latest")
    assert "ELITE_TAG=" not in elite.get("/about").text
