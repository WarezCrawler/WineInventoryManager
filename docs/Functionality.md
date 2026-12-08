# Functionality

The main functions of the app as a list, kept short. Details and rules are in [Vinlager_Python_SQLite_Design.md](Vinlager_Python_SQLite_Design.md) (section numbers in brackets).

Rows are never deleted. A delete function is a soft delete (a flag): an invoice, an invoice line (cancelled), an item (discontinued) and a customer (hidden). The one exception: rows of the sales and cost price lists are really deleted, as in Access (decision 19).

Status: **Done** = built, **v1** = planned for the first release, **Later** = backlog (after v1).

## 1. Main menu (§6.1)
- 1.1 List of open invoices (newest first) with invoice no., customer no., customer name, bottles, number of items and total excl. VAT; invoices without a customer show "(no customer)", and soft-deleted invoices are marked; a filter field above the list, as on Closed invoices: **Done**
- 1.2 Open invoice lines for the selected invoice: **Done**
- 1.3 Open invoice header for the selected invoice, or create a new one: **Done**
- 1.4 Open stock adjustment: **Done**
- 1.5 Open customer list: **Done** (version 1.x)
- 1.6 Open current stock report: **Done** (version 1.x)
- 1.7 Buttons for the Later functions shown disabled: **Done**; since version 1.x every menu button works
- 1.9 The menu on the left in groups (Invoice, Stock, Prices, Master data maintenance, Reports), the open invoices on the right: **Done**
- 1.8 Quit: **Done**

## 2. Stock adjustment (§6.2, §5.3)
- 2.1 Add or remove stock for an item and warehouse (signed quantity, comment, date; the fields of the Access form): **Done**
- 2.2 Show current stock and stock after the change, and all movements of the item in the warehouse (stock changes and sales, newest first, 20 to a page, with the stock after each one; owner, 2026-12-08): **Done**
- 2.3 Mass stock registration: an editable grid; paste many stock changes from Excel or type them (warehouse, item id or code, quantity, comment), check, then save all or nothing (replaces the Access button "Import vinlager tilgange/afgange", §6.2.1): **Done**
- 2.4 Structured stock count: a count session per warehouse, counted quantity per item, differences shown and booked in one step (after the stock ledger, see [Design_Evaluation.md](Design_Evaluation.md) step 2b.1): **Later**

## 3. Manage open invoices
- 3.1 Create an invoice and edit its header: **Done** (§6.3)
- 3.2 Add and edit invoice lines with live price, VAT and discount calculation: **Done** (§5.1, §6.4)
- 3.2a Cancel a wrong invoice line: quantity and amounts 0, a status flag, never printed (decision 16): **Done**
- 3.3 Close an invoice (it becomes read-only): **Done**
- 3.4 Soft delete an invoice (flagged, never removed): **Done**

