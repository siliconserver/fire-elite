import calendar
from collections import Counter
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

import models
import pictures

BERLIN = ZoneInfo("Europe/Berlin")

WEEKDAYS = [
    ("mon", "Montag"),
    ("tue", "Dienstag"),
    ("wed", "Mittwoch"),
    ("thu", "Donnerstag"),
    ("fri", "Freitag"),
    ("sat", "Samstag"),
    ("sun", "Sonntag"),
]

RANGE_PRESETS = [
    ("all", "Alle Daten"),
    ("today", "Heute"),
    ("yesterday", "Gestern"),
    ("last7", "Letzte 7 Tage"),
    ("last14", "Letzte 14 Tage"),
    ("last30", "Letzte 30 Tage"),
    ("last90", "Letzte 90 Tage"),
    ("last6m", "Letzte 6 Monate"),
    ("last12m", "Letzte 12 Monate"),
    ("ytd", "Dieses Jahr bis jetzt"),
    ("mtd", "Dieser Monat bis jetzt"),
    ("wtd", "Diese Woche bis jetzt"),
    ("custom", "Benutzerdefiniert"),
]


# --------------------------------------------------------------- Settings

def get_settings(db: Session) -> "models.Settings":
    """Holt die Settings-Zeile des aktuellen Mandanten (beim Elite-Admin bzw. in
    einer Session ohne Mandant: die globale Zeile), legt sie bei Bedarf an."""
    settings = db.query(models.Settings).first()
    if not settings:
        new_id = (
            db.query(func.max(models.Settings.id)).execution_options(all_tenants=True).scalar() or 0
        ) + 1
        settings = models.Settings(id=new_id)
        db.add(settings)
        db.commit()
        db.refresh(settings)
    return settings


# ------------------------------------------------- Mandanten (Issue #27)

def init_tenant(tenant_id: int, admin_email: str = None):
    """Grundausstattung eines Mandanten: reserviertes Einsatzmittel, Funktionen
    und Einstellungen. Wiederholbar (läuft bei jedem Start)."""
    import tenancy

    db = tenancy.tenant_session(tenant_id)
    try:
        bereitstellung_einsatzmittel_id(db)
        ensure_funktionen(db)
        db.commit()
        settings = get_settings(db)
        if admin_email and not settings.admin_email:
            settings.admin_email = admin_email
            db.commit()
    finally:
        db.close()


# ---------------------------------------------------------- Benutzernamen

USERNAME_MAX = 64


def find_user_by_username(db: Session, username: str, exclude_id=None):
    """Benutzer mit diesem Namen über alle Mandanten, ohne Groß-/Kleinschreibung."""
    q = (
        db.query(models.User).execution_options(all_tenants=True)
        .filter(func.lower(models.User.username) == (username or "").strip().lower())
    )
    if exclude_id is not None:
        q = q.filter(models.User.id != exclude_id)
    return q.first()


def check_username(db: Session, username: str, exclude_id=None) -> str:
    """Prüft einen neuen Benutzernamen und gibt ihn bereinigt zurück.

    Wirft ValueError mit einer Meldung für die Oberfläche."""
    username = (username or "").strip()
    if not username:
        raise ValueError("Der Benutzername darf nicht leer sein.")
    if len(username) > USERNAME_MAX:
        raise ValueError(f"Der Benutzername darf höchstens {USERNAME_MAX} Zeichen lang sein.")
    if any(c.isspace() for c in username):
        raise ValueError("Der Benutzername darf keine Leerzeichen enthalten.")
    other = find_user_by_username(db, username, exclude_id=exclude_id)
    if other:
        if other.username == username:
            raise ValueError(f"Den Benutzernamen „{username}“ gibt es schon.")
        raise ValueError(
            f"Den Benutzernamen „{username}“ gibt es schon als „{other.username}“ "
            "(Groß-/Kleinschreibung zählt nicht)."
        )
    return username


def rename_user(db: Session, user, new_username: str) -> str:
    """Benennt einen Benutzer um. Alles andere hängt an der Benutzer-ID
    (Sitzung, Telegram-Verknüpfung, Benachrichtigungen), zieht also mit."""
    new_username = check_username(db, new_username, exclude_id=user.id)
    user.username = new_username
    db.commit()
    return new_username


def create_tenant(db: Session, name: str, admin_username: str, admin_password: str):
    """Neuer Mandant mit seinem ersten Admin. db ist eine Session des Elite-Admins."""
    import auth

    name = (name or "").strip()
    admin_username = (admin_username or "").strip()
    if not name or not admin_username or not admin_password:
        raise ValueError("Name, Benutzername und Passwort sind Pflicht.")
    if db.query(models.Tenant).filter(models.Tenant.name == name).first():
        raise ValueError(f"Einen Mandanten „{name}“ gibt es schon.")
    admin_username = check_username(db, admin_username)
    tenant = models.Tenant(name=name)
    db.add(tenant)
    db.flush()
    db.add(models.User(
        username=admin_username,
        password_hash=auth.hash_password(admin_password),
        role=models.Role.admin,
        tenant_id=tenant.id,
    ))
    db.commit()
    init_tenant(tenant.id)
    return tenant


