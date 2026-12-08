"""Alembic: neue Datenbank, Datenbank aus 1.32 und altes Backup."""
import shutil
import subprocess

import pytest
from sqlalchemy import create_engine, inspect, text

from conftest import drop_database, recreate_database, scratch_url


@pytest.fixture
def leere_db(app_module):
    url = scratch_url("mig")
    recreate_database(url)
    engine = create_engine(url)
    yield engine
    engine.dispose()
    drop_database(url)


def _head():
    from alembic.script import ScriptDirectory

    import schema

    return ScriptDirectory.from_config(schema.alembic_config()).get_current_head()


def _schema_dump(engine):
    insp = inspect(engine)
    return {
        t: sorted((c["name"], str(c["type"])) for c in insp.get_columns(t))
        for t in insp.get_table_names()
    }


def test_neue_datenbank(leere_db):
    import schema

    schema.upgrade_database(leere_db)
    with leere_db.connect() as conn:
        assert schema.current_revision(conn) == _head()
        assert inspect(conn).has_table("einsaetze")
    # zweiter Lauf ändert nichts
    schema.upgrade_database(leere_db)


def test_datenbank_aus_1_32(leere_db):
    """Ohne alembic_version, aber mit Tabellen und Daten: alles bleibt erhalten."""
    import schema

    with leere_db.begin() as conn:
        schema.stand_1_32(conn)
        conn.execute(text("INSERT INTO tenants (name) VALUES ('Alt')"))
        # eine Spalte aus späterer Zeit fehlt in sehr alten Datenbanken
        conn.execute(text("ALTER TABLE users DROP COLUMN email"))
    schema.upgrade_database(leere_db)
    with leere_db.connect() as conn:
        assert schema.current_revision(conn) == _head()
        assert conn.execute(text("SELECT name FROM tenants")).scalar() == "Alt"
        assert "email" in {c["name"] for c in inspect(conn).get_columns("users")}


def test_neu_und_aktualisiert_sind_gleich(leere_db, app_module):
    import schema

    with leere_db.begin() as conn:
        schema.stand_1_32(conn)
    schema.upgrade_database(leere_db)
    from database import engine as haupt

    assert _schema_dump(leere_db) == _schema_dump(haupt)


@pytest.mark.skipif(not (shutil.which("pg_dump") and shutil.which("psql")), reason="pg_dump/psql fehlen")
def test_backup_und_restore(logged_in, app_module):
    """Backup anlegen, Daten ändern, Backup einspielen: alter Stand ist zurück."""
    import backup
    import models
    import tenancy

    r = logged_in.post("/einsaetze/new", data={
        "nummer": 4711, "start": "2026-05-01T10:00", "ende": "2026-05-01T11:00", "ort": "Vorher",
        "art": "TH", "funktion": "MA", "alarmierung": "TH1",
    })
    assert r.status_code == 303
    try:
        name = backup.run_backup()
    except RuntimeError as exc:  # z. B. pg_dump älter als der Server
        pytest.skip(f"pg_dump nicht nutzbar: {exc}")

    db = tenancy.tenant_session(logged_in.tenant_id)
    e = db.query(models.Einsatz).filter(models.Einsatz.nummer == 4711).one()
    e.ort = "Nachher"
    db.commit()
    db.close()

    backup.restore_backup(name)
    app_module.bootstrap()

    db = tenancy.tenant_session(logged_in.tenant_id)
    assert db.query(models.Einsatz).filter(models.Einsatz.nummer == 4711).one().ort == "Vorher"
    db.close()
    import schema
    with app_module.engine.connect() as conn:
        assert schema.current_revision(conn) == _head()


@pytest.mark.skipif(not shutil.which("psql"), reason="psql fehlt")
def test_restore_eines_backups_ohne_alembic(leere_db, app_module, tmp_path, monkeypatch):
    """Ein Backup aus 1.32 hat keine alembic_version. Beim Einspielen darf der
    aktuelle Stand nicht stehen bleiben, sonst kämen neuere Spalten nicht nach."""
    import gzip

    import backup
    import schema

    url = leere_db.url.render_as_string(hide_password=False)
    schema.upgrade_database(leere_db)
    dump = tmp_path / "alt.sql.gz"
    with gzip.open(dump, "wt") as f:
        f.write("DROP TABLE IF EXISTS beispiel; CREATE TABLE beispiel (id int);\n")
    monkeypatch.setattr(backup, "_database_url", lambda: url)
    backup._restore_sql_gz(dump)
    with leere_db.connect() as conn:
        assert schema.current_revision(conn) is None
    schema.upgrade_database(leere_db)
    with leere_db.connect() as conn:
        assert schema.current_revision(conn) == _head()
