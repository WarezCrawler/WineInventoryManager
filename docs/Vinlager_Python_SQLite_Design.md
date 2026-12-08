# Vinlager – Python + SQLite: Design and Implementation Plan (v1)

This document describes how v1 of the new wine inventory app is built: the data model, the business rules taken from the Access app, the screens and the implementation steps. v1 replaces the Access app 1:1. Improvements to the data model come after v1 (§9).

The plan follows [access-analysis/Vinlager_Python_Rebuild_Plan.md](access-analysis/Vinlager_Python_Rebuild_Plan.md): a self-contained app, SQLite, all logic in Python, a one-time data import, and Access kept only as an archive. The database is **SQLite**, a single local file that the app creates itself. (An earlier draft of this document used MySQL by mistake.)

**Locations:**
- Project root: `A:\Development\WineInventoryManager` (this repo).
- Source: the decomposed Access app in `A:\Development\WineDB_py\WineDB_work`. It is read-only. All `export/...` and `scripts/...` paths in this document are relative to that folder.
- Source files used: `export/schema.txt`, `export/code/*.vba.txt`, `export/modules/*`, `export/queries_sql.txt`, `export/forms/*`, `export/csv/*`, `export/data_quality_report.txt` and `scripts/check_rabat.py`.

**Terms used in this document:**

| Term | Meaning |
|---|---|
| wine | One row in the `items` table. A few rows are products that are not wine; v1 keeps them as they are. |
| stock movement | One row in `stock_transactions`: a signed quantity that adds stock to a warehouse or removes it. |
| invoice line | One row in `invoice_lines`: a sale of one wine on one invoice. |
| on-hand stock | The quantity of a wine in a warehouse, calculated from stock movements and invoice lines (§5.3). |
| schema migration | A numbered `.sql` file in `winedb/migrations/` that creates or changes tables (§4.2). |
| Access import | The one-time load of the historical Access data into a new, empty database (§8 step 3). |

## 1. Scope

**In v1 (to build).** [Functionality.md](Functionality.md) shows which parts are built.
1. Main menu (replaces the Access form `fNavigation`).
2. Stock change screen (replaces `fVinlager_Change`).
3. Invoice screens: the invoice header (`fFaktura`) and the invoice lines (`fVinlager_Salg`), including closing an invoice.
4. Invoice preview on screen and invoice PDF (replaces the Access report `rFaktura`; moved into v1 by the owner, 2026-11-21).
5. Simple maintenance of the master data (wines with their prices, customers, warehouses) and reopening a closed invoice (moved into v1 by the owner, 2026-11-25; decision 18).

**Not in v1:** the backlog in §9. v1 does not improve the data model: it copies the tables and columns 1:1.

## 2. Principles

- **Self-contained:** the app is one Python program and one SQLite file. It needs no server, and nothing must be installed except Python packages. The database file is **not in git**; the app creates it on first start (§4.2).
- **The database holds data and identity keys only.** It has the tables, primary keys with `AUTOINCREMENT`, indexes, `NOT NULL` and column defaults exactly as in Access. It has no foreign keys, triggers, views or procedures.
- **All logic is in Python:** price, VAT and discount calculation, on-hand stock, defaults, validation and workflow.
- **No foreign keys in v1, on purpose.** Access enforced none, and the data has orphan rows: 4 invoices point to customer 0 (invoice ids 6, 54, 59 and 108). Foreign keys would stop the 1:1 load.
- **Plain SQL, no ORM.** The app uses Python's built-in `sqlite3` with parameterised queries.
- **Language: British English** for the UI, the program code and the database structure (table, column and index names). The data is never translated: values such as `Rød`, `Alm`, `Tilbud`, `Frankrig` and the warehouse names stay exactly as they are in Access. Access object names (`fNavigation`, `tVinlager`) appear in this document only as references to the source.
- **The UI is separate from the logic.** The UI only calls functions in `stock.py` and `invoices.py`, so the UI toolkit can be replaced without changes to the logic.

## 3. Stack decisions

| Concern | Choice | Note |
|---|---|---|
| Database | SQLite (single file), standard-library `sqlite3` | No server and no driver to install. |
| Text comparison | `COLLATE NOCASE` on the text columns that are compared or searched | As in Access, `alm` equals `Alm`. SQLite folds case for ASCII letters only, so `ø` and `Ø` are different inside SQL. Searches that need them to match are done in Python (`casefold`). |
| UI | **NiceGUI** (pure Python, runs in the browser or in its own window) | The table browser already uses it. **Open:** the alternative is PySide6 (native window, more code). Decide before step 5; steps 1–4 do not depend on the UI. |
| Configuration | Environment variable `WINE_DB_PATH` (optional); default `data/wine_inventory.db` next to the program. The folder of the database is the **data folder**, with all user data (decision 20). App settings are in `settings.json` in the data folder (decision 13 in §10); `WINE_SETTINGS_PATH` overrides its location. | No credentials and no `.env` file. |
| Tests | pytest | |

## 4. Data model (1:1 copy)

**Type mapping from Access to SQLite:**

| Access type | SQLite type | Note |
|---|---|---|
| AutoNumber | `INTEGER PRIMARY KEY AUTOINCREMENT` | Ids are never used again, and the Access import can insert the original ids. |
| Long, Integer | `INTEGER` | |
| Text, Memo | `TEXT` | The Access length limits are not enforced. |
| Yes/No | `INTEGER` 0/1 | |
| Date/Time | `TEXT` in ISO form `YYYY-MM-DD HH:MM:SS` | This is the exact format of the CSV export, and it sorts correctly. |
| Double, Single | `REAL` (8 bytes) | Exported values such as `120.7575` load unchanged. |

**Table and column names are in English:** snake_case, ASCII only, no reserved words. Tables have descriptive names such as `items`, `invoice_header` and `invoice_lines`. Only the names change. Data values (`Standard`, `Alm`, `Rød`, country names, settings keys such as `<fakt_adr>`) load as they are. §4.1 shows the full mapping with the Access names. The same mapping is in `migrate/column_map.py` (`TABLE_MAP` and `COLUMN_MAP`), which is the single source for the names. The table definitions are in `winedb/migrations/001_init.sql`, and a test checks that their tables and columns are equal to the mapping.

```sql
CREATE TABLE warehouses (
  warehouse_id INTEGER PRIMARY KEY AUTOINCREMENT,
  warehouse_name TEXT, comment TEXT);

CREATE TABLE customers (
  customer_id INTEGER PRIMARY KEY AUTOINCREMENT,
  customer_name TEXT NOT NULL COLLATE NOCASE, first_name TEXT, last_name TEXT,
  city TEXT, postal_code INTEGER DEFAULT 0, address TEXT, phone TEXT,
  is_hidden INTEGER DEFAULT 0, email TEXT, on_mailing_list INTEGER DEFAULT 0,
  comment TEXT);

CREATE TABLE items (
  item_id INTEGER PRIMARY KEY AUTOINCREMENT,
  item_code TEXT NOT NULL COLLATE NOCASE, name TEXT NOT NULL COLLATE NOCASE, vintage INTEGER NOT NULL,
  country TEXT, producer TEXT, region TEXT,
  item_type TEXT COLLATE NOCASE, bottle_size TEXT COLLATE NOCASE, drink_by_year INTEGER, mature_year INTEGER,
  is_discontinued INTEGER DEFAULT 0, is_private INTEGER DEFAULT 0, comment TEXT);
CREATE UNIQUE INDEX item_code ON items (item_code);

CREATE TABLE invoice_header (
  invoice_id INTEGER PRIMARY KEY AUTOINCREMENT,
  customer_id INTEGER DEFAULT 0, is_closed INTEGER DEFAULT 0, comment TEXT,
  warehouse_id INTEGER, invoice_date TEXT, hide_subtotals INTEGER DEFAULT 0, is_deleted INTEGER DEFAULT 0);
CREATE INDEX invoice_header_warehouse_id ON invoice_header (warehouse_id);

CREATE TABLE stock_transactions (
  stock_line_id INTEGER PRIMARY KEY AUTOINCREMENT,
  created_at TEXT, item_id INTEGER NOT NULL, quantity INTEGER DEFAULT 0, comment TEXT,
  warehouse_id INTEGER NOT NULL);
CREATE INDEX stock_transactions_warehouse_id ON stock_transactions (warehouse_id);

CREATE TABLE invoice_lines (
  sales_line_id INTEGER PRIMARY KEY AUTOINCREMENT,
  item_id INTEGER NOT NULL, created_at TEXT, quantity INTEGER DEFAULT 0, comment TEXT,
  invoice_id INTEGER NOT NULL, sales_price REAL DEFAULT 0, amount_ex_vat REAL DEFAULT 0,
  amount_incl_vat REAL DEFAULT 0, price_type TEXT COLLATE NOCASE, cost_price REAL DEFAULT 0,
  amount_cost REAL DEFAULT 0, vat_rate REAL DEFAULT 0, warehouse_id INTEGER NOT NULL,
  discount REAL NOT NULL DEFAULT 0);
CREATE INDEX invoice_lines_warehouse_id ON invoice_lines (warehouse_id);

CREATE TABLE prices_cost (
  cost_price_id INTEGER PRIMARY KEY AUTOINCREMENT, item_id INTEGER NOT NULL, price_type TEXT COLLATE NOCASE,
  cost_price REAL, test_delete INTEGER);

CREATE TABLE prices_sales (
  sales_price_id INTEGER PRIMARY KEY AUTOINCREMENT, item_id INTEGER NOT NULL, price_type TEXT COLLATE NOCASE,
  sales_price REAL, vat_rate REAL NOT NULL DEFAULT 0.25);
```

