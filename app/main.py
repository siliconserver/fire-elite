import logging
import io
from contextlib import asynccontextmanager
import json
import os
from pathlib import Path
from datetime import date, datetime
from email.utils import parseaddr
from urllib.parse import quote

import pyotp
import qrcode
import qrcode.image.svg
from typing import List

from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy import func, text
from sqlalchemy.orm import Session, joinedload
from starlette.concurrency import run_in_threadpool
from starlette.middleware.sessions import SessionMiddleware

import atemschutz
import emailer
import jahresrueckblick
import pdf_export
import personalakte
import rechtliches
import auth
import backup
import crud
import csv_import
import datenexport
import uebung_import
import models
import notifier
import pictures
import tenancy
import updates
import scheduler
import schema
import security
import suche
from crud import BERLIN
from database import Base, engine, get_db

@asynccontextmanager
async def lifespan(_app):
    on_startup()
    yield
    sched = getattr(_app.state, "scheduler", None)
    if sched:
        sched.shutdown(wait=False)


# /docs gehört der Benutzer-Doku (Issue #50), deshalb keine Swagger-/OpenAPI-Seiten
app = FastAPI(title="Fire Elite", docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
app.add_middleware(
    SessionMiddleware,
    secret_key=security.SECRET_KEY,
    https_only=security.cookie_secure(),
    same_site="lax",
)
# zuletzt hinzugefügt = läuft zuerst: CSRF-Prüfung vor allem anderen
app.add_middleware(security.SecurityMiddleware)
APP_DIR = Path(__file__).resolve().parent
app.mount("/static", StaticFiles(directory=APP_DIR / "static"), name="static")
templates = Jinja2Templates(directory=APP_DIR / "templates")


def render(name: str, context: dict, status_code: int = 200):
    """Template-Antwort; der Kontext enthält immer "request" (seit Starlette 1.0
    ist die Anfrage ein eigenes Argument)."""
    return templates.TemplateResponse(context["request"], name, context, status_code=status_code)


def _doku_verzeichnis():
    """Mit MkDocs gebaute Doku (Issue #50): im Image unter docs_site/, beim
    Entwickeln nach `mkdocs build` im Projektordner unter site/."""
    here = Path(__file__).resolve().parent
    for kandidat in (here / "docs_site", here.parent / "site"):
        if (kandidat / "index.html").exists():
            return kandidat
    return None


DOKU_DIR = _doku_verzeichnis()
if DOKU_DIR:
    @app.get("/docs", include_in_schema=False)
    def docs_start():
        # relativ weiterleiten, damit es hinter einem HTTPS-Proxy beim https bleibt
        return RedirectResponse("/docs/", status_code=307)

    app.mount("/docs", StaticFiles(directory=str(DOKU_DIR), html=True), name="docs")
else:
    @app.get("/docs", response_class=HTMLResponse)
    @app.get("/docs/{rest:path}", response_class=HTMLResponse)
    def docs_fehlen(rest: str = ""):
        return HTMLResponse(
            "<p>Die Dokumentation ist in diesem Build nicht enthalten. "
            "Lokal bauen mit <code>mkdocs build</code> oder online lesen unter "
            '<a href="https://github.com/siliconserver/fire-elite/tree/main/docs">GitHub</a>.</p>',
            status_code=404,
        )


@app.get("/sw.js")
def service_worker():
    # aus dem Root-Pfad statt /static/sw.js ausgeliefert, damit der Scope
    # die ganze App abdeckt und nicht nur /static/
    with open(APP_DIR / "static" / "sw.js", encoding="utf-8") as f:
        js = f.read().replace("__APP_VERSION__", APP_VERSION)
    return Response(js, media_type="application/javascript", headers={"Cache-Control": "no-cache"})


MESSAGES = {
    "einsatz_created": "Einsatz wurde angelegt.",
    "einsatz_updated": "Einsatz wurde gespeichert.",
    "einsatz_deleted": "Einsatz wurde gelöscht.",
    "bilder_saved": "Bilder wurden gespeichert.",
    "bilder_typ": "Mindestens eine Datei wurde übersprungen, erlaubt sind JPG, PNG, GIF, WebP und HEIC.",
    "bild_deleted": "Bild wurde gelöscht.",
    "fahrzeug_created": "Einsatzmittel wurde angelegt.",
    "fahrzeug_deleted": "Einsatzmittel wurde gelöscht.",
    "fahrzeug_renamed": "Einsatzmittel wurde umbenannt.",
    "funktion_created": "Funktion wurde angelegt.",
    "funktion_renamed": "Funktion wurde umbenannt.",
    "funktion_deleted": "Funktion wurde gelöscht.",
    "schedule_ok": "Zeitplan gespeichert.",
    "email_ok": "E-Mail-Einstellungen gespeichert.",
    "weekly_ok": "Wochenreport wurde verschickt.",
    "user_created": "Benutzer wurde angelegt.",
    "user_exists": "Dieser Benutzername existiert bereits.",
    "username_updated": "Benutzername wurde geändert.",
    "user_deleted": "Benutzer wurde gelöscht.",
    "user_self": "Du kannst dich nicht selbst löschen.",
    "user_last_admin": "Der letzte Admin kann nicht gelöscht oder herabgestuft werden.",
    "user_role_updated": "Rolle wurde geändert.",
    "user_role_self": "Du kannst deine eigene Rolle nicht ändern.",
    "password_updated": "Passwort wurde geändert.",
    "password_wrong": "Aktuelles Passwort ist falsch.",
    "password_mismatch": "Die neuen Passwörter stimmen nicht überein.",
    "backup_ok": "Backup wurde erstellt.",
    "backup_error": "Backup fehlgeschlagen, siehe Server-Log.",
    "backup_deleted": "Backup wurde gelöscht.",
    "restore_ok": "Backup wurde eingespielt.",
    "restore_error": "Wiederherstellung fehlgeschlagen, siehe Server-Log.",
    "restore_not_confirmed": "Wiederherstellung abgebrochen: Bestätigung fehlt.",
    "totp_enabled": "Zwei-Faktor-Authentifizierung wurde aktiviert.",
    "totp_disabled": "Zwei-Faktor-Authentifizierung wurde deaktiviert.",
    "totp_invalid": "Code ungültig, bitte erneut versuchen.",
    "totp_disable_wrong_password": "Passwort falsch, 2FA wurde nicht deaktiviert.",
    "theme_updated": "Darstellung wurde gespeichert.",
    "notify_updated": "Benachrichtigungen wurden gespeichert.",
    "phone_invalid": "Handynummer ungültig, bitte im Format 0170 1234567 oder +49 170 1234567 eingeben.",
    "phone_updated": "Handynummer wurde gespeichert.",
    "email_invalid": "E-Mail-Adresse ungültig.",
    "smtp_saved": "E-Mail-Server wurde gespeichert.",
    "update_found": "Es gibt ein Update.",
    "update_none": "Kein Update gefunden, Elite ist auf dem neuesten Stand.",
    "update_check_error": "GitHub ist gerade nicht erreichbar, bitte später noch einmal prüfen.",
    "update_requested": "Update angefordert. Elite startet gleich neu, die Seite lädt dann von selbst.",
    "update_running": "Es läuft schon ein Update.",
    "update_no_updater": "Der Updater-Container läuft nicht, das Update bitte auf dem Server starten.",
    "footer_saved": "Footer wurde gespeichert.",
    "telegram_connected": "Telegram ist verbunden.",
    "telegram_not_found": "Keine Start-Nachricht gefunden. Bitte zuerst den Link öffnen und im Bot auf „Start“ tippen.",
    "telegram_disconnected": "Telegram wurde getrennt.",
    "tenant_created": "Mandant wurde angelegt.",
    "tenant_renamed": "Mandant wurde umbenannt.",
    "tenant_deleted": "Mandant wurde mit allen Daten gelöscht.",
    "tenant_delete_confirm": "Nicht gelöscht: Zur Bestätigung muss der Name des Mandanten genau eingetippt werden.",
    "password_reset": "Passwort wurde zurückgesetzt.",
    "password_short": "Das Passwort muss mindestens 8 Zeichen lang sein.",
    "uebung_created": "Übung wurde angelegt.",
    "uebung_updated": "Übung wurde gespeichert.",
    "uebung_deleted": "Übung wurde gelöscht.",
    "akte_saved": "Personalakte wurde gespeichert.",
    "foto_saved": "Foto wurde gespeichert.",
    "foto_typ": "Foto nicht gespeichert: erlaubt sind JPG, PNG, GIF und WebP.",
    "foto_deleted": "Foto wurde entfernt.",
    "akte_eintrag_invalid": "Eintrag nicht gespeichert: Bezeichnung fehlt.",
    "nachweis_typ": "Eintrag gespeichert, aber der Nachweis wurde übersprungen: erlaubt sind Fotos und PDF.",
    "nachweis_typ_nur": "Nachweis nicht gespeichert: bitte ein Foto oder PDF auswählen.",
    "nachweis_saved": "Nachweis wurde gespeichert.",
    "nachweis_deleted": "Nachweis wurde entfernt.",
    "bundesland_ok": "Bundesland wurde gespeichert.",
    "eintrag_saved": "Eintrag wurde gespeichert.",
    "eintrag_updated": "Eintrag wurde geändert.",
    "eintrag_deleted": "Eintrag wurde gelöscht.",
    "eintrag_invalid": "Eintrag nicht gespeichert: Art und Datum fehlen, oder bei G26 das Ablaufdatum.",
}

THEMES = {"system": "Wie Betriebssystem", "light": "Hell", "dark": "Dunkel"}
# Akzentfarben: Name -> (Anzeigename, Musterfarbe für die Auswahl). Die Farben
# für Hell und Dunkel stehen in style.css unter :root[data-accent="..."].
ACCENTS = {
    "orange": ("Orange (Standard)", "#e0512f"),
    "rot": ("Rot", "#e5484d"),
    "blau": ("Blau", "#3b82f6"),
    "gruen": ("Grün", "#2ea043"),
    "petrol": ("Petrol", "#1b9aaa"),
    "lila": ("Lila", "#a371f7"),
}
# Designs (1.34): Formen, Schrift und Dichte, unabhängig von Hell/Dunkel und
# Akzentfarbe. Die Regeln stehen in static/designs.css unter
# :root[data-design="..."]. Name -> (Anzeigename, Beschreibung)
DESIGNS = {
    "standard": ("Standard", "Ruhig und abgerundet, wie bisher."),
    "leitstelle": ("Leitstelle", "Kompakt und technisch: eckig, dichte Tabellen, viel auf einen Blick."),
    "einsatzbuch": ("Einsatzbuch", "Wie ein gedrucktes Buch: Papierton, Serifen und linierte Tabellen."),
    "signal": ("Signal", "Große Schrift, große Knöpfe, starker Kontrast. Gut fürs Handy draußen und mit Handschuhen."),
    "wache": ("Wache", "Menü als Seitenleiste in der Akzentfarbe, Inhalt ruhig und neutral. Angelehnt an Glutnest."),
}
templates.env.globals["MESSAGES"] = MESSAGES

def load_changelog():
    """Liest CHANGELOG.md (Abschnitte "## <Version> (<Datum>)" mit "- " Punkten)."""
    here = os.path.dirname(os.path.abspath(__file__))
    for path in (os.path.join(here, "CHANGELOG.md"), os.path.join(here, "..", "CHANGELOG.md")):
        if os.path.exists(path):
            break
    else:
        return []
    entries = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line.startswith("## "):
                head = line[3:].strip()
                version, _, date = head.partition(" ")
                entries.append({"version": version, "date": date.strip("()"), "items": []})
            elif line.startswith("- ") and entries:
                entries[-1]["items"].append(line[2:].strip())
    return entries


CHANGELOG = load_changelog()
APP_VERSION = CHANGELOG[0]["version"] if CHANGELOG else "unbekannt"
logger = logging.getLogger("main")
templates.env.globals["APP_VERSION"] = APP_VERSION
templates.env.globals["CHANGELOG"] = CHANGELOG
# Update-Prüfung (#36): liest nur den Cache, lädt höchstens alle 6 h im Hintergrund nach
templates.env.globals["format_duration"] = crud.format_duration
templates.env.globals["update_status"] = lambda: updates.status(APP_VERSION)
# Footer (Issue #51) und Doku-Link zur jeweiligen Seite (Issue #50)
templates.env.globals["footer_info"] = rechtliches.footer
templates.env.globals["doku_link"] = rechtliches.doku_link
templates.env.globals["kopf_foto"] = personalakte.kopf_foto
templates.env.globals["kopfzeile"] = personalakte.kopfzeile


class EliteRedirect(Exception):
    """Elite-Admin ruft eine Mandantenseite auf: zurück zur Mandantenverwaltung."""


# Seiten, die der Elite-Admin nutzen darf. Alles andere gehört den Mandanten.
ELITE_PATHS = ("/admin", "/profile", "/logout", "/about", "/login", "/impressum", "/datenschutz")


@app.exception_handler(EliteRedirect)
def _elite_redirect(request: Request, exc: EliteRedirect):
    return RedirectResponse("/admin", status_code=303)


def current_user(request: Request, db: Session):
    """Angemeldeter Benutzer; setzt zugleich den Mandanten für alle weiteren
    Abfragen dieser Anfrage (tenancy.py)."""
    user_id = request.session.get("user_id")
    if not user_id:
        return None
    user = (
        db.query(models.User)
        .execution_options(all_tenants=True)
        .filter(models.User.id == user_id)
        .first()
    )
    if not user:
        request.session.clear()
        return None
    tenancy.set_tenant(db, None if user.elite else user.tenant_id)
    if user.elite and not request.url.path.startswith(ELITE_PATHS):
        raise EliteRedirect()
    return user


def require_admin(user):
    """Admin eines Mandanten."""
    if not user or user.elite or user.role != models.Role.admin:
        raise HTTPException(403, "Nur für Admins")


def require_elite(user):
    if not user or not user.elite:
        raise HTTPException(403, "Nur für den Elite-Admin")


def _parse_minutes(value: str):
    """Minuten aus einem Formularfeld, leer oder ungültig = None."""
    try:
        n = int((value or "").strip())
    except ValueError:
        return None
    return n if 0 < n < 24 * 60 else None


def _parse_position(lat: str, lon: str) -> dict:
    """Koordinaten aus dem Formular; ungültig oder unvollständig = keine Karte."""
    try:
        la, lo = float(lat), float(lon)
    except (TypeError, ValueError):
        return {"lat": None, "lon": None}
    if not (-90 <= la <= 90 and -180 <= lo <= 180):
        return {"lat": None, "lon": None}
    return {"lat": round(la, 6), "lon": round(lo, 6)}


def _parse_local_dt(value: str) -> datetime:
    """Interpretiert ein <input type=datetime-local> als Europe/Berlin-Zeit,
    damit die TIMESTAMPTZ-Spalte den korrekten Offset speichert (wichtig an
    Tagen der Uhrumstellung)."""
    return datetime.strptime(value, "%Y-%m-%dT%H:%M").replace(tzinfo=BERLIN)


def ensure_elite_admin(db: Session):
    """Legt den Elite-Admin aus ELITE_ADMIN_USERNAME/ELITE_ADMIN_PASSWORD an,
    falls es noch keinen gibt."""
    if db.query(models.User).filter(models.User.elite.is_(True)).first():
        return
    username = os.environ.get("ELITE_ADMIN_USERNAME", "elite").strip() or "elite"
    password = os.environ.get("ELITE_ADMIN_PASSWORD", "")
    if crud.find_user_by_username(db, username):
        print(f"Elite-Admin nicht angelegt: Benutzername '{username}' ist schon vergeben. "
              "Bitte ELITE_ADMIN_USERNAME in der .env ändern.")
        return
    generated = not password
    if generated:
        import secrets
        password = secrets.token_urlsafe(12)
    db.add(models.User(
        username=username,
        password_hash=auth.hash_password(password),
        role=models.Role.admin,
        elite=True,
        tenant_id=None,
    ))
    db.commit()
    if generated:
        print(f"Elite-Admin '{username}' angelegt, Passwort: {password} (bitte im Profil ändern)")
    else:
        print(f"Elite-Admin '{username}' angelegt.")


def on_startup():
    bootstrap()
    security.warn_insecure_config()
    app.state.scheduler = scheduler.start_scheduler()
    updates.refresh_in_background(APP_VERSION)


def bootstrap():
    """Schema, Elite-Admin und Grundausstattung aller Mandanten. Beim Start und
    nach einem Restore."""
    schema.upgrade_database()

    db = tenancy.system_session()
    try:
        # Neuinstallation: erster Mandant mit Admin aus ADMIN_USERNAME/ADMIN_PASSWORD
        if db.query(models.Tenant).count() == 0:
            tenant = models.Tenant(name="Mandant 1")
            db.add(tenant)
            db.flush()
            admin_user = os.environ.get("ADMIN_USERNAME", "admin")
            admin_pw = os.environ.get("ADMIN_PASSWORD", "changeme")
            if not crud.find_user_by_username(db, admin_user):
                db.add(models.User(
                    username=admin_user,
                    password_hash=auth.hash_password(admin_pw),
                    role=models.Role.admin,
                    tenant_id=tenant.id,
                ))
                print(f"Admin-Benutzer '{admin_user}' angelegt.")
            db.commit()
        ensure_elite_admin(db)
        tenant_ids = [t.id for t in db.query(models.Tenant).all()]
    finally:
        db.close()

    for tid in tenant_ids:
        crud.init_tenant(tid, admin_email=os.environ.get("ADMIN_EMAIL"))

    db = tenancy.tenant_session(None)
    try:
        crud.get_settings(db)  # globale Zeile (Backup-Zeitplan)
    finally:
        db.close()


# ---------------------------------------------------------------- Auth ----

@app.get("/login", response_class=HTMLResponse)
def login_form(request: Request):
    if request.session.get("user_id"):
        return RedirectResponse("/", status_code=303)
    return render("login.html", {"request": request, "error": None})


_DUMMY_HASH = auth.hash_password("elite-dummy-passwort")


def _login_user(db: Session, username: str):
    """Benutzer zum eingetippten Namen. Groß-/Kleinschreibung zählt nicht; nur
    wenn es (aus alten Installationen) mehrere Treffer gibt, muss sie stimmen."""
    username = (username or "").strip()
    query = db.query(models.User).execution_options(all_tenants=True)
    exact = query.filter(models.User.username == username).first()
    if exact:
        return exact
    matches = query.filter(func.lower(models.User.username) == username.lower()).limit(2).all()
    return matches[0] if len(matches) == 1 else None


@app.post("/login")
def login(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    db: Session = Depends(get_db),
):
    key = security.login_key(username)
    locked = security.login_throttle.locked_for(key)
    if locked:
        logger.warning("Anmeldung gesperrt: %r von %s", username, security.client_ip(request))
        return render("login.html", {"request": request, "error": security.lock_message(locked)},
                      status_code=429)

    user = _login_user(db, username)
    if user:
        ok = auth.verify_password(password, user.password_hash)
    else:
        auth.verify_password(password, _DUMMY_HASH)  # gleiche Laufzeit wie bei echten Namen
        ok = False
    if not ok:
        logger.warning("Anmeldung fehlgeschlagen: %r von %s", username, security.client_ip(request))
        locked = security.login_throttle.fail(key)
        error = security.lock_message(locked) if locked else "Benutzername oder Passwort falsch"
        return render("login.html", {"request": request, "error": error},
                      status_code=429 if locked else 401)

    security.login_throttle.reset(key)
    request.session.clear()
    if user.totp_enabled:
        request.session["pending_2fa_user_id"] = user.id
        return RedirectResponse("/login/2fa", status_code=303)

    request.session["user_id"] = user.id
    return RedirectResponse("/", status_code=303)


@app.get("/login/2fa", response_class=HTMLResponse)
def login_2fa_form(request: Request):
    if not request.session.get("pending_2fa_user_id"):
        return RedirectResponse("/login", status_code=303)
    return render("login_2fa.html", {"request": request, "error": None})


@app.post("/login/2fa")
def login_2fa(request: Request, code: str = Form(...), db: Session = Depends(get_db)):
    user_id = request.session.get("pending_2fa_user_id")
    if not user_id:
        return RedirectResponse("/login", status_code=303)

    user = (
        db.query(models.User).execution_options(all_tenants=True)
        .filter(models.User.id == user_id).first()
    )
    key = security.totp_key(user_id)
    locked = security.login_throttle.locked_for(key)
    if not locked and (not user or not user.totp_enabled
                       or not pyotp.TOTP(user.totp_secret).verify(code.strip(), valid_window=1)):
        logger.warning("2FA-Code falsch: Benutzer %s von %s", user_id, security.client_ip(request))
        locked = security.login_throttle.fail(key)
        if not locked:
            return render(
                "login_2fa.html",
                {"request": request, "error": "Code ungültig"},
                status_code=401,
            )
    if locked:
        # zurück zum Passwort, damit niemand mit einer halben Anmeldung weiterraten kann
        request.session.pop("pending_2fa_user_id", None)
        return render("login.html", {"request": request, "error": security.lock_message(locked)},
                      status_code=429)

    security.login_throttle.reset(key)
    del request.session["pending_2fa_user_id"]
    request.session["user_id"] = user.id
    return RedirectResponse("/", status_code=303)


@app.get("/logout")
def logout(request: Request):
    request.session.clear()
    return RedirectResponse("/login", status_code=303)


# ------------------------------------- Impressum / Datenschutz (#51) --

def _rechtliche_seite(request: Request, db: Session, feld: str, titel: str):
    """Ohne Anmeldung erreichbar; ist ein Link hinterlegt, dorthin weiterleiten."""
    text_ = rechtliches.texte()[feld]
    if not text_:
        raise HTTPException(404, f"Kein {titel} hinterlegt")
    if rechtliches._ist_url(text_):
        return RedirectResponse(text_.strip(), status_code=303)
    user = current_user(request, db) if request.session.get("user_id") else None
    return render(
        "rechtliches.html",
        {"request": request, "user": user, "titel": titel, "inhalt": rechtliches.als_html(text_)},
    )


@app.get("/impressum", response_class=HTMLResponse)
def impressum_page(request: Request, db: Session = Depends(get_db)):
    return _rechtliche_seite(request, db, "impressum", "Impressum")


@app.get("/datenschutz", response_class=HTMLResponse)
def datenschutz_page(request: Request, db: Session = Depends(get_db)):
    return _rechtliche_seite(request, db, "datenschutz", "Datenschutzerklärung")


@app.get("/about", response_class=HTMLResponse)
def about_page(request: Request, db: Session = Depends(get_db)):
    # bewusst ohne Login-Zwang, erreichbar auch aus dem Footer der Login-Seite
    user = current_user(request, db)
    st = updates.status(APP_VERSION)
    installed = updates.version_tuple(APP_VERSION)
    local = {e["version"]: e for e in CHANGELOG}
    if st["data"] and st["data"]["versions"]:
        versions = [dict(v) for v in st["data"]["versions"]]
        for v in versions:
            # eingebauter Changelog hat Vorrang (gleicher Text, aber auch offline da)
            if v["version"] in local:
                v["items"] = local[v["version"]]["items"]
        known = {v["version"] for v in versions}
        versions += [
            {"version": e["version"], "date": e["date"], "items": e["items"], "commits": [], "url": None}
            for e in CHANGELOG if e["version"] not in known
        ]
        versions.sort(key=lambda v: updates.version_tuple(v["version"]), reverse=True)
    else:
        versions = [
            {"version": e["version"], "date": e["date"], "items": e["items"], "commits": [], "url": None}
            for e in CHANGELOG
        ]
    for v in versions:
        vt = updates.version_tuple(v["version"])
        v["installed"] = vt == installed
        v["newer"] = vt > installed
    inst = None
    if user and user.elite:
        inst = updates.install_status()
        if inst["since"]:
            inst["since_text"] = datetime.fromtimestamp(inst["since"], crud.BERLIN).strftime("%d.%m.%Y %H:%M")
    return render(
        "about.html",
        {"request": request, "user": user, "versions": versions, "status": st, "inst": inst},
    )


# -------------------------------------------------------------- Profil ----

def _totp_qr_svg(uri: str) -> str:
    img = qrcode.make(uri, image_factory=qrcode.image.svg.SvgPathImage, box_size=8)
    buf = io.BytesIO()
    img.save(buf)
    return buf.getvalue().decode("utf-8")


def _telegram_link(user):
    telegram = notifier.CHANNELS["telegram"]
    if not telegram.is_configured() or user.telegram_chat_id:
        return None
    try:
        return telegram.link_url(user)
    except Exception as exc:
        print(f"[Telegram FEHLER] getMe: {exc}")
        return None


@app.get("/profile", response_class=HTMLResponse)
def profile_page(request: Request, db: Session = Depends(get_db)):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    return render(
        "profile.html",
        {
            "request": request,
            "user": user,
            "themes": THEMES,
            "designs": DESIGNS,
            "accents": ACCENTS,
            "channels": notifier.CHANNELS.values(),
            "user_channels": notifier.user_channels(user),
            "telegram_link": _telegram_link(user),
        },
    )


@app.post("/profile/theme")
def profile_theme(
    request: Request,
    theme: str = Form(...),
    accent: str = Form("orange"),
    design: str = Form(""),
    db: Session = Depends(get_db),
):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    if theme in THEMES:
        user.theme = theme
    if accent in ACCENTS:
        user.accent = accent
    if design in DESIGNS:
        user.design = design
    db.commit()
    return RedirectResponse("/profile?msg=theme_updated", status_code=303)


@app.post("/profile/notifications")
def profile_notifications(
    request: Request,
    phone: str = Form(""),
    email: str = Form(""),
    channels: List[str] = Form([]),
    db: Session = Depends(get_db),
):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    normalized = notifier.normalize_phone(phone)
    if normalized is None:
        return RedirectResponse("/profile?msg=phone_invalid#benachrichtigungen", status_code=303)
    mail = notifier.normalize_email(email)
    if mail is None:
        return RedirectResponse("/profile?msg=email_invalid#benachrichtigungen", status_code=303)
    user.phone = normalized or None
    user.email = mail or None
    user.notify_channels = ",".join(c for c in channels if c in notifier.CHANNELS)
    db.commit()
    return RedirectResponse("/profile?msg=notify_updated#benachrichtigungen", status_code=303)


@app.post("/profile/telegram/connect")
def profile_telegram_connect(request: Request, db: Session = Depends(get_db)):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    telegram = notifier.CHANNELS["telegram"]
    try:
        chat_id = telegram.find_chat_id(user)
    except Exception as exc:
        request.session["flash"] = f"Telegram: Fehler ({exc})."
        return RedirectResponse("/profile#benachrichtigungen", status_code=303)
    if not chat_id:
        return RedirectResponse("/profile?msg=telegram_not_found#benachrichtigungen", status_code=303)
    user.telegram_chat_id = chat_id
    if "telegram" not in notifier.user_channels(user):
        user.notify_channels = ",".join(notifier.user_channels(user) + ["telegram"])
    db.commit()
    return RedirectResponse("/profile?msg=telegram_connected#benachrichtigungen", status_code=303)


@app.post("/profile/telegram/disconnect")
def profile_telegram_disconnect(request: Request, db: Session = Depends(get_db)):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    user.telegram_chat_id = None
    user.notify_channels = ",".join(c for c in notifier.user_channels(user) if c != "telegram")
    db.commit()
    return RedirectResponse("/profile?msg=telegram_disconnected#benachrichtigungen", status_code=303)


@app.post("/profile/notifications/test")
def profile_notifications_test(request: Request, db: Session = Depends(get_db)):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    results = scheduler.run_weekly_report(user.tenant_id, only_user=user) or []
    if not results:
        flash = "Nichts verschickt: kein eingeschalteter und eingerichteter Kanal."
    else:
        flash = " ".join(
            f"{label}: verschickt." if err is None else f"{label}: Fehler ({err})."
            for label, err in results
        )
    request.session["flash"] = flash
    return RedirectResponse("/profile#benachrichtigungen", status_code=303)


@app.post("/profile/username")
def profile_username(request: Request, username: str = Form(...), db: Session = Depends(get_db)):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    try:
        crud.rename_user(db, user, username)
    except ValueError as exc:
        db.rollback()
        request.session["flash"] = str(exc)
        return RedirectResponse("/profile#benutzername", status_code=303)
    return RedirectResponse("/profile?msg=username_updated#benutzername", status_code=303)


@app.post("/profile/password")
def profile_change_password(
    request: Request,
    current_password: str = Form(...),
    new_password: str = Form(...),
    new_password_confirm: str = Form(...),
    db: Session = Depends(get_db),
):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)

    if not auth.verify_password(current_password, user.password_hash):
        return RedirectResponse("/profile?msg=password_wrong", status_code=303)
    if new_password != new_password_confirm:
        return RedirectResponse("/profile?msg=password_mismatch", status_code=303)

    user.password_hash = auth.hash_password(new_password)
    db.commit()
    return RedirectResponse("/profile?msg=password_updated", status_code=303)


