"""1.36: Funktionen je Mandant einstellbar (Issue #72)

Bisher war die Funktion im Einsatz und in der Übung ein fester Postgres-Enum
(Typ „funktion“, gespeichert wurden die Namen tm, agt, ma, fez, gf, el,
in_bereitstellung). Jetzt gibt es die Tabelle funktionen je Mandant, Einsätze
und Übungen verweisen per funktion_id darauf.

Revision: 0003
Vorgänger: 0002
Angelegt: 2026-12-17
"""
from alembic import op
from sqlalchemy import inspect, text

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

# Enum-Name -> (Anzeigename, Kennung, Position), wie models.STANDARD_FUNKTIONEN
STANDARD = {
    "tm": ("TM", None, 1),
    "agt": ("AGT", "agt", 2),
    "ma": ("MA", None, 3),
    "fez": ("FEZ", None, 4),
    "gf": ("GF", None, 5),
    "el": ("EL", None, 6),
    "in_bereitstellung": ("In Bereitstellung", "bereitstellung", 7),
}


def upgrade():
    conn = op.get_bind()
    conn.execute(text(
        "CREATE TABLE IF NOT EXISTS funktionen ("
        " id SERIAL PRIMARY KEY,"
        " tenant_id INTEGER NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,"
        " name VARCHAR(64) NOT NULL,"
        " kennung VARCHAR(16),"
        " position INTEGER NOT NULL DEFAULT 0,"
        " created_at TIMESTAMP WITH TIME ZONE DEFAULT now(),"
        " CONSTRAINT uq_funktionen_tenant_name UNIQUE (tenant_id, name))"
    ))
    conn.execute(text("CREATE INDEX IF NOT EXISTS ix_funktionen_tenant_id ON funktionen (tenant_id)"))

    # Standardfunktionen für jeden Mandanten, der noch keine hat
    for enum_name, (name, kennung, pos) in STANDARD.items():
        conn.execute(text(
            "INSERT INTO funktionen (tenant_id, name, kennung, position)"
            " SELECT t.id, CAST(:name AS VARCHAR), CAST(:kennung AS VARCHAR), CAST(:pos AS INTEGER) FROM tenants t"
            " WHERE NOT EXISTS (SELECT 1 FROM funktionen f WHERE f.tenant_id = t.id AND f.name = CAST(:name AS VARCHAR))"
        ), {"name": name, "kennung": kennung, "pos": pos})

    for table, not_null in (("einsaetze", True), ("uebungen", False)):
        cols = {c["name"] for c in inspect(conn).get_columns(table)}
        conn.execute(text(
            f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS funktion_id INTEGER"
            " REFERENCES funktionen(id) ON DELETE RESTRICT"
        ))
        if "funktion" in cols:
            for enum_name, (name, _k, _p) in STANDARD.items():
                conn.execute(text(
                    f"UPDATE {table} AS x SET funktion_id = f.id FROM funktionen f"
                    f" WHERE f.tenant_id = x.tenant_id AND f.name = :name"
                    f" AND x.funktion::text = :enum_name AND x.funktion_id IS NULL"
                ), {"name": name, "enum_name": enum_name})
            conn.execute(text(f"ALTER TABLE {table} DROP COLUMN funktion"))
        if not_null:
            conn.execute(text(f"ALTER TABLE {table} ALTER COLUMN funktion_id SET NOT NULL"))
    conn.execute(text("DROP TYPE IF EXISTS funktion"))


def downgrade():
    raise NotImplementedError("Zurück auf feste Funktionen geht nicht ohne Datenverlust.")