These statements are the content of the first schema migration, `001_init.sql` (§4.2).

### 4.1 Column mapping (Access → SQLite)

The machine-readable version is `migrate/column_map.py` (`COLUMN_MAP[table][old_name] = new_name`). It was checked against the CSV headers and `schema.txt`: it covers every column, and no column is missing. The CSV columns are in the same order as the mapping, so the Access import can rename each column by its header.

| Table (Access → new) | Access column | New column | Meaning |
|---|---|---|---|
| tLagre → `warehouses` | Lager_ID / LagerNavn / Kommentar | warehouse_id / warehouse_name / comment | warehouse |
| tKunder → `customers` | Kunde_ID | customer_id | |
| | Kundenavn / Fornavn / Efternavn | customer_name / first_name / last_name | |
| | By / Post_nr / Adresse / Tlf | city / postal_code / address / phone | |
| | Skjul | is_hidden | not shown in customer pickers |
| | Mailadr / Maillist | email / on_mailing_list | |
| | Kommentar | comment | |
| tVinliste → `items` | Vin_ID / Vin_UID | item_id / item_code | unique short code |
| | Vin_Navn / Vin_Årgang | name / vintage | |
| | Vin_Land / Vin_Hus / Vin_Område | country / producer / region | `Hus` = wine house |
| | Vin_Type / Vin_Str | item_type / bottle_size | |
| | Vin_Udløb / Vin_Moden | drink_by_year / mature_year | |
| | Udgået / Private | is_discontinued / is_private | |
| | Vin_Kommentar | comment | |
| tFaktura → `invoice_header` | Fakt_ID / Kunde_ID / Lager_ID | invoice_id / customer_id / warehouse_id | |
| | Lukket | is_closed | |
| | FakturaDato / Kommentar | invoice_date / comment | |
| | HideSubTotals / Delete | hide_subtotals / is_deleted | `Delete` is a soft delete |
| tVinlager → `stock_transactions` | VinLager_ID | stock_line_id | |
| | Date_Create / Vin_ID / Lager_ID | created_at / item_id / warehouse_id | |
| | Quantity / Kommentar | quantity / comment | quantity is signed |
| tVinlager_Salg → `invoice_lines` | Vin_SalgID / Fakt_ID | sales_line_id / invoice_id | |
| | Vin_ID / Lager_ID / Date_Create | item_id / warehouse_id / created_at | |
| | Quantity / Kommentar | quantity / comment | |
| | SalgsPris | sales_price | unit price, VAT included |
| | SamletPris | amount_ex_vat | |
| | SamletPris_mMoms | amount_incl_vat | |
| | CostPris / SamletCostPris | cost_price / amount_cost | |
| | Momssats / PrisType | vat_rate / price_type | |
| | Rabat | discount | amount off the line, VAT included |
| tPrisliste_Cost → `prices_cost` | Id / Vin_ID | cost_price_id / item_id | |
| | PrisType / CostPris | price_type / cost_price | |
| | test_slet | test_delete | not used, kept 1:1 |
| tPrisliste_Salg → `prices_sales` | Id / Vin_ID | sales_price_id / item_id | |
| | PrisType / SalgsPris / Momssats | price_type / sales_price / vat_rate | |
| tSettings → `settings.json` (not a table, see decision 13 in §10) | Setting | invoice_address / invoice_bank_details / invoice_payment_terms / invoice_pdf_folder | from `<fakt_adr>`, `<fakt_bank_opl>`, `<fakt_betaling_bet>`, `<fakt_savelocation>`. The Danish `Description` column is documentation and is not copied. The app adds `logo_file` (decision 20); Access had the logo inside the report. |

**Notes:**
- Two names need care: `stock_transactions` (Access `tVinlager`) holds the stock movements (`stock_line_id`), and `invoice_lines` (Access `tVinlager_Salg`) holds the invoice lines (`sales_line_id`).
- `USysApplicationLog` is **not** imported. It holds 3 rows from an Access data macro that failed in 2013, and it is an Access system table.
- In Access, `created_at` has the default `Now()`. In the new app, Python sets it on every insert, because all logic stays in Python.
- `prices_cost.test_delete` is empty in all rows. It is kept only for the 1:1 copy.
- The Access setting `Required` becomes `NOT NULL`. The Access setting `Allow zero length` (empty text) has no SQLite equivalent and is not enforced.

### 4.2 First start: the app creates its own database

**Location:** the path in `WINE_DB_PATH`, or by default `data/wine_inventory.db` next to the program. The `data/` folder and all `*.db` and `*.sqlite*` files are in `.gitignore`.

**On every start,** `winedb.db.connect()` does these steps:
1. If the file does not exist, it creates the folder and the file. Then it applies every schema migration in `winedb/migrations/` in order (`001_init.sql` is §4). So the first start from a fresh clone gives an empty app that works.
2. If the file exists, it reads `PRAGMA user_version` and applies only the newer schema migrations, each in its own transaction. Before it upgrades a database that has rows, it copies the file to `<name>.bak-<timestamp>`.
3. If `user_version` is higher than the newest schema migration the program knows, the program is older than the database. It stops with a clear message and changes nothing.

After each schema migration, `connect()` sets `user_version` to the number of that migration. A schema change is one new numbered `.sql` file; a change to the logic needs no schema migration. This is also how the database gets patched, so nobody ever copies it by hand.

The empty database has no wines, customers or warehouses. The Access import (§8 step 3) loads the historical data into a new file, which it creates through the same `connect()`. It refuses to load into a database that already has rows.

**Connection settings:** the `sqlite3.Row` row factory. There are no foreign keys, so none are enforced. Only **one program instance at a time** may open the file, and the file must be on a local disk, not in a shared or synced folder.

## 5. Business logic from the Access code

All business logic is in Python; the database has none. Every rule below comes from the VBA code or the Access queries. None of it is guessed.

### 5.1 Line amounts (`fVinlager_Salg.CalcFullPrice`)
```
amount_incl_vat = round(sales_price * quantity - discount, 2)     # VAT included
amount_ex_vat   = round(amount_incl_vat / (1 + vat_rate), 2)     # VAT excluded
amount_cost     = round(cost_price * quantity, 2)
```
`sales_price` is the unit price with VAT included. `discount` is an amount off the whole line, also with VAT included. A NULL value counts as 0, as with the VBA function `Nz`. **Verified: these formulas give the stored values for all 665 historical invoice lines, with 0 mismatches** (`scripts/check_rabat.py`).

