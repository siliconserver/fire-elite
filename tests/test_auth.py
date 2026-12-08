import pyotp

import security
from conftest import login


def test_login_ok_und_falsch(client, make_tenant):
    _, user, pw = make_tenant()
    r = login(client, user, "falsch")
    assert r.status_code == 401
    assert "Benutzername oder Passwort falsch" in r.text
    r = login(client, user.upper(), pw)  # Groß-/Kleinschreibung egal
    assert r.status_code == 303
    assert client.get("/").status_code == 200


def test_sperre_nach_fehlversuchen(client, make_tenant):
    _, user, pw = make_tenant()
    for _ in range(security.MAX_FAILURES - 1):
        assert login(client, user, "falsch").status_code == 401
    r = login(client, user, "falsch")
    assert r.status_code == 429
    assert "gesperrt" in r.text
    # auch das richtige Passwort hilft während der Sperre nicht
    r = login(client, user, pw)
    assert r.status_code == 429
    assert client.get("/").status_code == 303


def test_sperre_gilt_auch_fuer_unbekannte_namen(client):
    for _ in range(security.MAX_FAILURES):
        r = login(client, "gibt-es-nicht", "x")
    assert r.status_code == 429


def test_erfolg_setzt_zaehler_zurueck(client, make_tenant):
    _, user, pw = make_tenant()
    for _ in range(security.MAX_FAILURES - 1):
        login(client, user, "falsch")
    assert login(client, user, pw).status_code == 303
    client.get("/logout")
    for _ in range(security.MAX_FAILURES - 1):
        assert login(client, user, "falsch").status_code == 401


def test_2fa_sperre(client, make_tenant):
    import models
    import tenancy

    _, user, pw = make_tenant()
    secret = pyotp.random_base32()
    db = tenancy.system_session()
    u = db.query(models.User).filter(models.User.username == user).one()
    u.totp_secret, u.totp_enabled = secret, True
    db.commit()
    db.close()

    assert login(client, user, pw).headers["location"] == "/login/2fa"
    for _ in range(security.MAX_FAILURES - 1):
        assert client.post("/login/2fa", data={"code": "000000"}).status_code == 401
    r = client.post("/login/2fa", data={"code": "000000"})
    assert r.status_code == 429
    # halbe Anmeldung ist verworfen, auch mit richtigem Code geht es nicht weiter
    r = client.post("/login/2fa", data={"code": pyotp.TOTP(secret).now()})
    assert r.headers["location"] == "/login"


def test_2fa_ok(client, make_tenant):
    import models
    import tenancy

    _, user, pw = make_tenant()
    secret = pyotp.random_base32()
    db = tenancy.system_session()
    u = db.query(models.User).filter(models.User.username == user).one()
    u.totp_secret, u.totp_enabled = secret, True
    db.commit()
    db.close()

    login(client, user, pw)
    r = client.post("/login/2fa", data={"code": pyotp.TOTP(secret).now()})
    assert r.status_code == 303 and r.headers["location"] == "/"


def test_throttle_laeuft_ab():
    now = [0.0]
    t = security.Throttle(max_failures=2, window=60, lock=30, clock=lambda: now[0])
    assert t.fail("k") == 0
    assert t.fail("k") == 30
    assert t.locked_for("k") > 0
    now[0] = 31
    assert t.locked_for("k") == 0
    # alte Fehlversuche außerhalb des Fensters zählen nicht
    t.fail("k")
    now[0] = 200
    assert t.fail("k") == 0


def test_passwort_hash_kompatibel():
    import auth

    # Hash aus passlib/bcrypt 4 (bis 1.32) muss weiter passen
    alt = "$2b$12$9yVhaePRIdOiWcM6em4VpevDRnsx4QgE7z9i/QNp6cK1OkhPZZ2g2"
    assert auth.verify_password("geheim", alt)
    assert not auth.verify_password("anders", alt)
    # langes Passwort mit Umlauten (über 72 Byte), ebenfalls aus passlib
    assert auth.verify_password("ä" * 50, "$2b$12$hfAK1OTSye1vmKY9W4pkXO15oTI/sgvbFambwEsv4uIEcKrEcIxCa")
    h = auth.hash_password("x" * 100)  # länger als 72 Byte: wird gekürzt wie früher
    assert auth.verify_password("x" * 100, h)
    assert not auth.verify_password("x", "kein-hash")
