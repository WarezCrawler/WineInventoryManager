"""Database backup (owner, 2026-12-08: a backup from the Advanced settings screen).

The backup is a full copy of the database file, made with the SQLite backup function. That gives a consistent
copy also while the program is open, which a plain file copy does not promise. The copy is then checked
(PRAGMA integrity_check). A backup never overwrites a file: the name has the date and time.

Where: the setting `backup_folder` (settings.json), or the folder "backups" in the data folder if it is empty.
A folder outside the data folder (for example in Dropbox) also protects against the loss of the disk.

Restore (owner, 2026-12-08): restore_backup() copies a backup back into the database, also while the program is
open (the SQLite backup function, in the other direction). Just before, it makes an automatic backup of the
current database, so a restore can itself be undone. By hand: close the program, keep the current database file
somewhere safe, copy the backup into the data folder and rename it to wine_inventory.db."""
import sqlite3
from datetime import datetime
from pathlib import Path

from winedb.config import data_dir, db_path
from winedb.db import connect, latest_version
from winedb.validation import ValidationError

PREFIX = "wine_inventory backup "
AUTOMATIC = " automatic before restore"      # the end of the name of the backup that a restore makes first


def backup_folder(settings: dict) -> Path:
    """The folder for backups: the setting `backup_folder`, or "backups" in the data folder."""
    folder = (settings.get("backup_folder") or "").strip().strip('"')
    return Path(folder) if folder else data_dir() / "backups"


def backup_database(folder: Path | str, now: datetime | None = None, automatic: bool = False) -> Path:
    """Copy the database into `folder` and return the new file. The folder "backups" in the data folder is
    created if needed; a folder from the settings must exist (it may be a drive that is not connected).
    `automatic` marks the backup that a restore makes first (in its name).
    Raises ValidationError if the folder is missing or the copy fails its check (the bad copy is removed)."""
    folder = Path(folder)
    if folder == data_dir() / "backups":
        folder.mkdir(parents=True, exist_ok=True)
    elif not folder.is_dir():
        raise ValidationError([f"The backup folder does not exist: {folder}. Connect the drive or create the "
                               "folder, or change the backup folder in the settings."])
    target = folder / f"{PREFIX}{(now or datetime.now()):%Y-%m-%d %H%M%S}{AUTOMATIC if automatic else ''}.db"
    if target.exists():
        raise ValidationError([f"A backup with this name exists already: {target}. Try again in a second."])
    tmp = target.with_name(target.name + ".tmp")
    source = connect()
    try:
        copy = sqlite3.connect(tmp)
        try:
            source.backup(copy)
            result = copy.execute("PRAGMA integrity_check").fetchone()[0]
        finally:
            copy.close()
    finally:
        source.close()
    if result != "ok":
        tmp.unlink(missing_ok=True)
        raise ValidationError([f"The backup failed its check ({result}). The database was not copied."])
    tmp.replace(target)
    return target


def list_backups(folder: Path | str) -> list[dict]:
    """The backups in the folder, newest first: `name`, `path`, `kind` ("Manual" or "Automatic, before restore"),
    `created` (YYYY-MM-DD HH:MM) and `size_kb`. An empty list if the folder does not exist."""
    folder = Path(folder)
    if not folder.is_dir():
        return []
    files = sorted(folder.glob(f"{PREFIX}*.db"), key=lambda p: p.name, reverse=True)
    return [{"name": p.name, "path": str(p),
             "kind": "Automatic, before restore" if p.stem.endswith(AUTOMATIC) else "Manual",
             "created": datetime.fromtimestamp(p.stat().st_mtime).strftime("%Y-%m-%d %H:%M"),
             "size_kb": round(p.stat().st_size / 1024)} for p in files]


def database_file() -> Path:
    """The database file that a backup copies."""
    return db_path()


def restore_backup(backup: Path | str, folder: Path | str) -> Path:
    """Replace the content of the database with the backup `backup` from `folder`, and return the automatic backup
    of the database as it was just before.

    1. The backup must be one of the backups in the folder, pass its check (PRAGMA integrity_check) and have a
       schema version that this program knows. Otherwise nothing changes.
    2. An automatic backup of the current database is made (backup_database(automatic=True)).
    3. The backup is copied into the database with the SQLite backup function, so this works while the program
       is open. A backup from an older version is then upgraded, as at every start.
    4. The restored database is checked.
    Raises ValidationError with the reason if a step fails before the copy."""
    backup, folder = Path(backup), Path(folder)
    if backup.parent != folder or backup.name not in {b["name"] for b in list_backups(folder)}:
        raise ValidationError([f"{backup.name} is not a backup in {folder}."])
    source = sqlite3.connect(backup)
    try:
        try:
            result = source.execute("PRAGMA integrity_check").fetchone()[0]
            version = source.execute("PRAGMA user_version").fetchone()[0]
        except sqlite3.DatabaseError as e:
            raise ValidationError([f"{backup.name} cannot be read as a database ({e}). Nothing is restored."]) from e
        if result != "ok":
            raise ValidationError([f"The backup {backup.name} is damaged ({result}). Nothing is restored."])
        if version > latest_version():
            raise ValidationError([f"The backup {backup.name} was made by a newer version of the program (schema "
                                   f"{version}). Update the program first. Nothing is restored."])
        if version < 1:
            raise ValidationError([f"{backup.name} is not a database of this program. Nothing is restored."])
        automatic = backup_database(folder, automatic=True)
        target = sqlite3.connect(db_path(), isolation_level=None)
        try:
            source.backup(target)
        finally:
            target.close()
    finally:
        source.close()
    conn = connect()                       # upgrades a backup from an older version
    try:
        result = conn.execute("PRAGMA integrity_check").fetchone()[0]
    finally:
        conn.close()
    if result != "ok":
        raise ValidationError([f"The restored database failed its check ({result}). Restore the automatic backup "
                               f"{automatic.name}."])
    return automatic
