"""1.40: Kopfzeile ohne Rollen-Kennzeichnung, Rolle im Tooltip (#83)."""
from conftest import login


def test_kopfzeile_rolle_im_tooltip(logged_in):
    r = logged_in.get("/")
    assert 'title="Mein Profil (angemeldet als ADMIN ' in r.text
    nav = r.text.split('class="nav-user"', 1)[1].split("</nav>", 1)[0]
    assert "role-badge" not in nav
    assert 'class="nav-user-text"' in nav


def test_kopfzeile_elite_admin(client):
    login(client, "elite", "elite-passwort")
    r = client.get("/admin")
    assert 'title="Mein Profil (angemeldet als ELITE-ADMIN elite)"' in r.text