### 5.2 Prices on an invoice line
- **Default cost price** (`GetCostPrisStandard`): the `cost_price` of the first `prices_cost` row for the wine with `price_type = 'Standard'`. "First" means the lowest `cost_price_id`. If there is no such row, the default is `0`. The user can also pick another cost row for the wine, or type a value.
- **Sales price:** the user picks one of the wine's `prices_sales` rows. This copies `sales_price`, `vat_rate` and `price_type` onto the invoice line. If the user types a price instead, the app sets `price_type = ''` (no price list row is selected) and keeps `vat_rate`.
- The invoice line stores a **copy** of the price, the VAT rate and the cost. Later changes to the price lists never change existing invoice lines.

### 5.3 On-hand stock (`TotalVinQ`, view `uVinlager`)
`on_hand(item_id, warehouse_id) = SUM(stock_transactions.quantity) − SUM(invoice_lines.quantity)`, over all rows for that wine and warehouse.

A stock movement with a negative quantity removes or corrects stock; 341 of the 863 stock movements are negative. Python calculates on-hand stock with two `SUM` queries, in `stock.on_hand()`, which is the only place that knows the formula.

**Difference from Access:** the calculation leaves out the invoice lines of soft-deleted invoices (`is_deleted = 1`), because calculations must leave out flagged invoices. Access counted them (`TotalVinQ` sums `uVinlager`, which does not filter on `Delete`). In the January 2015 export, the one soft-deleted invoice (149) has no lines, so the results are the same. Lines whose invoice row does not exist still count, as in Access. Access never stopped a sale or removal that made stock negative, so v1 does not either.

### 5.4 Invoice rules
- **Open invoice:** an invoice with `is_closed = 0`. Invoice lines can be added or changed only on open invoices. (The Access line form uses the query `qVinlager_Salg`, which filters on `is_closed <> True`.) To close an invoice, the app sets `invoice_header.is_closed = 1`. To reopen it, the app sets `is_closed = 0` (step 10, the button "Reopen invoice" on the Invoice screen, §6.3).
- **Defaults for a new invoice line:**
  - `invoice_id`: the selected invoice.
  - `warehouse_id`: the invoice's `warehouse_id` (`GetDefaultLagerID`). This column is `NOT NULL` on invoice lines, so if the invoice has no warehouse, the user must pick one. 3 invoices have no warehouse.
  - `created_at`: now.
  - `quantity` and `discount`: 0.
- **Invoice header fields:**
  - `customer_id`, set with a customer picker. The picker lists customers with `is_hidden = 0` in name order, and has a "contains" search on the name.
  - The default warehouse (`warehouse_id`), `invoice_date`, `comment`, `hide_subtotals`, `is_closed` and `is_deleted`.
  - The customer's address, postal code, city and phone are shown read-only.
- **Delete flag (`is_deleted`):** this is a soft delete; no row is removed. When the user sets the flag, the app shows the Access warning *"Be aware that this invoice will be suppressed, and must have zero quantity and amounts"* (the original text is kept). The exports (`uVinlager_Excel`) leave out flagged invoices.
- **Invoice number:** the invoice number is the `invoice_id` (auto-increment). Python reads the new id from the insert (`lastrowid`), which is always exact. The Access code used `DMax`, which could return the invoice number of another user.

### 5.5 Stock change rules (`fVinlager_Change`)
A stock change inserts one stock movement into `stock_transactions` with these fields: `item_id`, `warehouse_id`, `quantity` (signed: a positive value adds stock, a negative value removes it), `comment` and `created_at` (default now).

For the selected wine and warehouse, the screen shows the wine's name, vintage, producer, country, bottle size, type and the on-hand stock (`TotalVinQ`). The screen cannot delete existing stock movements; Access also did not allow it.

## 6. Screens

**Layout of every screen (owner, 2026-11-25):** the buttons (Save and the others) are at the top, the problem messages directly below them, then the form, and the list at the bottom. A screen with a form and a list (invoice lines, stock change, master data) therefore shows the form first.

**Names on the screens (owner, 2026-12-08):** the screens call the products **items**, not wines, because the stock also holds products that are not wine (wine boxes, tastings). For example, the menu button is "Item list" and the column is "Item code". The data, the Danish invoice PDF and the program name do not change. This document still says "wine" where it describes Access or the data.

**Columns of the lists (owner, 2026-11-28):** the lists (open invoices, invoice lines, items, customers, warehouses, closed invoices, the stock movements and the reports of §6.7) have a **Columns** button in their top bar that shows or hides columns. The first column (the number of the row) is always shown. The choice is remembered per list in `columns.json` in the data folder; the file holds the hidden columns, so a column that a later version adds is shown.

**Tabs (owner, 2026-12-08):** the program window works like a browser with tabs, so more than one screen can be open at the same time. The tab bar is the page `/` (`winedb/ui/tabs.py`). The first tab is the main menu (`/menu`); it cannot be closed. Each button of the main menu, each edit icon of a list (customer list, stock report) and the button **Open invoice** of the closed invoices opens its screen in a new tab. If a tab already shows that screen, the program shows that tab instead of a second copy. A move inside a screen (for example from an invoice to its lines) stays in its tab, and the tab takes the title of the new screen. **Back** and **Cancel** close the tab and show the tab that opened it; the **×** on a tab and a middle click also close it. In a tab, a link in the heading bar opens its screen in a tab; **Main menu** shows the menu tab. Each tab keeps its screen loaded, with its filter, choices and selection. When a tab is shown again, a screen with a list reads its data again (`tabs.on_activated()`), so it shows the changes made in other tabs: the open invoices of the menu, the master data lists, the closed invoices, the stock report, the customer list and the stock change. After a restore of the database (§6.7) all tabs close and the program starts again with the menu. Each tab is a frame with its own page; outside the tab bar (in a browser on another address, and in the tests) the same buttons move to the page instead.

**Copy and paste (owner, 2026-12-08):** the program window allows text selection, so the user can select any text or table cell and copy it with Ctrl+C. (pywebview blocks text selection by default; `app.py` sets `text_select`.) Each list also has a **Copy** button next to **Columns**. It copies the rows that pass the filter, with the shown columns and a heading row, separated by tabs, so that they paste into Excel as cells. Numbers use the decimal separator of Windows, so Excel reads them as numbers. The rows keep the order in which the list was loaded, not a sort order that the user clicked. The text is made by `clipboard_text.rows_as_text()`.

### 6.1 Main menu (from `fNavigation`)
The title is "Wine Inventory Manager". **On the left is the menu**, in five groups (owner, 2026-11-26): **Invoice** (Invoice, Open invoice lines, Generate invoice, Reopen closed invoice), **Stock** (Stock change, Mass stock registration), **Prices** (Sales price list, Cost price list), **Master data maintenance** (Item list, Maintain customers, Warehouses) and **Reports** (Customer list, Stock report, Export mailing list, Excel export, Advanced settings; all built in version 1.x), then Quit. **On the right is the list of open invoices** (`is_closed <> 1`), newest first, with the invoice number, customer number and customer name, and an overview of the lines: **Bottles** (the total quantity; a return counts as minus), **Items** (the number of different items) and **Total excl. VAT**. Cancelled lines are left out, as in the invoice totals. A filter field above the list filters it while the user types, as on the list of closed invoices. All text in the app is British English, so the buttons have English captions; the table shows the Access caption for reference:

| Button | Access caption | In v1 |
|---|---|---|
| Open invoice lines (opens the invoice lines of the selected invoice) | Åben Faktura | **yes** |
| Invoice (opens the header of the selected invoice; if no invoice is selected, a new one) | Åben faktura egenskaber | **yes** |
| Stock change (new entry) | Open Vinlager tilgange/afgange | **yes** |
| Mass stock registration (§6.2.1) | Import vinlager tilgange/afgange | **yes** |
| Generate invoice (preview and PDF, step 9) | Generer Faktura | **yes** (done in step 9; it opens the preview of the selected invoice) |
| Maintain customers, Reopen closed invoice, Item list, Sales price list, Cost price list, Warehouses (§6.6) | Vedligehold Kundedata, Gen­åben lukkede faktura, Vinliste, Prisliste Salg, Prisliste Cost, Open Lager Stamdata | **yes** (step 10; the two price lists open the item screen) |
| Customer list, Stock report | List Kunder, Vis lagerrapport | the report screens (version 1.x, on screen only, §6.7) |
| Excel export | (Excel export of the query uVinlager_Excel) | the export with the consistency check (version 1.x, §6.7) |
| Advanced settings | Show advanced settings | the settings screen with the database backup (version 1.x, §6.7) |
| Export mailing list | Mail Liste Export | the mailing list screen (version 1.x, §6.7) |
| Quit | Quit | yes |

