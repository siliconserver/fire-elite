"""Kompletter Datenexport eines Mandanten als ZIP (1.34).

Inhalt:
- einsaetze.csv und uebungen.csv im Format des CSV-Imports, also direkt
  wieder einspielbar
- daten.json mit allen Tabellen des Mandanten (Einsätze, Übungen, Fahrzeuge,
  Personalakte, Atemschutz, Einstellungen, Benutzer), ohne Passwörter und
  andere Geheimnisse
- dateien/ mit allen Bildern, dem Foto und den Nachweisen der Personalakte,
  so wie sie auf dem Server liegen
- LIESMICH.txt

Die Abfragen laufen über die normale Mandanten-Session, sehen also nur die
Daten des angemeldeten Mandanten (tenancy.py).
"""
import enum
import json
import zipfile
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from sqlalchemy import inspect as sa_inspect

import csv_import
import models
import pictures
import tenancy

# Spalten, die nie in den Export gehören
GEHEIM = {"password_hash", "totp_secret", "smtp_password", "smtp_user"}

# schon komprimierte Formate nicht noch einmal packen
_GEPACKT = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".heic", ".heif", ".pdf", ".zip", ".gz"}

LIESMICH = """Fire Elite – Datenexport
========================

Mandant: {mandant}
Erstellt: {zeit}
Version: {version}

einsaetze.csv   Alle Einsätze im Format des CSV-Imports (Einsätze → CSV-Import).
uebungen.csv    Alle Übungen im Format des Übungen-Imports (Übungen → CSV/Excel importieren).
daten.json      Alle Daten als JSON, eine Liste je Tabelle. Passwörter, 2FA-Schlüssel
                und Zugangsdaten zum Mailserver sind nicht enthalten.
dateien/        Bilder zu Einsätzen und Übungen, Foto und Nachweise der Personalakte,
                in derselben Ordnerstruktur wie auf dem Server.
"""


def _wert(v):
    if isinstance(v, (datetime, date)):
        return v.isoformat()
    if isinstance(v, enum.Enum):
        return v.value
    if isinstance(v, Decimal):
        return float(v)
    return v


def _zeilen(db, model) -> list:
    cols = [c for c in sa_inspect(model).columns if c.key not in GEHEIM]
    rows = db.query(model).order_by(model.id).all()
    return [{c.key: _wert(getattr(r, c.key)) for c in cols} for r in rows]


def daten(db, tenant_id: int) -> dict:
    out = {"mandant": None}
    tenant = db.get(models.Tenant, tenant_id)
    if tenant:
        out["mandant"] = {"id": tenant.id, "name": tenant.name, "angelegt": _wert(tenant.created_at)}
    for model in tenancy.TENANT_MODELS:
        out[model.__tablename__] = _zeilen(db, model)
    return out


def _add_bytes(zf, name: str, data: bytes):
    zf.writestr(name, data, compress_type=zipfile.ZIP_DEFLATED)


def build(db, tenant_id: int, target: Path, version: str = "", jetzt: datetime = None) -> Path:
    """Schreibt das ZIP nach target und gibt den Pfad zurück."""
    jetzt = jetzt or datetime.now()
    einsaetze = (db.query(models.Einsatz).order_by(models.Einsatz.nummer).all())
    uebungen = db.query(models.Uebung).order_by(models.Uebung.start).all()
    alles = daten(db, tenant_id)
    mandant = (alles.get("mandant") or {}).get("name") or f"Mandant {tenant_id}"

    with zipfile.ZipFile(target, "w", allowZip64=True) as zf:
        _add_bytes(zf, "LIESMICH.txt", LIESMICH.format(
            mandant=mandant, zeit=jetzt.strftime("%d.%m.%Y %H:%M"), version=version or "unbekannt",
        ).encode("utf-8"))
        _add_bytes(zf, "einsaetze.csv", csv_import.export_csv(einsaetze).encode("utf-8"))
        _add_bytes(zf, "uebungen.csv", csv_import.export_uebungen_csv(uebungen).encode("utf-8"))
        _add_bytes(zf, "daten.json", json.dumps(
            {"export": {"erstellt": jetzt.isoformat(), "version": version}, **alles},
            ensure_ascii=False, indent=2,
        ).encode("utf-8"))

        base = pictures.tenant_dir(tenant_id)
        if base.is_dir():
            for path in sorted(base.rglob("*")):
                rel = path.relative_to(base)
                # versteckte Zwischendateien (.restore-…, .tmp) auslassen
                if not path.is_file() or any(part.startswith(".") for part in rel.parts):
                    continue
                compress = zipfile.ZIP_STORED if path.suffix.lower() in _GEPACKT else zipfile.ZIP_DEFLATED
                zf.write(path, "dateien/" + rel.as_posix(), compress_type=compress)
    return target
