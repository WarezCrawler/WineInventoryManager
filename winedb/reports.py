"""Reports and the Excel export (version 1.x, items 4 to 6). The UI calls these functions and never queries
the tables itself.

- stock_report():     the Access report rVinliste (query qVinliste), shown on screen (owner, 2026-12-08)
- customer_list():    the Access report rKundeListe, shown on screen
- export_rows():      the Access query uVinlager_Excel, one row per stock movement and per invoice line
- write_xlsx():       writes export_rows() to an Excel file
- consistency_check(): the Access query "Consistency Check": the export against the tables
"""
import sqlite3
from datetime import datetime
from pathlib import Path

from winedb.config import data_dir
from winedb.stock import on_hand_table

# --- Stock report (rVinliste) ---


NO_MOVEMENTS = "(no stock movements)"


def stock_report(conn: sqlite3.Connection, include_zero: bool = False) -> list[dict]:
    """The stock of each item in each warehouse, based on the Access report rVinliste: the lines with a stock
    other than 0 (negative stock is shown). Sorted by warehouse, type, name and vintage (the groups of the report).

    A stock other than 0 is always shown, also for a discontinued item (owner, 2026-12-08; Access left out
    discontinued items, which hid stock that is still in a warehouse). `is_discontinued` is 1 or 0 on each row.

    `include_zero` (owner, 2026-12-08) also gives the lines with stock 0 of the items that are not discontinued:
    an item whose movements in a warehouse add up to 0, and an item with no movements at all (warehouse
    NO_MOVEMENTS, `warehouse_id` None, last). A discontinued item with stock 0 is never shown.

    The stock is the stock of the app (stock.on_hand_table): unlike Access, lines of soft-deleted invoices do
    not count (Roadmap, difference 4)."""
    stock = on_hand_table(conn)
    items = {r["item_id"]: dict(r) for r in conn.execute(
        "SELECT item_id, item_code, name, vintage, country, producer, region, item_type, bottle_size,"
        " CASE WHEN is_discontinued = 1 THEN 1 ELSE 0 END AS is_discontinued FROM items")}
    warehouses = {r[0]: r[1] for r in conn.execute("SELECT warehouse_id, warehouse_name FROM warehouses")}
    rows = []
    for (item_id, warehouse_id), quantity in stock.items():
        if item_id not in items or (quantity == 0 and (not include_zero or items[item_id]["is_discontinued"])):
            continue
        name = warehouses.get(warehouse_id) or f"Warehouse {warehouse_id}"
        rows.append({**items[item_id], "warehouse_id": warehouse_id, "warehouse_name": name, "quantity": quantity})
    if include_zero:
        moved = {item_id for item_id, _ in stock}
        rows += [{**item, "warehouse_id": None, "warehouse_name": NO_MOVEMENTS, "quantity": 0}
                 for item_id, item in items.items() if item_id not in moved and not item["is_discontinued"]]
    return sorted(rows, key=lambda r: (r["warehouse_id"] is None, r["warehouse_name"].casefold(),
                                       (r["item_type"] or "").casefold(), (r["name"] or "").casefold(),
                                       r["vintage"] or 0, r["item_id"]))


def stock_totals(rows: list[dict]) -> list[tuple[str, int]]:
    """The total quantity of each warehouse in the stock report (the group header of rVinliste), in the order
    of the report. Wines without stock movements are not a warehouse and are left out."""
    totals: dict[str, int] = {}
    for r in rows:
        if r["warehouse_id"] is not None:
            totals[r["warehouse_name"]] = totals.get(r["warehouse_name"], 0) + r["quantity"]
    return list(totals.items())


# --- Customer list (rKundeListe) ---


def customer_list(conn: sqlite3.Connection) -> list[dict]:
    """The customers that are not hidden, sorted by name and postal code, with the fields of the Access report
    rKundeListe."""
    rows = conn.execute(
        "SELECT customer_id, customer_name, address, postal_code, city, phone, email, on_mailing_list FROM customers"
        " WHERE COALESCE(is_hidden, 0) <> 1")
    return sorted((dict(r) for r in rows),
                  key=lambda c: ((c["customer_name"] or "").casefold(), c["postal_code"] or 0, c["customer_id"]))


# --- Excel export (uVinlager_Excel) ---

STOCK_CHANGE, SALE = "Stock change", "Sale"