def delete_tenant(tenant_id: int):
    """Löscht einen Mandanten mit allen Einsätzen, Fahrzeugen, Einstellungen,
    Benutzern und Bildern."""
    import tenancy

    db = tenancy.system_session()
    try:
        for model in (models.AtemschutzEintrag, models.AtemschutzPass, models.Einsatz,
                      models.Uebung, models.Einsatzmittel, models.Funktion, models.Settings,
                      models.User):
            db.query(model).filter(model.tenant_id == tenant_id).delete(synchronize_session=False)
        db.query(models.Tenant).filter(models.Tenant.id == tenant_id).delete(synchronize_session=False)
        db.commit()
    finally:
        db.close()
    pictures.delete_tenant_dir(tenant_id)


# ---------------------------------------------------------- Einsatzmittel

def list_einsatzmittel(db: Session):
    return db.query(models.Einsatzmittel).order_by(models.Einsatzmittel.name).all()


def create_einsatzmittel(db: Session, name: str) -> "models.Einsatzmittel":
    name = (name or "").strip()
    if not name:
        raise ValueError("Name darf nicht leer sein.")
    existing = db.query(models.Einsatzmittel).filter(models.Einsatzmittel.name == name).first()
    if existing:
        raise ValueError(f"Einsatzmittel „{name}“ existiert bereits.")
    em = models.Einsatzmittel(name=name)
    db.add(em)
    db.commit()
    db.refresh(em)
    return em


def get_or_create_einsatzmittel(db: Session, name: str):
    """Für den CSV-Import: legt ein fehlendes Einsatzmittel automatisch an."""
    name = (name or "").strip()
    if not name:
        return None
    em = db.query(models.Einsatzmittel).filter(models.Einsatzmittel.name == name).first()
    if em:
        return em
    em = models.Einsatzmittel(name=name)
    db.add(em)
    db.flush()
    return em


def bereitstellung_einsatzmittel_id(db: Session) -> int:
    """Id des reservierten Einsatzmittels „In Bereitstellung“, legt es bei Bedarf an."""
    return get_or_create_einsatzmittel(db, models.BEREITSTELLUNG_EINSATZMITTEL).id


def einsatzmittel_usage_counts(db: Session) -> dict:
    rows = (
        db.query(models.Einsatz.einsatzmittel_id, func.count(models.Einsatz.id))
        .group_by(models.Einsatz.einsatzmittel_id)
        .all()
    )
    return {k: v for k, v in rows if k is not None}


def rename_einsatzmittel(db: Session, einsatzmittel_id: int, name: str):
    """Fahrzeug umbenennen (Issue #73). Einsätze hängen an der Id und zeigen
    danach den neuen Namen."""
    em = db.query(models.Einsatzmittel).filter(models.Einsatzmittel.id == einsatzmittel_id).first()
    if not em:
        raise ValueError("Einsatzmittel nicht gefunden.")
    name = (name or "").strip()
    if not name:
        raise ValueError("Name darf nicht leer sein.")
    if len(name) > 64:
        raise ValueError("Name darf höchstens 64 Zeichen lang sein.")
    if em.name == models.BEREITSTELLUNG_EINSATZMITTEL:
        raise ValueError(
            f"Einsatzmittel „{em.name}“ ist reserviert und kann nicht umbenannt werden."
        )
    if name == em.name:
        return em
    if name == models.BEREITSTELLUNG_EINSATZMITTEL:
        raise ValueError(f"Der Name „{name}“ ist reserviert.")
    other = (db.query(models.Einsatzmittel)
             .filter(models.Einsatzmittel.name == name, models.Einsatzmittel.id != em.id).first())
    if other:
        raise ValueError(f"Einsatzmittel „{name}“ existiert bereits.")
    em.name = name
    db.commit()
    return em


def delete_einsatzmittel(db: Session, einsatzmittel_id: int):
    em = db.query(models.Einsatzmittel).filter(models.Einsatzmittel.id == einsatzmittel_id).first()
    if not em:
        raise ValueError("Einsatzmittel nicht gefunden.")
    if em.name == models.BEREITSTELLUNG_EINSATZMITTEL:
        raise ValueError(
            f"Einsatzmittel „{em.name}“ ist reserviert und kann nicht gelöscht werden."
        )
    in_use = db.query(models.Einsatz).filter(models.Einsatz.einsatzmittel_id == em.id).count()
    if in_use:
        raise ValueError(
            f"Einsatzmittel „{em.name}“ wird noch in {in_use} Einsatz/Einsätzen "
            "verwendet und kann nicht gelöscht werden."
        )
    db.delete(em)
    db.commit()


# --------------------------------------------------------------- Einsätze

def next_nummer(db: Session) -> int:
    max_n = db.query(func.max(models.Einsatz.nummer)).scalar()
    return (max_n or 0) + 1


