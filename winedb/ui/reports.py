"""Report screens (version 1.x): the stock report (Access rVinliste), the customer list (Access rKundeListe)
and the Excel export with its consistency check (Access uVinlager_Excel and "Consistency Check"). The reports
are shown on screen only (owner, 2026-12-08)."""
from nicegui import run, ui

from winedb.db import connect
from winedb.reports import (NO_MOVEMENTS, consistency_check, customer_list, export_path, export_rows, stock_report, stock_totals,
                            write_xlsx)
from winedb.ui.columns import column_chooser
from winedb.ui.forms import open_pane, open_record_pane
from winedb.ui.invoice_preview import open_file
from winedb.ui.labels import label
from winedb.ui.master_screens import CUSTOMERS
from winedb.ui.stock_change import stock_change_form

ALL_WAREHOUSES = "All warehouses"


def _header(title: str) -> None:
    with ui.header().classes("items-center"):
        ui.label(title).classes("text-xl font-bold")
        ui.space()
        ui.link("Main menu", "/")


def _columns(names, right=()) -> list[dict]:
    return [{"name": c, "label": label(c), "field": c, "align": "right" if c in right else "left", "sortable": True}
            for c in names]


EDIT_COLUMN = {"name": "open", "label": "Edit", "field": "open", "align": "center"}


def _edit_icon(table: ui.table, tooltip: str, on_open) -> None:
    """An edit icon in the column "open" (EDIT_COLUMN, the first column) of each row. A click runs
    `on_open(row)`, which opens the row in a pane over the report (forms.open_pane)."""
    table.add_slot("body-cell-open", f"""
        <q-td :props="props">
            <q-btn flat dense round size="sm" icon="edit" color="primary"
                   @click="() => $parent.$emit('open_row', props.row)">
                <q-tooltip>{tooltip}</q-tooltip>
            </q-btn>
        </q-td>""")
    table.on("open_row", lambda e: on_open(e.args))


@ui.page("/stock-report")
def stock_report_page():
    _header("Stock report")
    data: dict = {"rows": [], "zero": False}

    with ui.column().classes("w-full max-w-6xl"):
        with ui.row():                       # layout (owner): the buttons above
            ui.button("Back", on_click=lambda: ui.navigate.to("/")).props("no-caps flat")
        info = ui.label("").classes("text-sm")
        totals_row = ui.row().classes("gap-6").mark("totals")
        # The same field style (dense) for the picker and the filter, so their captions and values line up (owner).
        with ui.row().classes("items-center gap-4"):
            warehouse = ui.select([ALL_WAREHOUSES], value=ALL_WAREHOUSES, label="Warehouse").props("dense").classes("w-60")
            search = ui.input("Filter the list").props("clearable dense").classes("w-80")
            zero_button = ui.button().props("no-caps outline").mark("toggle-zero")
        table = ui.table(columns=[EDIT_COLUMN] + _columns(
            ("item_id", "warehouse_name", "item_type", "name", "vintage", "country", "producer", "region",
             "bottle_size", "item_code", "is_discontinued", "quantity"), right=("quantity",)),
                         rows=[], row_key="key", pagination=50)
        table.classes("w-full").props("dense").mark("list").bind_filter_from(search, "value")
        column_chooser(table, "stock_report")

    def load() -> None:
        """Read the report (again), with the lines with 0; the button shows or hides them."""
        conn = connect()
        try:
            everything = stock_report(conn, include_zero=True)
        finally:
            conn.close()
        for r in everything:
            r["key"] = f"{r['warehouse_id']}-{r['item_id']}"   # one row per item and warehouse
            r["is_discontinued"] = "Yes" if r["is_discontinued"] else ""
        data["rows"] = everything
        totals = stock_totals([r for r in everything if r["quantity"] != 0])
        totals_row.clear()
        with totals_row:
            for name, total in totals:
                ui.label(f"{name}: {total:,} bottles").classes("font-bold")
            ui.label(f"Total: {sum(t for _, t in totals):,} bottles").classes("font-bold")
        places = list(dict.fromkeys(r["warehouse_name"] for r in everything))   # report order; no movements last
        warehouse.set_options([ALL_WAREHOUSES] + places,
                              value=warehouse.value if warehouse.value in places else ALL_WAREHOUSES)

    def show() -> None:
        zero = data["zero"]
        rows = [r for r in data["rows"] if zero or r["quantity"] != 0]
        if warehouse.value != ALL_WAREHOUSES:
            rows = [r for r in rows if r["warehouse_name"] == warehouse.value]
        table.rows = rows
        zero_button.text = "Hide stock 0" if zero else "Show stock 0"
        zero_button.props(f"icon={'visibility_off' if zero else 'visibility'}", remove="icon")
        info.text = ("The stock by warehouse and type: every item with a stock other than 0, also a discontinued "
                     "item. " + ("Also the items that are not discontinued with stock 0 (an item without any "
                                 f"stock movement is listed as \"{NO_MOVEMENTS}\"). " if zero else "")
                     + "Lines of deleted invoices do not count.")

    def toggle_zero() -> None:
        data["zero"] = not data["zero"]
        show()

    def reload() -> None:
        load()
        show()

    def open_stock_change(row: dict) -> None:
        """The stock change of the item and warehouse in a pane over the report; the report is read again
        when the pane closes (owner, 2026-12-08)."""
        def build(close) -> None:
            ui.label("Stock change").classes("text-xl font-bold")
            stock_change_form(row["item_id"], row["warehouse_id"], close_text="Close", on_close=close, boxed=False)
        open_pane(build, on_close=reload)

    _edit_icon(table, "Open a stock change for this item in this warehouse", open_stock_change)
    zero_button.on_click(toggle_zero)
    warehouse.on_value_change(lambda _: show())
    reload()


