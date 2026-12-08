"""Personalakte (Issue #41): Stammdaten, Lehrgänge, Führerscheine, Laufbahn.

Eine Akte je Mandant, wie der Atemschutzpass. Atemschutz-Nachweise (G26, UVV,
Belastungsübung, …) werden hier eingetragen, liegen aber weiter in der
Tabelle atemschutz_eintraege; der Pass zeigt sie nur noch an. Die Lehrgänge
AGT und CSA erkennt der Pass am Namen des Lehrgangs.

Foto und Nachweise liegen im Bildordner des Mandanten unter personalakte/,
damit sie in der Sicherung und im tar.gz-Export der Bilder landen.
"""
import json
import re
import shutil
import uuid
from datetime import date
from pathlib import Path

from sqlalchemy import text

import models
import pictures
from atemschutz import WARN_MONTHS, add_months, fmt, today  # noqa: F401  (fmt für Templates)

# Bundesländer mit Kürzel, nach Namen sortiert (Kürzel RP statt RLP, wie seit 1.19 gespeichert).
BUNDESLAENDER = {
    "BW": "Baden-Württemberg",
    "BY": "Bayern",
    "BE": "Berlin",
    "BB": "Brandenburg",
    "HB": "Bremen",
    "HH": "Hamburg",
    "HE": "Hessen",
    "MV": "Mecklenburg-Vorpommern",
    "NI": "Niedersachsen",
    "NW": "Nordrhein-Westfalen",
    "RP": "Rheinland-Pfalz",
    "SL": "Saarland",
    "SN": "Sachsen",
    "ST": "Sachsen-Anhalt",
    "SH": "Schleswig-Holstein",
    "TH": "Thüringen",
}


# ------------------------------------------------- Dienstgrade (Issue #41, #47)
# Dienstgrade der Freiwilligen Feuerwehr, aufsteigend, je (männlich, weiblich).
# Quellen (Stand 12/2026):
#   BW  VwV Feuerwehrbekleidung und Dienstgrade (2022)
#   BY  § 5 AVBayFwG
#   BE  Dienstgrade der Freiwilligen Feuerwehr Berlin
#   BB  Anlage zur Verordnung GVBl. II Nr. 79/2024
#   HB  keine Landesvorschrift mit Liste gefunden: übliche Reihe
#   HH  FeuerwV HA 2019 (Erster Hauptbrandmeister, Brandinspektor), sonst übliche Reihe
#   HE  HFDV, Anlage 3 a
#   MV  FwLDAVO M-V, Anlage 1
#   NI  Niedersächsische Feuerwehrverordnung (2025), Anlage 3 Teil A
#   NW  VO über die Dienstgrade der FF NRW, Anlage 1
#   RP  Feuerwehrverordnung Rheinland-Pfalz, Anlage 3
#   SL  Brandschutzorganisationsverordnung (2008), § 13
#   SN  Sächsische Feuerwehrverordnung, Anlage 1
#   ST  LVO-FF Sachsen-Anhalt, Anlage
#   SH  Dienstgradordnung Schleswig-Holstein
#   TH  Thüringer Feuerwehr-Organisationsverordnung, Anlage 4
def _p(maennlich, weiblich=None):
    return (maennlich, weiblich or maennlich + "in")


def _erste(paar):
    m, w = paar
    return ("Erster " + m, "Erste " + w)


FMA = _p("Feuerwehrmann-Anwärter", "Feuerwehrfrau-Anwärterin")
FMA_ = _p("Feuerwehrmannanwärter", "Feuerwehrfrauanwärterin")
FA = _p("Feuerwehranwärter")
FM, OFM, HFM = (_p("Feuerwehrmann", "Feuerwehrfrau"), _p("Oberfeuerwehrmann", "Oberfeuerwehrfrau"),
                _p("Hauptfeuerwehrmann", "Hauptfeuerwehrfrau"))
LM, OLM, HLM = _p("Löschmeister"), _p("Oberlöschmeister"), _p("Hauptlöschmeister")
BM, OBM, HBM = _p("Brandmeister"), _p("Oberbrandmeister"), _p("Hauptbrandmeister")
BI, OBI, HBI = _p("Brandinspektor"), _p("Oberbrandinspektor"), _p("Hauptbrandinspektor")
_MANNSCHAFT = [FM, OFM, HFM]
_GRUNDSTUFEN = _MANNSCHAFT + [LM, OLM, HLM, BM, OBM, HBM]