In Access, the open-invoice list uses an **inner join to the customers**, so the 4 draft invoices with customer `0` do not show. The new app uses a **left join** (the default of decision 2 in §10) and shows "(no customer)", so the user can finish or delete these drafts.

Two more details of the list:
- A soft-deleted invoice that is not closed stays in the list, marked in the column "Deleted", so that the user can find it and remove the flag.
- The logo is not in the public repo. The setting `logo_file` names it: a `.png` or `.svg` file, in the data folder (a name alone) or anywhere (a full path). The app shows it in the header and prints it at the top of the invoice PDF; without it, there is no logo. The logo of the Access invoice is in the old Excel invoice template (`Faktura Template 2012.xlsm`, picture `image1.jpeg`, 828 x 134 pixels). `.gitignore` keeps `logo.png` and `logo.svg` out of git.

### 6.2 Stock change screen
The user fills in the fields in this order:
1. Item: search by the start of the `item_code` (as on the invoice lines screen) or by name. The list shows the name, vintage, type and bottle size.
2. Warehouse.
3. Signed quantity.
4. Comment.
5. Date (default now).

These are the fields of the Access form; version 1 adds none (decision 14 in §10). The item picker starts each row with the item code (`item_code`, Access `Vin_UID`), for example "SAbSe_RA09 – Seleccion Personal 2009 (Rød, Alm)". The picker does not show the word "Code" (owner, 2026-12-08); the picker of the invoice lines (§6.4) does the same. It lists the wines that Access listed, with one difference (owner decision, 2026-11-21): a discontinued wine whose stock over all warehouses is 0 is hidden. A discontinued wine with stock (also negative stock) stays, marked "(discontinued)", after the active wines, so that its stock can still be corrected. The rule is `stock.wines_for_stock_change()`. Mass registration (§6.2.1) accepts every wine.

Then the user clicks **Save** or **Cancel**. While the user types, the screen shows the on-hand stock now and after the change. Below the fields, it shows **all movements** of the selected item in the selected warehouse, newest first, 20 to a page (owner, 2026-12-08; before, the 20 latest stock movements only). The list has the stock changes and the sales on invoices (an invoice line, with a negative quantity and its invoice number), the same rows as the on-hand formula (§5.3): lines of deleted invoices and cancelled lines are left out. The column **Stock after** is the running total, the stock after each row, counted from the oldest row, so the newest row shows the on-hand stock. A row without a date counts as the oldest; a sale without a line date has the date of its invoice. The data function is `stock.movement_history()`.

**Open from the stock report (owner, 2026-12-08):** the edit icon of a row of the stock report (§6.7) opens `/stock-change?wine_id=<item>&warehouse_id=<warehouse>` in a new tab, with the item and the warehouse already chosen. For an item without any stock movement, only the item is chosen. **Cancel** closes the tab and shows the stock report again, which reads its data again.

#### 6.2.1 Mass stock registration

In Access, the button "Import vinlager tilgange/afgange" opened the query `qVinlager_Change_Import` as an editable grid: `SELECT Lager_ID, Vin_ID, Quantity, Kommentar FROM tVinlager WHERE Date_Create > Now()`. The filter makes the grid open empty (no row has a future date), and the user pastes many stock changes at once, usually from Excel. Each new row gets the date from the table default `Now()`. So it is a mass registration, not a file import.

