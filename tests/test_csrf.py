from conftest import login


def test_fremde_seite_wird_abgelehnt(client, make_tenant):
    _, user, pw = make_tenant()
    r = client.post("/login", data={"username": user, "password": pw},
                    headers={"Sec-Fetch-Site": "cross-site"})
    assert r.status_code == 403
    r = client.post("/login", data={"username": user, "password": pw},
                    headers={"Origin": "https://boese.example"})
    assert r.status_code == 403
    r = client.post("/login", data={"username": user, "password": pw},
                    headers={"Referer": "https://boese.example/formular"})
    assert r.status_code == 403


def test_eigene_seite_ist_erlaubt(client, make_tenant):
    _, user, pw = make_tenant()
    r = client.post("/login", data={"username": user, "password": pw},
                    headers={"Sec-Fetch-Site": "same-origin", "Origin": "http://testserver"})
    assert r.status_code == 303


def test_origin_hinter_proxy(client, make_tenant):
    _, user, pw = make_tenant()
    r = client.post("/login", data={"username": user, "password": pw},
                    headers={"Origin": "https://elite.example", "X-Forwarded-Host": "elite.example"})
    assert r.status_code == 303


def test_angemeldet_fremde_seite_kann_nichts_loeschen(logged_in):
    r = logged_in.post("/settings/users/1/delete", headers={"Sec-Fetch-Site": "same-site"})
    assert r.status_code == 403


def test_get_bleibt_erlaubt(client):
    r = client.get("/login", headers={"Sec-Fetch-Site": "cross-site"})
    assert r.status_code == 200


def test_sicherheits_kopfzeilen(client):
    r = client.get("/login")
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["x-frame-options"] == "SAMEORIGIN"
    assert r.headers["referrer-policy"] == "same-origin"


def test_secret_key_pruefung(monkeypatch):
    import security

    monkeypatch.setenv("SECRET_KEY", "bitte-aendern-zu-einem-langen-zufallsstring")
    key, problem = security._load_secret_key()
    assert problem and len(key) == 64
    monkeypatch.setenv("SECRET_KEY", "kurz")
    assert security._load_secret_key()[1]
    monkeypatch.delenv("SECRET_KEY")
    assert security._load_secret_key()[1]
    monkeypatch.setenv("SECRET_KEY", "a" * 40)
    assert security._load_secret_key() == ("a" * 40, None)


def test_cookie_secure(monkeypatch):
    import security

    monkeypatch.delenv("COOKIE_SECURE", raising=False)
    assert not security.cookie_secure()
    monkeypatch.setenv("COOKIE_SECURE", "true")
    assert security.cookie_secure()