## 4. Closed invoices
- 4.1 Reopen a closed invoice (on its Invoice screen; the list of closed invoices opens it): **Done** (§6.3, §6.6)
- 4.2 Copy an invoice (button "Copy invoice" on its Invoice screen; a customer you choose, today's date, always open, cancelled lines left out): **Done** (§6.3, version 1.x)
- 4.3 Preview an invoice on screen (layout need not match the PDF): **Done** (§6.5)
- 4.4 Create the invoice PDF directly, without a print step, saved to the PDF folder: **Done** (§6.5)
- 4.5 Ask before an existing invoice PDF is replaced: **Done** (decision 12)

## 5. Customers
- 5.1 Browse the customer table: **Done** (table browser)
- 5.2 Maintain customers: add, edit, delete (= hide, as Access): **Done** (§6.6)
- 5.3 Customer list report (on screen; the customers that are not hidden, by name and postal code, as the Access report rKundeListe; the edit icon on a row opens the customer card in a new tab, see 10.9): **Done** (§6.7, version 1.x)
- 5.4 Mailing list export (menu Reports, "Export mailing list": the addresses separated by "; ", a button that copies them, and the customers below; tick customers to use only their addresses): **Done** (§6.7, version 1.x)

## 6. Items, prices and warehouses
- 6.1 Browse the tables (items, prices, warehouses): **Done** (table browser)
- 6.2 Maintain the item list: add, edit, delete (= discontinue, as Access): **Done** (§6.6)
- 6.3 Maintain sales and cost prices (on the item screen; delete removes the row, as Access): **Done** (§6.6)
- 6.4 Price list reports (sales, cost): **Later**
- 6.5 Maintain warehouses: add, edit (no delete, as Access): **Done** (§6.6)

## 7. Reports
- 7.1 Current stock report, including negative stock (on screen; by warehouse and type with the total of each warehouse, every item with a stock other than 0, also a discontinued item (Access left out discontinued items); the button "Show stock 0" also lists the lines with stock 0 and the items without any stock movement, but never a discontinued item with stock 0; the edit icon on a row opens a stock change for that item in that warehouse, in a new tab, see 10.9): **Done** (§6.7, version 1.x)
- 7.2 Export to Excel (an .xlsx file in `data\exports`, one row per stock movement and per invoice line, as the Access query uVinlager_Excel): **Done** (§6.7, version 1.x)
- 7.3 Consistency check (on the Excel export screen: the export against the tables; rows, quantity and sales, as the Access query "Consistency Check"): **Done** (§6.7, version 1.x)

## 8. Settings
- 8.1 Settings in `settings.json` in the data folder, not in the database: the invoice texts and the PDF save folder (filled by the Access import), the logo file (`logo_file`, .png or .svg) and the colour of the heading bar (`header_colour`): **Done**
- 8.3 All user data in one folder (`data\`): the database, the settings, the logo and, by default, the invoice PDFs; the build keeps it, and a backup is a copy of it (decision 20): **Done**
- 8.2 Screen to view and edit the settings (menu Reports, "Advanced settings"; only the changed values are checked): **Done** (§6.7, version 1.x)

## 9. Database and migration
- 9.1 The database file is created on first start, and upgraded by numbered migrations with a backup first: **Done**
- 9.2 One-time load of the Access CSV export, loaded as-is: **Done** (`python -m migrate.load_csv`)
- 9.3 Check of the import against the source: every cell, row counts and column totals (amounts, costs, quantities); PASS or FAIL, nothing else; summary mode without row-level data: **Done**
- 9.4 "Import from Access database" button: pick the `.accdb`, read it directly, audit, then fill the empty database; shows the audit report: **Done**
- 9.5 Parallel run check: compare what Access and the program stored for the same scenario, field by field (`python -m migrate.parallel_run`, [Parallel_Run.md](Parallel_Run.md)): **Done**

## 10. Program
- 10.1 Table browser: lists the tables and shows their rows: **Done**
- 10.2 Runs as a Windows program (`build.ps1`, own window): **Done**
- 10.3 Database backup (Advanced settings, "Back up the database now": a checked copy, also while the program is open, to `dataackups` or the setting `backup_folder`; the screen lists the backups. Restore: select a backup, "Restore selected backup", a warning, and the user must type "restore"; an automatic backup of the current database is made first (marked "Automatic, before restore"), then the backup is copied in, upgraded if older, and checked): **Done**. Logins: **Later**
- 10.4 User-friendly column names in the front-end, in every list, grid and form (for example "Customer name" instead of `customer_name`, "Amount excl. VAT" instead of `amount_ex_vat`). The database names stay technical; the labels are defined in one place, so a name can be changed without touching the screens. The labels are in `winedb/ui/labels.py`, and every screen uses them. The table browser (a technical view of the tables) shows the database names: **Done**
- 10.5 All front-end code lives in one folder (`winedb/ui`), the only place that uses the UI libraries, so the UI toolkit can be replaced without touching the data and business code (checked by a test): **Done**
- 10.6 Show or hide the columns of each list; the choice is remembered in `data\columns.json`: **Done**
- 10.7 Copy and paste: any text and table cell can be selected and copied (Ctrl+C) in the program window; the "Copy" button of each list copies the rows that pass the filter, with the shown columns, to paste into Excel: **Done**
- 10.8 The screens call the products "items", not "wines" (owner, 2026-12-08; the stock also holds products that are not wine). An item picker shows the code, the name, the vintage, the type and the size, for example "TBeGr_HA11 – Grauburgunder 2011 (Hvid, Alm)": **Done**
- 10.9 Tabs, as in a browser: the main menu is the first tab; each menu button and each edit icon opens its screen in a new tab (or shows the tab that already has it), so more than one screen can be open at the same time. Back and Cancel close the tab and show the tab that opened it. A list reads its data again when its tab is shown again (owner, 2026-12-08): **Done**