@app.get("/profile/2fa/setup", response_class=HTMLResponse)
def profile_2fa_setup_form(request: Request, db: Session = Depends(get_db)):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    if user.totp_enabled:
        return RedirectResponse("/profile", status_code=303)

    secret = request.session.get("pending_totp_secret")
    if not secret:
        secret = pyotp.random_base32()
        request.session["pending_totp_secret"] = secret

    uri = pyotp.TOTP(secret).provisioning_uri(name=user.username, issuer_name="Fire Elite")
    return render(
        "profile_2fa_setup.html",
        {
            "request": request,
            "user": user,
            "secret": secret,
            "qr_svg": _totp_qr_svg(uri),
            "error": None,
        },
    )


@app.post("/profile/2fa/setup")
def profile_2fa_setup(request: Request, code: str = Form(...), db: Session = Depends(get_db)):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)

    secret = request.session.get("pending_totp_secret")
    if not secret or not pyotp.TOTP(secret).verify(code, valid_window=1):
        return RedirectResponse("/profile/2fa/setup?msg=totp_invalid", status_code=303)

    user.totp_secret = secret
    user.totp_enabled = True
    db.commit()
    del request.session["pending_totp_secret"]
    return RedirectResponse("/profile?msg=totp_enabled", status_code=303)


@app.post("/profile/2fa/disable")
def profile_2fa_disable(
    request: Request, current_password: str = Form(...), db: Session = Depends(get_db)
):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)

    if not auth.verify_password(current_password, user.password_hash):
        return RedirectResponse("/profile?msg=totp_disable_wrong_password", status_code=303)

    user.totp_secret = None
    user.totp_enabled = False
    db.commit()
    return RedirectResponse("/profile?msg=totp_disabled", status_code=303)