def _beide(paare):
    return [name for paar in paare for name in paar]


DIENSTGRADE = {
    "BW": _beide(_GRUNDSTUFEN),
    "BY": _beide([FA] + _GRUNDSTUFEN),
    "BE": _beide([FMA, FM, OFM, BM, OBM, HBM, _erste(HBM), BI, _p("Brandoberinspektor")]),
    "BB": _beide([FMA_] + _MANNSCHAFT + [_erste(HFM), LM, OLM, HLM, _erste(HLM),
                                         BM, OBM, HBM, _erste(HBM), BI, OBI, HBI]),
    "HB": _beide([FMA] + _GRUNDSTUFEN),
    "HH": _beide([FMA] + _GRUNDSTUFEN + [_erste(HBM), BI]),
    "HE": _beide([FMA] + _GRUNDSTUFEN),
    "MV": _beide([FMA_] + _GRUNDSTUFEN + [
        _p("Gemeindebrandmeister"), _p("2. Stadtbrandmeister"), _p("Amtsbrandmeister"),
        _p("1. Stadtbrandmeister"), _p("2. Kreisbrandmeister"), _p("1. Kreisbrandmeister"),
    ]),
    "NI": _beide([FMA_] + _MANNSCHAFT + [_erste(HFM), BM, OBM, HBM, _erste(HBM),
                                         BI, OBI, HBI, _erste(HBI),
                                         _p("Gemeindebrandinspektor"), _p("Stadtbrandinspektor"),
                                         _p("Abschnittsbrandinspektor"), _erste(_p("Abschnittsbrandinspektor")),
                                         _p("Kreisbrandinspektor"), _erste(_p("Kreisbrandinspektor")),
                                         _p("Regierungsbrandinspektor"), _p("Landesbrandinspektor")]),
    "NW": _beide([FMA] + _MANNSCHAFT + [_p("Unterbrandmeister"), BM, OBM, HBM, BI, _p("Brandoberinspektor"),
                                        _p("Gemeindebrandinspektor"), _p("Stadtbrandinspektor")]),
    "RP": _beide([FMA_] + _GRUNDSTUFEN + [
        _p("Stellvertretender Wehrleiter", "Stellvertretende Wehrleiterin"),
        _p("Wehrleiter"),
    ]),
    "SL": _beide([FA] + _GRUNDSTUFEN),
    "SN": _beide([FMA] + _MANNSCHAFT + [LM, HLM, BM, OBM, HBM, BI, OBI, HBI]),
    "ST": _beide(_MANNSCHAFT + [_erste(HFM), LM, OLM, HLM, BM, OBM, HBM, BI, OBI, HBI]),
    "SH": _beide([FMA_] + _GRUNDSTUFEN + [_erste(HBM), _p("Kreisbrandmeister"), _p("Stadtbrandmeister"),
                                          _p("Landesbrandmeister")]),
    "TH": _beide([FMA] + _MANNSCHAFT + [LM, OLM, BM, OBM, HBM]),
}


# --------------------------------------------------------------- Funktionen
def _stv(*namen):
    """Funktion und ihre Stellvertretung."""
    out = []
    for n in namen:
        out += [n, "Stellvertretender " + n]
    return out


