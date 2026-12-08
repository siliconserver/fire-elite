"""Datenbankschema und Migrationen (1.33, Alembic).

Ablauf beim Start und nach jedem Restore (upgrade_database):
- Leere Datenbank: Revision 0001 legt alle Tabellen nach dem aktuellen Modell an,
  danach wird sie auf den neuesten Stand gestempelt (spätere Revisionen sind im
  Modell schon enthalten).
- Datenbank ohne Alembic-Tabelle (bis 1.32 oder ein altes Backup): alle
  Revisionen laufen, 0001 zieht dabei wiederholbar alles bis 1.32 nach.
- Sonst: nur die noch fehlenden Revisionen.

Neue Spalten oder Tabellen kommen ab jetzt als neue Datei in
migrations/versions/ (siehe migrations/README.md), nicht mehr hier.
"""
import logging
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import inspect, text

import models  # noqa: F401  (registriert alle Tabellen bei Base)
import personalakte
import pictures
from database import Base, engine

logger = logging.getLogger("schema")

MIGRATIONS_DIR = Path(__file__).resolve().parent / "migrations"


def alembic_config(connection=None) -> Config:
    cfg = Config()
    cfg.set_main_option("script_location", str(MIGRATIONS_DIR))
    if connection is not None:
        cfg.attributes["connection"] = connection
    return cfg


def current_revision(conn):
    if not inspect(conn).has_table("alembic_version"):
        return None
    return conn.execute(text("SELECT version_num FROM alembic_version")).scalar()


def upgrade_database(bind=None):
    """Bringt die Datenbank auf den neuesten Stand. Wiederholbar."""
    bind = bind or engine
    with bind.begin() as conn:
        insp = inspect(conn)
        fresh = not insp.has_table("users")
        cfg = alembic_config(conn)
        if fresh:
            command.upgrade(cfg, "0001")
            command.stamp(cfg, "head")
            logger.info("Neue Datenbank angelegt")
        else:
            before = current_revision(conn)
            command.upgrade(cfg, "head")
            after = current_revision(conn)
            if before != after:
                logger.info("Datenbank aktualisiert: %s -> %s", before or "vor 1.33", after)
        ensure_username_lower_index(conn)


def stand_1_32(conn):
    """Schema auf den Stand von 1.32 bringen: Tabellen anlegen und alle Spalten
    nachziehen, die bis dahin bei jedem Start per ALTER TABLE kamen. Jeder
    Schritt ist wiederholbar, deshalb passt das für jede ältere Datenbank und
    für ein Backup aus der Zeit vor Alembic. Aufgerufen von Revision 0001."""
    Base.metadata.create_all(bind=conn)
    # create_all legt keine neuen Spalten in bestehenden Tabellen an
    conn.execute(text(
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS theme VARCHAR(8) NOT NULL DEFAULT 'system'"
    ))
    conn.execute(text(
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS accent VARCHAR(16) NOT NULL DEFAULT 'orange'"
    ))
    conn.execute(text("ALTER TABLE einsaetze ADD COLUMN IF NOT EXISTS bilder_ordner VARCHAR(255)"))
    conn.execute(text("ALTER TABLE einsaetze ADD COLUMN IF NOT EXISTS agt_dauer_min INTEGER"))
    conn.execute(text("ALTER TABLE einsaetze ADD COLUMN IF NOT EXISTS adresse VARCHAR(255)"))
    conn.execute(text("ALTER TABLE einsaetze ADD COLUMN IF NOT EXISTS lat DOUBLE PRECISION"))
    conn.execute(text("ALTER TABLE einsaetze ADD COLUMN IF NOT EXISTS lon DOUBLE PRECISION"))
    conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS phone VARCHAR(20)"))
    conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS telegram_chat_id VARCHAR(32)"))
    conn.execute(text(
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS notify_channels VARCHAR(255) NOT NULL DEFAULT ''"
    ))
    _migrate_tenants(conn)
    conn.execute(text("ALTER TABLE settings ADD COLUMN IF NOT EXISTS bundesland VARCHAR(4)"))
    for col, typ in (("smtp_host", "VARCHAR(255)"), ("smtp_port", "INTEGER"), ("smtp_user", "VARCHAR(255)"),
                     ("smtp_password", "VARCHAR(255)"), ("smtp_from", "VARCHAR(255)"),
                     ("smtp_from_name", "VARCHAR(255)"),
                     ("smtp_tls", "VARCHAR(8)"), ("rueckblick_gesendet", "INTEGER"),
                     ("footer_impressum", "TEXT"), ("footer_datenschutz", "TEXT"),
                     ("footer_freitext", "TEXT")):
        conn.execute(text(f"ALTER TABLE settings ADD COLUMN IF NOT EXISTS {col} {typ}"))
    conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS email VARCHAR(255)"))
    personalakte.migrate(conn)