@ui.page("/customer-list")
def customer_list_page():
    _header("Customer list")

    with ui.column().classes("w-full max-w-6xl"):
        with ui.row():
            ui.button("Back", on_click=lambda: ui.navigate.to("/")).props("no-caps flat")
        count = ui.label("").classes("text-sm")
        search = ui.input("Filter the list").props("clearable dense").classes("w-80")
        columns = [EDIT_COLUMN] + _columns(
            ("customer_id", "customer_name", "address", "postal_code", "city", "phone", "email", "on_mailing_list"))
        table = ui.table(columns=columns, rows=[], row_key="customer_id", pagination=50)
        table.classes("w-full").props("dense").mark("list").bind_filter_from(search, "value")
        column_chooser(table, "customer_list")

    def load() -> None:
        conn = connect()
        try:
            table.rows = [{**c, "on_mailing_list": "Yes" if c["on_mailing_list"] else ""} for c in customer_list(conn)]
        finally:
            conn.close()
        count.text = f"{len(table.rows)} customers that are not hidden, by name."

    # The customer card opens in a pane over the list; the list is read again when the pane closes (owner).
    _edit_icon(table, "Open the customer card",
               lambda row: open_record_pane(CUSTOMERS, row["customer_id"], on_close=load))
    load()


@ui.page("/excel-export")
def excel_export_page():
    conn = connect()
    try:
        rows = export_rows(conn)
        checks = consistency_check(conn, rows)
    finally:
        conn.close()
    _header("Excel export")

    with ui.column().classes("w-full max-w-5xl"):
        with ui.row():
            create = ui.button("Create Excel file", icon="table_view").props("no-caps")
            ui.button("Back", on_click=lambda: ui.navigate.to("/")).props("no-caps flat")
        ui.label(f"{len(rows):,} rows: every stock movement and every invoice line, with the item, the warehouse, "
                 "the invoice and the customer. A sale has a negative quantity. Lines of deleted invoices and "
                 "cancelled lines are left out. The file is saved in the folder \"exports\" in the data folder "
                 "and opened.").classes("text-sm")
        result = ui.label("").classes("text-sm").mark("result")

        ui.label("Consistency check").classes("text-lg font-bold mt-4")
        all_ok = all(c["ok"] for c in checks)
        ui.label("The export matches the tables." if all_ok else "The export does NOT match the tables. "
                 "Do not use the file; report the difference.").classes(
            "font-bold " + ("text-positive" if all_ok else "text-negative")).mark("check-result")
        check_rows = [{**c, "n": n, "result": "OK" if c["ok"] else "Difference",
                       "expected": f"{c['expected']:,}", "found": f"{c['found']:,}"} for n, c in enumerate(checks)]
        ui.table(columns=[{"name": "check", "label": "Check", "field": "check", "align": "left"},
                          {"name": "expected", "label": "Tables", "field": "expected", "align": "right"},
                          {"name": "found", "label": "Export", "field": "found", "align": "right"},
                          {"name": "result", "label": "Result", "field": "result", "align": "left"},
                          {"name": "detail", "label": "Detail", "field": "detail", "align": "left"}],
                 rows=check_rows, row_key="n").classes("w-full").props("dense").mark("checks")

    async def on_create() -> None:
        create.disable()
        try:
            target = await run.io_bound(write_xlsx, rows, export_path())
        except OSError as e:
            result.text = f"The file could not be written: {e}"
            result.classes(replace="text-sm text-negative")
            return
        finally:
            create.enable()
        result.text = f"Saved: {target}"
        result.classes(replace="text-sm")
        ui.notify("The Excel file is created.", type="positive")
        try:
            open_file(target)
        except OSError:
            ui.notify("The file is saved, but it could not be opened. Open it from the folder.", type="warning")

    create.on_click(on_create)