_FUNKTIONEN_ALLGEMEIN = [
    "Truppführer", "Gruppenführer", "Zugführer", "Verbandsführer", "Maschinist", "Gerätewart",
    "Atemschutzgerätewart", "Jugendfeuerwehrwart", "Kinderfeuerwehrwart", "Ausbilder",
    "Sicherheitsbeauftragter", "Brandschutzerzieher", "Kassenverwalter", "Schriftführer",
]
FUNKTIONEN = {
    "BW": _stv("Kommandant", "Abteilungskommandant") + ["Kreisbrandmeister"],
    "BY": _stv("Kommandant") + ["Kreisbrandmeister", "Kreisbrandinspektor", "Kreisbrandrat",
                                "Stadtbrandinspektor", "Stadtbrandrat"],
    "BE": _stv("Wehrleiter") + ["Landesbeauftragter der Freiwilligen Feuerwehren"],
    "BB": _stv("Ortswehrführer", "Gemeindewehrführer") + [
        "Stadtwehrführer", "Amtswehrführer", "Verbandsgemeindewehrführer", "Kreisbrandmeister"],
    "HB": _stv("Wehrführer"),
    "HH": ["Wehrführer", "Wehrführervertreter", "Bereichsführer", "Landesbereichsführer"],
    "HE": _stv("Wehrführer", "Gemeindebrandinspektor", "Stadtbrandinspektor")
          + ["Kreisbrandinspektor", "Sprecher der Feuerwehr"],
    "MV": _stv("Ortswehrführer", "Gemeindewehrführer") + ["Amtswehrführer", "Stadtwehrführer",
                                                         "Kreiswehrführer"],
    "NI": _stv("Ortsbrandmeister", "Gemeindebrandmeister", "Stadtbrandmeister", "Abschnittsleiter",
               "Kreisbrandmeister") + ["Regierungsbrandmeister"],
    "NW": _stv("Einheitsführer", "Leiter der Feuerwehr", "Kreisbrandmeister")
          + ["Sprecher der Freiwilligen Feuerwehr", "Bezirksbrandmeister"],
    "RP": _stv("Wehrführer", "Wehrleiter"),
    "SL": _stv("Löschbezirksführer", "Löschabschnittsführer", "Wehrführer")
          + ["Brandinspekteur", "Landesbrandinspekteur"],
    "SN": _stv("Ortswehrleiter", "Gemeindewehrleiter") + ["Kreisbrandmeister"],
    "ST": _stv("Ortswehrleiter", "Gemeindewehrleiter", "Stadtwehrleiter")
          + ["Abschnittsleiter", "Kreisbrandmeister", "Landesbrandmeister"],
    "SH": _stv("Ortswehrführer", "Gemeindewehrführer", "Wehrführer")
          + ["Amtswehrführer", "Stadtwehrführer", "Kreiswehrführer"],
    "TH": _stv("Ortsbrandmeister", "Stadtbrandmeister", "Wehrführer")
          + ["Kreisbrandmeister", "Kreisbrandinspektor", "Leiter der Jugendfeuerwehr"],
}

AGT_LEHRGANG = "Atemschutzgeräteträger (AGT)"
CSA_LEHRGANG = "Chemikalienschutzanzug (CSA)"
LEHRGAENGE = [
    "Truppmann Teil 1 (Grundausbildung)", "Truppmann Teil 2", "Sprechfunker / Digitalfunk",
    AGT_LEHRGANG, CSA_LEHRGANG, "Maschinist", "Truppführer", "Technische Hilfeleistung",
    "ABC-Einsatz", "Motorsägenführer", "Gruppenführer", "Zugführer", "Verbandsführer",
    "Atemschutzgerätewart", "Gerätewart", "Ausbilder", "Erste Hilfe", "Sanitätsausbildung",
]

FUEHRERSCHEINE = [
    "B", "BE", "C1", "C1E", "C", "CE", "D1", "D1E", "D", "DE", "T", "L",
    "Feuerwehrführerschein bis 4,75 t", "Feuerwehrführerschein bis 7,5 t",
]
# Klassen, die nach 5 Jahren verlängert werden müssen
BEFRISTET = re.compile(r"^(C|C1|CE|C1E|D|D1|DE|D1E)$")


# ---------------------------------------------------- Ehrungen (Issue #47)
# Staatliche Ehrenzeichen je Land (Stiftungsgesetze bzw. -erlasse der Länder,
# BW: VwV Feuerwehr-Ehrenzeichen 2025). Bremen und Hamburg verleihen keine
# eigenen Feuerwehr-Ehrenzeichen. Dazu kommen die bundesweiten Ehrungen.
def _stufen(name, *stufen):
    return [f"{name} {s}" for s in stufen]


