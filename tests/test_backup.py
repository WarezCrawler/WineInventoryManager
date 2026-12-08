"""Database backup (owner, 2026-12-08)."""
import sqlite3
from datetime import datetime

import pytest

from winedb.backup import backup_database, backup_folder, list_backups
from winedb.db import connect
from winedb.validation import ValidationError


@pytest.fixture
def db(tmp_path, monkeypatch):
    path = tmp_path / "data" / "wine_inventory.db"
    path.parent.mkdir()
    monkeypatch.setenv("WINE_DB_PATH", str(path))
    conn = connect(path)
    conn.execute("INSERT INTO warehouses (warehouse_id, warehouse_name) VALUES (1, 'Kælder')")
    conn.commit()
    conn.close()
    return path


def test_backup_is_a_checked_copy_in_the_backups_folder_by_default(db):
    folder = backup_folder({"backup_folder": ""})
    assert folder == db.parent / "backups"
    target = backup_database(folder, datetime(2026, 12, 8, 18, 30, 5))
    assert target == folder / "wine_inventory backup 2026-12-08 183005.db"
    copy = sqlite3.connect(target)
    assert copy.execute("SELECT warehouse_name FROM warehouses").fetchall() == [("Kælder",)]
    copy.close()
    assert not list(folder.glob("*.tmp"))
    assert [b["name"] for b in list_backups(folder)] == [target.name]


def test_backup_works_while_the_database_is_open(db):
    conn = connect(db)                                   # the program holds a connection
    conn.execute("INSERT INTO warehouses (warehouse_id, warehouse_name) VALUES (2, 'Fridge')")
    conn.commit()
    target = backup_database(backup_folder({}))
    conn.close()
    assert sqlite3.connect(target).execute("SELECT COUNT(*) FROM warehouses").fetchone()[0] == 2


def test_a_folder_from_the_settings_must_exist_and_a_backup_is_never_overwritten(db, tmp_path):
    with pytest.raises(ValidationError, match="does not exist"):
        backup_database(backup_folder({"backup_folder": str(tmp_path / "Dropbox" / "gone")}))
    folder = tmp_path / "Dropbox"
    folder.mkdir()
    when = datetime(2026, 12, 8, 18, 30, 5)
    first = backup_database(backup_folder({"backup_folder": f'"{folder}"'}), when)
    with pytest.raises(ValidationError, match="exists already"):
        backup_database(folder, when)
    later = backup_database(folder, datetime(2026, 12, 9, 8, 0, 0))
    assert [b["name"] for b in list_backups(folder)] == [later.name, first.name]   # newest first
    assert list_backups(tmp_path / "nowhere") == []
