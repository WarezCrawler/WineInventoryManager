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


# --- Restore (owner, 2026-12-08) ---

from winedb.backup import restore_backup  # noqa: E402


def warehouses(db):
    conn = sqlite3.connect(db)
    try:
        return [r[0] for r in conn.execute("SELECT warehouse_name FROM warehouses ORDER BY warehouse_id")]
    finally:
        conn.close()


def test_restore_makes_an_automatic_backup_first_and_brings_back_the_old_content(db):
    folder = backup_folder({})
    old = backup_database(folder, datetime(2026, 12, 1, 9, 0, 0))
    conn = connect(db)                                   # later work, and the program stays open
    conn.execute("INSERT INTO warehouses (warehouse_id, warehouse_name) VALUES (2, 'Later')")
    conn.commit()
    automatic = restore_backup(old, folder)
    conn.close()
    assert warehouses(db) == ["Kælder"]                  # the later work is gone
    assert automatic.name.endswith(" automatic before restore.db")
    assert warehouses(automatic) == ["Kælder", "Later"]  # but kept in the automatic backup
    kinds = {b["name"]: b["kind"] for b in list_backups(folder)}
    assert kinds == {old.name: "Manual", automatic.name: "Automatic, before restore"}


def test_restore_of_an_older_schema_is_upgraded(db, tmp_path):
    folder = backup_folder({})
    folder.mkdir()
    old = folder / "wine_inventory backup 2026-11-20 100000.db"
    connect(old, version=1).close()                      # a backup from version 1 (schema 1)
    restore_backup(old, folder)
    conn = connect(db)
    assert conn.execute("PRAGMA user_version").fetchone()[0] == 2
    conn.close()


def test_restore_refuses_and_changes_nothing(db, tmp_path):
    folder = backup_folder({})
    folder.mkdir()
    broken = folder / "wine_inventory backup 2026-11-21 100000.db"
    broken.write_bytes(b"not a database at all, not a database at all, not a database at all.")
    newer = folder / "wine_inventory backup 2026-11-22 100000.db"
    c = sqlite3.connect(newer)
    c.execute("PRAGMA user_version = 99")
    c.close()
    other = tmp_path / "elsewhere.db"
    other.write_bytes(b"")
    for path, reason in ((broken, "cannot be read"), (newer, "newer version"), (other, "is not a backup"),
                         (folder / "wine_inventory backup missing.db", "is not a backup")):
        with pytest.raises(ValidationError, match=reason):
            restore_backup(path, folder)
    assert warehouses(db) == ["Kælder"]
    assert not any(b["kind"].startswith("Automatic") for b in list_backups(folder))   # no backup made either
