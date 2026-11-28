# Release notes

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
