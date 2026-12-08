# WineInventoryManager

A small, self-contained wine stock and invoicing app: Python plus a single SQLite file, no server. It replaces a Microsoft Access application that has been in use for over ten years.

**Status: version 1.0.0 released** (2026-11-28, [release notes](docs/Release_Notes.md)). It has the functions of the Access app: invoices with lines, the invoice PDF, stock changes and mass stock registration, master data (items with prices, customers, warehouses), and the one-time import from the Access file, checked against the source. It is delivered as a Windows program (`build.ps1`).

**Next version, 1.1.0 (on `develop`, not released yet):** the last Access functions (copy an invoice, the mailing list, the stock report, the customer list, the Excel export with its consistency check, the settings screen), database backup and restore, and changes from testing. See the [release notes](docs/Release_Notes.md). What comes next: [docs/Roadmap.md](docs/Roadmap.md); the list of functions: [docs/Functionality.md](docs/Functionality.md).

## Documentation

- [Release notes](docs/Release_Notes.md): what each version contains, and how to start using it with the Access data.
- [Functionality list](docs/Functionality.md): the main functions, what is done and what is planned.
- [Design and implementation plan](docs/Vinlager_Python_SQLite_Design.md): scope of v1 (main menu, stock changes, invoice input), data model, business rules taken from the Access code, screens, build steps and backlog.

## Principles

- **Self-contained:** one program and one SQLite file the app creates itself on first start.
- **Logic in Python, data in the database:** the database holds tables and identity keys only.
- **Data model kept 1:1 with Access in v1**, with English table and column names (mapping in `migrate/column_map.py`).

## Data stays out of this repository

This repository is public. The business data (customers, invoices, bank details) and the database file are never committed: `.gitignore` excludes database files, `*.csv` and `*.accdb`, and the CI check fails if such a file is tracked. Tests use synthetic data only.

## The program

Build it once (Windows, needs Python 3.10+ installed):

```
.\build.ps1
```

This creates `dist\WineInventoryManager\WineInventoryManager.exe`. Double-click it: the program opens in its own window, with the menu on the left and the open invoices on the right. The link **Tables** at the top shows the content of each table. Closing the window ends the program. The whole `dist\WineInventoryManager` folder is the program: copy or move it as a folder.

The **database is created on the first start** in a `data` folder next to the `.exe` (`data\wine_inventory.db`). **All user data is in that `data` folder**: the database, `settings.json` (the invoice texts, the PDF folder, the logo file, the colour of the heading bar and the backup folder), the logo (`.png` or `.svg`, named by `logo_file`), the database backups (`data\backups`, unless the setting `backup_folder` names another folder), the Excel exports (`data\exports`) and, when no PDF folder is set, the invoice PDFs (`data\invoices`). A copy of the `data` folder is a backup of all user data. A new build with `build.ps1` keeps the whole folder: it moves it out before the build and puts it back afterwards. Close the program before you build; the script refuses to build while it runs. The database stays there when you replace the program with a newer build, and a newer program upgrades it automatically (with a backup copy first). To back up the database, open **Advanced settings** and click **Back up the database now**; the program can stay open. The same screen restores a backup (see the [design doc, §6.7](docs/Vinlager_Python_SQLite_Design.md)). The **"Import from Access database"** button reads an Access file (`.accdb`) directly (no Access or driver needed), checks the result with an independent audit, and only then fills the empty database. It works once, into an empty database. Use a copy of the Access file; it is only read. The same import as a command: `python -m migrate.load_csv <csv_dir> <new.db>` (for an export that is already CSV).

For development, run from source instead: `python -m pip install -r requirements.txt`, then `python -m winedb` (`--mode browser` opens it in the browser instead of a window, `--mode server --port 8080` only serves). `WINE_DB_PATH` points the database elsewhere.

## Contributing

Work goes into `develop` through pull requests; `main` holds released versions only (see [docs/Branching_Strategy.md](docs/Branching_Strategy.md)). Both branches are protected, and the `test` check must pass. Before each pull request, run the tests and `build.ps1`.

```
python -m pip install -r requirements-test.txt
python -m pytest
```

The tests include click-through tests of the screens (`tests/test_ui.py`, NiceGUI's simulated user, no browser needed). The golden tests on the real data run only when `WINE_CSV_DIR` points to the Access CSV export.
