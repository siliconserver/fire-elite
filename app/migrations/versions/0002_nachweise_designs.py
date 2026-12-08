"""1.34: Nachweis-Datei bei Atemschutz-Einträgen, Design-Auswahl im Profil

Revision: 0002
Vorgänger: 0001
Angelegt: 2026-12-08
"""
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("ALTER TABLE atemschutz_eintraege ADD COLUMN IF NOT EXISTS nachweis VARCHAR(255)")
    op.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS design VARCHAR(16) NOT NULL DEFAULT 'standard'")


def downgrade():
    op.execute("ALTER TABLE users DROP COLUMN IF EXISTS design")
    op.execute("ALTER TABLE atemschutz_eintraege DROP COLUMN IF EXISTS nachweis")
