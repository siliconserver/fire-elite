"""Footer mit Impressum, Datenschutz und Freitext (Issue #51) und die
seitenbezogenen Links zur Dokumentation (Issue #50).

Die Texte stehen in der globalen Settings-Zeile (ohne Mandant) und werden vom
Elite-Admin gepflegt. Impressum und Datenschutz sind entweder ein Link (die
Eingabe ist nur eine URL) oder ein Text, den Elite unter /impressum bzw.
/datenschutz als eigene Seite zeigt. Beide Seiten sind ohne Anmeldung
erreichbar, wie es für ein Impressum nötig ist.
"""

import html
import logging
import re
import time

from markupsafe import Markup

logger = logging.getLogger("rechtliches")

# Footer-Daten stehen auf jeder Seite; kurz zwischenspeichern statt bei jedem
# Aufruf die Datenbank zu fragen. Speichern im Admin leert den Cache sofort.
_CACHE_SEKUNDEN = 60
_cache = {"zeit": 0.0, "daten": None}

_URL_RE = re.compile(r"^https?://\S+$")
_LINK_RE = re.compile(r"(https?://[^\s<>\"'\x00]+[^\s<>\"'\x00.,;:!?)\]])|([\w.+-]+@[\w-]+(?:\.[\w-]+)+)")
_FETT_RE = re.compile(r"\*\*(.+?)\*\*")
# Markdown-Bild ![alt](url) und Markdown-Link [Text](url), optional mit "Titel"
_MD_RE = re.compile(r'(!?)\[([^\]\n]*)\]\(\s*([^\s)]+)(?:\s+"([^"\n]*)")?\s*\)')
# Erlaubte Ziele: http(s), mailto (nur Links) und Pfade auf diesem Server.
# javascript:, data: usw. werden nicht verlinkt.
_SICHER_EXTERN_RE = re.compile(r"^https?://[^\s<>\"']+$", re.IGNORECASE)
_SICHER_MAIL_RE = re.compile(r"^mailto:[^\s<>\"']+$", re.IGNORECASE)
_SICHER_PFAD_RE = re.compile(r"^/(?!/)[^\s<>\"'\\]*$")


def _ist_url(text: str) -> bool:
    return bool(_URL_RE.match(text.strip()))


def _laden():
    import models
    import tenancy

    db = tenancy.tenant_session(None)
    try:
        s = db.query(models.Settings).filter(models.Settings.tenant_id.is_(None)).first()
        if s is None:
            return {"impressum": "", "datenschutz": "", "freitext": ""}
        return {
            "impressum": (s.footer_impressum or "").strip(),
            "datenschutz": (s.footer_datenschutz or "").strip(),
            "freitext": (s.footer_freitext or "").strip(),
        }
    except Exception:
        logger.exception("Footer-Texte nicht lesbar")
        return {"impressum": "", "datenschutz": "", "freitext": ""}
    finally:
        db.close()


def texte() -> dict:
    """Rohtexte aus der globalen Zeile (gecacht)."""
    jetzt = time.monotonic()
    if _cache["daten"] is None or jetzt - _cache["zeit"] > _CACHE_SEKUNDEN:
        _cache["daten"] = _laden()
        _cache["zeit"] = jetzt
    return _cache["daten"]


def cache_leeren():
    _cache["daten"] = None


def _link(text: str, pfad: str):
    """Ziel des Footer-Links: externe URL, eigene Seite oder None (ausgeblendet)."""
    if not text:
        return None
    if _ist_url(text):
        return {"href": text.strip(), "extern": True}
    return {"href": pfad, "extern": False}


def footer() -> dict:
    t = texte()
    return {
        "impressum": _link(t["impressum"], "/impressum"),
        "datenschutz": _link(t["datenschutz"], "/datenschutz"),
        "freitext": inline(t["freitext"]) if t["freitext"] else None,
    }


def _auto_links(roh: str) -> str:
    """Escaped den Text und macht aus Web- und E-Mail-Adressen Links."""
    teile, pos = [], 0
    for m in _LINK_RE.finditer(roh):
        teile.append(_fett(html.escape(roh[pos:m.start()])))
        ziel = html.escape(m.group(0))
        if m.group(1):
            teile.append(f'<a href="{ziel}" rel="noopener" target="_blank">{ziel}</a>')
        else:
            teile.append(f'<a href="mailto:{ziel}">{ziel}</a>')
        pos = m.end()
    teile.append(_fett(html.escape(roh[pos:])))
    return "".join(teile)


def sicheres_ziel(url: str, bild: bool = False):
    """URL, wenn sie als Link- oder Bildziel erlaubt ist, sonst None."""
    url = url.strip()
    if _SICHER_EXTERN_RE.match(url) or _SICHER_PFAD_RE.match(url):
        return url
    if not bild and _SICHER_MAIL_RE.match(url):
        return url
    return None