The new screen does the same, with the same table and fields. It is an editable **grid**, as the Access datasheet was:
1. **Columns:** line, warehouse, wine, quantity, comment, and a read-only check column that shows the result of each row after a check: "OK" or its problems. The warehouse and wine cells hold the id or code, and show the name next to it ("1 – Vinotrentino", "SAbSe_RA09 – Seleccion Personal 2009").
   **Lists in the cells:** in a warehouse cell, double-click, Enter or F2 opens a dropdown list, and typing a character opens the normal text editor. A wine cell is a text box with **suggestions while the user types**: the browser filters the wines on any part of the code or the name (an HTML datalist; AG Grid's own searchable list is an Enterprise feature). The value is the typed or picked code, or a typed id. The wine suggestions are the list of the stock change screen (discontinued wines without stock are hidden).
2. **Paste from Excel:** the user selects a cell and pastes (Ctrl+V). The copied cells fill the grid from that cell down and to the right, and the grid grows when it needs more rows. A heading row is skipped when the paste starts in the warehouse column. Cells after the comment column are left out, and the screen says how many. The user can also type in the cells. As in an Access datasheet, the last row is always a new, empty row: the grid starts with only that row, grows by exactly the rows that are pasted, and gets the next new row as soon as the user types into the new row. Empty rows are ignored.
   AG Grid's own paste of many cells is an Enterprise feature, so the page catches the paste in the browser: text with a tab or a line break goes to the server with the row and column of the selected cell (`stock_mass.PASTE_JS`).
3. **Wine:** the wine id (as in Access) or the wine code. A whole number that is a wine id gives that wine. Other text is looked up as a code, with upper and lower case the same. A number that is the id of one wine and the code of another wine is refused as ambiguous.
4. **Check** fills in the result columns of every row.
5. **Save all** is possible only after a check without problems, and only while no cell has changed since. It saves **all rows or none**, in one transaction. All rows get the same date: now. After the save, the grid is empty again.

The data functions are `mass_entry.paste_into()`, `mass_entry.check_rows()` and `stock.add_movements()`.

### 6.3 Invoice header screen
The screen is at `/invoice/new` and `/invoice/<number>`; the main menu button "Invoice" opens the selected invoice, or a new one. The fields are those in §5.4:
- **Customer:** a picker with the customers that are not hidden, sorted by name; typing searches the name (Access: the combo box and the "contains" search). The customer's address, postal code, city and phone are shown read-only. A new invoice must have a customer; the Access default of customer `0` is not offered. An old draft with customer 0 shows "(no customer)" and can still be changed in other fields.
- **Default warehouse** (optional, as in Access), **invoice date** (a calendar; today for a new invoice, decision 3; stored as `YYYY-MM-DD 00:00:00` like Access), **comment**, **hide subtotals**.
- **Delete:** the soft-delete flag. Setting it shows the Access warning in English: "Be aware that this invoice will be suppressed, and must have zero quantity and amounts!"

Buttons: **Save** (saves only the changed fields), **Close invoice** (asks first, saves open changes, then sets `is_closed = 1` and nothing else, decision 8), **Open lines** (step 8), **Reopen invoice** (asks first, then sets `is_closed = 0` and nothing else, the reverse of Close; step 10). Close and Reopen share one place: an open invoice shows only Close invoice, a closed one only Reopen invoice, **Back**. **Copy invoice** (version 1.x; also on a closed invoice) asks for a customer (the same customer by default) and makes a new, open invoice dated today with the warehouse, "hide subtotals" and lines of this invoice; the lines keep their prices, and cancelled lines are not copied (`invoices.copy_invoice()`, §9). A closed invoice opens read-only. The data functions are `invoices.create_header()`, `update_header()`, `set_deleted()`, `close()` and `reopen()`; only `set_deleted()`, `close()` and `reopen()` change the status of an invoice.

### 6.4 Invoice lines screen
The screen is at `/invoice/<number>/lines`. The main menu button "Open invoice lines" and the button "Open lines" on the invoice header screen open it. As the Access split form, it has a grid of the lines and, below it, an entry panel for one line:
- **Top:** invoice number, customer and invoice date. A closed invoice shows its lines read-only.
- **Grid:** the lines of the invoice in the order they were entered, with line number, wine, warehouse, quantity, unit price, discount, price type, VAT, the amounts without and with VAT, and the status ("Cancelled"). Click a line to edit it.
- **Below the grid:** the invoice totals without VAT and with VAT. Cancelled lines are left out.
- **Entry panel** (layout, owner 2026-11-28): row 1 wine, warehouse, quantity; row 2 pick a sales price, unit price, VAT %; row 3 pick a cost price, unit cost price, discount; row 4 comment. A picker sits left of the value it fills in.
  - **Wine:** a searchable picker (code or name). First the wines that are neither discontinued nor private, sorted by name and vintage (the Access picker); then the others, marked, because the Access code search also found them. Picking a wine sets the default cost price (§5.2).
  - **Warehouse:** the invoice's warehouse by default (`GetDefaultLagerID`); the on-hand stock in that warehouse is shown.
  - **Quantity** (negative for a return), **comment**.
  - **Sales price:** pick a row of the wine's sales price list (copies price, VAT rate and price type), or type a price (the price type becomes empty, the VAT rate stays).
  - **VAT %**, **discount** (an amount off the line, with VAT), **cost price** (pick a row of the cost price list, or type it).
  - The line amounts update while the user types, with the formula of §5.1.
- **Buttons:** Save line, New line, Undo, **Cancel line** (decision 16; replaces the Access "Delete" button, which deleted the row), Close invoice, **Open invoice** (back to the invoice header, also on a closed invoice).

The data functions are `invoices.save_line()` (the only function that writes a line; it calculates the amounts), `cancel_line()`, `lines()`, `totals()`, `sales_prices()`, `cost_prices()`, `wines_for_sale()` and `logic.default_cost()`.

### 6.5 Invoice preview and PDF
The screen is at `/invoice/<number>/preview`. The main menu button "Generate invoice" (Access "Generer Faktura") and the link "Invoice preview" on the invoice lines screen open it. It replaces the Access report `rFaktura` and its button "Create PDF".
- **Preview** (in English, as the rest of the program): the invoice number and date, the customer number, name and address, the lines grouped by wine house, the total quantity, the adjustment (the sum of the discounts), the totals with and without VAT, the VAT, the invoice comment and the three texts from `settings.json`. With "Hide subtotals", the unit prices and line totals are not shown.
- **Create PDF:** makes the PDF with ReportLab in the layout of `rFaktura` (A4, the positions from `rFaktura.spec.json`, Calibri when Windows has it), saves it in the folder `invoice_pdf_folder` and opens it in the default viewer. The file name is the Access name: `F<invoice>_<customer initials><customer number>_<invoice date DD-MM-YYYY>.pdf`, with today's date if the invoice has no date. If the file exists, the program asks before it replaces it (decision 12). If the folder is not set or does not exist, the program shows a message and makes no file.
- **What the PDF shows:** the content of `rFaktura`, with the Danish labels (decision 17). For each line: the quantity, "name - type", the vintage, the unit price, and the line amount before the discount (`amount_incl_vat + discount`, as in Access). Below the lines: "stk i alt", "Evt. Justering" (minus the sum of the discounts; not shown when it is 0), "Samlet pris" (the sum of `amount_incl_vat`), "Heraf moms", "Pris uden moms" (the sum of `amount_ex_vat`) and the invoice comment. Each page has the three texts at the foot. "Hide subtotals" removes the unit prices and the line amounts. Cancelled lines (decision 16) are never printed.
- **Order:** the wine houses from A to Z (case is ignored; æ, ø and å come after z). In a house, the lines are in the order they were entered. Access had no order in a house, so its order looked random.

The functions are `invoice_print.invoice_document()` (the content, used by the preview and by the PDF), `pdf_file_name()`, `pdf_path()` and `write_pdf()`.

### 6.6 Master data screens and closed invoices (step 10)
Simple maintenance of the master data, so that the app works on its own (owner, 2026-11-25, decision 18). A dedicated master data module comes later (version 2). Each screen has a list with a filter and an edit panel with **Save**, **New**, **Undo** and, where Access had one, **Delete**. A problem is shown in red at the field, in the line above the buttons and in a pop-up. The checks are on write only: a new row checks every field; a changed row checks only the changed fields, so an old row that breaks a rule can still be edited.

| Screen | Replaces | Fields | Delete (as in Access) |
|---|---|---|---|
| Items (`/wines`) | `fVinliste_Vedligehold` | in rows (owner, 2026-11-28): code (unique, case ignored), name, producer; vintage (required), mature year, drink-by year; country, region; type, bottle size; comment (multi-line). **Private** is a button in the button row that switches it on and off; Save stores it | **Delete (discontinue)** sets `is_discontinued`, the Access "Udgået"; **Restore** removes it. The list hides discontinued items unless "Show discontinued items" is ticked, as the Access form did. |
| Sales prices, cost prices (on the wine screen, for the selected wine) | `fPrisliste_Salg`, `fPrisliste_Cost` | price type, price incl. VAT, VAT % (default 25); price type (default "Standard"), cost price | **Delete** removes the row, after a question (decision 19). |
| Customers (`/customers`) | `fKunder` | name (required), first name, last name, address, postal code (whole number), city, phone, email, mailing list, comment | **Delete (hide)** sets `is_hidden`, the Access "Skjul kunde"; **Show again** removes it. Hidden customers are not in the list (unless "Show hidden customers" is ticked) or in the invoice picker. The edit icon of the customer list (§6.7) opens `/customers?customer=<number>` in a new tab, with that customer in the form. |
| Warehouses (`/warehouses`) | `fLagre` | name (required), comment | None: Access did not allow it. |

Producer, country, region, type, bottle size and price type are free text that suggests the values in the data while the user types. The Access value lists (for example `Alm;Halv;Magnum;Db. Mgm;50 cl.`) are data values, so they are not written into the program; the data also has `MGM` and `DMGM`.

**Closed invoices** (`/invoices/closed`, the main menu button "Reopen closed invoice"; replaces the list of `fFaktura_genåben`): the closed invoices, newest first. The user picks one and opens its Invoice screen, which has the button **Reopen invoice** (§6.3).

The data functions are in `winedb/masterdata.py` (`save_wine()`, `set_wine_discontinued()`, `save_sales_price()`, `save_cost_price()`, `delete_sales_price()`, `delete_cost_price()`, `save_customer()`, `set_customer_hidden()`, `save_warehouse()`, `suggestions()`), and `invoices.reopen()` and `closed_invoices()`. The screens are built by `winedb/ui/forms.py` from a description of their fields (`winedb/ui/master_screens.py`).

### 6.7 Reports, Excel export and settings (version 1.x)

These screens replace the last Access functions (§9). They are in the menu group **Reports**. The reports are shown on screen only, without a PDF (owner, 2026-12-08).

| Screen | Replaces | Content |
|---|---|---|
| Customer list (`/customer-list`) | `rKundeListe` | The customers that are not hidden, by name and postal code, with address, phone, email and mailing list. The **edit icon** at the start of a row opens the customer card in a new tab (§6.6). |
| Stock report (`/stock-report`) | `rVinliste` (query `qVinliste`) | The stock of each item in each warehouse, by warehouse, type, name and vintage. The total of each warehouse is at the top. A warehouse picker and a filter field narrow the list. By default the report shows only a stock other than 0, as Access did (negative stock is shown). A stock other than 0 is always shown, also for a discontinued item, with "Yes" in the column Discontinued (owner, 2026-12-08; Access left out discontinued items, so their stock was not in the report). The button **Show stock 0** also shows the lines with stock 0 and the items without any stock movement (as "(no stock movements)", at the end), for items that are not discontinued only; **Hide stock 0** removes them again. The totals do not change. The **edit icon** opens a stock change for that item and warehouse in a new tab (§6.2); when the report tab is shown again, it shows the new stock. The stock is the stock of the app, so lines of deleted invoices do not count. |
| Mailing list (`/mailing-list`) | `fKunder_Mailliste` | The addresses of the customers that are on the mailing list, are not hidden and have an email address, separated by "; ", for the Bcc field of an email. **Copy addresses** copies them. Each address is listed once and trimmed. The user can tick customers in the list below: then the addresses and the copy contain only the ticked customers. **Clear the selection** goes back to all customers. |
| Excel export (`/excel-export`) | query `uVinlager_Excel` and the query "Consistency Check" | **Create Excel file** writes an `.xlsx` file to `data\exports` (the date and time are in the name) and opens it. It has one row per stock movement and per invoice line, with its number; Access grouped equal rows of the same day. A sale has a negative quantity, as in Access. Lines of deleted invoices and cancelled lines are left out. Below, the **consistency check** compares the export with the tables: the number of rows, the total stock and the sales excl. VAT. |
| Advanced settings (`/settings`) | `fSettings` | The database backup (below) and the settings of `settings.json`: the three invoice texts, the PDF folder, the logo file, the colour of the heading bar and the backup folder. **Save** checks only the changed values: a folder must exist, the logo must be an existing `.png` or `.svg` file, the colour must be `#RRGGBB` or `#RGB`. An empty value is allowed and means the standard behaviour. |

**Database backup (owner, 2026-12-08).** **Back up the database now** copies the database with the SQLite backup function. That gives a consistent copy also while the program is open. The program then checks the copy (`PRAGMA integrity_check`) and removes it if the check fails. The name holds the date and time, for example `wine_inventory backup 2026-12-08 183005.db`, so a backup never replaces another file. The backups go to the folder in the setting `backup_folder`; if it is empty, they go to `data\backups`. A folder outside the program folder, for example in Dropbox, also protects against the loss of the disk. The screen lists the backups, newest first, with their kind: "Manual", or "Automatic, before restore".

**Restore a backup (owner, 2026-12-08).** The restore replaces all data in the database with the data of the backup. Everything entered after the backup is lost, so the program asks twice and makes a backup first:
1. Select a backup in the list.
2. Click **Restore selected backup**. A warning names the backup and its date.
3. Type `restore` in the text box. The **Restore** button works only after this word.
4. Click **Restore**.

The program then makes an automatic backup of the current database (its name ends with "automatic before restore"), so a restore can be undone with another restore. It copies the backup into the database with the SQLite backup function, so the program can stay open. A backup from an older version of the program is upgraded at once, as at every start; the upgrade keeps a copy of the file as it was. The program checks the restored database and opens the main menu, so that every screen loads the restored data. The program refuses a damaged file, a file that is not in the backup list, and a backup from a newer version of the program (a schema version that it does not know); then nothing changes and no automatic backup is made.

The data functions are in `winedb/reports.py` (`stock_report()`, `stock_totals()`, `customer_list()`, `export_rows()`, `write_xlsx()`, `consistency_check()`), `winedb/backup.py` (`backup_database()`, `list_backups()`, `restore_backup()`), `masterdata.mailing_list()` and `mailing_addresses()`, and `settings.update_settings()`.

## 7. Code layout

```
WineInventoryManager/   # project root
  docs/                # this document
  data/                # SQLite file, created on first start, git-ignored
  winedb/
    config.py        # database path (WINE_DB_PATH or default)
    db.py            # connect() = create-if-missing + schema migrations (§4.2). A transaction() helper comes
                     #   with the first write function (step 4 or later); it is not built yet
    settings.py      # settings.json in the data folder (decisions 13 and 20), logo_path(), move_old_files()
    migrations/      # 001_init.sql (§4), then 002_..., numbered
    logic.py         # pure functions without database access: line_amounts(), default_cost()
    stock.py         # on_hand(), add_movement(), movement_history()
    invoices.py      # open_invoices(), get/save_header(), lines(), save_line(), close()
    invoice_print.py # the invoice document and its PDF (ReportLab): invoice_document(), write_pdf()
    masterdata.py    # items, prices, customers, warehouses: read, save, the Access "delete" (step 10), mailing list
    reports.py       # stock report, customer list, Excel export and consistency check (version 1.x)
    backup.py        # database backup and restore (version 1.x)
    clipboard_text.py # the text of the Copy button of the lists (tab-separated rows for Excel)
    browse.py        # read-only table content for the table browser (no UI imports)
    ui/              # the whole front-end, and the only place that imports NiceGUI/pywebview:
                     #   app.py (table browser, import dialog), menu, stock_change, stock_mass, invoice_header,
                     #   invoice_lines, invoice_preview, master_screens and closed_invoices (step 10), mailing_list, reports
                     #   and settings_screen (version 1.x), columns.py (the Columns and Copy buttons), forms.py (the shared
                     #   master data screen) and labels.py (user-friendly column names). tests/test_architecture.py
                     #   fails if any other code imports the UI libraries or if the back-end imports winedb.ui
  migrate/
    column_map.py    # Access -> English table and column names (§4.1)
    load_csv.py      # Access import: CSV -> SQLite; verify.py then compares the result with the source
  tests/
```

## 8. Implementation steps

Do the steps in order. Each step has a check; the step is complete when the check passes.

1. **Skeleton.** **Done.** Repo, venv, `pytest`, NiceGUI, and `config.py` with the database path.
   *Check:* `pytest` runs, and no database exists yet.
2. **Schema and first start (§4.2).** **Done.** `001_init.sql` from §4, and `db.connect()`, which creates a missing database and handles `user_version`.
   *Check:* after you delete `data/` and start the app, the file exists with all 8 tables and `user_version = 1`. A second start changes nothing. A database with `user_version = 99` is refused. The column names are equal to `COLUMN_MAP`, and the types and nullability match `schema.txt`.
3. **Access import and check against the source (`migrate/load_csv.py`, `migrate/verify.py`).** **Done.** The import reads the 9 CSV files (UTF-8 with BOM) from `export/csv/`. The "Import from Access database" button in the app reads the `.accdb` file directly instead, and gets the same data. The import does these steps:
   - It renames each header with `COLUMN_MAP` (§4.1). It fails if a CSV file has a column that the map does not know, or if the map has a column that the CSV file does not have.
   - It converts the booleans `True`/`False` to 1/0.
   - It stores an empty cell as `NULL`. The CSV format cannot show the difference between an empty text and NULL, so text fields lose that difference.
   - It inserts the rows with their original ids, so all keys stay the same. `AUTOINCREMENT` continues after the highest id (SQLite keeps it in `sqlite_sequence`; a test insert checks it).
   - It creates the target database through `connect()` and refuses a target that has rows. To run the import again, delete the target file first.

   *Check:* the row counts are 143 / 176 / 3 / 240 / 442 / 4 / 863 / 665 / 228. The sum of `amount_ex_vat` is 326,572.40. The highest `invoice_id` is 150. There are 129 closed and 14 open invoices, and 341 stock movements with a negative quantity.
4. **Logic and golden test.** **Done.** `logic.line_amounts()` (§5.1) and `stock.on_hand()` (§5.3). The golden tests are in `tests/test_golden.py`; they run only when `WINE_CSV_DIR` points to the CSV export.
   *Check:* pytest calculates all 665 invoice lines again from the database and gets the stored totals, with 0 mismatches. The on-hand stock for all 283 combinations of wine and warehouse matches the calculation from the CSV files. 15 of them are negative, as in the data quality report.
5. **UI shell and main menu.** **Done.** The main menu is `winedb/ui/menu.py`, and the table browser moved to `/tables`. The buttons for steps 6–8 show a message until those screens exist. The NiceGUI app, the main menu with the list of open invoices and the buttons (§6.1), and the disabled backlog buttons.
   *Check:* the list shows the 14 open invoices (10 if the inner join is kept).
6. **Stock change screen** (§6.2). **Done.**
   *Check:* a stock change of +6 and then one of −2 change the on-hand stock by +4. They write two rows to `stock_transactions` with the correct `created_at`.
7. **Invoice header screen** (§5.4, §6.3). **Done.**
   *Check:* create an invoice, change it, set the delete flag and close it. The row in `invoice_header` is the same as Access would store it.
8. **Invoice lines screen** (§5.2, §6.4). **Done.** The golden test enters every historical line again through `save_line()`: 660 lines give the stored amounts with 0 mismatches (38 with a discount, 146 with 0 % VAT, 10 with a negative quantity); 5 old lines cannot be entered under the new rules (quantity 0 or empty, warehouse 0).
   *Check:* enter three historical invoices again: one with a `discount`, one with 0% VAT and one with a negative quantity. The new invoice lines have the same values as the stored ones. Closed invoices are read-only.
9. **Invoice preview and PDF** (decision 12 in §10, replaces `rFaktura`; §6.5). **Done.** The golden test makes the PDF of the five reference invoices (62: 0 % VAT, two pages; 66: negative quantities, two pages; 83: a discount, and again with "Hide subtotals"; 116: plain). It compares the text with the Access PDF: every amount, every wine line, the labels, the header numbers, the three texts and the number of pages are the same. The test needs `pdftotext` (poppler) and the reference PDFs. Only the order of the lines in a wine house can differ (§6.5). The preview on screen and the PDF use the line and total calculation of §5.1. The PDF is made directly with ReportLab and saved to the PDF folder from `settings.json`. The texts (address, bank details, payment terms) come from `settings.json` when the PDF is made; the saved PDF keeps them.
   *Check:* for each reference invoice in `export/reference_invoices/`, the new PDF shows the same lines, totals and texts.
10. **Master data screens and reopen invoice** (§6.3, §6.6; decisions 18 and 19). **Done.** Wines with their sales and cost prices, customers and warehouses can be added, changed and "deleted" as in Access. A closed invoice can be reopened from its Invoice screen.
   *Check:* a new wine with a sales price and a cost price can be picked on an invoice line, and gets the Standard cost. A deleted wine leaves the lists and the pickers and can be restored. A hidden customer leaves the invoice picker. A reopened invoice is the same row as before it was closed, except `is_closed`.
11. **End-to-end test and parallel run.** Use a copy of the database after the Access import. Enter the same new invoice and the same stock change in Access and in the new app, then compare the stored rows.
   **Tools done; the parallel run by the owner is open.**
   - *End-to-end test* (`tests/test_end_to_end.py`): the daily work through the screens on one database: a new customer, a new wine with a sales and a cost price, stock in, a new invoice with two lines (one cancelled), the preview and the PDF, close, reopen and close again. Then it checks every stored row and the on-hand stock.
   - *Parallel run check* (`python -m migrate.parallel_run BEFORE.accdb AFTER.accdb APP.db`): it reads both Access files with the reader of the import and works out what each system changed since BEFORE. Then it compares the changes field by field: new rows in the order they were made, with their links; times of entry by date only; a line cancelled in the app and deleted in Access is a note. A real Access file compared with its own import gives PASS (test with `WINE_ACCDB`). The procedure and the scenario for the owner are in [Parallel_Run.md](Parallel_Run.md).
   - Found with it: a new master data row now leaves an empty field out, so the column gets its Access default (for example postal code 0 for a new customer, as Access).

The numbers in the checks come from an old copy of the Access data (see "Old copy of the data" under Risks in §10).

## 9. Backlog (not in v1)

These functions of the Access app come after v1, in about this order of priority. The invoice PDF moved into v1 (step 9), and the master data screens and reopening an invoice into step 10. Specification: `export/report_spec/rFaktura.spec.json`; reference PDFs: `export/reference_invoices/`.

1. **Copy an invoice** (`DBCopyFakt`). **Done (version 1.x).** Access copies the header with a new customer, today's date, and `is_closed`, `warehouse_id` and `hide_subtotals`. It copies the invoice lines with today's date and all their values unchanged. The new app does the same (`invoices.copy_invoice`), with three owner decisions (2026-12-08): the copy is always open, also when the source is closed; the line prices, cost, VAT, discount and amounts are copied unchanged, not taken from the current price list; the comment stays empty (the Access comment "Oprettet som kopi af faktura N" was commented out). Cancelled lines are not copied. Only the customer is checked.
2. **Mail list export.** **Done (version 1.x).** The export selects customers with `on_mailing_list = 1 AND is_hidden = 0 AND email <> ''`; 128 customers match. Access (`fKunder_Mailliste`) showed their addresses in one text box, separated by ";". The screen `/mailing-list` (`masterdata.mailing_list`, `mailing_addresses`) shows the same text, separated by "; ", with a button that copies it, and the customers below. Each address is trimmed and listed once (case does not matter): 123 addresses.
3. **Settings screen** for `settings.json`, including the PDF folder. **Done (version 1.x):** `/settings`, `settings.update_settings` (only changed values are checked: the PDF folder must exist, the logo must be an existing .png or .svg, the colour #RRGGBB or #RGB; empty is allowed). Unknown keys in the file are kept.
4. **Stock report** (`qVinliste`) and **customer list** (`rKundeListe`). **Done (version 1.x), on screen only** (owner, 2026-12-08): `/stock-report` (`reports.stock_report`: stock other than 0, also of discontinued items, by warehouse, type, name and vintage, with the total of each warehouse; the stock of the app, so lines of deleted invoices do not count) and `/customer-list` (`reports.customer_list`: not hidden, by name and postal code).
5. **Excel export** (`uVinlager_Excel`). **Done (version 1.x):** `/excel-export` writes an `.xlsx` file (openpyxl) to `data\exports` and opens it (`reports.export_rows`, `write_xlsx`). One row per stock movement and per invoice line, with its number; Access grouped equal rows of the same day. A sale has a negative quantity, as in Access. Lines of deleted invoices and cancelled lines are left out.
6. **Consistency check query.** **Done (version 1.x)** on the Excel export screen (`reports.consistency_check`): the rows of the export = stock movements + invoice lines − the lines left out; the quantity of the export = the total stock; the sales excl. VAT of the export = the sum of the counted invoice lines. On the Access data all three pass (1,582 rows).
7. **A master data module** (version 2): value lists for type, bottle size and price type, and the rules that the simple screens of step 10 do not have.

(The stock import, `qVinlager_Change_Import`, moved into version 1 as the mass stock registration, §6.2.1.)

### 9.1 Key strategy: identity keys now, business keys later

- **v1:** every relation uses the identity key (surrogate key), 1:1 with Access: `item_id`, `customer_id`, `warehouse_id`, `invoice_id` and the other id columns.
- **Direction:** each dimension will get a **business key that the users give and name themselves**, and relations will point to that key instead of the identity key. The dimensions are wine, customer and warehouse, and the free-text lookups such as `price_type`, `item_type` and `bottle_size`.
- **Example in the existing system:** `item_code` (`Vin_UID`) is such a business key. It was added later, it is unique, users type it to find a wine, and it has worked for more than 10 years. But the tables still relate through `item_id`, not through the code, and v1 keeps it that way. `price_type` is in practice a business key too (free text, used in comparisons), but it is not a real dimension.
- **Rules for v1 that keep the later change small:**
  1. Keep `item_code` unique (a `UNIQUE INDEX` enforces it) and show it next to the name in wine pickers and lists.
  2. Find a wine from a typed code in **one** function (`find_item_by_code`). Never hard-code identity values, and never assume that ids are consecutive or have a meaning.
  3. Keep each relation lookup (the joins on `item_id`, `customer_id` and `warehouse_id`) in the data functions in `stock.py` and `invoices.py`, not in the UI.
- **How to make the change later:** write one numbered schema migration per dimension (§4.2), with these steps:
  1. Add the business key column.
  2. Fill it, and check that it is unique and never empty.
  3. Add the unique index.
  4. Add the new key column to the child tables, and fill it with a join on the old id.
  5. Rebuild the tables without the old column.

  The golden tests (§8 step 4) must give the same results before and after the change.
- **Open (not for v1):** which dimensions get a business key, and what the key looks like (customer number? warehouse code?). Whether the business key becomes the primary key or stays a unique alternate key. What to do when users want to rename a code after history exists, because the history must still point to the same wine.

**After v1 is stable:** clean up the data model (foreign keys, lookup tables, one spelling for `alm`/`Alm`, products that are not wine but are stored as wines, stored totals), and add logins and a backup routine. Package the app as a single Windows `.exe` with PyInstaller; the database stays outside the `.exe` in the `data` folder.

## 10. Open decisions and risks

| # | Item | Default if not decided |
|---|---|---|
| 1 | UI toolkit: NiceGUI or PySide6 | NiceGUI (used from step 5) |
| 2 | Open-invoice list: inner join (as in Access) or left join (also shows the 4 drafts with customer 0) | Left join (used from step 5) |
| 3 | `invoice_date`: the Access form has no default. Fill in today's date, or leave it blank as in Access? | Fill in today, the user can change it |
| 4 | A wine can have more than one `Standard` cost row (not checked in the data) | Use the lowest `cost_price_id` and log a warning |
| 5 | Warn when a sale or removal makes the stock negative? Access never warned, and 15 combinations of wine and warehouse are already negative. | No warning in v1 |
| 6 | NULL or empty string for empty text fields on load | NULL |
| 7 | Access `Single` columns are stored as 8-byte `REAL` | `REAL` |
| 8 | Invoice date and `is_closed` when an invoice is closed (Access has no extra step) | Same as Access |
| 9 | Access stores "no value" in lookup columns in two ways: as `0` (`invoice_header.customer_id` in 4 rows, `invoice_lines.warehouse_id` in 2 rows of the snapshot) and as NULL (`invoice_header.warehouse_id` in 3 rows). The Access import keeps both as they are. Should one explicit step after the import change 0 to NULL, and report each change, so that NULL is the only "no value"? | Keep as loaded; decide before the first release |
| 10 | Access creates the invoice first and assigns the customer later; this is why some invoices have customer 0. The new app may change this process, so that the user picks the customer when the invoice is created. | Same as Access in v1; redesign later |
| 11 | **Decided: rows are never deleted.** If a delete function exists, it is a soft delete: it sets a flag and the row stays. Access could delete rows: the invoice lines form had a "Delete" button that deleted the line. **Answered (owner, 2026-11-25):** a wrong line is cancelled, see decision 16. | Done |
| 12 | Invoice output. **In version 1, step 9 (owner, 2026-11-21).** **Decided:** the app shows the invoice in an on-screen **preview**, which does not have to look exactly like the PDF. ReportLab (pure Python, works in the packaged `.exe`, no printing step) makes the PDF directly from the data. The app saves it to the PDF folder from `settings.json` and opens it in the default viewer. The preview and the PDF use the same document (`invoice_print.invoice_document()`), so their amounts are always the same. The PDFs are checked against the reference PDFs in `export/reference_invoices/`. **Answered (owner, 2026-11-25):** when a PDF of the invoice exists, the app asks before it replaces it. | Done (step 9, §6.5) |
| 13 | **Decided: the app configuration is in `settings.json`, not in the database.** The database holds only master data and transactions. `settings.json` is in the data folder (decision 20; `WINE_SETTINGS_PATH` overrides the location). It holds the four Access settings: `invoice_address`, `invoice_bank_details` and `invoice_payment_terms` (text printed on invoices) and `invoice_pdf_folder` (different on each machine). The Access import writes the file from `tSettings`, and the check against the source compares every value. **Planned after version 1** (with the invoice PDF): copy the three invoice texts onto each invoice record, so that each invoice keeps its own texts. Version 1 makes no schema change after `001`, so until then the file holds the texts for all invoices. It also holds `logo_file`, the company logo (decision 20), `header_colour` and `backup_folder` (the folder for database backups, §6.7). The Advanced settings screen edits the file (§6.7). | Done as described |
| 14 | **Changed 2026-11-21 (owner): moved to version 2.** Version 1 keeps data transformations to a minimum: no schema change after `001`. Version 1 stores only the Access fields; the cause of a stock change stays in the free-text comment, as in Access. The step 2b mapping from comment to type (`Design_Evaluation.md`) therefore also covers the rows entered with version 1. Originally decided: three new columns outside the 1:1 copy (`Design_Evaluation.md`, M14 and M15), because this data cannot be added later. (a) `stock_transactions.movement_type`: the cause of a stock change, which the user picks on the stock change screen (purchase, count, transfer, write-off, sample, other; "other" needs a comment). (b) `recorded_at` on `stock_transactions`, `invoice_header` and `invoice_lines`: the time when the program wrote the row. The program sets it, and nobody can edit it. (c) `invoice_header.closed_at`: the time when the invoice was closed, set at each close. All three are NULL on rows from Access, and are required only on new rows (validate on write). A numbered schema migration after `001` adds them. The Access import still loads into the 1:1 schema of version 1, and then the program upgrades the file. The import gap is solved with decision 16: `connect(version=1)` stops at version 1 for the Access import. | Version 2 (step 2b) |
| 15 | **Decided (owner, 2026-11-21): the data stays next to the program.** The database (`data\`) and `settings.json` stay in the program folder, as today; no separate data folder. `build.ps1` keeps both, and the optional `logo.png`, during a build. | Done as described |
| 20 | **Decided (owner, 2026-11-26): all user data is in the data folder, and every file in it is protected.** The data folder is the folder of the database (`data\` next to the program, or the folder of `WINE_DB_PATH`). It holds the database and its backups, `settings.json`, `columns.json` (the hidden columns of each list), the logo and, when `invoice_pdf_folder` is empty, the invoice PDFs (`data\invoices`, made when needed). `build.ps1` keeps the whole folder during a build, and a copy of the folder is a backup of all user data. The Advanced settings screen also makes backups of the database (`data\backups` by default, §6.7), and the Excel export writes to `data\exports`. The setting `logo_file` names the logo, a `.png` or `.svg` file (an SVG is drawn into the PDF with svglib). At its first start, the program moves `settings.json` and `logo.png` of earlier versions from next to the program into the data folder; it never overwrites a file there. The setting `header_colour` (`#RRGGBB` or `#RGB`) sets the background of the heading bar on every screen, for example the background of the logo (`#FFFFFF`); the text in the bar is dark on a light colour and white on a dark one. Empty means the standard blue. It is read at start. | Done |
| 16 | **Decided (owner, 2026-11-25): a wrong invoice line is cancelled, not deleted.** "Cancel line" sets the quantity, the discount and the amounts to 0, sets the new flag `invoice_lines.is_deleted` to 1, and writes the old quantity into the comment. The row stays. A cancelled line is never printed and does not count in stock or totals. The flag is the one exception to the version 1 rule "no schema change" (migration `002`). The owner's reason: it does not change the 1:1 import; only data entered from now on is handled differently. The Access import still loads into schema version 1 (`connect(version=1)`), and the program then upgrades the file; old lines read 0 (not cancelled). | Done |
| 17 | **Decided (owner, 2026-11-25): the printed invoice keeps the Danish labels of the Access report** ("Faktura nummer", "stk i alt", "Samlet pris", "Heraf moms" and so on) and the Danish formats of numbers and dates ("kr. 1.805,00", "03-05-2014"). The company and its customers are Danish. This is the one exception to the rule "no Danish in the program": the labels are in `invoice_print.PRINT_LABELS`, and `tests/test_language.py` names the exception. The preview on screen is in English. **Later:** read the labels from configuration. | Done |
| 18 | **Decided (owner, 2026-11-25): simple master data maintenance and reopening an invoice are in version 1** (step 10, §6.6). "Simple editing of the lists is needed for the app to work"; a dedicated master data module comes later. **Delete works as in Access** (owner: "same method as in Access"): a wine is marked discontinued (`is_discontinued`, Access "Udgået"), a customer is hidden (`is_hidden`, Access "Skjul kunde"), and a warehouse cannot be deleted (the Access form did not allow it). Both flags can be undone. No schema change. Reopen is on the Invoice screen, the reverse of Close. | Done |
| 19 | **Decided (owner, 2026-11-25): sales and cost price rows are really deleted**, as the Access price forms did (their "Delete" button). This is the one exception to the rule "rows are never deleted". Nothing points to a price row: each invoice line keeps its own copy of the price, the VAT rate and the price type (§5.2), so old invoices do not change. The app asks first. | Done |

**Risks:**
- **Old copy of the data:** the numbers and data facts in this document (row counts, sums, orphan rows, negative stock) come from an export whose last row is from January 2015. The live Access file is newer. The import and its check against the source do not depend on these numbers. But repeat the checks in §8 that quote them on a current copy before the release.
- **Rounding:** VBA `Round` rounds half to even. Python's `round` does the same and matched all 665 invoice lines. Keep the golden test: a change to `Decimal` or to another rounding rule would break the amounts without any error.
- **One user at a time:** only one program instance may use the SQLite file, and the file must be on a local disk. If a second instance tries to write, it gets the error "database is locked". Do not keep the file in a synced folder (Dropbox, OneDrive) while the app runs, because the sync can corrupt it. To back up, copy the file while the app is closed.
- **Case in text comparison:** `NOCASE` folds ASCII letters only. Inside SQL, `Ø` and `ø` are different, so the app compares in Python where Danish letters are important.
- **Personal and bank data** is in the CSV files and in `settings.json`. Keep them out of all shared repos (`settings.json` is in `.gitignore`).
- **Not verified:** the display behaviour of the Access forms (tab order, exact layout) is not copied. This document specifies only how the data behaves.
