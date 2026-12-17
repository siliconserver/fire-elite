"""Suche und Filter in den Listen der Einsätze und Übungen (1.34).

Die Filter stehen als GET-Parameter in der Adresse, damit sich ein gefiltertes
Ergebnis als Lesezeichen speichern lässt und der CSV-Export dieselbe Auswahl
bekommt. Der Suchtext wird in Wörter zerlegt; jedes Wort muss in einem der
Textfelder vorkommen (Groß-/Kleinschreibung egal).
"""
from dataclasses import dataclass, field
from urllib.parse import urlencode

from sqlalchemy import String, cast, extract, func, or_
from sqlalchemy.orm import joinedload

import crud
import models

POSITIONEN = ("mit", "ohne")


def _woerter(q: str) -> list:
    return [w for w in (q or "").split() if w][:8]


def _like(word: str) -> str:
    esc = word.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{esc}%"


def _int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


@dataclass
class Filter:
    q: str = ""
    jahr: int = None
    art: str = ""
    funktion: str = ""
    fahrzeug: int = None
    agt: bool = False
    position: str = ""      # "mit" / "ohne" Kartenposition (Issue #79)
    preset: str = ""        # Zeitraum wie auf der Karte (preset/from/to), Issue #79
    von: str = ""
    bis: str = ""
    params: dict = field(default_factory=dict)

    @property
    def aktiv(self) -> bool:
        return bool(self.q or self.jahr or self.art or self.funktion or self.fahrzeug or self.agt
                    or self.position or any(self.zeitraum))

    @property
    def zeitraum(self) -> tuple:
        """(start, end) des Zeitraums oder (None, None), wenn keiner gesetzt ist."""
        if not self.preset:
            return None, None
        try:
            return crud.resolve_range(self.preset, self.von or None, self.bis or None)
        except ValueError:
            return None, None

    @property
    def zeitraum_label(self) -> str:
        return crud.range_label(self.preset, self.von or None, self.bis or None) if any(self.zeitraum) else ""

    def ohne(self, *keys) -> str:
        """Query-String ohne die genannten Parameter, z. B. um einen Filter zu entfernen."""
        rest = {k: v for k, v in self.params.items() if k not in keys}
        return ("?" + urlencode(rest)) if rest else ""

    @property
    def query_string(self) -> str:
        """Für Links (z. B. CSV-Export) mit derselben Auswahl, mit führendem „?“."""
        return ("?" + urlencode(self.params)) if self.params else ""


def filter_aus(params) -> Filter:
    """Liest die Filter aus request.query_params."""
    f = Filter(
        q=(params.get("q") or "").strip()[:200],
        jahr=_int(params.get("jahr")),
        art=(params.get("art") or "").strip(),
        funktion=(params.get("funktion") or "").strip(),
        fahrzeug=_int(params.get("fahrzeug")),
        agt=params.get("agt") in ("1", "on", "ja"),
        position=params.get("position") if params.get("position") in POSITIONEN else "",
        preset=(params.get("preset") or "").strip()[:20],
        von=(params.get("from") or "").strip()[:10],
        bis=(params.get("to") or "").strip()[:10],
    )
    if not any(f.zeitraum):
        f.preset = f.von = f.bis = ""
    elif f.preset != "custom":
        f.von = f.bis = ""
    f.params = {k: v for k, v in (
        ("q", f.q), ("jahr", f.jahr or ""), ("art", f.art), ("funktion", f.funktion),
        ("fahrzeug", f.fahrzeug or ""), ("agt", "1" if f.agt else ""), ("position", f.position),
        ("preset", f.preset), ("from", f.von), ("to", f.bis),
    ) if v}
    return f


def _jahr_filter(column, jahr):
    # Die Session läuft in Europe/Berlin, extract() liefert also das deutsche Jahr
    return extract("year", column) == jahr


def einsaetze(db, f: Filter, order_desc=True):
    query = db.query(models.Einsatz).options(joinedload(models.Einsatz.einsatzmittel))
    if f.q:
        query = query.outerjoin(models.Einsatz.einsatzmittel)
        for w in _woerter(f.q):
            like = _like(w)
            query = query.filter(or_(
                models.Einsatz.ort.ilike(like, escape="\\"),
                models.Einsatz.adresse.ilike(like, escape="\\"),
                models.Einsatz.alarmierung.ilike(like, escape="\\"),
                models.Einsatz.bemerkungen.ilike(like, escape="\\"),
                models.Einsatzmittel.name.ilike(like, escape="\\"),
                cast(models.Einsatz.nummer, String) == w,
            ))
    if f.jahr:
        query = query.filter(_jahr_filter(models.Einsatz.start, f.jahr))
    if f.art in {a.value for a in models.Art}:
        query = query.filter(models.Einsatz.art == models.Art(f.art))
    if f.funktion:
        query = query.filter(models.Einsatz.funktion.has(models.Funktion.name == f.funktion))
    if f.fahrzeug:
        query = query.filter(models.Einsatz.einsatzmittel_id == f.fahrzeug)
    if f.agt:
        query = query.filter(models.Einsatz.angeschnauft.is_(True))
    if f.position == "mit":
        query = query.filter(models.Einsatz.lat.isnot(None), models.Einsatz.lon.isnot(None))
    elif f.position == "ohne":
        query = query.filter(or_(models.Einsatz.lat.is_(None), models.Einsatz.lon.is_(None)))
    start, end = f.zeitraum
    if start:
        query = query.filter(models.Einsatz.start >= start)
    if end:
        query = query.filter(models.Einsatz.start < end)
    order = models.Einsatz.nummer.desc() if order_desc else models.Einsatz.nummer
    return query.order_by(order).all()


def uebungen(db, f: Filter, order_desc=True):
    query = db.query(models.Uebung)
    for w in _woerter(f.q):
        like = _like(w)
        query = query.filter(or_(
            models.Uebung.thema.ilike(like, escape="\\"),
            models.Uebung.ort.ilike(like, escape="\\"),
            models.Uebung.bemerkung.ilike(like, escape="\\"),
        ))
    if f.jahr:
        query = query.filter(_jahr_filter(models.Uebung.start, f.jahr))
    if f.art in models.UEBUNG_ARTEN:
        query = query.filter(models.Uebung.art == f.art)
    if f.funktion:
        query = query.filter(models.Uebung.funktion.has(models.Funktion.name == f.funktion))
    if f.agt:
        query = query.filter(models.Uebung.angeschnauft.is_(True))
    start, end = f.zeitraum
    if start:
        query = query.filter(models.Uebung.start >= start)
    if end:
        query = query.filter(models.Uebung.start < end)
    order = models.Uebung.start.desc() if order_desc else models.Uebung.start
    return query.order_by(order).all()


def jahre(db, column) -> list:
    """Alle Jahre mit Daten, neuestes zuerst (für die Auswahl)."""
    year = extract("year", column)
    rows = db.query(func.distinct(year)).filter(column.isnot(None)).all()
    return sorted((int(r[0]) for r in rows if r[0] is not None), reverse=True)
