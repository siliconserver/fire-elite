"""Versionen und Update-Prüfung über GitHub (Issue #36).

Holt höchstens alle 6 Stunden die Releases und die letzten Commits des
Repositorys von GitHub (ohne Anmeldung, GitHub erlaubt 60 Anfragen pro Stunde
und IP, ein Abruf braucht 4) und ordnet jeden Commit seiner Version zu. Die
Releases legt .github/workflows/release.yml automatisch an, ihr Ziel-Commit ist
der Merge auf main.

Ist GitHub nicht erreichbar, zeigt die About-Seite den eingebauten Changelog.
"""
import json
import logging
import os
import re
import threading
import time
import urllib.error
import urllib.request

logger = logging.getLogger("updates")

REPO = os.environ.get("GITHUB_REPO", "siliconserver/fire-elite")
API = "https://api.github.com"
CACHE_SECONDS = 6 * 3600
COMMIT_PAGES = 3  # je 100 Commits

_lock = threading.Lock()
_cache = {"fetched_at": 0.0, "data": None, "error": None}


def version_tuple(v: str):
    return tuple(int(x) for x in re.findall(r"\d+", v or "")) or (0,)


def _get(path: str, app_version: str):
    req = urllib.request.Request(
        f"{API}{path}",
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": f"fire-elite/{app_version} (+https://github.com/{REPO})",
        },
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _fetch(app_version: str) -> dict:
    releases = _get(f"/repos/{REPO}/releases?per_page=100", app_version)
    releases = [r for r in releases if not r.get("draft")]
    commits = []
    for page in range(1, COMMIT_PAGES + 1):
        batch = _get(f"/repos/{REPO}/commits?sha=main&per_page=100&page={page}", app_version)
        commits.extend(batch)
        if len(batch) < 100:
            break

    target = {r["target_commitish"]: r for r in releases}
    versions = []
    by_tag = {}
    for r in releases:
        v = {
            "version": r["tag_name"].lstrip("v"),
            "tag": r["tag_name"],
            "date": (r.get("published_at") or "")[:10],
            "url": r["html_url"],
            "items": [line[2:].strip() for line in (r.get("body") or "").splitlines() if line.startswith("- ")],
            "commits": [],
        }
        versions.append(v)
        by_tag[r["tag_name"]] = v
    versions.sort(key=lambda v: version_tuple(v["version"]), reverse=True)

    # Commits laufen neueste zuerst. Alles vor dem ersten Release-Commit ist
    # noch unveröffentlicht, danach gehört jeder Commit zum zuletzt gesehenen Release.
    unreleased = []
    current = None
    for c in commits:
        if c["sha"] in target:
            current = by_tag[target[c["sha"]]["tag_name"]]
        entry = {
            "sha": c["sha"][:7],
            "url": c["html_url"],
            "message": (c["commit"]["message"] or "").splitlines()[0],
            "date": (c["commit"]["committer"] or {}).get("date", "")[:10],
            "merge": len(c.get("parents") or []) > 1,
        }
        (current["commits"] if current else unreleased).append(entry)

    latest = versions[0]["version"] if versions else None
    return {"versions": versions, "unreleased": unreleased, "latest": latest}


def refresh(app_version: str, force: bool = False):
    """Lädt neu, wenn der Cache älter als 6 Stunden ist. Fehler werden
    gemerkt, der letzte gute Stand bleibt erhalten."""
    with _lock:
        if not force and time.time() - _cache["fetched_at"] < CACHE_SECONDS:
            return
        _cache["fetched_at"] = time.time()  # auch bei Fehlern erst in 6 h wieder
    try:
        data = _fetch(app_version)
        with _lock:
            _cache["data"] = data
            _cache["error"] = None
        logger.info("Versionen von GitHub geladen, neueste: %s", data["latest"])
    except (urllib.error.URLError, OSError, ValueError, KeyError) as exc:
        with _lock:
            _cache["error"] = str(exc)
        logger.warning("Update-Prüfung fehlgeschlagen: %s", exc)


def refresh_in_background(app_version: str):
    threading.Thread(target=refresh, args=(app_version,), daemon=True).start()


def status(app_version: str) -> dict:
    """Für Templates: installierte und neueste Version, ob ein Update da ist.
    Stößt bei veraltetem Cache einen Abruf im Hintergrund an, blockiert nie."""
    if time.time() - _cache["fetched_at"] >= CACHE_SECONDS:
        refresh_in_background(app_version)
    data = _cache["data"]
    latest = data["latest"] if data else None
    return {
        "installed": app_version,
        "latest": latest,
        "update_available": bool(latest) and version_tuple(latest) > version_tuple(app_version),
        "checked_at": _cache["fetched_at"],
        "error": _cache["error"],
        "data": data,
        "repo": REPO,
    }


# ------------------------------------- Update aus der App (Issue #77) --
#
# Die App selbst hat keinen Zugriff auf Docker. Sie legt nur eine Anforderung
# in UPDATE_DIR (./data/update) ab. Der optionale Container „updater“ aus der
# docker-compose.yml (Profil „updater“) schaut alle 5 Sekunden nach, schreibt
# dabei einen Lebenszeichen-Zeitstempel und startet für das Update einen
# eigenen kurzlebigen Container mit `docker compose pull && docker compose up -d`
# im Projektordner. Dateien:
#   alive     Zeitstempel des Updaters (Unix-Sekunden)
#   request   Anforderung der App
#   started   Zeitstempel, als der Updater das Update gestartet hat
#   exitcode  Ergebnis des Updates (0 = erfolgreich)
#   update.log  Ausgabe von pull und up

UPDATE_DIR = os.environ.get("UPDATE_DIR", "/data/update")
ALIVE_SECONDS = 30
CHECK_MIN_SECONDS = 60
# ELITE_TAG aus der .env: bei fester Version holt `docker compose pull` nichts Neueres
ELITE_TAG = os.environ.get("ELITE_TAG", "").strip()


def _path(name: str) -> str:
    return os.path.join(UPDATE_DIR, name)


def _read_int(name: str):
    try:
        with open(_path(name), encoding="utf-8") as f:
            return int(f.read().strip().split()[0])
    except (OSError, ValueError, IndexError):
        return None


def _mtime(name: str):
    try:
        return os.path.getmtime(_path(name))
    except OSError:
        return None


def updater_aktiv(now: float = None) -> bool:
    alive = _read_int("alive")
    return alive is not None and abs((now or time.time()) - alive) < ALIVE_SECONDS


def fest_eingestellte_version():
    """ELITE_TAG, wenn dort eine feste Version steht (nicht latest/main)."""
    return ELITE_TAG if ELITE_TAG and ELITE_TAG not in ("latest", "main") else None


def install_status() -> dict:
    """Zustand des Updates für die Seite „Über Elite“:
    state None (nie gelaufen), requested, running, ok oder failed."""
    now = time.time()
    state, since = None, None
    if os.path.exists(_path("request")):
        state, since = "requested", _mtime("request")
    elif os.path.exists(_path("exitcode")):
        state = "ok" if _read_int("exitcode") == 0 else "failed"
        since = _mtime("exitcode")
    elif os.path.exists(_path("started")):
        state, since = "running", _read_int("started") or _mtime("started")
        if since and now - since > 1800:
            state = "failed"  # nach 30 Minuten ohne Ergebnis gilt es als gescheitert
    log = ""
    if state in ("ok", "failed", "running"):
        try:
            with open(_path("update.log"), encoding="utf-8", errors="replace") as f:
                log = "".join(f.readlines()[-40:]).strip()
        except OSError:
            pass
    return {
        "updater": updater_aktiv(now),
        "state": state,
        "since": since,
        "log": log,
        "pinned": fest_eingestellte_version(),
    }


def request_install(version: str = "") -> str:
    """Fordert beim Updater ein Update an. Gibt eine Meldungs-Kennung zurück."""
    if not updater_aktiv():
        return "update_no_updater"
    st = install_status()
    if st["state"] in ("requested", "running"):
        return "update_running"
    os.makedirs(UPDATE_DIR, exist_ok=True)
    tmp = _path("request.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(f"{int(time.time())} {version}\n")
    os.replace(tmp, _path("request"))
    logger.info("Update angefordert (neueste Version laut GitHub: %s)", version or "unbekannt")
    return "update_requested"


def check_now(app_version: str) -> bool:
    """„Auf Updates prüfen“: fragt GitHub sofort, aber höchstens einmal pro Minute.
    True, wenn wirklich abgefragt wurde."""
    if time.time() - _cache["fetched_at"] < CHECK_MIN_SECONDS:
        return False
    refresh(app_version, force=True)
    return True
