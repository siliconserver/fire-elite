"""Stand 1.32: alle Tabellen und Spalten aus der Zeit vor Alembic

Revision: 0001
Vorgänger: keiner
Angelegt: 2026-12-08

Läuft auf einer leeren Datenbank (legt alles an) und auf jeder Datenbank aus
1.32 oder älter, auch nach dem Einspielen eines alten Backups. Jeder Schritt
ist wiederholbar (CREATE ... IF NOT EXISTS, ADD COLUMN IF NOT EXISTS).
"""
from alembic import op

import schema

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    schema.stand_1_32(op.get_bind())


def downgrade():
    raise NotImplementedError("Vor 1.32 geht es nur über ein Backup zurück.")