def _md_element(m) -> str | None:
    bild, text, url, titel = m.group(1) == "!", m.group(2), m.group(3), m.group(4)
    ziel = sicheres_ziel(url, bild=bild)
    if ziel is None:
        return None
    ziel = html.escape(ziel)
    titel_attr = f' title="{html.escape(titel)}"' if titel else ""
    if bild:
        return f'<img src="{ziel}" alt="{html.escape(text)}"{titel_attr} loading="lazy">'
    extern = ziel.lower().startswith(("http://", "https://"))
    ziel_attr = ' rel="noopener" target="_blank"' if extern else ""
    return f'<a href="{ziel}"{titel_attr}{ziel_attr}>{_fett(html.escape(text or url))}</a>'


def _verlinken(roh: str) -> str:
    """Escaped den Text; Markdown-Links/-Bilder sowie Web- und E-Mail-Adressen
    werden zu Links bzw. Bildern. Unsichere Ziele bleiben als Text stehen."""
    roh = roh.replace("\x00", "")
    elemente = []

    def platzhalter(m):
        element = _md_element(m)
        if element is None:
            return m.group(0)
        elemente.append(element)
        return f"\x00{len(elemente) - 1}\x00"

    text = _auto_links(_MD_RE.sub(platzhalter, roh))
    return re.sub(r"\x00(\d+)\x00", lambda m: elemente[int(m.group(1))], text)


def _fett(escaped: str) -> str:
    return _FETT_RE.sub(r"<strong>\1</strong>", escaped)


def inline(text: str) -> Markup:
    """Freitext für den Footer: Links, Bilder und **fett**, Zeilenumbrüche bleiben."""
    zeilen = [_verlinken(z.strip()) for z in text.splitlines() if z.strip()]
    return Markup("<br>".join(zeilen))


def als_html(text: str) -> Markup:
    """Einfaches Format für Impressum und Datenschutz: Leerzeile = neuer Absatz,
    Zeile mit # / ## = Überschrift, - am Zeilenanfang = Aufzählung,
    **fett**, [Text](url) = Link, ![Beschreibung](url) = Bild, Webadressen und
    E-Mail-Adressen werden zu Links. HTML wird nicht übernommen, sondern als Text
    angezeigt."""
    teile = []
    for block in re.split(r"\n\s*\n", text.replace("\r\n", "\n").strip()):
        zeilen = [z.rstrip() for z in block.split("\n") if z.strip()]
        if not zeilen:
            continue
        absatz = []

        def absatz_schliessen():
            if absatz:
                teile.append("<p>" + "<br>".join(absatz) + "</p>")
                absatz.clear()

        liste = []

        def liste_schliessen():
            if liste:
                teile.append("<ul>" + "".join(f"<li>{x}</li>" for x in liste) + "</ul>")
                liste.clear()

        for z in zeilen:
            roh = z.strip()
            m = re.match(r"^(#{1,3})\s+(.*)$", roh)
            if m:
                absatz_schliessen()
                liste_schliessen()
                ebene = 2 if len(m.group(1)) == 1 else 3
                teile.append(f"<h{ebene}>{_verlinken(m.group(2))}</h{ebene}>")
            elif roh.startswith(("- ", "* ")):
                absatz_schliessen()
                liste.append(_verlinken(roh[2:].strip()))
            else:
                liste_schliessen()
                absatz.append(_verlinken(roh))
        absatz_schliessen()
        liste_schliessen()
    return Markup("\n".join(teile))


# --------------------------------------------- Doku-Links je Seite (#50) --

# Längster passender Pfad gewinnt; Ziel relativ zu /docs/
DOKU_SEITEN = [
    ("/einsaetze/import", "benutzer/csv-import/"),
    ("/einsaetze", "benutzer/einsaetze/"),
    ("/uebungen", "benutzer/uebungen/"),
    ("/statistiken", "benutzer/statistiken/"),
    ("/jahresrueckblick", "benutzer/jahresrueckblick/"),
    ("/karte", "benutzer/karte/"),
    ("/personalakte", "benutzer/personalakte/"),
    ("/atemschutz", "benutzer/atemschutzpass/"),
    ("/fahrzeuge", "benutzer/fahrzeuge/"),
    ("/settings/fahrzeuge", "benutzer/fahrzeuge/"),
    ("/settings", "benutzer/einstellungen/"),
    ("/settings/hilfe", "benutzer/hilfe/"),
    ("/profile", "benutzer/profil/"),
    ("/about", "benutzer/ueber-elite/"),
    ("/login", "benutzer/anmelden/"),
    ("/admin", "elite-admin/"),
    ("/admin/email", "elite-admin/email/"),
    ("/admin/backups", "elite-admin/backups/"),
    ("/admin/footer", "elite-admin/footer/"),
    ("/admin/hilfe", "benutzer/hilfe/"),
]


def doku_link(pfad: str, elite: bool = False) -> str:
    """Passende Doku-Seite zur aufgerufenen Seite der App."""
    if pfad == "/":
        return "/docs/benutzer/dashboard/"
    if elite and pfad.startswith("/profile"):
        return "/docs/elite-admin/"
    treffer = [(p, ziel) for p, ziel in DOKU_SEITEN if pfad == p or pfad.startswith(p + "/")]
    if not treffer:
        return "/docs/"
    return "/docs/" + max(treffer, key=lambda t: len(t[0]))[1]
