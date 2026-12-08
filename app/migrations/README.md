# Datenbank-Migrationen (Alembic)

Seit 1.33 kommen Änderungen am Datenbankschema als Alembic-Revisionen.
Elite spielt beim Start und nach jedem Restore automatisch alle fehlenden
Revisionen ein (`schema.upgrade_database()`), von Hand ist nichts zu tun.

## Neue Spalte oder Tabelle

1. Modell in `app/models.py` ändern.
2. Revision anlegen (im Ordner `app/`, mit erreichbarer Datenbank in `DATABASE_URL`):

   ```sh
   alembic revision -m "Kurze Beschreibung"
   ```

   Oder die Datei in `versions/` von Hand anlegen: fortlaufende Nummer
   (`0002_...py`), `revision = "0002"`, `down_revision = "0001"`.
3. In `upgrade()` die Änderung eintragen, möglichst wiederholbar, z. B.

   ```python
   op.execute("ALTER TABLE einsaetze ADD COLUMN IF NOT EXISTS foo VARCHAR(64)")
   ```

   Warum wiederholbar: Eine neue, leere Datenbank wird mit Revision 0001 nach
   dem aktuellen Modell angelegt und dann auf den neuesten Stand gestempelt.
   Eine sehr alte Datenbank durchläuft dagegen alle Revisionen, und dabei kann
   0001 Tabellen schon in der neuen Form anlegen.
4. Test schreiben (`tests/test_migrations.py` zeigt, wie).

## Nützliche Befehle

```sh
docker compose exec app alembic current   # aktueller Stand
docker compose exec app alembic history   # alle Revisionen
```
