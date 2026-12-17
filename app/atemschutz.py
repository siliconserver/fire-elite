"""Atemschutzpass (Issue #32): Einträge, Tauglichkeit und Erinnerungen.

Ein Pass je Mandant. Name, Geburtsdatum, Feuerwehr, die Lehrgänge AGT/CSA
und alle Nachweise pflegt man seit 1.19 in der Personalakte (Issue #41), der
Pass zeigt sie nur an. Realeinsätze werden nicht gespeichert, sondern direkt aus
den Einsätzen gelesen (Funktion AGT und angeschnauft), damit Pass und
Einsatzliste nie auseinanderlaufen. Dasselbe gilt für Übungen mit Funktion
AGT und angeschnauft (Issue #42): sie zählen als Einsatzübung.

Tauglichkeit (wie in Issue #32 beschrieben):
- G26: Ablaufdatum aus der Bescheinigung muss in der Zukunft liegen.
- Belastungsübung und UVV-Unterweisung: im aktuellen oder letzten Jahr, gültig
  bis zum 31.12. des Folgejahres (02.02.2026 gilt bis 31.12.2027).
- Realeinsatz oder Einsatzübung im aktuellen Jahr, ersatzweise eine zweite
  Belastungsübung im selben Jahr. Ist das nur im letzten Jahr erfüllt, steht
  der Punkt auf gelb („dieses Jahr noch offen“).
Ampel: rot = fehlt oder abgelaufen (nicht tauglich), gelb = läuft in den
nächsten 3 Monaten ab, grün = gültig.
"""
import calendar
import json
import logging
from datetime import date, datetime

import models
from crud import BERLIN

logger = logging.getLogger("atemschutz")

WARN_MONTHS = 3
OK, WARN, BAD = "ok", "warn", "bad"


def today() -> date:
    return datetime.now(BERLIN).date()


def add_months(d: date, months: int) -> date:
    m = d.month - 1 + months
    y = d.year + m // 12
    m = m % 12 + 1
    return date(y, m, min(d.day, calendar.monthrange(y, m)[1]))


def fmt(d) -> str:
    return d.strftime("%d.%m.%Y") if d else "—"


# ----------------------------------------------------------------- Daten

def get_pass(db) -> "models.AtemschutzPass":
    p = db.query(models.AtemschutzPass).first()
    if not p:
        p = models.AtemschutzPass()
        db.add(p)
        db.commit()
        db.refresh(p)
    return p


def realeinsaetze(db):
    return (
        db.query(models.Einsatz)
        .filter(models.Einsatz.funktion.has(kennung=models.FUNKTION_AGT), models.Einsatz.angeschnauft.is_(True))
        .order_by(models.Einsatz.start.desc())
        .all()
    )


def eintraege(db) -> list:
    """Alle Einträge des Passes, neueste zuerst, als einheitliche dicts."""
    rows = []
    for e in realeinsaetze(db):
        rows.append({
            "id": None,
            "einsatz_id": e.id,
            "einsatz_nummer": e.nummer,
            "art": "realeinsatz",
            "art_label": "Realeinsatz",
            "datum": e.start.astimezone(BERLIN).date(),
            "gueltig_bis": None,
            "ort": e.ort,
            "geraet": e.agt.value if e.agt else None,
            "dauer_min": e.agt_dauer_min,
            "bemerkung": e.alarmierung,
        })
    # Übungen mit Funktion AGT und angeschnauft zählen als Einsatzübung (Issue #42)
    for u in (db.query(models.Uebung)
              .filter(models.Uebung.funktion.has(kennung=models.FUNKTION_AGT), models.Uebung.angeschnauft.is_(True))
              .all()):
        rows.append({
            "id": None,
            "einsatz_id": None,
            "einsatz_nummer": None,
            "uebung_id": u.id,
            "art": "einsatzuebung",
            "art_label": "Einsatzübung",
            "datum": u.start.astimezone(BERLIN).date(),
            "gueltig_bis": None,
            "ort": u.ort,
            "geraet": u.agt.value if u.agt else None,
            "dauer_min": u.agt_dauer_min,
            "bemerkung": u.thema,
        })
    for e in db.query(models.AtemschutzEintrag).all():
        rows.append({
            "id": e.id,
            "einsatz_id": None,
            "einsatz_nummer": None,
            "art": e.art,
            "art_label": models.EINTRAG_ARTEN.get(e.art, e.art),
            "datum": e.datum,
            "gueltig_bis": e.gueltig_bis,
            "ort": e.ort,
            "geraet": e.geraet.value if e.geraet else None,
            "dauer_min": e.dauer_min,
            "bemerkung": e.bemerkung,
            "nachweis": e.nachweis,
        })
    rows.sort(key=lambda r: (r["datum"], r["id"] or 0), reverse=True)
    return rows


def lehrgaenge(db):
    """(AGT-Datum, CSA-Datum) aus den Lehrgängen der Personalakte (Issue #41)."""
    import personalakte  # hier importiert: personalakte nutzt Hilfen aus diesem Modul

    return personalakte.atemschutz_lehrgaenge(db)


