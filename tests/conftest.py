"""Gemeinsame Test-Einrichtung.

Die Tests laufen gegen ein echtes PostgreSQL. Die Datenbank aus
TEST_DATABASE_URL (Standard: postgresql://fe:fe@localhost:5432/fe_test) wird
zu Beginn gelöscht und neu angelegt, der Benutzer braucht deshalb das Recht
CREATEDB. Ohne erreichbare Datenbank werden alle Tests übersprungen.

Lokal:  pip install -r requirements-dev.txt && pytest
"""
import os
import sys
import tempfile
import uuid
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parent.parent
APP_DIR = ROOT / "app"

TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL", "postgresql://fe:fe@localhost:5432/fe_test")
_TMP = Path(tempfile.mkdtemp(prefix="elite-tests-"))

# Muss vor dem ersten Import der App stehen: database.py, backup.py usw. lesen
# die Umgebung beim Import.
os.environ.update({
    "DATABASE_URL": TEST_DATABASE_URL,
    "SECRET_KEY": "t" * 64,
    "ADMIN_USERNAME": "admin",
    "ADMIN_PASSWORD": "admin-passwort",
    "ELITE_ADMIN_USERNAME": "elite",
    "ELITE_ADMIN_PASSWORD": "elite-passwort",
    "BACKUP_DIR": str(_TMP / "backups"),
    "PICTURES_DIR": str(_TMP / "pictures"),
})
os.environ.pop("ADMIN_EMAIL", None)
for key in ("TELEGRAM_BOT_TOKEN", "SIGNAL_API_URL", "SIGNAL_NUMBER", "SMTP_HOST"):
    os.environ.pop(key, None)

sys.path.insert(0, str(APP_DIR))


def _server_url(url: str) -> str:
    return make_url(url).set(database="postgres").render_as_string(hide_password=False)


def recreate_database(url: str):
    name = make_url(url).database
    engine = create_engine(_server_url(url), isolation_level="AUTOCOMMIT")
    try:
        with engine.connect() as conn:
            conn.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
            conn.execute(text(f'CREATE DATABASE "{name}"'))
    finally:
        engine.dispose()


def drop_database(url: str):
    name = make_url(url).database
    engine = create_engine(_server_url(url), isolation_level="AUTOCOMMIT")
    try:
        with engine.connect() as conn:
            conn.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
    finally:
        engine.dispose()


def scratch_url(suffix: str) -> str:
    """URL einer zusätzlichen, leeren Datenbank (z. B. für Migrationstests)."""
    base = make_url(TEST_DATABASE_URL)
    return base.set(database=f"{base.database}_{suffix}").render_as_string(hide_password=False)


try:
    recreate_database(TEST_DATABASE_URL)
    DB_ERROR = None
except Exception as exc:  # pragma: no cover - nur ohne Datenbank
    DB_ERROR = exc


def pytest_collection_modifyitems(config, items):
    if DB_ERROR is None:
        return
    skip = pytest.mark.skip(reason=f"Keine Test-Datenbank erreichbar: {DB_ERROR}")
    for item in items:
        item.add_marker(skip)


@pytest.fixture(scope="session")
def app_module():
    import main

    main.bootstrap()
    return main


@pytest.fixture
def client(app_module):
    from fastapi.testclient import TestClient

    # ohne „with“: kein Lifespan, also kein Scheduler und keine Update-Prüfung
    return TestClient(app_module.app, follow_redirects=False)


@pytest.fixture(autouse=True)
def _reset_throttle():
    import security

    security.login_throttle.clear()
    yield
    security.login_throttle.clear()


@pytest.fixture
def make_tenant(app_module):
    """Legt einen Mandanten mit einem Admin an und gibt (tenant_id, username, password) zurück."""
    import auth
    import crud
    import models
    import tenancy

    def _make(password="geheim-passwort", role="admin"):
        username = f"user-{uuid.uuid4().hex[:8]}"
        db = tenancy.system_session()
        try:
            tenant = models.Tenant(name=f"Mandant {username}")
            db.add(tenant)
            db.flush()
            db.add(models.User(
                username=username,
                password_hash=auth.hash_password(password),
                role=models.Role(role),
                tenant_id=tenant.id,
            ))
            db.commit()
            tenant_id = tenant.id
        finally:
            db.close()
        crud.init_tenant(tenant_id)
        return tenant_id, username, password

    return _make


def login(client, username, password):
    return client.post("/login", data={"username": username, "password": password})


@pytest.fixture
def logged_in(client, make_tenant):
    """Client, angemeldet als Admin eines frischen Mandanten."""
    tenant_id, username, password = make_tenant()
    r = login(client, username, password)
    assert r.status_code == 303, r.text
    client.tenant_id = tenant_id
    client.username = username
    return client