# ---------------------------------------------------------- Dashboard ----

@app.get("/", response_class=HTMLResponse)
def dashboard(
    request: Request,
    preset: str = "all",
    from_date: str = Query(None, alias="from"),
    to_date: str = Query(None, alias="to"),
    db: Session = Depends(get_db),
):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)

    start, end = crud.resolve_range(preset, from_date, to_date)
    stats = crud.get_dashboard_stats(db, start, end)
    # </script> im JSON würde sonst das eingebettete <script>-Tag vorzeitig
    # beenden, falls Freitext (z.B. Bemerkungen/Ort) das enthält.
    stats_json = json.dumps(stats).replace("</", "<\\/")

    return render(
        "dashboard.html",
        {
            "request": request,
            "user": user,
            "stats": stats,
            "stats_json": stats_json,
            "preset": preset,
            "from_date": from_date or "",
            "to_date": to_date or "",
            "range_presets": crud.RANGE_PRESETS,
            "range_label": crud.range_label(preset, from_date, to_date),
        },
    )


STAT_WORTE = {
    "einsaetze": {"sg": "Einsatz", "pl": "Einsätze", "dat": "Einsätzen", "dauer": "Einsatzdauer",
                  "art": "Einsatzart", "lang": "längster Einsatz", "kurz": "kürzester Einsatz"},
    "uebungen": {"sg": "Übung", "pl": "Übungen", "dat": "Übungen", "dauer": "Übungsdauer",
                 "art": "Übungsart", "lang": "längste Übung", "kurz": "kürzeste Übung"},
    "gesamt": {"sg": "Dienst", "pl": "Dienste", "dat": "Diensten", "dauer": "Dauer",
               "art": "Art", "lang": "längster Dienst", "kurz": "kürzester Dienst"},
}


@app.get("/statistiken", response_class=HTMLResponse)
def statistiken(
    request: Request,
    preset: str = "all",
    from_date: str = Query(None, alias="from"),
    to_date: str = Query(None, alias="to"),
    quelle: str = "einsaetze",
    geraet: str = "",
    db: Session = Depends(get_db),
):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)

    if quelle not in crud.STAT_QUELLEN:
        quelle = "einsaetze"
    if geraet not in {k for k, _ in atemschutz.GERAETE}:
        geraet = ""
    start, end = crud.resolve_range(preset, from_date, to_date)
    stats = crud.get_extended_stats(db, start, end, quelle)
    dienst = crud.dienst_summary(db, start, end)
    agt = atemschutz.zeit_statistik(db, start, end, geraet)
    charts = {k: stats[k] for k in (
        "by_weekday", "by_month", "by_year", "by_hour", "by_duration", "avg_duration_by_art",
    )}
    charts["dienst_per_month"] = dienst["per_month"]
    charts["agt_by_year"] = agt["by_year"]
    charts["agt_serien"] = agt["serien"]
    charts_json = json.dumps(charts).replace("</", "<\\/")

    return render(
        "statistiken.html",
        {
            "request": request,
            "user": user,
            "stats": stats,
            "dienst": dienst,
            "agt": agt,
            "geraet": geraet,
            "agt_namen": atemschutz.GERAET_NAMEN,
            "quelle": quelle,
            "quellen": crud.STAT_QUELLEN,
            "W": STAT_WORTE[quelle],
            "charts_json": charts_json,
            "preset": preset,
            "from_date": from_date or "",
            "to_date": to_date or "",
            "range_presets": crud.RANGE_PRESETS,
            "range_label": crud.range_label(preset, from_date, to_date),
        },
    )


KARTE_FARBEN = {
    models.Art.brand.value: "#e03131",
    models.Art.th.value: "#1c7ed6",
    models.Art.dienstleistung.value: "#2f9e44",
    models.Art.gefahrstoffe.value: "#f08c00",
}


@app.get("/karte", response_class=HTMLResponse)
def karte(
    request: Request,
    preset: str = "all",
    from_date: str = Query(None, alias="from"),
    to_date: str = Query(None, alias="to"),
    db: Session = Depends(get_db),
):
    """Karte aller Einsätze mit Position (Issue #40)."""
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)

    start, end = crud.resolve_range(preset, from_date, to_date)
    q = db.query(models.Einsatz)
    if start:
        q = q.filter(models.Einsatz.start >= start)
    if end:
        q = q.filter(models.Einsatz.start < end)
    points, ohne = [], 0
    counts = {art: 0 for art in KARTE_FARBEN}
    for e in q.order_by(models.Einsatz.start).all():
        if e.lat is None or e.lon is None:
            ohne += 1
            continue
        art = e.art.value if e.art else ""
        counts[art] = counts.get(art, 0) + 1
        points.append({
            "id": e.id,
            "nummer": e.nummer,
            "datum": e.start.astimezone(crud.BERLIN).strftime("%d.%m.%Y %H:%M"),
            "art": art,
            "stichwort": e.alarmierung or "",
            "ort": e.adresse or e.ort or "",
            "lat": e.lat,
            "lon": e.lon,
        })

    return render(
        "karte.html",
        {
            "request": request,
            "user": user,
            "points_json": json.dumps(points).replace("</", "<\\/"),
            "colors_json": json.dumps(KARTE_FARBEN),
            "farben": KARTE_FARBEN,
            "counts": counts,
            "anzahl": len(points),
            "ohne_position": ohne,
            "preset": preset,
            "from_date": from_date or "",
            "to_date": to_date or "",
            "range_presets": crud.RANGE_PRESETS,
            "range_label": crud.range_label(preset, from_date, to_date),
        },
    )


# ------------------------------------------------------------ Einsätze ----

def _einsatz_form_context(request: Request, user, db: Session, einsatz=None):
    return {
        "request": request,
        "user": user,
        "einsatz": einsatz,
        "next_nummer": einsatz.nummer if einsatz else crud.next_nummer(db),
        "einsatzmittel_list": crud.list_einsatzmittel(db),
        "bereitstellung_name": models.BEREITSTELLUNG_EINSATZMITTEL,
        "alarmierungen": crud.distinct_alarmierungen(db),
        "art_options": list(models.Art),
        "funktion_options": crud.list_funktionen(db),
        "agt_options": list(models.AgtGeraet),
    }


@app.get("/einsaetze", response_class=HTMLResponse)
def einsaetze_list(request: Request, db: Session = Depends(get_db)):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    f = suche.filter_aus(request.query_params)
    einsaetze = suche.einsaetze(db, f)
    return render("einsaetze_list.html", {
        "request": request, "user": user, "einsaetze": einsaetze, "filter": f,
        "gesamt": db.query(func.count(models.Einsatz.id)).scalar() if f.aktiv else len(einsaetze),
        "jahre": suche.jahre(db, models.Einsatz.start),
        "arten": [a.value for a in models.Art],
        "funktionen": [x.name for x in crud.list_funktionen(db)],
        "fahrzeuge": db.query(models.Einsatzmittel).order_by(models.Einsatzmittel.name).all(),
    })