# ----------------------------------------------------------- Tauglichkeit

def _expiring(until: date, now: date) -> str:
    if until < now:
        return BAD
    if until <= add_months(now, WARN_MONTHS):
        return WARN
    return OK


def _yearly(rows, art, label, now):
    """Belastungsübung / UVV: letzte im aktuellen oder letzten Jahr, gültig bis 31.12. Folgejahr."""
    dates = [r["datum"] for r in rows if r["art"] == art]
    if not dates:
        return {"key": art, "label": label, "state": BAD, "until": None, "text": "nicht eingetragen"}
    last = max(dates)
    until = date(last.year + 1, 12, 31)
    state = _expiring(until, now)
    text = f"zuletzt {fmt(last)}, gültig bis {fmt(until)}"
    if state == BAD:
        text = f"abgelaufen am {fmt(until)} (zuletzt {fmt(last)})"
    return {"key": art, "label": label, "state": state, "until": until, "text": text}


def _einsatz_check(rows, now):
    label = "Realeinsatz oder Einsatzübung"

    def fulfilled(year):
        einsatz = [r for r in rows if r["art"] in ("realeinsatz", "einsatzuebung") and r["datum"].year == year]
        belastung = [r for r in rows if r["art"] == "belastungsuebung" and r["datum"].year == year]
        if einsatz:
            last = max(r["datum"] for r in einsatz)
            return f"{'Realeinsatz' if any(r['art'] == 'realeinsatz' for r in einsatz) else 'Einsatzübung'} am {fmt(last)}"
        if len(belastung) >= 2:
            return f"zweite Belastungsübung am {fmt(sorted(r['datum'] for r in belastung)[1])}"
        return None

    this_year = fulfilled(now.year)
    if this_year:
        return {"key": "einsatz", "label": label, "state": OK, "until": date(now.year, 12, 31),
                "text": f"{now.year} erfüllt: {this_year}"}
    last_year = fulfilled(now.year - 1)
    if last_year:
        return {"key": "einsatz", "label": label, "state": WARN, "until": date(now.year, 12, 31),
                "text": f"für {now.year} noch offen ({now.year - 1}: {last_year}), "
                        "ersatzweise zweite Belastungsübung"}
    return {"key": "einsatz", "label": label, "state": BAD, "until": None,
            "text": f"weder {now.year} noch {now.year - 1} erfüllt"}


def checks(db, p=None, now=None) -> list:
    now = now or today()
    p = p or get_pass(db)
    rows = eintraege(db)
    result = []

    agt, csa = lehrgaenge(db)
    if agt:
        result.append({"key": "lehrgang", "label": "Atemschutzlehrgang", "state": OK, "until": None,
                       "text": f"AGT am {fmt(agt)}" + (f", CSA am {fmt(csa)}" if csa else "")})
    else:
        result.append({"key": "lehrgang", "label": "Atemschutzlehrgang", "state": BAD, "until": None,
                       "text": "AGT-Lehrgang fehlt in der Personalakte"})

    g26 = [r for r in rows if r["art"] == "g26" and r["gueltig_bis"]]
    if g26:
        latest = max(g26, key=lambda r: r["gueltig_bis"])
        until = latest["gueltig_bis"]
        state = _expiring(until, now)
        text = (f"abgelaufen am {fmt(until)}" if state == BAD
                else f"ausgestellt {fmt(latest['datum'])}, gültig bis {fmt(until)}")
        result.append({"key": "g26", "label": "G26", "state": state, "until": until, "text": text})
    else:
        result.append({"key": "g26", "label": "G26", "state": BAD, "until": None, "text": "nicht eingetragen"})

    result.append(_yearly(rows, "belastungsuebung", "Belastungsübung", now))
    result.append(_yearly(rows, "uvv", "UVV-Unterweisung", now))
    result.append(_einsatz_check(rows, now))
    return result


def overall(check_list) -> dict:
    states = {c["state"] for c in check_list}
    if BAD in states:
        return {"state": BAD, "text": "Nicht tauglich"}
    if WARN in states:
        return {"state": WARN, "text": "Tauglich, Fristen beachten"}
    return {"state": OK, "text": "Tauglich"}


# ------------------------------------------------------------ Erinnerungen

REMIND_KEYS = ("g26", "belastungsuebung", "uvv", "einsatz")


def reminder_text(check) -> str:
    if check["state"] == BAD:
        return f"⚠️ Atemschutz – {check['label']}: {check['text']}. Damit bist du nicht tauglich."
    return f"Atemschutz – {check['label']}: {check['text']}."