def make_room_for_nummer(db: Session, nummer: int):
    """Zählt alle Einsätze mit nummer >= dem Zielwert eins hoch, damit die
    Zielnummer frei wird. Höchste Nummer zuerst, damit unter dem unique
    constraint nie zwei Zeilen kurzzeitig dieselbe Nummer tragen."""
    q = db.query(models.Einsatz).filter(models.Einsatz.nummer >= nummer)
    for row in q.order_by(models.Einsatz.nummer.desc()).all():
        row.nummer += 1
        db.flush()


def move_einsatz_nummer(db: Session, einsatz: "models.Einsatz", nummer: int):
    """Verschiebt einen bestehenden Einsatz auf eine andere Nummer und rückt
    die Einsätze dazwischen nach, sodass weder Lücken noch Duplikate
    entstehen. Beispiel: 5 -> 3 macht aus 3, 4 die 4, 5; 3 -> 5 macht aus
    4, 5 die 3, 4. Eine Zielnummer hinter der höchsten wird auf die höchste
    begrenzt, damit am Ende keine Lücke bleibt."""
    old = einsatz.nummer
    max_n = db.query(func.max(models.Einsatz.nummer)).scalar() or old
    nummer = max(1, min(nummer, max_n))
    if nummer == old:
        return

    # Eigene Nummer erst auf einen freien Platzhalter parken, sonst kollidiert
    # das Nachrücken mit dem unique constraint (das war der 500er aus Issue #4).
    einsatz.nummer = -einsatz.id
    db.flush()

    if nummer < old:
        rows = (
            db.query(models.Einsatz)
            .filter(models.Einsatz.nummer >= nummer, models.Einsatz.nummer < old)
            .order_by(models.Einsatz.nummer.desc())
            .all()
        )
        step = 1
    else:
        rows = (
            db.query(models.Einsatz)
            .filter(models.Einsatz.nummer > old, models.Einsatz.nummer <= nummer)
            .order_by(models.Einsatz.nummer.asc())
            .all()
        )
        step = -1
    # Zeile für Zeile in passender Reihenfolge, damit nie zwei Zeilen
    # kurzzeitig dieselbe Nummer tragen.
    for row in rows:
        row.nummer += step
        db.flush()

    einsatz.nummer = nummer
    db.flush()


# ------------------------------------------------- Funktionen (Issue #72)

FUNKTION_NAME_MAX = 64


def ensure_funktionen(db: Session):
    """Neuer Mandant: Standardfunktionen anlegen. Danach nur noch sicherstellen,
    dass AGT und „In Bereitstellung“ da sind; gelöschte eigene oder
    Standardfunktionen kommen nicht wieder."""
    rows = db.query(models.Funktion).all()
    if not rows:
        for pos, (name, kennung) in enumerate(models.STANDARD_FUNKTIONEN, start=1):
            db.add(models.Funktion(name=name, kennung=kennung, position=pos))
        db.flush()
        return
    kennungen = {r.kennung for r in rows}
    by_name = {r.name: r for r in rows}
    for pos, (name, kennung) in enumerate(models.STANDARD_FUNKTIONEN, start=1):
        if kennung and kennung not in kennungen:
            vorhanden = by_name.get(name)
            if vorhanden and not vorhanden.kennung:
                vorhanden.kennung = kennung
            else:
                db.add(models.Funktion(name=name if not vorhanden else f"{name} ({kennung})",
                                       kennung=kennung, position=pos))
    db.flush()


def list_funktionen(db: Session, mit_bereitstellung: bool = True):
    q = db.query(models.Funktion).order_by(models.Funktion.position, models.Funktion.name)
    rows = q.all()
    if not rows and db.info.get("tenant_id") is not None:
        ensure_funktionen(db)
        rows = q.all()
    if not mit_bereitstellung:
        rows = [r for r in rows if not r.is_bereitstellung]
    return rows


def funktion_by_kennung(db: Session, kennung: str) -> "models.Funktion":
    f = db.query(models.Funktion).filter(models.Funktion.kennung == kennung).first()
    if f is None and db.info.get("tenant_id") is not None:
        ensure_funktionen(db)
        f = db.query(models.Funktion).filter(models.Funktion.kennung == kennung).first()
    return f


def funktion_by_name(db: Session, name: str):
    """Funktion zum Namen aus Formular, Filter oder Import; ohne Rücksicht auf
    Groß-/Kleinschreibung, wenn es keinen genauen Treffer gibt."""
    name = (name or "").strip()
    if not name:
        return None
    rows = list_funktionen(db)
    for f in rows:
        if f.name == name:
            return f
    for f in rows:
        if f.name.lower() == name.lower():
            return f
    return None


def funktion_usage_counts(db: Session) -> dict:
    """{funktion_id: (Einsätze, Übungen)}"""
    counts = {}
    for model, idx in ((models.Einsatz, 0), (models.Uebung, 1)):
        rows = (db.query(model.funktion_id, func.count(model.id))
                .filter(model.funktion_id.isnot(None))
                .group_by(model.funktion_id).all())
        for fid, n in rows:
            c = counts.setdefault(fid, [0, 0])
            c[idx] = n
    return {k: tuple(v) for k, v in counts.items()}