def _migrate_tenants(conn):
    """Mandanten (Issue #27): Spalten anlegen und alles, was noch keinem
    Mandanten gehört (Daten aus der Zeit davor oder aus einem alten Backup),
    dem ersten Mandanten zuordnen."""
    fk = "INTEGER REFERENCES tenants(id) ON DELETE CASCADE"
    for table in ("users", "einsaetze", "einsatzmittel", "settings"):
        conn.execute(text(f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS tenant_id {fk}"))
    conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS elite BOOLEAN NOT NULL DEFAULT false"))

    legacy = conn.execute(text(
        "SELECT (SELECT count(*) FROM einsaetze WHERE tenant_id IS NULL)"
        " + (SELECT count(*) FROM einsatzmittel WHERE tenant_id IS NULL)"
        " + (SELECT count(*) FROM users WHERE tenant_id IS NULL AND NOT elite)"
    )).scalar()
    tenant_id = conn.execute(text("SELECT min(id) FROM tenants")).scalar()
    if legacy:
        if tenant_id is None:
            tenant_id = conn.execute(text(
                "INSERT INTO tenants (name) VALUES ('Mandant 1') RETURNING id"
            )).scalar()
        for table in ("einsaetze", "einsatzmittel"):
            conn.execute(text(f"UPDATE {table} SET tenant_id = :t WHERE tenant_id IS NULL"), {"t": tenant_id})
        conn.execute(text("UPDATE users SET tenant_id = :t WHERE tenant_id IS NULL AND NOT elite"), {"t": tenant_id})
        # Die alte einzige Settings-Zeile bleibt die globale (Backup-Zeit), der
        # Mandant bekommt eine Kopie mit seinen Wochenreport-Einstellungen.
        has_own = conn.execute(text("SELECT count(*) FROM settings WHERE tenant_id = :t"), {"t": tenant_id}).scalar()
        if not has_own:
            conn.execute(text(
                "INSERT INTO settings (id, tenant_id, admin_email, weekly_report_day, weekly_report_time,"
                " backup_time, backup_retention, weekly_report_subject, weekly_report_intro)"
                " SELECT (SELECT coalesce(max(id), 0) + 1 FROM settings), :t, admin_email, weekly_report_day,"
                " weekly_report_time, backup_time, backup_retention, weekly_report_subject, weekly_report_intro"
                " FROM settings WHERE tenant_id IS NULL ORDER BY id LIMIT 1"
            ), {"t": tenant_id})

    for table in ("einsaetze", "einsatzmittel"):
        conn.execute(text(f"ALTER TABLE {table} ALTER COLUMN tenant_id SET NOT NULL"))
    # Einsatznummern und Fahrzeugnamen sind nur noch je Mandant eindeutig
    conn.execute(text("DROP INDEX IF EXISTS ix_einsaetze_nummer"))
    conn.execute(text("CREATE INDEX IF NOT EXISTS ix_einsaetze_nummer ON einsaetze (nummer)"))
    conn.execute(text("ALTER TABLE einsatzmittel DROP CONSTRAINT IF EXISTS einsatzmittel_name_key"))
    for table, name, cols in (
        ("einsaetze", "uq_einsaetze_tenant_nummer", "tenant_id, nummer"),
        ("einsatzmittel", "uq_einsatzmittel_tenant_name", "tenant_id, name"),
        ("settings", "settings_tenant_id_key", "tenant_id"),
    ):
        conn.execute(text(
            f"DO $$ BEGIN IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = '{name}') THEN "
            f"ALTER TABLE {table} ADD CONSTRAINT {name} UNIQUE ({cols}); END IF; END $$"
        ))
    for table in ("users", "einsaetze", "einsatzmittel"):
        conn.execute(text(f"CREATE INDEX IF NOT EXISTS ix_{table}_tenant_id ON {table} (tenant_id)"))

    if tenant_id is not None:
        pictures.move_legacy_folders(tenant_id)


def ensure_username_lower_index(conn):
    """Benutzernamen sind ohne Groß-/Kleinschreibung eindeutig (1.31). Gibt es
    in einer alten Installation schon „Max“ und „max“, bleibt der Index weg und
    das Log nennt die Namen; die App prüft beim Anlegen und Umbenennen trotzdem."""
    dupes = conn.execute(text(
        "SELECT lower(username), string_agg(username, ', ') FROM users "
        "GROUP BY lower(username) HAVING count(*) > 1"
    )).all()
    if dupes:
        names = "; ".join(row[1] for row in dupes)
        print(f"Hinweis: Benutzernamen unterscheiden sich nur in Groß-/Kleinschreibung ({names}). "
              "Bitte einen davon umbenennen, dann wird beim nächsten Start der eindeutige Index angelegt.")
        return
    conn.execute(text(
        "CREATE UNIQUE INDEX IF NOT EXISTS uq_users_username_lower ON users (lower(username))"
    ))