def due_reminders(db, now=None):
    """Prüfpunkte, für die eine Erinnerung fällig ist (gelb: einmal 3 Monate
    vorher, rot: einmal beim Ablauf). Merkt sich Verschicktes im Pass."""
    p = get_pass(db)
    if not lehrgaenge(db)[0]:
        return []  # kein AGT-Lehrgang eingetragen: nicht erinnern
    try:
        sent = json.loads(p.erinnerungen or "{}")
    except ValueError:
        sent = {}
    due = []
    for c in checks(db, p, now):
        if c["key"] not in REMIND_KEYS:
            continue
        if c["state"] == OK:
            sent.pop(c["key"], None)
            continue
        marker = f"{c['state']}:{c['until'] or ''}"
        if sent.get(c["key"]) != marker:
            due.append(c)
            sent[c["key"]] = marker
    p.erinnerungen = json.dumps(sent)
    db.commit()
    return due


# ------------------------------------------------- Zeit unter Atemschutz (1.35)

GERAETE = [(g.value, g.value) for g in models.AgtGeraet] + [("ohne", "ohne Angabe")]
GERAET_NAMEN = {"PA": "Pressluftatmer", "Filter": "Filtergerät", "CSA": "Chemikalienschutzanzug",
                "ohne": "Gerät nicht angegeben"}
# Diese Einträge bedeuten, dass man unter Atemschutz war; fehlen dort Minuten,
# weist die Statistik darauf hin.
TRAGE_ARTEN = ("realeinsatz", "einsatzuebung", "belastungsuebung")


def _hm(minutes: int) -> str:
    h, m = divmod(int(minutes), 60)
    return f"{h} h {m:02d} min" if h else f"{m} min"


def _eintrag_url(r) -> str:
    if r.get("einsatz_id"):
        return f"/einsaetze/{r['einsatz_id']}"
    if r.get("uebung_id"):
        return f"/uebungen/{r['uebung_id']}"
    return "/atemschutz"


def zeit_statistik(db, start=None, end=None, geraet: str = "") -> dict:
    """Gesamtzeit unter Atemschutz im Zeitraum, wahlweise nur für ein Gerät
    (PA, Filter, CSA oder „ohne“ = ohne Angabe). Grundlage sind dieselben
    Einträge wie im Atemschutzpass: Einsätze und Übungen mit Funktion AGT und
    angeschnauft sowie die Einträge aus der Personalakte (Belastungsübung,
    Fortbildung …). start/end wie crud.resolve_range, end ausschließlich."""
    first = start.astimezone(BERLIN).date() if start else None
    last = end.astimezone(BERLIN).date() if end else None
    rows = [r for r in eintraege(db)
            if (first is None or r["datum"] >= first) and (last is None or r["datum"] < last)]
    for r in rows:
        r["geraet_key"] = r["geraet"] or "ohne"

    mit_zeit = [r for r in rows if r["dauer_min"]]
    # Karten je Gerät, immer ungefiltert, damit man sieht, was es gibt
    by_geraet = []
    for key, label in GERAETE:
        rs = [r for r in mit_zeit if r["geraet_key"] == key]
        if key == "ohne" and not rs:
            continue
        by_geraet.append({"key": key, "label": label, "name": GERAET_NAMEN[key],
                          "minuten": sum(r["dauer_min"] for r in rs), "count": len(rs),
                          "dauer": _hm(sum(r["dauer_min"] for r in rs))})

    if geraet:
        rows = [r for r in rows if r["geraet_key"] == geraet]
        mit_zeit = [r for r in mit_zeit if r["geraet_key"] == geraet]

    total = sum(r["dauer_min"] for r in mit_zeit)
    arten = {}
    for r in mit_zeit:
        a = arten.setdefault(r["art_label"], {"label": r["art_label"], "minuten": 0, "count": 0})
        a["minuten"] += r["dauer_min"]
        a["count"] += 1
    by_art = sorted(arten.values(), key=lambda a: -a["minuten"])
    for a in by_art:
        a["dauer"] = _hm(a["minuten"])

    # Minuten je Jahr, gestapelt nach Gerät
    jahre = {}
    for r in mit_zeit:
        j = jahre.setdefault(r["datum"].year, {k: 0 for k, _ in GERAETE})
        j[r["geraet_key"]] += r["dauer_min"]
    by_year = []
    if jahre:
        for y in range(min(jahre), max(jahre) + 1):
            by_year.append({"label": str(y), **jahre.get(y, {k: 0 for k, _ in GERAETE})})
    serien = [{"key": k, "label": label} for k, label in GERAETE
              if any(y[k] for y in by_year)]

    longest = max(mit_zeit, key=lambda r: r["dauer_min"], default=None)
    return {
        "geraet": geraet,
        "minuten": total,
        "dauer": _hm(total),
        "stunden": round(total / 60, 1),
        "count": len(mit_zeit),
        "avg": _hm(round(total / len(mit_zeit))) if mit_zeit else None,
        "longest": {"dauer": _hm(longest["dauer_min"]), "url": _eintrag_url(longest),
                    "title": f"{longest['art_label']} am {fmt(longest['datum'])}"} if longest else None,
        "ohne_minuten": sum(1 for r in rows if not r["dauer_min"] and r["art"] in TRAGE_ARTEN),
        "by_geraet": by_geraet,
        "by_art": by_art,
        "by_year": by_year,
        "serien": serien,
    }