def _check_funktion_name(db: Session, name: str, ausser_id=None) -> str:
    name = (name or "").strip()
    if not name:
        raise ValueError("Name darf nicht leer sein.")
    if len(name) > FUNKTION_NAME_MAX:
        raise ValueError(f"Name darf höchstens {FUNKTION_NAME_MAX} Zeichen lang sein.")
    for f in list_funktionen(db):
        if f.id != ausser_id and f.name.lower() == name.lower():
            raise ValueError(f"Funktion „{f.name}“ gibt es schon.")
    return name


def create_funktion(db: Session, name: str) -> "models.Funktion":
    name = _check_funktion_name(db, name)
    pos = (db.query(func.max(models.Funktion.position)).scalar() or 0) + 1
    f = models.Funktion(name=name, position=pos)
    db.add(f)
    db.commit()
    return f


def get_or_create_funktion(db: Session, name: str):
    """Für Importe: unbekannte Funktionen werden angelegt, None bei leerem Namen."""
    f = funktion_by_name(db, name)
    if f or not (name or "").strip():
        return f
    name = name.strip()[:FUNKTION_NAME_MAX]
    pos = (db.query(func.max(models.Funktion.position)).scalar() or 0) + 1
    f = models.Funktion(name=name, position=pos)
    db.add(f)
    db.flush()
    return f


def rename_funktion(db: Session, funktion_id: int, name: str) -> "models.Funktion":
    f = db.query(models.Funktion).filter(models.Funktion.id == funktion_id).first()
    if not f:
        raise ValueError("Funktion nicht gefunden.")
    f.name = _check_funktion_name(db, name, ausser_id=f.id)
    db.commit()
    return f


def delete_funktion(db: Session, funktion_id: int):
    f = db.query(models.Funktion).filter(models.Funktion.id == funktion_id).first()
    if not f:
        raise ValueError("Funktion nicht gefunden.")
    if f.kennung:
        raise ValueError(f"Funktion „{f.name}“ wird von Elite gebraucht und kann nur umbenannt werden.")
    einsaetze, uebungen = funktion_usage_counts(db).get(f.id, (0, 0))
    if einsaetze or uebungen:
        raise ValueError(
            f"Funktion „{f.name}“ steht noch in {einsaetze} Einsatz/Einsätzen und "
            f"{uebungen} Übung(en) und kann nicht gelöscht werden."
        )
    db.delete(f)
    db.commit()


def normalize_einsatz_fields(db: Session, funktion, eingesetzt, angeschnauft, agt):
    """Erzwingt serverseitig dieselbe Feld-Logik wie im Formular-JS, damit
    manipulierte Requests keine inkonsistenten Zustände erzeugen können.
    funktion ist eine models.Funktion (oder None, dann TM bzw. die erste)."""
    if not eingesetzt:
        funktion = funktion_by_kennung(db, models.FUNKTION_BEREITSTELLUNG)
    elif funktion is None or funktion.is_bereitstellung:
        funktion = list_funktionen(db, mit_bereitstellung=False)[0]

    if not funktion.is_agt:
        angeschnauft = None
        agt = None
    else:
        angeschnauft = bool(angeschnauft)
        if not angeschnauft:
            agt = None

    return funktion, angeschnauft, agt


def create_einsatz(db: Session, *, nummer, start, ende, ort, art, funktion, eingesetzt,
                    alarmierung, bemerkungen, einsatzmittel_id, angeschnauft, agt,
                    agt_dauer_min=None, adresse=None, lat=None, lon=None) -> "models.Einsatz":
    funktion, angeschnauft, agt = normalize_einsatz_fields(db, funktion, eingesetzt, angeschnauft, agt)
    if not eingesetzt:
        einsatzmittel_id = bereitstellung_einsatzmittel_id(db)

    if db.query(models.Einsatz).filter(models.Einsatz.nummer == nummer).first():
        make_room_for_nummer(db, nummer)

    einsatz = models.Einsatz(
        nummer=nummer,
        start=start,
        ende=ende,
        ort=ort,
        art=art,
        funktion=funktion,
        eingesetzt=eingesetzt,
        alarmierung=alarmierung,
        bemerkungen=bemerkungen or None,
        einsatzmittel_id=einsatzmittel_id,
        angeschnauft=angeschnauft,
        agt=agt,
        agt_dauer_min=agt_dauer_min if angeschnauft else None,
        adresse=adresse or None,
        lat=lat,
        lon=lon,
    )
    db.add(einsatz)
    db.commit()
    db.refresh(einsatz)
    pictures.sync_folders(db)  # nachgerückte Einsätze: Bildordner umbenennen
    return einsatz