# (column, heading) in the order of the Excel file. The values of the Access query, in British English.
EXPORT_COLUMNS = (
    ("change_type", "Change type"), ("source_id", "Movement or line no."), ("date", "Date"),
    ("item_id", "Item no."), ("item_code", "Item code"), ("name", "Name"), ("vintage", "Vintage"),
    ("country", "Country"), ("producer", "Producer"), ("region", "Region"), ("item_type", "Type"),
    ("bottle_size", "Bottle size"), ("drink_by_year", "Drink by (year)"), ("mature_year", "Mature from (year)"),
    ("is_discontinued", "Discontinued"), ("warehouse_id", "Warehouse no."), ("warehouse_name", "Warehouse"),
    ("quantity", "Quantity"), ("comment", "Comment"), ("invoice_id", "Invoice no."), ("invoice_date", "Invoice date"),
    ("customer_id", "Customer no."), ("customer_name", "Customer name"), ("invoice_closed", "Invoice closed"),
    ("sales_price", "Unit price"), ("price_type", "Price type"), ("cost_price", "Cost price"),
    ("discount", "Discount"), ("vat_rate", "VAT rate"), ("amount_ex_vat", "Amount excl. VAT"),
    ("amount_incl_vat", "Amount incl. VAT"), ("amount_cost", "Cost amount"),
)

_ITEM = ("i.item_code, i.name, i.vintage, i.country, i.producer, i.region, i.item_type, i.bottle_size,"
         " i.drink_by_year, i.mature_year, COALESCE(i.is_discontinued, 0) AS is_discontinued")

# The rows the export leaves out, as in the on-hand formula: lines of soft-deleted invoices (Access left them
# out too) and cancelled lines (owner decision 16; Access had no cancelled lines).
_SALE_COUNTS = "COALESCE(h.is_deleted, 0) = 0 AND COALESCE(l.is_deleted, 0) = 0"

_EXPORT = f"""
    SELECT '{STOCK_CHANGE}' AS change_type, s.stock_line_id AS source_id, s.created_at AS date, s.item_id, {_ITEM},
        s.warehouse_id, w.warehouse_name, COALESCE(s.quantity, 0) AS quantity, s.comment,
        NULL AS invoice_id, NULL AS invoice_date, NULL AS customer_id, NULL AS customer_name, NULL AS invoice_closed,
        NULL AS sales_price, NULL AS price_type, NULL AS cost_price, NULL AS discount, NULL AS vat_rate,
        NULL AS amount_ex_vat, NULL AS amount_incl_vat, NULL AS amount_cost, 0 AS sort_type
    FROM stock_transactions AS s
        LEFT JOIN items AS i ON i.item_id = s.item_id
        LEFT JOIN warehouses AS w ON w.warehouse_id = s.warehouse_id
    UNION ALL
    SELECT '{SALE}', l.sales_line_id, l.created_at, l.item_id, {_ITEM},
        l.warehouse_id, w.warehouse_name, -COALESCE(l.quantity, 0), l.comment,
        l.invoice_id, h.invoice_date, h.customer_id, c.customer_name, COALESCE(h.is_closed, 0),
        l.sales_price, l.price_type, l.cost_price, l.discount, l.vat_rate,
        l.amount_ex_vat, l.amount_incl_vat, l.amount_cost, 1
    FROM invoice_lines AS l
        LEFT JOIN invoice_header AS h ON h.invoice_id = l.invoice_id
        LEFT JOIN customers AS c ON c.customer_id = h.customer_id
        LEFT JOIN items AS i ON i.item_id = l.item_id
        LEFT JOIN warehouses AS w ON w.warehouse_id = l.warehouse_id
    WHERE {_SALE_COUNTS}
    ORDER BY sort_type, source_id"""


def export_rows(conn: sqlite3.Connection) -> list[dict]:
    """The rows of the Excel export (Access query uVinlager_Excel): every stock movement and every invoice line,
    with the wine, the warehouse and, for a line, the invoice and the customer. A sale has a negative quantity,
    as in Access; its amounts stay as stored. Lines of soft-deleted invoices and cancelled lines are left out.

    Difference from Access: one row per stock movement or line, with its number. Access grouped rows with the
    same values on the same day into one row, which made the rows hard to trace back."""
    rows = []
    for r in conn.execute(_EXPORT):
        row = {k: r[k] for k, _ in EXPORT_COLUMNS}
        for key in ("date", "invoice_date"):
            row[key] = row[key][:10] if row[key] else None
        rows.append(row)
    return rows


