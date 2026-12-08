import gzip
import logging
import os
import shutil
import subprocess
import tarfile
import uuid
from datetime import datetime
from pathlib import Path

import pictures

logger = logging.getLogger("backup")

BACKUP_DIR = Path(os.environ.get("BACKUP_DIR", "/data/backups"))
BACKUP_PREFIX = "fireelite_backup_"
# Seit 1.14: .tar mit Datenbank-Dump (datenbank.sql.gz) und allen Erinnerungsbildern
# (pictures/). Ältere Backups sind reine .sql.gz-Dumps und lassen sich weiter
# wiederherstellen (nur die Datenbank, die Bilder bleiben dann wie sie sind).
BACKUP_SUFFIXES = (".tar", ".sql.gz")
DB_MEMBER = "datenbank.sql.gz"
PICTURES_MEMBER = "pictures"


def _is_backup_name(name: str) -> bool:
    return name.startswith(BACKUP_PREFIX) and name.endswith(BACKUP_SUFFIXES) and "/" not in name


def _backup_files():
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    return [f for f in BACKUP_DIR.iterdir() if f.is_file() and _is_backup_name(f.name)]


def _human_size(size: int) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return f"{size:.0f} {unit}" if unit == "B" else f"{size:.1f} {unit}".replace(".", ",")
        size /= 1024


def _database_url() -> str:
    return os.environ.get("DATABASE_URL", "postgresql://fireelite:fireelite@fire-elite-db:5432/fireelite")


def list_backups():
    """Liste aller vorhandenen Backups, neueste zuerst."""
    files = sorted(_backup_files(), key=lambda f: f.name, reverse=True)
    result = []
    for f in files:
        stat = f.stat()
        result.append(
            {
                "filename": f.name,
                "size": _human_size(stat.st_size),
                "with_pictures": f.name.endswith(".tar"),
                "created_at": datetime.fromtimestamp(stat.st_mtime),
            }
        )
    return result


def run_backup(retention: int = 14) -> str:
    """Erstellt ein Backup (Datenbank + Erinnerungsbilder) als .tar und löscht
    alte Backups über das Limit hinaus. Die Bilder werden nicht noch einmal
    komprimiert, Fotos werden dadurch kaum kleiner."""
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    sql_path = BACKUP_DIR / f".{BACKUP_PREFIX}{timestamp}.sql"
    gz_path = BACKUP_DIR / f".{BACKUP_PREFIX}{timestamp}.sql.gz"
    tar_tmp = BACKUP_DIR / f".{BACKUP_PREFIX}{timestamp}.tar.part"
    tar_path = BACKUP_DIR / f"{BACKUP_PREFIX}{timestamp}.tar"

    cmd = [
        "pg_dump",
        _database_url(),
        "--clean",
        "--if-exists",
        "-f",
        str(sql_path),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    if result.returncode != 0:
        raise RuntimeError(f"pg_dump fehlgeschlagen: {result.stderr}")

    try:
        with open(sql_path, "rb") as f_in, gzip.open(gz_path, "wb") as f_out:
            shutil.copyfileobj(f_in, f_out)
        sql_path.unlink()

        with tarfile.open(tar_tmp, "w") as tar:
            tar.add(gz_path, arcname=DB_MEMBER)
            if pictures.PICTURES_DIR.is_dir():
                tar.add(
                    pictures.PICTURES_DIR,
                    arcname=PICTURES_MEMBER,
                    filter=lambda ti: None if Path(ti.name).name.startswith(".") else ti,
                )
        tar_tmp.rename(tar_path)
    finally:
        for tmp in (sql_path, gz_path, tar_tmp):
            tmp.unlink(missing_ok=True)

    _cleanup_old_backups(retention)
    logger.info(f"Backup erstellt: {tar_path.name}")
    return tar_path.name


def _cleanup_old_backups(retention: int):
    files = sorted(_backup_files(), key=lambda p: p.stat().st_mtime, reverse=True)
    for old_file in files[retention:]:
        old_file.unlink()
        logger.info(f"Altes Backup gelöscht: {old_file.name}")


def restore_backup(filename: str):
    """Spielt ein Backup zurück (überschreibt alle aktuellen Daten, bei .tar
    auch alle Erinnerungsbilder)."""
    path = backup_path(filename)
    if path.name.endswith(".tar"):
        _restore_tar(path)
    else:
        _restore_sql_gz(path)


def _restore_tar(tar_path: Path):
    work = BACKUP_DIR / f".restore-{uuid.uuid4().hex}"
    work.mkdir()
    try:
        with tarfile.open(tar_path, "r") as tar:
            tar.extractall(work, filter="data")
        db_dump = work / DB_MEMBER
        if not db_dump.is_file():
            raise RuntimeError("Backup enthält keinen Datenbank-Dump")
        _restore_sql_gz(db_dump)
        _replace_pictures(work / PICTURES_MEMBER)
    finally:
        shutil.rmtree(work, ignore_errors=True)


def _replace_pictures(source: Path):
    """Ersetzt den Inhalt von PICTURES_DIR durch den Stand aus dem Backup. Der
    Ordner selbst bleibt stehen, weil er in Docker ein eingebundenes Volume ist."""
    target = pictures.PICTURES_DIR
    target.mkdir(parents=True, exist_ok=True)
    incoming = target / f".restore-{uuid.uuid4().hex}"
    old = target / f".alt-{uuid.uuid4().hex}"
    # erst ins Zielvolume kopieren, dann umhängen (kein Rename über Dateisystemgrenzen)
    if source.is_dir():
        shutil.copytree(source, incoming)
    else:
        incoming.mkdir()
    old.mkdir()
    for entry in list(target.iterdir()):
        if entry.name.startswith("."):
            continue
        entry.rename(old / entry.name)
    for entry in list(incoming.iterdir()):
        entry.rename(target / entry.name)
    shutil.rmtree(incoming, ignore_errors=True)
    shutil.rmtree(old, ignore_errors=True)


def _restore_sql_gz(gz_path: Path):
    sql_path = gz_path.parent / f".{gz_path.name}.restore.sql"
    with gzip.open(gz_path, "rb") as f_in, open(sql_path, "wb") as f_out:
        shutil.copyfileobj(f_in, f_out)

    try:
        # Den Migrationsstand bestimmt das Backup: Backups ab 1.33 bringen ihre
        # eigene alembic_version mit, ältere keine. Ohne das DROP bliebe sonst
        # der aktuelle Stand stehen, und fehlende Spalten kämen nicht nach.
        cmd = ["psql", _database_url(), "-c", "DROP TABLE IF EXISTS alembic_version"]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        if result.returncode != 0:
            raise RuntimeError(f"Restore fehlgeschlagen: {result.stderr}")
        cmd = ["psql", _database_url(), "-f", str(sql_path)]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        if result.returncode != 0:
            raise RuntimeError(f"Restore fehlgeschlagen: {result.stderr}")
    finally:
        sql_path.unlink(missing_ok=True)


def delete_backup(filename: str):
    try:
        backup_path(filename).unlink()
    except FileNotFoundError:
        pass


def backup_path(filename: str) -> Path:
    path = BACKUP_DIR / filename
    if not _is_backup_name(filename) or not path.is_file():
        raise FileNotFoundError("Backup nicht gefunden")
    return path