def update_einsatz(db: Session, einsatz: "models.Einsatz", *, nummer, start, ende, ort, art,
                    funktion, eingesetzt, alarmierung, bemerkungen, einsatzmittel_id,
                    angeschnauft, agt, agt_dauer_min=None, adresse=None, lat=None,
                    lon=None) -> "models.Einsatz":
    funktion, angeschnauft, agt = normalize_einsatz_fields(db, funktion, eingesetzt, angeschnauft, agt)
    if not eingesetzt:
        einsatzmittel_id = bereitstellung_einsatzmittel_id(db)

    if nummer != einsatz.nummer:
        move_einsatz_nummer(db, einsatz, nummer)

    einsatz.start = start
    einsatz.ende = ende
    einsatz.ort = ort
    einsatz.art = art
    einsatz.funktion = funktion
    einsatz.eingesetzt = eingesetzt
    einsatz.alarmierung = alarmierung
    einsatz.bemerkungen = bemerkungen or None
    einsatz.einsatzmittel_id = einsatzmittel_id
    einsatz.angeschnauft = angeschnauft
    einsatz.agt = agt
    einsatz.agt_dauer_min = agt_dauer_min if angeschnauft else None
    einsatz.adresse = adresse or None
    einsatz.lat = lat
    einsatz.lon = lon
    db.commit()
    db.refresh(einsatz)
    pictures.sync_folders(db)  # Nummer/Datum/Stichwort geändert: Bildordner umbenennen
    return einsatz


def delete_einsatz(db: Session, einsatz: "models.Einsatz"):
    """Löscht den Einsatz und rückt alle nachfolgenden Nummern eins auf,
    damit keine Lücke bleibt."""
    nummer = einsatz.nummer
    pictures.delete_folder(einsatz)
    db.delete(einsatz)
    db.flush()
    rows = (
        db.query(models.Einsatz)
        .filter(models.Einsatz.nummer > nummer)
        .order_by(models.Einsatz.nummer.asc())
        .all()
    )
    for row in rows:
        row.nummer -= 1
        db.flush()
    db.commit()
    pictures.sync_folders(db)


def distinct_alarmierungen(db: Session):
    """Für die Autovervollständigung im Formular, häufigste zuerst."""
    rows = (
        db.query(models.Einsatz.alarmierung, func.count(models.Einsatz.id))
        .group_by(models.Einsatz.alarmierung)
        .order_by(func.count(models.Einsatz.id).desc())
        .all()
    )
    return [r[0] for r in rows]


# ------------------------------------------------------------- Zeitraum

def _months_ago(dt: datetime, n: int) -> datetime:
    month = dt.month - n
    year = dt.year + (month - 1) // 12
    month = (month - 1) % 12 + 1
    day = min(dt.day, calendar.monthrange(year, month)[1])
    return dt.replace(year=year, month=month, day=day)


def range_label(preset: str, from_str: str = None, to_str: str = None) -> str:
    """Lesbarer Zeitraum für Ausdruck/PDF, z.B. „Letzte 30 Tage“ oder „01.01.2026 bis 31.03.2026“."""
    if preset == "custom" and from_str:
        def de(value):
            try:
                return datetime.strptime(value, "%Y-%m-%d").strftime("%d.%m.%Y")
            except (TypeError, ValueError):
                return None
        return f"{de(from_str)} bis {de(to_str) or 'heute'}"
    return dict(RANGE_PRESETS).get(preset, "Alle Daten") if preset != "custom" else "Alle Daten"


def resolve_range(preset: str, from_str: str = None, to_str: str = None):
    """Liefert (start, end) als tz-aware Grenzen (Europe/Berlin). end=None
    bedeutet 'bis jetzt/unbegrenzt'. (None, None) bedeutet 'alle Daten'."""
    now = datetime.now(BERLIN)
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)

    if preset == "today":
        return today_start, None
    if preset == "yesterday":
        y_start = today_start - timedelta(days=1)
        return y_start, today_start
    if preset == "last7":
        return now - timedelta(days=7), None
    if preset == "last14":
        return now - timedelta(days=14), None
    if preset == "last30":
        return now - timedelta(days=30), None
    if preset == "last90":
        return now - timedelta(days=90), None
    if preset == "last6m":
        return _months_ago(now, 6), None
    if preset == "last12m":
        return _months_ago(now, 12), None
    if preset == "ytd":
        return today_start.replace(month=1, day=1), None
    if preset == "mtd":
        return today_start.replace(day=1), None
    if preset == "wtd":
        monday = today_start - timedelta(days=today_start.weekday())
        return monday, None
    if preset == "custom" and from_str:
        start = datetime.strptime(from_str, "%Y-%m-%d").replace(tzinfo=BERLIN)
        end = None
        if to_str:
            end_date = datetime.strptime(to_str, "%Y-%m-%d").replace(tzinfo=BERLIN)
            end = end_date + timedelta(days=1)
        return start, end
    return None, None  # "all" oder unbekannter Preset