@app.get("/einsaetze/export.csv")
def einsaetze_export_csv(request: Request, db: Session = Depends(get_db)):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    # mit denselben Filtern wie die Liste (1.34), ohne Filter alle Einsätze
    rows = suche.einsaetze(db, suche.filter_aus(request.query_params), order_desc=False)
    filename = f"einsaetze-{datetime.now(crud.BERLIN):%Y-%m-%d}.csv"
    return Response(
        content=csv_import.export_csv(rows),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.get("/einsaetze/import", response_class=HTMLResponse)
def einsaetze_import_form(request: Request, db: Session = Depends(get_db)):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    require_admin(user)
    return render(
        "einsaetze_import.html", {"request": request, "user": user, "error": None}
    )


@app.post("/einsaetze/import")
async def einsaetze_import(request: Request, file: UploadFile = File(...), db: Session = Depends(get_db)):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    require_admin(user)

    content = await file.read()
    try:
        result = csv_import.import_csv(db, content)
    except csv_import.CsvImportError as exc:
        return render(
            "einsaetze_import.html",
            {"request": request, "user": user, "error": str(exc)},
            status_code=400,
        )

    msg = f"{result['imported']} Einsätze importiert."
    if result["created_einsatzmittel"]:
        msg += f" Neue Einsatzmittel angelegt: {', '.join(result['created_einsatzmittel'])}."
    if result.get("created_funktionen"):
        msg += f" Neue Funktionen angelegt: {', '.join(result['created_funktionen'])}."
    request.session["flash"] = msg
    return RedirectResponse("/einsaetze", status_code=303)


@app.get("/einsaetze/new", response_class=HTMLResponse)
def einsatz_new_form(request: Request, db: Session = Depends(get_db)):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    require_admin(user)
    return render("einsatz_form.html", _einsatz_form_context(request, user, db))


@app.post("/einsaetze/new")
def einsatz_new(
    request: Request,
    nummer: int = Form(...),
    start: str = Form(...),
    ende: str = Form(...),
    ort: str = Form(...),
    art: str = Form(...),
    funktion: str = Form(...),
    eingesetzt: str = Form(None),
    alarmierung: str = Form(...),
    bemerkungen: str = Form(""),
    einsatzmittel_id: str = Form(""),
    angeschnauft: str = Form(None),
    agt: str = Form(""),
    agt_dauer_min: str = Form(""),
    adresse: str = Form(""),
    lat: str = Form(""),
    lon: str = Form(""),
    db: Session = Depends(get_db),
):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    require_admin(user)

    crud.create_einsatz(
        db,
        nummer=nummer,
        start=_parse_local_dt(start),
        ende=_parse_local_dt(ende),
        ort=ort.strip(),
        art=models.Art(art),
        funktion=crud.funktion_by_name(db, funktion),
        eingesetzt=bool(eingesetzt),
        alarmierung=alarmierung.strip(),
        bemerkungen=bemerkungen,
        einsatzmittel_id=int(einsatzmittel_id) if einsatzmittel_id else None,
        angeschnauft=bool(angeschnauft),
        agt=models.AgtGeraet(agt) if agt else None,
        agt_dauer_min=_parse_minutes(agt_dauer_min),
        adresse=adresse.strip(),
        **_parse_position(lat, lon),
    )
    return RedirectResponse("/einsaetze?msg=einsatz_created", status_code=303)


@app.get("/einsaetze/{einsatz_id}", response_class=HTMLResponse)
def einsatz_detail(einsatz_id: int, request: Request, db: Session = Depends(get_db)):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    einsatz = (
        db.query(models.Einsatz)
        .options(joinedload(models.Einsatz.einsatzmittel))
        .filter(models.Einsatz.id == einsatz_id)
        .first()
    )
    if not einsatz:
        raise HTTPException(404, "Nicht gefunden")
    return render(
        "einsatz_detail.html",
        {
            "request": request,
            "user": user,
            "einsatz": einsatz,
            "bilder": pictures.list_pictures(einsatz),
            "bilder_ordner": pictures.folder_for(einsatz),
        },
    )


# ------------------------------------------- Erinnerungsbilder (Issue #29)

def _einsatz_or_404(db: Session, einsatz_id: int):
    einsatz = db.query(models.Einsatz).filter(models.Einsatz.id == einsatz_id).first()
    if not einsatz:
        raise HTTPException(404, "Nicht gefunden")
    return einsatz


@app.get("/einsaetze/{einsatz_id}/bilder/{filename}")
def einsatz_bild(einsatz_id: int, filename: str, request: Request, download: int = 0,
                 db: Session = Depends(get_db)):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    einsatz = _einsatz_or_404(db, einsatz_id)
    try:
        path = pictures.picture_path(einsatz, filename)
    except (FileNotFoundError, ValueError):
        raise HTTPException(404, "Nicht gefunden")
    return FileResponse(
        path,
        filename=path.name if download else None,
        headers={"Cache-Control": "private, max-age=3600"},
    )


@app.post("/einsaetze/{einsatz_id}/bilder")
def einsatz_bilder_upload(einsatz_id: int, request: Request,
                          files: List[UploadFile] = File(...), db: Session = Depends(get_db)):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    require_admin(user)
    einsatz = _einsatz_or_404(db, einsatz_id)
    skipped = False
    for f in files:
        if not f.filename:
            continue
        if not pictures.save_picture(db, einsatz, f):
            skipped = True
    msg = "bilder_typ" if skipped else "bilder_saved"
    return RedirectResponse(f"/einsaetze/{einsatz.id}?msg={msg}#bilder", status_code=303)


@app.post("/einsaetze/{einsatz_id}/bilder/{filename}/delete")
def einsatz_bild_delete(einsatz_id: int, filename: str, request: Request,
                        db: Session = Depends(get_db)):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    require_admin(user)
    einsatz = _einsatz_or_404(db, einsatz_id)
    try:
        pictures.delete_picture(einsatz, filename)
    except (FileNotFoundError, ValueError):
        raise HTTPException(404, "Nicht gefunden")
    return RedirectResponse(f"/einsaetze/{einsatz.id}?msg=bild_deleted#bilder", status_code=303)


@app.get("/einsaetze/{einsatz_id}/edit", response_class=HTMLResponse)
def einsatz_edit_form(einsatz_id: int, request: Request, db: Session = Depends(get_db)):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    require_admin(user)
    einsatz = db.query(models.Einsatz).filter(models.Einsatz.id == einsatz_id).first()
    if not einsatz:
        raise HTTPException(404, "Nicht gefunden")
    return render(
        "einsatz_form.html", _einsatz_form_context(request, user, db, einsatz)
    )


@app.post("/einsaetze/{einsatz_id}/edit")
def einsatz_edit(
    einsatz_id: int,
    request: Request,
    nummer: int = Form(...),
    start: str = Form(...),
    ende: str = Form(...),
    ort: str = Form(...),
    art: str = Form(...),
    funktion: str = Form(...),
    eingesetzt: str = Form(None),
    alarmierung: str = Form(...),
    bemerkungen: str = Form(""),
    einsatzmittel_id: str = Form(""),
    angeschnauft: str = Form(None),
    agt: str = Form(""),
    agt_dauer_min: str = Form(""),
    adresse: str = Form(""),
    lat: str = Form(""),
    lon: str = Form(""),
    db: Session = Depends(get_db),
):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    require_admin(user)

    einsatz = db.query(models.Einsatz).filter(models.Einsatz.id == einsatz_id).first()
    if not einsatz:
        raise HTTPException(404, "Nicht gefunden")

    crud.update_einsatz(
        db,
        einsatz,
        nummer=nummer,
        start=_parse_local_dt(start),
        ende=_parse_local_dt(ende),
        ort=ort.strip(),
        art=models.Art(art),
        funktion=crud.funktion_by_name(db, funktion),
        eingesetzt=bool(eingesetzt),
        alarmierung=alarmierung.strip(),
        bemerkungen=bemerkungen,
        einsatzmittel_id=int(einsatzmittel_id) if einsatzmittel_id else None,
        angeschnauft=bool(angeschnauft),
        agt=models.AgtGeraet(agt) if agt else None,
        agt_dauer_min=_parse_minutes(agt_dauer_min),
        adresse=adresse.strip(),
        **_parse_position(lat, lon),
    )
    return RedirectResponse(f"/einsaetze/{einsatz.id}?msg=einsatz_updated", status_code=303)


@app.post("/einsaetze/{einsatz_id}/delete")
def einsatz_delete(einsatz_id: int, request: Request, db: Session = Depends(get_db)):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    require_admin(user)
    einsatz = db.query(models.Einsatz).filter(models.Einsatz.id == einsatz_id).first()
    if not einsatz:
        raise HTTPException(404, "Nicht gefunden")
    crud.delete_einsatz(db, einsatz)
    return RedirectResponse("/einsaetze?msg=einsatz_deleted", status_code=303)


# ------------------------------------------- Adresssuche für die Karte (#35)

@app.get("/geocode")
def geocode_search(request: Request, q: str = "", db: Session = Depends(get_db)):
    """Sucht eine Adresse bei OSM Nominatim (nur auf Knopfdruck im Einsatzformular)."""
    user = current_user(request, db)
    if not user:
        raise HTTPException(401, "Nicht angemeldet")
    require_admin(user)
    import geocode
    from fastapi.responses import JSONResponse

    try:
        result = geocode.search(q[:255], APP_VERSION)
    except Exception as exc:
        return JSONResponse({"error": f"Suche nicht möglich: {exc}"}, status_code=502)
    if not result:
        return JSONResponse({"error": "Adresse nicht gefunden. Setz die Stecknadel einfach von Hand."}, status_code=404)
    return result


# ------------------------------------------------ Jahresrückblick (#43) --

@app.get("/jahresrueckblick", response_class=HTMLResponse)
def jahresrueckblick_page(request: Request, jahr: int = None, db: Session = Depends(get_db)):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    now = datetime.now(crud.BERLIN)
    # Im Januar zeigt die Seite zuerst das abgeschlossene Vorjahr
    jahr = jahr or (now.year - 1 if now.month == 1 else now.year)
    d = jahresrueckblick.data(db, jahr)
    return render(
        "jahresrueckblick.html",
        {
            "request": request,
            "user": user,
            "r": d,
            "jahre": jahresrueckblick.jahre(db),
            "points_json": json.dumps(d["points"]).replace("</", "<\\/"),
        },
    )


@app.post("/pdf")
async def pdf_download(request: Request, db: Session = Depends(get_db)):
    """Seite als PDF (1.35): static/pdf-export.js schickt die Seite samt
    Diagrammen und Bildern, WeasyPrint macht daraus eine PDF zum Herunterladen."""
    user = current_user(request, db)
    if not user:
        raise HTTPException(401)
    body = await request.body()
    if len(body) > pdf_export.MAX_HTML_BYTES:
        raise HTTPException(413, "Seite zu groß für die PDF")
    try:
        data = json.loads(body)
        html, title = str(data["html"]), str(data.get("title") or "Fire Elite")
    except (ValueError, KeyError, TypeError):
        raise HTTPException(400, "Ungültige Anfrage")
    try:
        pdf = await run_in_threadpool(pdf_export.render, html)
    except Exception as exc:
        logger.exception("PDF-Export fehlgeschlagen")
        raise HTTPException(500, f"PDF konnte nicht erstellt werden: {exc}")
    name = pdf_export.file_name(title)
    return Response(pdf, media_type="application/pdf", headers={
        "Content-Disposition": f"attachment; filename=\"fire-elite.pdf\"; filename*=UTF-8''{quote(name)}",
        "Cache-Control": "no-store",
    })


@app.get("/jahresrueckblick/{jahr}.pdf")
def jahresrueckblick_pdf(jahr: int, request: Request, db: Session = Depends(get_db)):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    if not 1990 <= jahr <= 2100:
        raise HTTPException(404, "Nicht gefunden")
    try:
        pdf = jahresrueckblick.render_pdf(db, jahr, APP_VERSION)
    except Exception as exc:
        logger.exception("Jahresrückblick-PDF fehlgeschlagen")
        raise HTTPException(500, f"PDF konnte nicht erstellt werden: {exc}")
    return Response(pdf, media_type="application/pdf", headers={
        "Content-Disposition": f'inline; filename="jahresrueckblick-{jahr}.pdf"',
        "Cache-Control": "private, no-cache",
    })


@app.post("/profile/rueckblick/test")
def profile_rueckblick_test(request: Request, db: Session = Depends(get_db)):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    jahr = datetime.now(crud.BERLIN).year - 1
    try:
        results = jahresrueckblick.send(db, jahr, APP_VERSION, only_user=user)
    except Exception as exc:
        results = [("PDF", str(exc))]
    if not results:
        flash = "Nichts verschickt: kein eingeschalteter und eingerichteter Kanal."
    else:
        flash = f"Jahresrückblick {jahr}: " + " ".join(
            f"{label}: verschickt." if err is None else f"{label}: Fehler ({err})." for label, err in results)
    request.session["flash"] = flash
    return RedirectResponse("/profile#benachrichtigungen", status_code=303)


# ------------------------------------------------------- Übungen (#42) --

def _uebung_or_404(db: Session, uebung_id: int):
    u = db.query(models.Uebung).filter(models.Uebung.id == uebung_id).first()
    if not u:
        raise HTTPException(404, "Nicht gefunden")
    return u


def _uebung_form_context(request: Request, user, db: Session, uebung=None):
    return {
        "request": request,
        "user": user,
        "uebung": uebung,
        "arten": models.UEBUNG_ARTEN,
        "funktion_options": crud.list_funktionen(db, mit_bereitstellung=False),
        "agt_options": list(models.AgtGeraet),
    }


def _apply_uebung_form(db, u, start, ende, thema, art, ort, funktion, angeschnauft, agt, agt_dauer_min, bemerkung):
    u.start = _parse_local_dt(start)
    u.ende = max(_parse_local_dt(ende), u.start)
    u.thema = thema.strip()[:255] or "Übung"
    u.art = art if art in models.UEBUNG_ARTEN else "sonstiges"
    u.ort = ort.strip()[:255] or None
    f = crud.funktion_by_name(db, funktion)
    u.funktion = f if f and not f.is_bereitstellung else None
    u.angeschnauft = bool(angeschnauft)
    u.agt = models.AgtGeraet(agt) if u.angeschnauft and agt in {g.value for g in models.AgtGeraet} else None
    u.agt_dauer_min = _parse_minutes(agt_dauer_min) if u.angeschnauft else None
    u.bemerkung = bemerkung.strip() or None


@app.get("/uebungen", response_class=HTMLResponse)
def uebungen_list(request: Request, db: Session = Depends(get_db)):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    f = suche.filter_aus(request.query_params)
    rows = suche.uebungen(db, f)
    stunden = round(sum((u.ende - u.start).total_seconds() for u in rows) / 3600, 1)
    return render("uebungen_list.html", {
        "request": request, "user": user, "uebungen": rows, "stunden": stunden, "filter": f,
        "gesamt": db.query(func.count(models.Uebung.id)).scalar() if f.aktiv else len(rows),
        "jahre": suche.jahre(db, models.Uebung.start),
        "arten": models.UEBUNG_ARTEN,
        "funktionen": [x.name for x in crud.list_funktionen(db, mit_bereitstellung=False)],
    })


@app.get("/uebungen/export.csv")
def uebungen_export_csv(request: Request, db: Session = Depends(get_db)):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    rows = suche.uebungen(db, suche.filter_aus(request.query_params), order_desc=False)
    filename = f"uebungen-{datetime.now(crud.BERLIN):%Y-%m-%d}.csv"
    return Response(
        content=csv_import.export_uebungen_csv(rows),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


def _uebung_import_context(request: Request, user, rows=None, error=None, columns=None):
    return {
        "request": request,
        "user": user,
        "rows": rows,
        "error": error,
        "columns": columns or [],
        "arten": models.UEBUNG_ARTEN,
        "fehler": sum(1 for r in rows or [] if r["errors"] and r["use"]),
    }


@app.get("/uebungen/import", response_class=HTMLResponse)
def uebungen_import_form(request: Request, db: Session = Depends(get_db)):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    require_admin(user)
    return render("uebungen_import.html", _uebung_import_context(request, user))


@app.post("/uebungen/import", response_class=HTMLResponse)
async def uebungen_import_preview(request: Request, file: UploadFile = File(...), db: Session = Depends(get_db)):
    """Schritt 1: Datei lesen und als korrigierbare Vorschau zeigen."""
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    require_admin(user)
    content = await file.read()
    try:
        parsed = uebung_import.parse_file(db, file.filename or "", content)
    except uebung_import.UebungImportError as exc:
        return render(
            "uebungen_import.html", _uebung_import_context(request, user, error=str(exc)), status_code=400
        )
    return render(
        "uebungen_import.html", _uebung_import_context(request, user, parsed["rows"], columns=parsed["columns"])
    )


@app.post("/uebungen/import/save", response_class=HTMLResponse)
async def uebungen_import_save(request: Request, db: Session = Depends(get_db)):
    """Schritt 2: korrigierte Vorschau übernehmen (alles oder nichts)."""
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    require_admin(user)
    form = await request.form(max_fields=uebung_import.MAX_ROWS * 16)
    rows = uebung_import.rows_from_form(form)
    try:
        count = uebung_import.import_rows(db, rows)
    except uebung_import.UebungImportError as exc:
        db.rollback()
        return render(
            "uebungen_import.html", _uebung_import_context(request, user, rows, error=str(exc)), status_code=400
        )
    request.session["flash"] = f"{count} {'Übung' if count == 1 else 'Übungen'} importiert."
    return RedirectResponse("/uebungen", status_code=303)


@app.get("/uebungen/new", response_class=HTMLResponse)
def uebung_new_form(request: Request, db: Session = Depends(get_db)):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    require_admin(user)
    return render("uebung_form.html", _uebung_form_context(request, user, db))


@app.post("/uebungen/new")
def uebung_new(
    request: Request,
    start: str = Form(...),
    ende: str = Form(...),
    thema: str = Form(...),
    art: str = Form("uebungsdienst"),
    ort: str = Form(""),
    funktion: str = Form(""),
    angeschnauft: str = Form(None),
    agt: str = Form(""),
    agt_dauer_min: str = Form(""),
    bemerkung: str = Form(""),
    db: Session = Depends(get_db),
):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    require_admin(user)
    u = models.Uebung()
    _apply_uebung_form(db, u, start, ende, thema, art, ort, funktion, angeschnauft, agt, agt_dauer_min, bemerkung)
    db.add(u)
    db.commit()
    return RedirectResponse(f"/uebungen/{u.id}?msg=uebung_created", status_code=303)


@app.get("/uebungen/{uebung_id}", response_class=HTMLResponse)
def uebung_detail(uebung_id: int, request: Request, db: Session = Depends(get_db)):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    u = _uebung_or_404(db, uebung_id)
    return render(
        "uebung_detail.html",
        {
            "request": request,
            "user": user,
            "uebung": u,
            "bilder": pictures.list_pictures(u),
            "bilder_ordner": u.bilder_ordner or pictures.folder_for(u),
        },
    )


@app.get("/uebungen/{uebung_id}/edit", response_class=HTMLResponse)
def uebung_edit_form(uebung_id: int, request: Request, db: Session = Depends(get_db)):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    require_admin(user)
    return render(
        "uebung_form.html", _uebung_form_context(request, user, db, _uebung_or_404(db, uebung_id))
    )


@app.post("/uebungen/{uebung_id}/edit")
def uebung_edit(
    uebung_id: int,
    request: Request,
    start: str = Form(...),
    ende: str = Form(...),
    thema: str = Form(...),
    art: str = Form("uebungsdienst"),
    ort: str = Form(""),
    funktion: str = Form(""),
    angeschnauft: str = Form(None),
    agt: str = Form(""),
    agt_dauer_min: str = Form(""),
    bemerkung: str = Form(""),
    db: Session = Depends(get_db),
):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    require_admin(user)
    u = _uebung_or_404(db, uebung_id)
    _apply_uebung_form(db, u, start, ende, thema, art, ort, funktion, angeschnauft, agt, agt_dauer_min, bemerkung)
    db.commit()
    return RedirectResponse(f"/uebungen/{u.id}?msg=uebung_updated", status_code=303)


@app.post("/uebungen/{uebung_id}/delete")
def uebung_delete(uebung_id: int, request: Request, db: Session = Depends(get_db)):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    require_admin(user)
    u = _uebung_or_404(db, uebung_id)
    pictures.delete_folder(u)
    db.delete(u)
    db.commit()
    return RedirectResponse("/uebungen?msg=uebung_deleted", status_code=303)


@app.get("/uebungen/{uebung_id}/bilder/{filename}")
def uebung_bild(uebung_id: int, filename: str, request: Request, download: int = 0,
                db: Session = Depends(get_db)):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    u = _uebung_or_404(db, uebung_id)
    try:
        path = pictures.picture_path(u, filename)
    except (FileNotFoundError, ValueError):
        raise HTTPException(404, "Nicht gefunden")
    return FileResponse(path, filename=path.name if download else None,
                        headers={"Cache-Control": "private, max-age=3600"})


@app.post("/uebungen/{uebung_id}/bilder")
def uebung_bilder_upload(uebung_id: int, request: Request,
                         files: List[UploadFile] = File(...), db: Session = Depends(get_db)):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    require_admin(user)
    u = _uebung_or_404(db, uebung_id)
    skipped = False
    for f in files:
        if f.filename and not pictures.save_picture(db, u, f):
            skipped = True
    msg = "bilder_typ" if skipped else "bilder_saved"
    return RedirectResponse(f"/uebungen/{u.id}?msg={msg}#bilder", status_code=303)


@app.post("/uebungen/{uebung_id}/bilder/{filename}/delete")
def uebung_bild_delete(uebung_id: int, filename: str, request: Request, db: Session = Depends(get_db)):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    require_admin(user)
    u = _uebung_or_404(db, uebung_id)
    try:
        pictures.delete_picture(u, filename)
    except (FileNotFoundError, ValueError):
        raise HTTPException(404, "Nicht gefunden")
    return RedirectResponse(f"/uebungen/{u.id}?msg=bild_deleted#bilder", status_code=303)


# ------------------------------------------------ Atemschutzpass (#32) --

def _parse_date(value: str):
    try:
        return datetime.strptime((value or "").strip(), "%Y-%m-%d").date()
    except ValueError:
        return None


@app.get("/atemschutz", response_class=HTMLResponse)
def atemschutz_page(request: Request, db: Session = Depends(get_db)):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    p = atemschutz.get_pass(db)
    check_list = atemschutz.checks(db, p)
    return render(
        "atemschutz.html",
        {
            "request": request,
            "user": user,
            "pass_": p,
            "akte": personalakte.get_akte(db),
            "lehrgaenge": atemschutz.lehrgaenge(db),
            "checks": check_list,
            "overall": atemschutz.overall(check_list),
            "eintraege": atemschutz.eintraege(db),
            "agt_zeit": atemschutz.zeit_statistik(db),
            "arten": models.EINTRAG_ARTEN,
            "agt_options": list(models.AgtGeraet),
            "tenant": db.get(models.Tenant, user.tenant_id),
            "today": atemschutz.today(),
            "fmt": atemschutz.fmt,
        },
    )


# --------------------------------------------------- Personalakte (#41) --

def _akte_redirect(msg: str, anchor: str = ""):
    return RedirectResponse(f"/personalakte?msg={msg}{'#' + anchor if anchor else ''}", status_code=303)


@app.get("/personalakte", response_class=HTMLResponse)
def personalakte_page(request: Request, db: Session = Depends(get_db)):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    akte = personalakte.get_akte(db)
    rows = personalakte.eintraege(db)
    bundesland = crud.get_settings(db).bundesland
    by = {b: [r for r in rows if r.bereich == b] for b in models.AKTE_BEREICHE}
    asr = (db.query(models.AtemschutzEintrag)
           .order_by(models.AtemschutzEintrag.datum.desc(), models.AtemschutzEintrag.id.desc()).all())
    return render(
        "personalakte.html",
        {
            "request": request,
            "user": user,
            "akte": akte,
            "by": by,
            "laufbahn_rows": sorted(
                (r for r in rows if r.bereich in models.LAUFBAHN_BEREICHE),
                key=lambda r: (r.datum or date.min, r.id), reverse=True),
            "laufbahn": personalakte.laufbahn(rows),
            "dienstzeit": personalakte.dienstzeit(akte.eintritt),
            "fs_status": {r.id: personalakte.fuehrerschein_status(r) for r in by["fuehrerschein"]},
            "atemschutz_eintraege": asr,
            "bereiche": models.AKTE_BEREICHE,
            "laufbahn_bereiche": models.LAUFBAHN_BEREICHE,
            "arten": models.EINTRAG_ARTEN,
            "agt_options": list(models.AgtGeraet),
            "lehrgaenge": personalakte.LEHRGAENGE,
            "fuehrerscheine": personalakte.FUEHRERSCHEINE,
            "dienstgrade": personalakte.dienstgrade(bundesland),
            "funktionen": personalakte.funktionen(bundesland),
            "auszeichnungen": personalakte.auszeichnungen(bundesland),
            "bundesland": personalakte.BUNDESLAENDER.get(bundesland),
            "ist_agt": personalakte.ist_agt,
            "ist_csa": personalakte.ist_csa,
            "today": atemschutz.today(),
            "fmt": atemschutz.fmt,
        },
    )


@app.post("/personalakte/stammdaten")
def personalakte_stammdaten(
    request: Request,
    name: str = Form(""),
    geburtsdatum: str = Form(""),
    feuerwehr: str = Form(""),
    eintritt: str = Form(""),
    db: Session = Depends(get_db),
):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    require_admin(user)
    akte = personalakte.get_akte(db)
    akte.name = name.strip() or None
    akte.geburtsdatum = _parse_date(geburtsdatum)
    akte.feuerwehr = feuerwehr.strip() or None
    akte.eintritt = _parse_date(eintritt)
    db.commit()
    return _akte_redirect("akte_saved", "stammdaten")


@app.get("/personalakte/foto")
def personalakte_foto(request: Request, db: Session = Depends(get_db)):
    user = current_user(request, db)
    if not user:
        raise HTTPException(401)
    try:
        path = personalakte.foto_path(personalakte.get_akte(db))
    except (FileNotFoundError, ValueError):
        raise HTTPException(404, "Kein Foto")
    return FileResponse(path, headers={"Cache-Control": "private, no-cache"})


@app.post("/personalakte/foto")
def personalakte_foto_upload(request: Request, foto: UploadFile = File(...), db: Session = Depends(get_db)):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    require_admin(user)
    akte = personalakte.get_akte(db)
    if not personalakte.save_foto(akte, foto):
        return _akte_redirect("foto_typ", "stammdaten")
    db.commit()
    return _akte_redirect("foto_saved", "stammdaten")


@app.post("/personalakte/foto/delete")
def personalakte_foto_delete(request: Request, db: Session = Depends(get_db)):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    require_admin(user)
    akte = personalakte.get_akte(db)
    personalakte.delete_foto(akte)
    db.commit()
    return _akte_redirect("foto_deleted", "stammdaten")


@app.post("/personalakte/eintraege/new")
def personalakte_eintrag_new(
    request: Request,
    bereich: str = Form(...),
    titel: str = Form(""),
    datum: str = Form(""),
    bis: str = Form(""),
    ort: str = Form(""),
    bemerkung: str = Form(""),
    nachweis: UploadFile = File(None),
    db: Session = Depends(get_db),
):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    require_admin(user)
    anchor = "laufbahn" if bereich in models.LAUFBAHN_BEREICHE else bereich
    if bereich not in models.AKTE_BEREICHE or not titel.strip():
        return _akte_redirect("akte_eintrag_invalid", anchor)
    e = models.AkteEintrag(
        bereich=bereich,
        titel=titel.strip()[:255],
        datum=_parse_date(datum),
        bis=_parse_date(bis) if bereich in ("fuehrerschein", "bestellung") else None,
        ort=ort.strip()[:255] or None,
        bemerkung=bemerkung.strip() or None,
    )
    db.add(e)
    db.commit()
    msg = "eintrag_saved"
    if nachweis is not None and nachweis.filename:
        if personalakte.save_nachweis(e, nachweis):
            db.commit()
        else:
            msg = "nachweis_typ"
    return _akte_redirect(msg, anchor)


def _akte_eintrag(db, eintrag_id: int):
    e = db.query(models.AkteEintrag).filter(models.AkteEintrag.id == eintrag_id).first()
    if not e:
        raise HTTPException(404, "Nicht gefunden")
    return e


_NACHWEIS_ARTEN = {"eintraege": models.AkteEintrag, "atemschutz": models.AtemschutzEintrag}


def _nachweis_eintrag(db, art: str, eintrag_id: int):
    model = _NACHWEIS_ARTEN.get(art)
    e = db.query(model).filter(model.id == eintrag_id).first() if model else None
    if not e:
        raise HTTPException(404, "Nicht gefunden")
    return e


def _nachweis_anchor(e) -> str:
    if isinstance(e, models.AtemschutzEintrag):
        return "atemschutz"
    return "laufbahn" if e.bereich in models.LAUFBAHN_BEREICHE else e.bereich


@app.get("/personalakte/{art}/{eintrag_id}/nachweis")
def personalakte_nachweis(art: str, eintrag_id: int, request: Request, db: Session = Depends(get_db)):
    user = current_user(request, db)
    if not user:
        raise HTTPException(401)
    e = _nachweis_eintrag(db, art, eintrag_id)
    try:
        path = personalakte.nachweis_path(e)
    except (FileNotFoundError, ValueError):
        raise HTTPException(404, "Kein Nachweis")
    return FileResponse(path, filename=e.nachweis, content_disposition_type="inline",
                        headers={"Cache-Control": "private, no-cache"})


@app.post("/personalakte/{art}/{eintrag_id}/nachweis")
def personalakte_nachweis_upload(art: str, eintrag_id: int, request: Request,
                                 nachweis: UploadFile = File(None), db: Session = Depends(get_db)):
    """Nachweis nachträglich hochladen oder ersetzen (1.34)."""
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    require_admin(user)
    e = _nachweis_eintrag(db, art, eintrag_id)
    if nachweis is None or not nachweis.filename or not personalakte.save_nachweis(e, nachweis):
        return _akte_redirect("nachweis_typ_nur", _nachweis_anchor(e))
    db.commit()
    return _akte_redirect("nachweis_saved", _nachweis_anchor(e))


@app.post("/personalakte/{art}/{eintrag_id}/nachweis/delete")
def personalakte_nachweis_delete(art: str, eintrag_id: int, request: Request, db: Session = Depends(get_db)):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    require_admin(user)
    e = _nachweis_eintrag(db, art, eintrag_id)
    personalakte.delete_nachweis(e)
    db.commit()
    return _akte_redirect("nachweis_deleted", _nachweis_anchor(e))


@app.post("/personalakte/eintraege/{eintrag_id}/edit")
def personalakte_eintrag_edit(
    eintrag_id: int,
    request: Request,
    bereich: str = Form(""),
    titel: str = Form(""),
    datum: str = Form(""),
    bis: str = Form(""),
    ort: str = Form(""),
    bemerkung: str = Form(""),
    db: Session = Depends(get_db),
):
    """Eintrag der Akte nachträglich korrigieren (1.35). Die Art lässt sich nur
    innerhalb der Laufbahn wechseln, der Nachweis bleibt, wie er ist."""
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    require_admin(user)
    e = _akte_eintrag(db, eintrag_id)
    if e.bereich in models.LAUFBAHN_BEREICHE and bereich in models.LAUFBAHN_BEREICHE:
        e.bereich = bereich
    anchor = "laufbahn" if e.bereich in models.LAUFBAHN_BEREICHE else e.bereich
    if not titel.strip():
        return _akte_redirect("akte_eintrag_invalid", anchor)
    e.titel = titel.strip()[:255]
    e.datum = _parse_date(datum)
    e.bis = _parse_date(bis) if e.bereich in ("fuehrerschein", "bestellung") else None
    e.ort = ort.strip()[:255] or None
    e.bemerkung = bemerkung.strip() or None
    db.commit()
    return _akte_redirect("eintrag_updated", anchor)


@app.post("/personalakte/eintraege/{eintrag_id}/delete")
def personalakte_eintrag_delete(eintrag_id: int, request: Request, db: Session = Depends(get_db)):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    require_admin(user)
    e = _akte_eintrag(db, eintrag_id)
    anchor = "laufbahn" if e.bereich in models.LAUFBAHN_BEREICHE else e.bereich
    personalakte.delete_nachweis(e)
    db.delete(e)
    db.commit()
    return _akte_redirect("eintrag_deleted", anchor)


def _apply_atemschutz_form(e, art, datum, gueltig_bis, ort, geraet, dauer_min, bemerkung) -> bool:
    """Formularwerte in einen Atemschutz-Eintrag übernehmen; False bei ungültigen Werten."""
    d = _parse_date(datum)
    bis = _parse_date(gueltig_bis)
    if art not in models.EINTRAG_ARTEN or not d or (art == "g26" and not bis):
        return False
    e.art = art
    e.datum = d
    e.gueltig_bis = bis if art == "g26" else None
    e.ort = ort.strip()[:255] or None
    e.geraet = models.AgtGeraet(geraet) if geraet in {g.value for g in models.AgtGeraet} else None
    e.dauer_min = _parse_minutes(dauer_min)
    e.bemerkung = bemerkung.strip() or None
    return True


@app.post("/personalakte/atemschutz/new")
def personalakte_atemschutz_new(
    request: Request,
    art: str = Form(...),
    datum: str = Form(""),
    gueltig_bis: str = Form(""),
    ort: str = Form(""),
    geraet: str = Form(""),
    dauer_min: str = Form(""),
    bemerkung: str = Form(""),
    nachweis: UploadFile = File(None),
    db: Session = Depends(get_db),
):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    require_admin(user)
    e = models.AtemschutzEintrag()
    if not _apply_atemschutz_form(e, art, datum, gueltig_bis, ort, geraet, dauer_min, bemerkung):
        return _akte_redirect("eintrag_invalid", "atemschutz")
    db.add(e)
    db.commit()
    msg = "eintrag_saved"
    if nachweis is not None and nachweis.filename:
        if personalakte.save_nachweis(e, nachweis):
            db.commit()
        else:
            msg = "nachweis_typ"
    return _akte_redirect(msg, "atemschutz")


@app.post("/personalakte/atemschutz/{eintrag_id}/edit")
def personalakte_atemschutz_edit(
    eintrag_id: int,
    request: Request,
    art: str = Form(...),
    datum: str = Form(""),
    gueltig_bis: str = Form(""),
    ort: str = Form(""),
    geraet: str = Form(""),
    dauer_min: str = Form(""),
    bemerkung: str = Form(""),
    db: Session = Depends(get_db),
):
    """Atemschutz-Nachweis nachträglich korrigieren (1.35)."""
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    require_admin(user)
    e = db.query(models.AtemschutzEintrag).filter(models.AtemschutzEintrag.id == eintrag_id).first()
    if not e:
        raise HTTPException(404, "Nicht gefunden")
    if not _apply_atemschutz_form(e, art, datum, gueltig_bis, ort, geraet, dauer_min, bemerkung):
        db.rollback()
        return _akte_redirect("eintrag_invalid", "atemschutz")
    db.commit()
    return _akte_redirect("eintrag_updated", "atemschutz")


@app.post("/personalakte/atemschutz/{eintrag_id}/delete")
def personalakte_atemschutz_delete(eintrag_id: int, request: Request, db: Session = Depends(get_db)):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    require_admin(user)
    e = db.query(models.AtemschutzEintrag).filter(models.AtemschutzEintrag.id == eintrag_id).first()
    if not e:
        raise HTTPException(404, "Nicht gefunden")
    personalakte.delete_nachweis(e)
    db.delete(e)
    db.commit()
    return _akte_redirect("eintrag_deleted", "atemschutz")


@app.post("/settings/bundesland")
def settings_bundesland(request: Request, bundesland: str = Form(""), db: Session = Depends(get_db)):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    require_admin(user)
    settings = crud.get_settings(db)
    settings.bundesland = bundesland if bundesland in personalakte.BUNDESLAENDER else None
    db.commit()
    return RedirectResponse("/settings?msg=bundesland_ok#bundesland", status_code=303)


# ----------------------------------------------------------- Fahrzeuge ----

@app.get("/fahrzeuge")
def fahrzeuge_list(request: Request):
    """Fahrzeuge stehen seit 1.36 unter Einstellungen → Fahrzeuge."""
    return RedirectResponse("/settings/fahrzeuge", status_code=303)


@app.post("/fahrzeuge/new")
def fahrzeug_new(request: Request, name: str = Form(...), db: Session = Depends(get_db)):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    require_admin(user)
    try:
        crud.create_einsatzmittel(db, name)
    except ValueError as exc:
        request.session["flash"] = str(exc)
        return RedirectResponse("/settings/fahrzeuge", status_code=303)
    return RedirectResponse("/settings/fahrzeuge?msg=fahrzeug_created", status_code=303)


@app.post("/fahrzeuge/{einsatzmittel_id}/rename")
def fahrzeug_rename(einsatzmittel_id: int, request: Request, name: str = Form(...),
                    db: Session = Depends(get_db)):
    """Fahrzeug umbenennen (Issue #73)."""
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    require_admin(user)
    try:
        crud.rename_einsatzmittel(db, einsatzmittel_id, name)
    except ValueError as exc:
        request.session["flash"] = str(exc)
        return RedirectResponse("/settings/fahrzeuge", status_code=303)
    return RedirectResponse("/settings/fahrzeuge?msg=fahrzeug_renamed", status_code=303)


@app.post("/fahrzeuge/{einsatzmittel_id}/delete")
def fahrzeug_delete(einsatzmittel_id: int, request: Request, db: Session = Depends(get_db)):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    require_admin(user)
    try:
        crud.delete_einsatzmittel(db, einsatzmittel_id)
    except ValueError as exc:
        request.session["flash"] = str(exc)
        return RedirectResponse("/settings/fahrzeuge", status_code=303)
    return RedirectResponse("/settings/fahrzeuge?msg=fahrzeug_deleted", status_code=303)


# ------------------------------------------------ Funktionen (Issue #72) ----

def _funktion_aktion(request: Request, db: Session, aktion, msg: str):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    require_admin(user)
    try:
        aktion()
    except ValueError as exc:
        db.rollback()
        request.session["flash"] = str(exc)
        return RedirectResponse("/settings/funktionen", status_code=303)
    return RedirectResponse(f"/settings/funktionen?msg={msg}", status_code=303)


@app.post("/settings/funktionen/new")
def funktion_new(request: Request, name: str = Form(...), db: Session = Depends(get_db)):
    return _funktion_aktion(request, db, lambda: crud.create_funktion(db, name), "funktion_created")


@app.post("/settings/funktionen/{funktion_id}/rename")
def funktion_rename(funktion_id: int, request: Request, name: str = Form(...),
                    db: Session = Depends(get_db)):
    return _funktion_aktion(request, db, lambda: crud.rename_funktion(db, funktion_id, name),
                            "funktion_renamed")


@app.post("/settings/funktionen/{funktion_id}/delete")
def funktion_delete(funktion_id: int, request: Request, db: Session = Depends(get_db)):
    return _funktion_aktion(request, db, lambda: crud.delete_funktion(db, funktion_id),
                            "funktion_deleted")


# ----------------------------------------------------------- Settings ----

# Unterseiten der Einstellungen (1.36): Schlüssel, Titel
SETTINGS_BEREICHE = (
    ("allgemein", "Allgemein"),
    ("funktionen", "Funktionen"),
    ("fahrzeuge", "Fahrzeuge"),
    ("benutzer", "Benutzer"),
    ("sicherung", "Datensicherung & Export"),
    ("hilfe", "Hilfe"),
)


def _settings_page(request: Request, db: Session, bereich: str):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    require_admin(user)

    ctx = {
        "request": request,
        "user": user,
        "bereich": bereich,
        "bereiche": SETTINGS_BEREICHE,
        "tenant": db.get(models.Tenant, user.tenant_id),
    }
    if bereich == "allgemein":
        ctx.update(settings=crud.get_settings(db), weekdays=crud.WEEKDAYS,
                   channels=notifier.CHANNELS.values(), bundeslaender=personalakte.BUNDESLAENDER)
    elif bereich == "funktionen":
        ctx.update(funktionen=crud.list_funktionen(db), funktion_counts=crud.funktion_usage_counts(db))
    elif bereich == "fahrzeuge":
        ctx.update(fahrzeuge=crud.list_einsatzmittel(db), counts=crud.einsatzmittel_usage_counts(db),
                   bereitstellung_name=models.BEREITSTELLUNG_EINSATZMITTEL)
    elif bereich == "benutzer":
        ctx.update(users=db.query(models.User).order_by(models.User.username).all())
    return render("settings.html", ctx)


@app.get("/settings", response_class=HTMLResponse)
def settings_page(request: Request, db: Session = Depends(get_db)):
    return _settings_page(request, db, "allgemein")


@app.get("/settings/funktionen", response_class=HTMLResponse)
def settings_funktionen(request: Request, db: Session = Depends(get_db)):
    return _settings_page(request, db, "funktionen")


@app.get("/settings/fahrzeuge", response_class=HTMLResponse)
def settings_fahrzeuge(request: Request, db: Session = Depends(get_db)):
    return _settings_page(request, db, "fahrzeuge")


@app.get("/settings/benutzer", response_class=HTMLResponse)
def settings_benutzer(request: Request, db: Session = Depends(get_db)):
    return _settings_page(request, db, "benutzer")


@app.get("/settings/sicherung", response_class=HTMLResponse)
def settings_sicherung(request: Request, db: Session = Depends(get_db)):
    return _settings_page(request, db, "sicherung")


@app.get("/settings/hilfe", response_class=HTMLResponse)
def settings_hilfe(request: Request, db: Session = Depends(get_db)):
    return _settings_page(request, db, "hilfe")


@app.post("/settings/schedule")
def settings_schedule(
    request: Request,
    weekly_report_day: str = Form(...),
    weekly_report_time: str = Form(...),
    db: Session = Depends(get_db),
):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    require_admin(user)

    settings = crud.get_settings(db)
    settings.weekly_report_day = weekly_report_day
    settings.weekly_report_time = weekly_report_time
    db.commit()

    scheduler.reschedule(app.state.scheduler)
    return RedirectResponse("/settings?msg=schedule_ok#zeitplan", status_code=303)


@app.post("/settings/email-texts")
def settings_email_texts(
    request: Request,
    admin_email: str = Form(""),
    weekly_report_subject: str = Form(...),
    weekly_report_intro: str = Form(...),
    db: Session = Depends(get_db),
):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    require_admin(user)

    settings = crud.get_settings(db)
    settings.admin_email = admin_email or None
    settings.weekly_report_subject = weekly_report_subject
    settings.weekly_report_intro = weekly_report_intro
    db.commit()

    return RedirectResponse("/settings?msg=email_ok#email", status_code=303)


@app.post("/settings/send-weekly-report-now")
def settings_send_weekly_report_now(request: Request, db: Session = Depends(get_db)):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    require_admin(user)
    scheduler.run_weekly_report(user.tenant_id)
    return RedirectResponse("/settings?msg=weekly_ok#email", status_code=303)


# ------------------------------------------------------ Benutzerverwaltung

@app.post("/settings/users/new")
def settings_user_new(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    role: str = Form(...),
    phone: str = Form(""),
    db: Session = Depends(get_db),
):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    require_admin(user)

    try:
        username = crud.check_username(db, username)
    except ValueError as exc:
        request.session["flash"] = str(exc)
        return RedirectResponse("/settings/benutzer", status_code=303)
    normalized_phone = notifier.normalize_phone(phone)
    if normalized_phone is None:
        return RedirectResponse("/settings/benutzer?msg=phone_invalid", status_code=303)

    role_enum = models.Role.admin if role == "admin" else models.Role.viewer
    new_user = models.User(
        username=username,
        password_hash=auth.hash_password(password),
        role=role_enum,
        phone=normalized_phone or None,
    )
    db.add(new_user)
    db.commit()
    return RedirectResponse("/settings/benutzer?msg=user_created", status_code=303)


@app.post("/settings/users/{user_id}/username")
def settings_user_username(
    user_id: int,
    request: Request,
    username: str = Form(...),
    db: Session = Depends(get_db),
):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    require_admin(user)

    target = db.query(models.User).filter(models.User.id == user_id).first()
    if not target:
        raise HTTPException(404, "Nicht gefunden")
    try:
        crud.rename_user(db, target, username)
    except ValueError as exc:
        db.rollback()
        request.session["flash"] = str(exc)
        return RedirectResponse("/settings/benutzer", status_code=303)
    return RedirectResponse("/settings/benutzer?msg=username_updated", status_code=303)


@app.post("/settings/users/{user_id}/role")
def settings_user_role(
    user_id: int,
    request: Request,
    role: str = Form(...),
    db: Session = Depends(get_db),
):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    require_admin(user)

    target = db.query(models.User).filter(models.User.id == user_id).first()
    if not target:
        raise HTTPException(404, "Nicht gefunden")
    if target.id == user.id:
        return RedirectResponse("/settings/benutzer?msg=user_role_self", status_code=303)

    role_enum = models.Role.admin if role == "admin" else models.Role.viewer
    if target.role == models.Role.admin and role_enum == models.Role.viewer:
        remaining_admins = (
            db.query(models.User)
            .filter(models.User.role == models.Role.admin, models.User.id != target.id)
            .count()
        )
        if remaining_admins == 0:
            return RedirectResponse("/settings/benutzer?msg=user_last_admin", status_code=303)

    target.role = role_enum
    db.commit()
    return RedirectResponse("/settings/benutzer?msg=user_role_updated", status_code=303)


@app.post("/settings/users/{user_id}/phone")
def settings_user_phone(
    user_id: int,
    request: Request,
    phone: str = Form(""),
    db: Session = Depends(get_db),
):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    require_admin(user)

    target = db.query(models.User).filter(models.User.id == user_id).first()
    if not target:
        raise HTTPException(404, "Nicht gefunden")
    normalized = notifier.normalize_phone(phone)
    if normalized is None:
        return RedirectResponse("/settings/benutzer?msg=phone_invalid", status_code=303)
    target.phone = normalized or None
    db.commit()
    return RedirectResponse("/settings/benutzer?msg=phone_updated", status_code=303)


@app.post("/settings/users/{user_id}/delete")
def settings_user_delete(user_id: int, request: Request, db: Session = Depends(get_db)):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    require_admin(user)

    target = db.query(models.User).filter(models.User.id == user_id).first()
    if not target:
        raise HTTPException(404, "Nicht gefunden")
    if target.id == user.id:
        return RedirectResponse("/settings/benutzer?msg=user_self", status_code=303)

    remaining_admins = (
        db.query(models.User)
        .filter(models.User.role == models.Role.admin, models.User.id != target.id)
        .count()
    )
    if target.role == models.Role.admin and remaining_admins == 0:
        return RedirectResponse("/settings/benutzer?msg=user_last_admin", status_code=303)

    db.delete(target)
    db.commit()
    return RedirectResponse("/settings/benutzer?msg=user_deleted", status_code=303)


@app.post("/settings/users/{user_id}/2fa/disable")
def settings_user_2fa_disable(user_id: int, request: Request, db: Session = Depends(get_db)):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    require_admin(user)

    target = db.query(models.User).filter(models.User.id == user_id).first()
    if not target:
        raise HTTPException(404, "Nicht gefunden")

    target.totp_secret = None
    target.totp_enabled = False
    db.commit()
    return RedirectResponse("/settings/benutzer?msg=totp_disabled", status_code=303)


# ----------------------------------- Datensicherung des Mandanten (#27) ---

@app.get("/settings/bilder.tar.gz")
def settings_pictures_archive(request: Request, db: Session = Depends(get_db)):
    """Alle Erinnerungsbilder des eigenen Mandanten als tar.gz."""
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    require_admin(user)
    import tempfile
    from starlette.background import BackgroundTask

    fd, tmp = tempfile.mkstemp(suffix=".tar.gz")
    os.close(fd)
    pictures.build_tenant_archive(user.tenant_id, Path(tmp))
    filename = f"bilder-{datetime.now(crud.BERLIN):%Y-%m-%d}.tar.gz"
    return FileResponse(
        tmp, filename=filename, media_type="application/gzip",
        background=BackgroundTask(os.unlink, tmp),
    )


@app.get("/settings/export.zip")
def settings_export_zip(request: Request, db: Session = Depends(get_db)):
    """Alle Daten des eigenen Mandanten als ZIP (1.34): CSV, JSON und Dateien."""
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    require_admin(user)
    import tempfile
    from starlette.background import BackgroundTask

    fd, tmp = tempfile.mkstemp(suffix=".zip")
    os.close(fd)
    try:
        datenexport.build(db, user.tenant_id, Path(tmp), version=APP_VERSION,
                          jetzt=datetime.now(crud.BERLIN))
    except Exception:
        os.unlink(tmp)
        raise
    filename = f"fire-elite-export-{datetime.now(crud.BERLIN):%Y-%m-%d}.zip"
    return FileResponse(
        tmp, filename=filename, media_type="application/zip",
        background=BackgroundTask(os.unlink, tmp),
    )


# ------------------------------------------- Elite-Admin: Mandanten (#27) --

def _admin_redirect(msg: str, bereich: str = "mandanten"):
    return RedirectResponse(f"{ADMIN_PFADE[bereich]}?msg={msg}", status_code=303)


# Unterseiten der Elite-Verwaltung (Issue #77): Schlüssel, Titel, Pfad
ADMIN_BEREICHE = (
    ("mandanten", "Mandanten", "/admin"),
    ("email", "E-Mail", "/admin/email"),
    ("backups", "Backups", "/admin/backups"),
    ("footer", "Footer", "/admin/footer"),
    ("hilfe", "Hilfe", "/admin/hilfe"),
)
ADMIN_PFADE = {key: pfad for key, _, pfad in ADMIN_BEREICHE}
templates.env.globals["ADMIN_BEREICHE"] = ADMIN_BEREICHE


def _admin_page(request: Request, db: Session, bereich: str):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    require_elite(user)

    ctx = {
        "request": request,
        "user": user,
        "bereich": bereich,
        "titel": next(t for k, t, _ in ADMIN_BEREICHE if k == bereich),
        "secret_key_problem": security.SECRET_KEY_PROBLEM,
    }
    if bereich == "mandanten":
        tenants = db.query(models.Tenant).order_by(models.Tenant.name).all()
        # Nur Benutzername und Rolle der Mandanten-Benutzer, keine Einsatzdaten
        users = (
            db.query(models.User).execution_options(all_tenants=True)
            .filter(models.User.tenant_id.isnot(None))
            .order_by(models.User.username).all()
        )
        users_by_tenant = {}
        for u in users:
            users_by_tenant.setdefault(u.tenant_id, []).append(u)
        ctx.update(tenants=tenants, users_by_tenant=users_by_tenant)
    elif bereich == "email":
        ctx.update(settings=crud.get_settings(db), smtp=emailer.get_config(), tls_modes=emailer.TLS_MODES)
    elif bereich == "backups":
        ctx.update(settings=crud.get_settings(db), backups=backup.list_backups())
    elif bereich == "footer":
        ctx.update(settings=crud.get_settings(db))
    return render("admin.html", ctx)


@app.get("/admin", response_class=HTMLResponse)
def admin_page(request: Request, db: Session = Depends(get_db)):
    return _admin_page(request, db, "mandanten")


@app.get("/admin/email", response_class=HTMLResponse)
def admin_email_page(request: Request, db: Session = Depends(get_db)):
    return _admin_page(request, db, "email")


@app.get("/admin/backups", response_class=HTMLResponse)
def admin_backups_page(request: Request, db: Session = Depends(get_db)):
    return _admin_page(request, db, "backups")


@app.get("/admin/footer", response_class=HTMLResponse)
def admin_footer_page(request: Request, db: Session = Depends(get_db)):
    return _admin_page(request, db, "footer")


@app.get("/admin/hilfe", response_class=HTMLResponse)
def admin_hilfe_page(request: Request, db: Session = Depends(get_db)):
    return _admin_page(request, db, "hilfe")


@app.post("/admin/smtp")
def admin_smtp(
    request: Request,
    smtp_host: str = Form(""),
    smtp_port: str = Form(""),
    smtp_tls: str = Form("starttls"),
    smtp_from: str = Form(""),
    smtp_from_name: str = Form(""),
    smtp_user: str = Form(""),
    smtp_password: str = Form(""),
    smtp_password_clear: str = Form(None),
    db: Session = Depends(get_db),
):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    require_elite(user)
    settings = crud.get_settings(db)
    settings.smtp_host = smtp_host.strip() or None
    try:
        port = int(smtp_port)
        settings.smtp_port = port if 0 < port < 65536 else None
    except ValueError:
        settings.smtp_port = None
    settings.smtp_tls = smtp_tls if smtp_tls in emailer.TLS_MODES else "starttls"
    # „Name <adresse>“ im Absenderfeld wird in Name und Adresse zerlegt
    from_name, from_addr = parseaddr(smtp_from.strip())
    if not from_addr or "@" not in from_addr:
        from_name, from_addr = "", smtp_from.strip()
    settings.smtp_from = from_addr or None
    settings.smtp_from_name = smtp_from_name.strip() or from_name.strip() or None
    settings.smtp_user = smtp_user.strip() or None
    if smtp_password_clear:
        settings.smtp_password = None
    elif smtp_password:
        settings.smtp_password = smtp_password
    db.commit()
    return _admin_redirect("smtp_saved", "email")


@app.post("/admin/footer")
def admin_footer(
    request: Request,
    footer_impressum: str = Form(""),
    footer_datenschutz: str = Form(""),
    footer_freitext: str = Form(""),
    db: Session = Depends(get_db),
):
    """Impressum, Datenschutz und Freitext im Footer (Issue #51)."""
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    require_elite(user)
    settings = crud.get_settings(db)
    settings.footer_impressum = footer_impressum.strip() or None
    settings.footer_datenschutz = footer_datenschutz.strip() or None
    settings.footer_freitext = footer_freitext.strip() or None
    db.commit()
    rechtliches.cache_leeren()
    return _admin_redirect("footer_saved", "footer")


@app.post("/admin/smtp/test")
def admin_smtp_test(request: Request, to: str = Form(...), db: Session = Depends(get_db)):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    require_elite(user)
    address = notifier.normalize_email(to)
    if not address:
        request.session["flash"] = "Testmail: Adresse ungültig."
        return RedirectResponse("/admin/email", status_code=303)
    try:
        emailer.send_mail(address, "Fire Elite: Testmail",
                          "Diese Testmail zeigt, dass der E-Mail-Server richtig eingerichtet ist.",
                          raise_errors=True)
        request.session["flash"] = f"Testmail an {address} verschickt."
    except Exception as exc:
        request.session["flash"] = f"Testmail fehlgeschlagen: {exc}"
    return RedirectResponse("/admin/email", status_code=303)


@app.post("/admin/tenants/new")
def admin_tenant_new(
    request: Request,
    name: str = Form(...),
    admin_username: str = Form(...),
    admin_password: str = Form(...),
    db: Session = Depends(get_db),
):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    require_elite(user)
    try:
        crud.create_tenant(db, name, admin_username, admin_password)
    except ValueError as exc:
        request.session["flash"] = str(exc)
        return RedirectResponse("/admin", status_code=303)
    scheduler.reschedule(app.state.scheduler)
    return _admin_redirect("tenant_created")


@app.post("/admin/tenants/{tenant_id}/rename")
def admin_tenant_rename(tenant_id: int, request: Request, name: str = Form(...),
                        db: Session = Depends(get_db)):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    require_elite(user)
    tenant = db.get(models.Tenant, tenant_id)
    if not tenant:
        raise HTTPException(404, "Nicht gefunden")
    name = name.strip()
    clash = db.query(models.Tenant).filter(models.Tenant.name == name, models.Tenant.id != tenant_id).first()
    if not name or clash:
        request.session["flash"] = f"Einen Mandanten „{name}“ gibt es schon." if clash else "Name fehlt."
        return RedirectResponse("/admin", status_code=303)
    tenant.name = name
    db.commit()
    return _admin_redirect("tenant_renamed")


@app.post("/admin/tenants/{tenant_id}/delete")
def admin_tenant_delete(tenant_id: int, request: Request, confirm_name: str = Form(""),
                        db: Session = Depends(get_db)):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    require_elite(user)
    tenant = db.get(models.Tenant, tenant_id)
    if not tenant:
        raise HTTPException(404, "Nicht gefunden")
    if confirm_name.strip() != tenant.name:
        return _admin_redirect("tenant_delete_confirm")
    db.rollback()
    crud.delete_tenant(tenant_id)
    scheduler.reschedule(app.state.scheduler)
    return _admin_redirect("tenant_deleted")


@app.post("/admin/users/{user_id}/username")
def admin_user_username(user_id: int, request: Request, username: str = Form(...),
                        db: Session = Depends(get_db)):
    """Benutzernamen eines Mandanten-Benutzers ändern, z.B. bei einem Tippfehler."""
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    require_elite(user)
    target = (
        db.query(models.User).execution_options(all_tenants=True)
        .filter(models.User.id == user_id, models.User.tenant_id.isnot(None)).first()
    )
    if not target:
        raise HTTPException(404, "Nicht gefunden")
    try:
        crud.rename_user(db, target, username)
    except ValueError as exc:
        db.rollback()
        request.session["flash"] = str(exc)
        return RedirectResponse("/admin", status_code=303)
    return _admin_redirect("username_updated")


@app.post("/admin/users/{user_id}/password")
def admin_user_password(user_id: int, request: Request, password: str = Form(...),
                        db: Session = Depends(get_db)):
    """Passwort eines Mandanten-Admins zurücksetzen (z.B. vergessen)."""
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    require_elite(user)
    target = (
        db.query(models.User).execution_options(all_tenants=True)
        .filter(models.User.id == user_id, models.User.tenant_id.isnot(None)).first()
    )
    if not target or target.role != models.Role.admin:
        raise HTTPException(404, "Nicht gefunden")
    if len(password) < 8:
        return _admin_redirect("password_short")
    target.password_hash = auth.hash_password(password)
    db.commit()
    return _admin_redirect("password_reset")


# ------------------------------- Elite-Admin: Update aus der App (#77) --

@app.post("/admin/update/check")
def admin_update_check(request: Request, db: Session = Depends(get_db)):
    """„Auf Updates prüfen“ auf der Seite „Über Elite“."""
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    require_elite(user)
    updates.check_now(APP_VERSION)
    st = updates.status(APP_VERSION)
    if st["error"] and not st["latest"]:
        msg = "update_check_error"
    elif st["update_available"]:
        msg = "update_found"
    else:
        msg = "update_none"
    return RedirectResponse(f"/about?msg={msg}#updates", status_code=303)


@app.post("/admin/update/install")
def admin_update_install(request: Request, db: Session = Depends(get_db)):
    """„Update installieren“: Anforderung an den Updater-Container."""
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    require_elite(user)
    st = updates.status(APP_VERSION)
    if not st["update_available"]:
        return RedirectResponse("/about?msg=update_none#updates", status_code=303)
    msg = updates.request_install(st["latest"] or "")
    return RedirectResponse(f"/about?msg={msg}#updates", status_code=303)


@app.get("/admin/update/status")
def admin_update_status(request: Request, db: Session = Depends(get_db)):
    """Für die Seite „Über Elite“, solange ein Update läuft."""
    user = current_user(request, db)
    require_elite(user)
    st = updates.install_status()
    return JSONResponse({"state": st["state"], "version": APP_VERSION, "updater": st["updater"]})


# ------------------------------------------ Elite-Admin: Backups (global) --

@app.post("/admin/backup-schedule")
def admin_backup_schedule(
    request: Request,
    backup_time: str = Form(...),
    backup_retention: int = Form(...),
    db: Session = Depends(get_db),
):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    require_elite(user)
    settings = crud.get_settings(db)
    settings.backup_time = backup_time
    settings.backup_retention = max(1, backup_retention)
    db.commit()
    scheduler.reschedule(app.state.scheduler)
    return _admin_redirect("schedule_ok", "backups")


@app.post("/admin/backups/run")
def admin_backup_run(request: Request, db: Session = Depends(get_db)):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    require_elite(user)

    settings = crud.get_settings(db)
    try:
        backup.run_backup(retention=settings.backup_retention)
        return _admin_redirect("backup_ok", "backups")
    except Exception:
        return _admin_redirect("backup_error", "backups")


@app.get("/admin/backups/{filename}/download")
def admin_backup_download(filename: str, request: Request, db: Session = Depends(get_db)):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    require_elite(user)

    try:
        path = backup.backup_path(filename)
    except FileNotFoundError:
        raise HTTPException(404, "Backup nicht gefunden")
    media = "application/x-tar" if filename.endswith(".tar") else "application/gzip"
    return FileResponse(path, filename=filename, media_type=media)


@app.post("/admin/backups/{filename}/restore")
def admin_backup_restore(
    filename: str,
    request: Request,
    confirm: str = Form(""),
    db: Session = Depends(get_db),
):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    require_elite(user)

    if confirm != "JA":
        return _admin_redirect("restore_not_confirmed", "backups")

    # Offene Transaktion dieser Anfrage beenden: sie hält Sperren auf „users“
    # (vom Login-Check), und das DROP TABLE im Dump würde sonst ewig darauf warten.
    db.rollback()
    db.close()
    try:
        backup.restore_backup(filename)
        bootstrap()
        scheduler.reschedule(app.state.scheduler)
        return _admin_redirect("restore_ok", "backups")
    except Exception:
        return _admin_redirect("restore_error", "backups")


@app.post("/admin/backups/{filename}/delete")
def admin_backup_delete(filename: str, request: Request, db: Session = Depends(get_db)):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    require_elite(user)

    backup.delete_backup(filename)
    return _admin_redirect("backup_deleted", "backups")
