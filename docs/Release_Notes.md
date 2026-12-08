# Release notes

## v1.1.0 (not released yet)

This version adds the Access functions that were not in version 1.0.0, a database backup and restore, and changes from testing. The database structure does not change (schema version 2), so version 1.0.0 and version 1.1.0 can open the same database.

### New

- **Tabs:** the program window has tabs, as a browser has. The main menu is the first tab. Each menu button and each edit icon opens its screen in a new tab, so you can have more than one screen open at the same time. If the screen is already open, its tab is shown. Back and Cancel close the tab. When you go back to a tab with a list, the list shows the changes made in other tabs.
- **Copy an invoice:** the button "Copy invoice" on the Invoice screen makes a new, open invoice for a customer you choose, dated today, with the same lines and prices. Cancelled lines are not copied.
- **Mailing list:** Reports > "Export mailing list" shows the email addresses of the customers on the mailing list, ready for the Bcc field. Tick customers to use only their addresses.
- **Stock report:** the stock of each item in each warehouse, with the total of each warehouse. A stock other than 0 is always shown, also for a discontinued item (Access left out discontinued items). "Show stock 0" also shows the lines with stock 0 of the items that are not discontinued. The edit icon on a row opens a stock change for that item in a new tab.
- **Customer list:** the customers that are not hidden. The edit icon on a row opens the customer card in a new tab.
- **Excel export:** an `.xlsx` file with every stock movement and every invoice line, in `data\exports`. The consistency check on the same screen compares the export with the database.
- **Advanced settings:** edit the invoice texts, the PDF folder, the logo, the colour of the heading bar and the backup folder.
- **Database backup and restore:** on Advanced settings. A restore asks you to type "restore", and it makes an automatic backup first.
- **Copy and paste:** select any text or table cell and copy it with Ctrl+C. The "Copy" button of each list copies the filtered rows for Excel.
- **Filter on the main page:** a filter field above the list of open invoices.

### Changed

- The screens say "item" instead of "wine", for example "Item list" and "Item code". The data and the invoice PDF do not change.
- The item pickers show the code without the word "Code", for example "TBeGr_HA11 – Grauburgunder 2011 (Hvid, Alm)".
- The lists of the reports, the mailing list and the closed invoices use the full width of the window, so all columns fit.
- **Stock change:** the list below the form shows all movements of the item in the warehouse, 20 to a page, not only the latest 20. It also shows the sales on invoices, and the column "Stock after" shows the stock after each movement.
- Every menu button now works. Version 1.0.0 showed the reports as disabled buttons.
- The program shows the version "1.1.0-dev" until the release.

## v1.0.0 (2026-11-28)

The first version of Wine Inventory Manager. It replaces the Access application "Vinlager": it has the same functions and the same data, with a small number of differences that are listed in the [Roadmap](Roadmap.md#differences-from-access-in-version-1).

### What the program does

- **Invoices:** create an invoice and edit its header; add, change and cancel invoice lines, with the price, VAT and discount calculated while you type; close and reopen an invoice; the list of open invoices with the bottles, the number of wines and the total of each.
- **Invoice PDF:** a preview on screen and a PDF in the layout of the Access invoice, with the Danish labels and the company logo. The PDF is saved in the PDF folder and opened in the PDF viewer.
- **Stock:** stock changes one at a time, and mass stock registration (paste many changes from Excel, check them, then save all or nothing).
- **Master data:** wines with their sales and cost prices, customers and warehouses. "Delete" works as in Access: a wine is marked discontinued, a customer is hidden, a price row is removed.
- **Lists:** each list can show or hide columns; the program remembers the choice.
- **Import from Access:** the button "Import from Access database" reads the Access file, checks the result against the source (every cell, row counts and totals) and fills an empty database.

### Your data

All your data is in the folder `data` next to the program: the database, `settings.json` (the invoice texts, the PDF folder, the logo file and the colour of the heading bar), the logo, the column choices and, if no PDF folder is set, the invoice PDFs. To make a backup, close the program and copy the `data` folder. A new build keeps the folder.

### To start using it with your Access data

1. Close Access. Make a copy of the live Access file.
2. Move the test database `data\wine_inventory.db` out of the `data` folder (keep it until you are sure).
3. Start the program, click **Tables**, then **Import from Access database**, and select the copy. The import must end with "The import matches the source".
4. Check the open invoices and the stock against Access.

The import works only into an empty database, once. After it, enter all new work in the new program only.

### Checks done for this release

- 224 automatic tests pass, including the golden tests on the Access data: every historical invoice line calculates to the stored amounts, the stock of every wine and warehouse matches, the invoice PDF shows the same amounts, lines and texts as five reference invoices from Access, and an Access file compared with its own import gives no differences.
- A rehearsal on a copy of the owner's database: the program starts and changes no data.
- The owner tested the program and reconciled the data in Power BI (2026-11-26 to 2026-11-28).

### Not in this version

Copy an invoice, the mailing list export, the settings screen, the stock report and the customer list, the Excel export and the consistency check come in version 1.x. See the [Roadmap](Roadmap.md).

### Known points

- The data used for the checks ends in March 2015. The import of the live Access file follows; then repeat step 4 above.