def get_dashboard_stats(db: Session, start, end) -> dict:
    """Lädt Einsätze im Zeitraum und aggregiert alle Dashboard-Kennzahlen in
    Python (Counter). Bei der Datenmenge eines Feuerwehr-Einsatzlogs (Größen-
    ordnung Hunderte/Tausende Zeilen) ist das einfacher und DB-portabler als
    datenbankspezifische SQL-Aggregation, ohne spürbaren Performance-Nachteil."""
    q = db.query(models.Einsatz).options(joinedload(models.Einsatz.einsatzmittel))
    if start:
        q = q.filter(models.Einsatz.start >= start)
    if end:
        q = q.filter(models.Einsatz.start < end)
    rows = q.all()

    count = len(rows)
    total_seconds = sum((r.ende - r.start).total_seconds() for r in rows)
    total_hours = round(total_seconds / 3600, 1)
    avg_hours = round(total_hours / count, 2) if count else 0.0

    def dist(items, key_func):
        counter = Counter(key_func(r) for r in items)
        denom = len(items)
        result = []
        for label, cnt in counter.most_common():
            pct = round(cnt / denom * 100, 1) if denom else 0.0
            result.append({"label": label, "count": cnt, "pct": pct})
        return result

    agt_rows = [r for r in rows if r.funktion.is_agt]
    angeschnauft_rows = [r for r in rows if r.angeschnauft]

    month_counter = Counter()
    for r in rows:
        local = r.start.astimezone(BERLIN)
        month_counter[(local.year, local.month)] += 1
    monthly = [
        {"label": f"{y}-{m:02d}", "count": c}
        for (y, m), c in sorted(month_counter.items())
    ]

    return {
        "count": count,
        "total_hours": total_hours,
        "avg_hours": avg_hours,
        "eingesetzt": dist(rows, lambda r: "Ja" if r.eingesetzt else "Nein"),
        "art": dist(rows, lambda r: r.art.value),
        "funktion": dist(rows, lambda r: r.funktion.name),
        "einsatzmittel": dist(rows, lambda r: r.einsatzmittel.name if r.einsatzmittel else "—"),
        "ort": dist(rows, lambda r: r.ort),
        "alarmierung": dist(rows, lambda r: r.alarmierung),
        "pa_einsaetze": dist(agt_rows, lambda r: "Ja" if r.angeschnauft else "Nein"),
        "pa_typen": dist(angeschnauft_rows, lambda r: r.agt.value if r.agt else "—"),
        "monthly": monthly,
    }


MONTH_NAMES = [
    "Januar", "Februar", "März", "April", "Mai", "Juni",
    "Juli", "August", "September", "Oktober", "November", "Dezember",
]
MONTH_SHORT = ["Jan", "Feb", "Mär", "Apr", "Mai", "Jun", "Jul", "Aug", "Sep", "Okt", "Nov", "Dez"]
WEEKDAY_SHORT = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]

# Dauer-Klassen für das Diagramm „Einsatzdauer“: (Obergrenze in Minuten, Label)
DURATION_BUCKETS = [
    (30, "bis 30 min"),
    (60, "30–60 min"),
    (120, "1–2 h"),
    (240, "2–4 h"),
    (480, "4–8 h"),
    (None, "über 8 h"),
]


def format_duration(seconds: float) -> str:
    """Sekunden als „2 h 05 min“ bzw. „45 min“."""
    minutes = int(round(seconds / 60))
    h, m = divmod(minutes, 60)
    return f"{h} h {m:02d} min" if h else f"{m} min"


STAT_QUELLEN = {
    "einsaetze": "Einsätze",
    "uebungen": "Übungen",
    "gesamt": "Gesamt",
}


class _StatRow:
    """Einheitliche Sicht auf Einsätze und Übungen für die Statistik."""
    __slots__ = ("start", "ende", "art_label", "url", "title")

    def __init__(self, start, ende, art_label, url, title):
        self.start, self.ende, self.art_label, self.url, self.title = start, ende, art_label, url, title


def _in_range(q, model, start, end):
    if start:
        q = q.filter(model.start >= start)
    if end:
        q = q.filter(model.start < end)
    return q


def stat_rows(db: Session, start, end, quelle="einsaetze"):
    rows = []
    if quelle in ("einsaetze", "gesamt"):
        for r in _in_range(db.query(models.Einsatz), models.Einsatz, start, end).all():
            rows.append(_StatRow(r.start, r.ende, r.art.value, f"/einsaetze/{r.id}", f"Nr. {r.nummer}"))
    if quelle in ("uebungen", "gesamt"):
        for r in _in_range(db.query(models.Uebung), models.Uebung, start, end).all():
            title = r.thema if len(r.thema) <= 30 else r.thema[:29] + "…"
            rows.append(_StatRow(r.start, r.ende, r.art_label, f"/uebungen/{r.id}", title))
    rows.sort(key=lambda r: r.start)
    return rows