AUSZEICHNUNGEN_ALLGEMEIN = (
    _stufen("Leistungsabzeichen", "Bronze", "Silber", "Gold")
    + ["Leistungsspange der Deutschen Jugendfeuerwehr"]
    + _stufen("Deutsches Feuerwehr-Ehrenkreuz", "Bronze", "Silber", "Gold")
    + ["Deutsche Feuerwehr-Ehrenmedaille"]
    + _stufen("Ehrennadel des Deutschen Feuerwehrverbandes", "Silber", "Gold")
    + ["Ehrennadel des Landesfeuerwehrverbandes", "Ehrennadel des Kreisfeuerwehrverbandes",
       "Ehrennadel", "Ehrenmitglied"]
)

AUSZEICHNUNGEN_LAND = {
    "BW": _stufen("Feuerwehr-Ehrenzeichen", "Bronze", "Silber", "Gold", "Gold in besonderer Ausführung")
          + ["Feuerwehr-Ehrenzeichen der Sonderstufe"],
    "BY": _stufen("Feuerwehr-Ehrenzeichen", "Silber", "Gold", "Steckkreuz (Sonderstufe)")
          + _stufen("Leistungsprüfung Stufe", "1 (Bronze)", "2 (Silber)", "3 (Gold)", "4 (Gold-Blau)",
                    "5 (Gold-Grün)", "6 (Gold-Rot)"),
    "BE": _stufen("Feuerwehr- und Katastrophenschutz-Ehrenzeichen", "Silber", "Gold",
                  "Gold mit Eichenlaub", "Sonderstufe (Steckkreuz)")
          + ["Berliner Ehrenzeichen für besondere Leistungen im Dienst"],
    "BB": _stufen("Feuerwehr-Ehrenzeichen", "Silber", "Gold", "Sonderstufe in Gold (Steckkreuz)")
          + _stufen("Medaille für Treue Dienste in der Freiwilligen Feuerwehr", "Bronze", "Silber", "Gold"),
    "HB": [],
    "HH": [],
    "HE": _stufen("Brandschutzehrenzeichen", "Silber am Bande", "Gold am Bande", "Steckkreuz",
                  "Sonderstufe Silber am Bande", "Sonderstufe Gold am Bande", "Sonderstufe Steckkreuz"),
    "MV": _stufen("Brandschutz-Ehrenzeichen", "Silber am Bande", "Gold am Bande", "Sonderstufe (Steckkreuz)")
          + ["Brandschutz-Ehrenspange"]
          + _stufen("Feuerwehrehrenzeichen für langjährige Verdienste", "Silber", "Silber-Gold", "Gold")
          + _stufen("Feuerwehrehrenzeichen für Verdienste", "Silber am Bande", "Gold am Bande"),
    "NI": ["Niedersächsische Feuerwehr-Ehrenmedaille", "Ehrenzeichen des Landesfeuerwehrverbandes Niedersachsen"],
    "NW": _stufen("Feuerwehr-Ehrenzeichen", "Silber", "Gold", "Gold mit Goldkranz")
          + ["Feuerwehr- und Katastrophenschutz-Ehrenzeichen (Steckkreuz)"]
          + _stufen("Brand- und Katastrophenschutz-Verdienst-Ehrenzeichen", "Silber", "Gold")
          + ["Feuerwehr- und Katastrophenschutz-Einsatzzeichen"],
    "RP": _stufen("Feuerwehr-Ehrenzeichen", "Bronze", "Silber", "Gold", "Silber am Bande", "Gold am Bande",
                  "Gold als Steckkreuz")
          + ["Feuerwehr-Ehrenkreuz in Gold"],
    "SL": _stufen("Feuerwehr-Ehrenzeichen", "Silber am Bande", "Gold am Bande", "Gold als Steckkreuz")
          + ["Feuerwehr-Leistungsabzeichen Saarland"],
    "SN": _stufen("Feuerwehr- und Helfer-Ehrenzeichen", "Bronze", "Silber", "Gold",
                  "Silber als Steckkreuz", "Gold als Steckkreuz"),
    "ST": _stufen("Brandschutz- und Katastrophenschutz-Ehrenzeichen", "Silber am Bande", "Gold am Bande",
                  "Gold als Steckkreuz")
          + _stufen("Anstecknadel für langjährige Tätigkeit im Brandschutz", "Bronze", "Silber", "Gold",
                    "Silber mit Eichenlaub", "Gold mit Eichenlaub")
          + ["Feuerwehrspange des Landes Sachsen-Anhalt"],
    "SH": _stufen("Feuerwehr-Ehrenkreuz", "Bronze", "Silber", "Gold als Steckkreuz")
          + _stufen("Brandschutz-Ehrenzeichen", "Silber", "Gold", "Gold als Steckkreuz"),
    "TH": ["Brandschutzmedaille"]
          + _stufen("Brandschutzehrenzeichen", "Silber am Bande", "Gold am Bande",
                    "Silber als Steckkreuz", "Gold als Steckkreuz")
          + _stufen("Feuerwehrleistungsabzeichen", "Bronze", "Silber", "Gold"),
}

