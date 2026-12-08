"""Alembic-Umgebung für Elite. Beim Start ruft schema.upgrade_database() das
mit einer offenen Verbindung auf; von der Kommandozeile (alembic ...) wird die
Verbindung aus DATABASE_URL gebaut."""
import sys
from pathlib import Path

from alembic import context

# app/ als Importpfad, damit models, database usw. wie in der App gefunden werden
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import models  # noqa: E402,F401  (registriert alle Tabellen)
from database import Base, engine  # noqa: E402

target_metadata = Base.metadata


def run():
    connection = context.config.attributes.get("connection")
    if connection is not None:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()
        return
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    raise SystemExit("Offline-Modus (--sql) wird nicht unterstützt.")
run()