def dienst_summary(db: Session, start, end) -> dict:
    """Einsätze und Übungen nebeneinander (Issue #42): Anzahl, Stunden,
    Atemschutzminuten und Stunden je Monat."""
    einsaetze = _in_range(db.query(models.Einsatz), models.Einsatz, start, end).all()
    uebungen = _in_range(db.query(models.Uebung), models.Uebung, start, end).all()

    def hours(rows):
        return round(sum((r.ende - r.start).total_seconds() for r in rows) / 3600, 1)

    def agt(rows):
        return sum(r.agt_dauer_min or 0 for r in rows if r.angeschnauft)

    per_month = {}
    for kind, rows in (("einsaetze", einsaetze), ("uebungen", uebungen)):
        for r in rows:
            key = r.start.astimezone(BERLIN).strftime("%Y-%m")
            per_month.setdefault(key, {"einsaetze": 0.0, "uebungen": 0.0})
            per_month[key][kind] += (r.ende - r.start).total_seconds() / 3600
    months = []
    if per_month:
        first, last = min(per_month), max(per_month)
        y, m = int(first[:4]), int(first[5:])
        while f"{y:04d}-{m:02d}" <= last:
            key = f"{y:04d}-{m:02d}"
            v = per_month.get(key, {"einsaetze": 0.0, "uebungen": 0.0})
            months.append({"label": f"{MONTH_SHORT[m - 1]} {y % 100:02d}",
                           "einsaetze": round(v["einsaetze"], 1), "uebungen": round(v["uebungen"], 1)})
            m += 1
            if m > 12:
                y, m = y + 1, 1
        months = months[-36:]  # höchstens drei Jahre, sonst wird das Diagramm unlesbar
    return {
        "einsaetze": len(einsaetze),
        "uebungen": len(uebungen),
        "einsatz_stunden": hours(einsaetze),
        "uebung_stunden": hours(uebungen),
        "gesamt_stunden": round(hours(einsaetze) + hours(uebungen), 1),
        "agt_einsatz_min": agt(einsaetze),
        "agt_uebung_min": agt(uebungen),
        "per_month": months,
    }


