"""Main menu (design doc §6.1, replaces the Access form fNavigation). All text is British English."""
from nicegui import app, ui

from winedb import __version__

from winedb.db import connect
from winedb.invoices import open_invoices
from winedb.settings import load_settings, logo_path
from winedb.ui.columns import column_chooser
from winedb.ui.labels import label
from winedb.ui.tabs import MENU, on_activated, open_tab

NO_CUSTOMER = "(no customer)"

# The menu, in groups (owner, 2026-11-26). (caption, page); a page of None is a button that needs a selected
# invoice and is set up in menu_page(). The price lists are part of the wine screen (step 10).
STOCK_BUTTONS = [("Stock change", "/stock-change"), ("Mass stock registration", "/stock-mass")]
PRICE_BUTTONS = [("Sales price list", "/wines"), ("Cost price list", "/wines")]
MASTER_DATA_BUTTONS = [("Item list", "/wines"), ("Maintain customers", "/customers"), ("Warehouses", "/warehouses")]
# The Access reports and tools, all built in version 1.x. "Excel export" also shows the consistency check.
REPORT_BUTTONS = [("Customer list", "/customer-list"), ("Stock report", "/stock-report"),
                  ("Export mailing list", "/mailing-list"), ("Excel export", "/excel-export"),
                  ("Advanced settings", "/settings")]


def _rows() -> list[dict]:
    conn = connect()
    try:
        invoices = open_invoices(conn)
    finally:
        conn.close()
    return [{**r, "customer_name": r["customer_name"] or NO_CUSTOMER, "is_deleted": "Yes" if r["is_deleted"] else ""}
            for r in invoices]


@ui.page(MENU)
def menu_page():
    """The first tab of the tab bar (tabs.py). Each button opens its screen in a tab (owner, 2026-12-08)."""
    with ui.header().classes("items-center"):
        try:
            logo = logo_path(load_settings())     # optional and not in git: the setting logo_file (.png or .svg)
        except ValueError:
            logo = None                           # a broken settings.json must not stop the main menu
        if logo:
            ui.image(logo).props("fit=contain").classes("h-10 w-56 bg-white rounded")
        ui.label("Wine Inventory Manager").classes("text-xl font-bold")
        ui.label(f"v{__version__}").classes("text-xs opacity-60")
        ui.space()
        ui.link("Tables", "/tables")

    def group(title: str) -> None:
        ui.label(title).classes("text-xs font-bold uppercase opacity-60 mt-3")

    def go(caption: str, path: str, style: str = "no-caps dense"):
        return ui.button(caption, on_click=lambda: open_tab(path, caption)).props(style).classes("w-full")

    # Layout (owner): the menu on the left, in groups; the list of open invoices on the right.
    with ui.row().classes("w-full no-wrap items-start gap-8"):
        menu = ui.column().classes("w-72 gap-1")
        with ui.column().classes("grow"):
            ui.label("Open invoices").classes("text-lg font-bold")
            search = ui.input("Filter the list").props("clearable dense").classes("w-80")   # as on Closed invoices
            columns = [{"name": c, "label": label(c), "field": c, "align": "left", "sortable": True}
                       for c in ("invoice_id", "customer_id", "customer_name", "is_deleted")]
            # The overview of the lines (cancelled lines left out). The numbers stay numbers, so they sort.
            columns[3:3] = [
                {"name": "total_quantity", "label": label("total_quantity"), "field": "total_quantity", "align": "right",
                 "sortable": True},
                {"name": "wine_count", "label": label("wine_count"), "field": "wine_count", "align": "right", "sortable": True},
                {"name": "amount_ex_vat", "label": label("invoice_total_ex_vat"), "field": "amount_ex_vat", "align": "right",
                 "sortable": True,
                 ":format": "value => value.toLocaleString('en-GB', {minimumFractionDigits: 2, maximumFractionDigits: 2})"},
            ]
            table = ui.table(columns=columns, rows=_rows(), row_key="invoice_id", selection="single", pagination=20)
            table.classes("w-full").props("dense").bind_filter_from(search, "value")
            column_chooser(table, "open_invoices")

        with menu:
            def selected() -> dict | None:
                return table.selected[0] if table.selected else None

            async def open_lines() -> None:
                number = selected()["invoice_id"]
                await open_tab(f"/invoice/{number}/lines", f"Invoice {number} lines")

            async def open_header() -> None:
                inv = selected()
                await (open_tab(f"/invoice/{inv['invoice_id']}", f"Invoice {inv['invoice_id']}") if inv
                       else open_tab("/invoice/new", "New invoice"))

            group("Invoice")
            ui.button("Invoice", on_click=open_header).props("no-caps dense").classes("w-full").mark("invoice").tooltip(
                "The details of the selected invoice. With no invoice selected: a new invoice.")
            lines_button = ui.button("Open invoice lines", on_click=open_lines).props("no-caps dense").classes("w-full")
            invoice_button = ui.button("Generate invoice", on_click=lambda: open_tab(
                f"/invoice/{selected()['invoice_id']}/preview", f"Invoice {selected()['invoice_id']} preview")).props("no-caps dense").classes("w-full").tooltip(
                "Preview the selected invoice and create its PDF")
            go("Reopen closed invoice", "/invoices/closed", "no-caps dense flat")
            for button in (lines_button, invoice_button):
                button.disable()
            table.on_select(lambda e: [b.set_enabled(bool(e.selection)) for b in (lines_button, invoice_button)])

            group("Stock")
            for caption, path in STOCK_BUTTONS:
                go(caption, path)
            group("Prices")
            for caption, path in PRICE_BUTTONS:
                go(caption, path, "no-caps dense flat")
            group("Master data maintenance")
            for caption, path in MASTER_DATA_BUTTONS:
                go(caption, path, "no-caps dense flat")
            group("Reports")
            for caption, path in REPORT_BUTTONS:
                go(caption, path, "no-caps dense flat")
            ui.separator().classes("mt-3")
            ui.button("Quit", on_click=app.shutdown).props("no-caps dense outline").classes("w-full")

    def reload() -> None:
        """The open invoices again, when the menu tab is shown again (changes in other tabs)."""
        chosen = {r["invoice_id"] for r in table.selected}
        table.rows = _rows()
        table.selected = [r for r in table.rows if r["invoice_id"] in chosen]
        for button in (lines_button, invoice_button):
            button.set_enabled(bool(table.selected))

    on_activated(reload)