JUBILAEEN = (10, 25, 40, 50, 60)

NACHWEIS_EXTENSIONS = pictures.ALLOWED_EXTENSIONS | {".pdf"}


def _alle(quelle, bundesland, zusatz=()):
    """Liste des Bundeslands; ohne Bundesland alle Länder, doppelte nur einmal."""
    if bundesland in quelle:
        listen = [quelle[bundesland]]
    else:
        listen = list(quelle.values())
    seen = []
    for liste in listen + [list(zusatz)]:
        seen += [x for x in liste if x not in seen]
    return seen


def dienstgrade(bundesland):
    return _alle(DIENSTGRADE, bundesland)


def funktionen(bundesland):
    return _alle(FUNKTIONEN, bundesland, _FUNKTIONEN_ALLGEMEIN)


def auszeichnungen(bundesland):
    """Ehrenzeichen des Landes zuerst, dann die bundesweiten."""
    return _alle(AUSZEICHNUNGEN_LAND, bundesland, AUSZEICHNUNGEN_ALLGEMEIN)


# ----------------------------------------------------------------- Daten

def get_akte(db) -> "models.Personalakte":
    a = db.query(models.Personalakte).first()
    if not a:
        a = models.Personalakte()
        db.add(a)
        db.commit()
        db.refresh(a)
    return a


def eintraege(db, bereich=None):
    q = db.query(models.AkteEintrag)
    if bereich:
        q = q.filter(models.AkteEintrag.bereich == bereich)
    return q.order_by(models.AkteEintrag.datum.desc().nullslast(), models.AkteEintrag.id.desc()).all()


def ist_agt(titel: str) -> bool:
    t = (titel or "").lower()
    return "atemschutzgeräteträger" in t or bool(re.search(r"\bagt\b", t))


def ist_csa(titel: str) -> bool:
    t = (titel or "").lower()
    return "chemikalienschutz" in t or bool(re.search(r"\bcsa\b", t))


def atemschutz_lehrgaenge(db):
    """(AGT-Datum, CSA-Datum) aus den Lehrgängen, jeweils der früheste."""
    agt = csa = None
    for e in eintraege(db, "lehrgang"):
        if not e.datum:
            continue
        if ist_agt(e.titel) and (agt is None or e.datum < agt):
            agt = e.datum
        if ist_csa(e.titel) and (csa is None or e.datum < csa):
            csa = e.datum
    return agt, csa


def laufbahn(rows, now=None):
    """Aktueller Dienstgrad und laufende Funktionen."""
    now = now or today()
    befoerderungen = sorted((r for r in rows if r.bereich == "befoerderung" and r.datum),
                            key=lambda r: r.datum)
    dienstgrad = befoerderungen[-1] if befoerderungen else None
    funktionen_jetzt = [r for r in rows if r.bereich == "bestellung"
                        and (not r.datum or r.datum <= now) and (not r.bis or r.bis >= now)]
    return {"dienstgrad": dienstgrad, "funktionen": funktionen_jetzt}


def dienstzeit(eintritt, now=None):
    """Dienstjahre und nächstes Jubiläum ab Eintritt."""
    if not eintritt:
        return None
    now = now or today()
    jahre = now.year - eintritt.year - ((now.month, now.day) < (eintritt.month, eintritt.day))
    naechstes = next((j for j in JUBILAEEN if j > jahre), None)
    erreicht = [j for j in JUBILAEEN if j <= jahre]
    result = {"jahre": max(jahre, 0), "erreicht": erreicht[-1] if erreicht else None, "naechstes": None}
    if naechstes:
        try:
            am = eintritt.replace(year=eintritt.year + naechstes)
        except ValueError:  # 29.02.
            am = date(eintritt.year + naechstes, 3, 1)
        result["naechstes"] = {"jahre": naechstes, "am": am}
    return result