def get_extended_stats(db: Session, start, end, quelle: str = "einsaetze") -> dict:
    """Erweiterte Auswertungen für die Seite „Statistiken“ (Issue #26), seit
    Issue #42 wahlweise für Einsätze, Übungen oder beides. Ein Eintrag zählt
    immer zu dem Tag/der Stunde, an dem er begonnen hat (Ortszeit Europe/Berlin)."""
    rows = stat_rows(db, start, end, quelle)

    local = [(r, r.start.astimezone(BERLIN)) for r in rows]
    count = len(rows)

    # --- Wann: Wochentage, Monate, Jahre, Uhrzeit
    wd = Counter(l.weekday() for _, l in local)
    by_weekday = [{"label": WEEKDAYS[i][1], "count": wd[i]} for i in range(7)]
    mo = Counter(l.month for _, l in local)
    by_month = [{"label": MONTH_NAMES[i], "count": mo[i + 1]} for i in range(12)]
    yr = Counter(l.year for _, l in local)
    by_year = [{"label": str(y), "count": yr[y]} for y in range(min(yr), max(yr) + 1)] if yr else []
    hr = Counter(l.hour for _, l in local)
    by_hour = [{"label": f"{h:02d}", "count": hr[h]} for h in range(24)]

    def top_of(items):
        """Eintrag mit den meisten Einsätzen (bei Gleichstand der erste)."""
        best = max(items, key=lambda i: i["count"], default=None)
        return best if best and best["count"] else None

    # --- Kalendertage (TT.MM., über alle Jahre zusammengefasst)
    per_day_of_year = Counter((l.month, l.day) for _, l in local)
    per_date = Counter(l.date() for _, l in local)

    # Welche Kalendertage liegen überhaupt im gewählten Zeitraum? Ohne Grenzen
    # zählt der Zeitraum vom ersten Einsatz bis heute.
    today = datetime.now(BERLIN).date()
    range_first = start.astimezone(BERLIN).date() if start else (local[0][1].date() if local else None)
    range_last = (end.astimezone(BERLIN) - timedelta(seconds=1)).date() if end else today
    covered = set()
    if range_first and range_first <= range_last:
        d = range_first
        while d <= range_last and len(covered) < 366:
            covered.add((d.month, d.day))
            d += timedelta(days=1)

    calendar_rows = []
    zero_days = []
    max_day_count = max(per_day_of_year.values(), default=0)
    for m in range(1, 13):
        days = []
        for day in range(1, 32):
            if day > calendar.monthrange(2024, m)[1]:  # 2024: Schaltjahr, damit der 29.02. dabei ist
                days.append(None)
                continue
            c = per_day_of_year[(m, day)]
            in_range = (m, day) in covered
            level = 0
            if c and max_day_count:
                level = min(4, 1 + (c - 1) * 4 // max_day_count) if max_day_count > 1 else 4
            days.append({"day": day, "count": c, "in_range": in_range, "level": level})
            if in_range and not c:
                zero_days.append((m, day))
        calendar_rows.append({"month": MONTH_SHORT[m - 1], "days": days})

    zero_by_month = []
    for m in range(1, 13):
        ds = [d for (mm, d) in zero_days if mm == m]
        if ds:
            zero_by_month.append({"month": MONTH_NAMES[m - 1], "days": ", ".join(f"{d}." for d in ds)})

    top_days_of_year = [
        {"label": f"{d:02d}.{m:02d}.", "count": c}
        for (m, d), c in sorted(per_day_of_year.items(), key=lambda kv: (-kv[1], kv[0]))[:10]
    ]
    top_dates = [
        {"label": d.strftime("%d.%m.%Y"), "weekday": WEEKDAY_SHORT[d.weekday()], "count": c}
        for d, c in sorted(per_date.items(), key=lambda kv: (-kv[1], kv[0]))[:10]
    ]

    # --- Dauer
    durations = [((r.ende - r.start).total_seconds(), r) for r in rows]
    secs = sorted(s for s, _ in durations)
    duration = None
    if secs:
        n = len(secs)
        median = secs[n // 2] if n % 2 else (secs[n // 2 - 1] + secs[n // 2]) / 2
        longest = max(durations, key=lambda x: x[0])
        shortest = min(durations, key=lambda x: x[0])
        duration = {
            "total": format_duration(sum(secs)),
            "avg": format_duration(sum(secs) / n),
            "median": format_duration(median),
            "longest": format_duration(longest[0]),
            "longest_einsatz": {"url": longest[1].url, "title": longest[1].title},
            "shortest": format_duration(shortest[0]),
            "shortest_einsatz": {"url": shortest[1].url, "title": shortest[1].title},
        }
    bucket_counter = Counter()
    for s in secs:
        minutes = s / 60
        for limit, label in DURATION_BUCKETS:
            if limit is None or minutes <= limit:
                bucket_counter[label] += 1
                break
    by_duration = [{"label": label, "count": bucket_counter[label]} for _, label in DURATION_BUCKETS] if secs else []

    art_secs = {}
    for s, r in durations:
        art_secs.setdefault(r.art_label, []).append(s)
    avg_duration_by_art = sorted(
        (
            {"label": a, "count": round(sum(v) / len(v) / 60), "einsaetze": len(v)}
            for a, v in art_secs.items()
        ),
        key=lambda i: -i["count"],
    )

    # --- Weitere Kennzahlen
    def pct(part):
        return round(part / count * 100, 1) if count else 0.0

    night = sum(1 for _, l in local if l.hour >= 22 or l.hour < 6)
    weekend = sum(1 for _, l in local if l.weekday() >= 5)

    dates = sorted(per_date)
    longest_streak = 0
    longest_gap = None
    if dates:
        streak = 1
        longest_streak = 1
        for prev, cur in zip(dates, dates[1:]):
            diff = (cur - prev).days
            if diff == 1:
                streak += 1
                longest_streak = max(longest_streak, streak)
            else:
                streak = 1
            days_between = diff - 1
            if days_between > 0 and (longest_gap is None or days_between > longest_gap["days"]):
                longest_gap = {
                    "days": days_between,
                    "from": prev.strftime("%d.%m.%Y"),
                    "to": cur.strftime("%d.%m.%Y"),
                }

    days_in_range = (range_last - range_first).days + 1 if range_first and range_first <= range_last else 0
    per_month_avg = round(count / (days_in_range / 30.4375), 1) if days_in_range else 0.0

    return {
        "count": count,
        "by_weekday": by_weekday,
        "by_month": by_month,
        "by_year": by_year,
        "by_hour": by_hour,
        "top_weekday": top_of(by_weekday),
        "top_month": top_of(by_month),
        "top_year": top_of(by_year),
        "top_hour": top_of(by_hour),
        "calendar": calendar_rows,
        "covered_days": len(covered),
        "zero_days_count": len(zero_days),
        "zero_by_month": zero_by_month,
        "top_days_of_year": top_days_of_year,
        "top_dates": top_dates,
        "duration": duration,
        "by_duration": by_duration,
        "avg_duration_by_art": avg_duration_by_art,
        "night_count": night,
        "night_pct": pct(night),
        "weekend_count": weekend,
        "weekend_pct": pct(weekend),
        "days_with_einsatz": len(per_date),
        "max_per_day": max(per_date.values(), default=0),
        "longest_streak": longest_streak,
        "longest_gap": longest_gap,
        "per_month_avg": per_month_avg,
        "days_in_range": days_in_range,
    }


def weekly_report_data(db: Session) -> dict:
    """Kennzahlen der letzten 7 Tage für den wöchentlichen E-Mail-Report."""
    start = datetime.now(BERLIN) - timedelta(days=7)
    rows = (
        db.query(models.Einsatz)
        .filter(models.Einsatz.start >= start)
        .order_by(models.Einsatz.start)
        .all()
    )
    total_seconds = sum((r.ende - r.start).total_seconds() for r in rows)
    return {
        "count": len(rows),
        "total_hours": round(total_seconds / 3600, 1),
        "rows": rows,
    }
