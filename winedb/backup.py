"""Database backup (owner, 2026-12-08: a backup from the Advanced settings screen).

The backup is a full copy of the database file, made with the SQLite backup function. That gives a consistent
copy also while the program is open, which a plain file copy does not promise. The copy is then checked
(PRAGMA integrity_check). A backup never overwrites a file: the name has the date and time.

Where: the setting `backup_folder` (settings.json), or the folder "backups" in the data folder if it is empty.
A folder outside the data folder (for example in Dropbox) also protects against the loss of the disk.

To restore: close the program, keep the current database file somewhere safe, copy the backup into the data
folder and rename it to the name of the database file (wine_inventory.db), then start the program."""
import sqlite3
from datetime import datetime
from pathlib import Path

from winedb.config import data_dir, db_path
from winedb.db import connect
from winedb.validation import ValidationError

PREFIX = "wine_inventory backup "


def backup_folder(settings: dict) -> Path:
    """The folder for backups: the setting `backup_folder`, or "backups" in the data folder."""
    folder = (settings.get("backup_folder") or "").strip().strip('"')
    return Path(folder) if folder else data_dir() / "backups"


def backup_database(folder: Path | str, now: datetime | None = None) -> Path:
    """Copy the database into `folder` and return the new file. The folder "backups" in the data folder is
    created if needed; a folder from the settings must exist (it may be a drive that is not connected).
    Raises ValidationError if the folder is missing or the copy fails its check (the bad copy is removed)."""
    folder = Path(folder)
    if folder == data_dir() / "backups":
        folder.mkdir(parents=True, exist_ok=True)
    elif not folder.is_dir():
        raise ValidationError([f"The backup folder does not exist: {folder}. Connect the drive or create the "
                               "folder, or change the backup folder in the settings."])
    target = folder / f"{PREFIX}{(now or datetime.now()):%Y-%m-%d %H%M%S}.db"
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
    """The backups in the folder, newest first: `name`, `path`, `created` (YYYY-MM-DD HH:MM) and `size_kb`.
    An empty list if the folder does not exist."""
    folder = Path(folder)
    if not folder.is_dir():
        return []
    files = sorted(folder.glob(f"{PREFIX}*.db"), key=lambda p: p.name, reverse=True)
    return [{"name": p.name, "path": str(p),
             "created": datetime.fromtimestamp(p.stat().st_mtime).strftime("%Y-%m-%d %H:%M"),
             "size_kb": round(p.stat().st_size / 1024)} for p in files]


def database_file() -> Path:
    """The database file that a backup copies."""
    return db_path()