# ------------------------------------------------------------ Führerscheine

def ist_befristet(klasse: str) -> bool:
    return bool(BEFRISTET.match((klasse or "").strip().upper()))


def fuehrerschein_status(e, now=None):
    """ok / warn / bad für einen Führerschein mit Ablaufdatum, sonst None."""
    if not e.bis:
        return None
    now = now or today()
    if e.bis < now:
        return "bad"
    if e.bis <= add_months(now, WARN_MONTHS):
        return "warn"
    return "ok"


def due_reminders(db, now=None):
    """Führerscheine, die in 3 Monaten ablaufen (gelb) oder abgelaufen sind
    (rot); je Stufe eine Erinnerung, gemerkt in der Akte."""
    a = db.query(models.Personalakte).first()
    if not a:
        return []
    try:
        sent = json.loads(a.erinnerungen or "{}")
    except ValueError:
        sent = {}
    due = []
    for e in eintraege(db, "fuehrerschein"):
        state = fuehrerschein_status(e, now)
        key = f"fs-{e.id}"
        if state in (None, "ok"):
            sent.pop(key, None)
            continue
        marker = f"{state}:{e.bis}"
        if sent.get(key) != marker:
            due.append({"state": state, "titel": e.titel, "bis": e.bis})
            sent[key] = marker
    a.erinnerungen = json.dumps(sent)
    db.commit()
    return due


def reminder_text(d) -> str:
    if d["state"] == "bad":
        return f"⚠️ Führerschein {d['titel']}: abgelaufen am {fmt(d['bis'])}."
    return f"Führerschein {d['titel']}: läuft am {fmt(d['bis'])} ab."


# ------------------------------------------------------------------ Dateien

def akte_dir(tenant_id: int) -> Path:
    return pictures.tenant_dir(tenant_id) / "personalakte"


def _safe(path: Path, tenant_id: int) -> Path:
    base = akte_dir(tenant_id).resolve()
    path = path.resolve()
    if base not in path.parents:
        raise FileNotFoundError
    return path


def _store(upload, folder: Path, stem: str, allowed) -> str:
    ext = Path(upload.filename or "").suffix.lower()
    if ext not in allowed:
        return None
    folder.mkdir(parents=True, exist_ok=True)
    name = f"{stem}{ext}"
    with open(folder / name, "wb") as out:
        shutil.copyfileobj(upload.file, out, length=1024 * 1024)
    return name


def save_foto(akte, upload) -> bool:
    folder = akte_dir(akte.tenant_id)
    name = _store(upload, folder, f"foto-{uuid.uuid4().hex[:8]}", pictures.BROWSER_EXTENSIONS)
    if not name:
        return False
    delete_foto(akte)
    akte.foto = name
    return True


def delete_foto(akte):
    if akte.foto:
        path = akte_dir(akte.tenant_id) / akte.foto
        if path.is_file():
            path.unlink()
        akte.foto = None


# Anreden und Titel, die vor dem Vornamen stehen können
_TITEL = {"herr", "frau", "dr", "prof", "dipl", "ing"}


def vorname(name):
    """Vorname aus dem Namen der Personalakte oder None.

    „Max Mustermann“ → Max, „Mustermann, Max“ → Max, „Dr. Max Mustermann“ → Max.
    Ein einzelnes Wort gilt als Vorname."""
    name = (name or "").strip()
    if not name:
        return None
    if "," in name:
        rest = name.split(",", 1)[1].strip()
        name = rest or name.split(",", 1)[0].strip()
    teile = [t for t in name.split() if t.rstrip(".").lower() not in _TITEL and not t.endswith(".")]
    return teile[0] if teile else None