def _excel_value(key: str, value):
    if value is None:
        return None
    if key in ("date", "invoice_date"):
        try:
            return datetime.strptime(value, "%Y-%m-%d").date()
        except ValueError:
            return value                      # an old value that is not a date: written as it is
    if key in ("is_discontinued", "invoice_closed"):
        return "Yes" if value else "No"
    return value


def export_path(now: datetime | None = None) -> Path:
    """Where the Excel file goes: the folder "exports" in the data folder, with the date and time in the name,
    so an earlier export is never overwritten."""
    return data_dir() / "exports" / f"Wine inventory {(now or datetime.now()):%Y-%m-%d %H%M%S}.xlsx"


def write_xlsx(rows: list[dict], target: Path | str) -> Path:
    """Write the export rows to an Excel file (one sheet, a heading row, a filter on the headings, the heading
    row frozen). Numbers stay numbers and dates are dates, so Excel can sum and sort them."""
    from openpyxl import Workbook
    from openpyxl.styles import Font
    from openpyxl.utils import get_column_letter

    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    book = Workbook()
    sheet = book.active
    sheet.title = "Stock movements"
    sheet.append([heading for _, heading in EXPORT_COLUMNS])
    for cell in sheet[1]:
        cell.font = Font(bold=True)
    for row in rows:
        sheet.append([_excel_value(k, row[k]) for k, _ in EXPORT_COLUMNS])
    for n, (key, heading) in enumerate(EXPORT_COLUMNS, start=1):
        letter = get_column_letter(n)
        if key in ("date", "invoice_date"):
            for cell in sheet[letter][1:]:
                cell.number_format = "yyyy-mm-dd"
        sheet.column_dimensions[letter].width = max(10, min(40, len(heading) + 2))
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions
    tmp = target.with_name(target.name + ".tmp")
    book.save(tmp)
    tmp.replace(target)
    return target


# --- Consistency check ("Consistency Check") ---


def consistency_check(conn: sqlite3.Connection, rows: list[dict] | None = None) -> list[dict]:
    """Check the Excel export against the tables, as the Access query "Consistency Check" did (it compared the
    row counts and the quantity sums of uVinlager, uVinlager_Excel and the two tables). Each check has a
    `check`, the `expected` and `found` values and `ok`.

    1. Rows: the stock movements plus the invoice lines, less the rows left out on purpose, are the rows of the
       export.
    2. Quantity: the quantity of the export is the total stock of the app (stock.on_hand_table).
    3. Sales: the amount excl. VAT of the export sales is the sum of the invoice totals (soft-deleted invoices
       and cancelled lines left out)."""
    rows = export_rows(conn) if rows is None else rows
    movements = conn.execute("SELECT COUNT(*) FROM stock_transactions").fetchone()[0]
    lines, left_out = conn.execute(
        f"SELECT COUNT(*), SUM(CASE WHEN {_SALE_COUNTS} THEN 0 ELSE 1 END) FROM invoice_lines AS l"
        " LEFT JOIN invoice_header AS h ON h.invoice_id = l.invoice_id").fetchone()
    left_out = left_out or 0
    stock = sum(on_hand_table(conn).values())
    sales = conn.execute(
        f"SELECT COALESCE(SUM(l.amount_ex_vat), 0) FROM invoice_lines AS l"
        f" LEFT JOIN invoice_header AS h ON h.invoice_id = l.invoice_id WHERE {_SALE_COUNTS}").fetchone()[0]
    export_quantity = sum(r["quantity"] for r in rows)
    export_sales = sum(r["amount_ex_vat"] or 0 for r in rows if r["change_type"] == SALE)
    checks = [
        ("Rows: stock movements + invoice lines − lines left out (deleted invoices, cancelled lines)",
         movements + lines - left_out, len(rows),
         f"{movements} movements + {lines} lines − {left_out} left out"),
        ("Quantity: the total stock of all items in all warehouses", stock, export_quantity, ""),
        ("Sales excl. VAT: the sum of the invoice lines", round(sales, 2), round(export_sales, 2), ""),
    ]
    return [{"check": c, "expected": e, "found": f, "ok": e == f, "detail": d} for c, e, f, d in checks]