def kopfzeile(user):
    """Foto-URL und Anzeigename für die Kopfzeile oben rechts.

    Der Name ist der Vorname aus der Personalakte, sonst der Benutzername.
    Der Dateiname des Fotos steht in der URL, damit ein neues Foto sofort
    erscheint und der Browser das alte nicht aus dem Cache nimmt."""
    ergebnis = {"foto": None, "name": user.username if user else ""}
    if not user or getattr(user, "elite", False) or not user.tenant_id:
        return ergebnis
    import tenancy

    db = tenancy.tenant_session(user.tenant_id)
    try:
        akte = db.query(models.Personalakte.name, models.Personalakte.foto).first()
    except Exception:
        return ergebnis
    finally:
        db.close()
    if not akte:
        return ergebnis
    if akte.foto:
        ergebnis["foto"] = f"/personalakte/foto?v={akte.foto}"
    ergebnis["name"] = vorname(akte.name) or user.username
    return ergebnis


def kopf_foto(user):
    """URL des Personalakte-Fotos für die Kopfzeile oder None."""
    return kopfzeile(user)["foto"]


def foto_path(akte) -> Path:
    if not akte.foto:
        raise FileNotFoundError
    path = _safe(akte_dir(akte.tenant_id) / akte.foto, akte.tenant_id)
    if not path.is_file():
        raise FileNotFoundError
    return path


def _nachweis_dir(eintrag) -> Path:
    """Nachweise der Akte liegen unter nachweise/, die der Atemschutz-Einträge
    (1.34) unter nachweise/atemschutz/, weil beide Tabellen eigene IDs haben."""
    base = akte_dir(eintrag.tenant_id) / "nachweise"
    return base / "atemschutz" if isinstance(eintrag, models.AtemschutzEintrag) else base


def save_nachweis(eintrag, upload) -> bool:
    """Speichert (oder ersetzt) den Nachweis eines Eintrags. Der Dateiname
    bekommt eine Zufallsendung, damit ein Ersatz mit gleichem Namen die neue
    Datei nicht gleich wieder löscht."""
    original = Path(upload.filename or "")
    stem = f"{eintrag.id}-{pictures._safe_part(original.stem, 60)}-{uuid.uuid4().hex[:6]}"
    name = _store(upload, _nachweis_dir(eintrag), stem, NACHWEIS_EXTENSIONS)
    if not name:
        return False
    delete_nachweis(eintrag)
    eintrag.nachweis = name
    return True


def delete_nachweis(eintrag):
    if eintrag.nachweis:
        try:
            path = _safe(_nachweis_dir(eintrag) / eintrag.nachweis, eintrag.tenant_id)
        except FileNotFoundError:
            path = None
        if path and path.is_file():
            path.unlink()
        eintrag.nachweis = None


def nachweis_path(eintrag) -> Path:
    if not eintrag.nachweis:
        raise FileNotFoundError
    path = _safe(_nachweis_dir(eintrag) / eintrag.nachweis, eintrag.tenant_id)
    if not path.is_file():
        raise FileNotFoundError
    return path


# ---------------------------------------------------------------- Migration

def migrate(conn):
    """Name, Geburtsdatum, Feuerwehr und die Lehrgangsdaten aus dem
    Atemschutzpass (bis 1.18) in die Personalakte übernehmen. Wiederholbar:
    übernommene Lehrgangsdaten werden im Pass geleert, eine vorhandene Akte
    wird nicht überschrieben."""
    conn.execute(text(
        "INSERT INTO personalakten (tenant_id, name, geburtsdatum, feuerwehr, erinnerungen)"
        " SELECT p.tenant_id, p.name, p.geburtsdatum, p.feuerwehr, '{}' FROM atemschutz_pass p"
        " WHERE NOT EXISTS (SELECT 1 FROM personalakten a WHERE a.tenant_id = p.tenant_id)"
    ))
    for column, titel in (("agt_lehrgang", AGT_LEHRGANG), ("csa_lehrgang", CSA_LEHRGANG)):
        conn.execute(text(
            f"INSERT INTO akte_eintraege (tenant_id, bereich, titel, datum)"
            f" SELECT tenant_id, 'lehrgang', :titel, {column} FROM atemschutz_pass WHERE {column} IS NOT NULL"
        ), {"titel": titel})
        conn.execute(text(f"UPDATE atemschutz_pass SET {column} = NULL WHERE {column} IS NOT NULL"))
