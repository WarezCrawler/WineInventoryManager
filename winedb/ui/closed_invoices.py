"""Closed invoices (step 10; replaces the list of the Access form fFaktura_genaaben). The user picks a closed
invoice and opens its Invoice screen, which has the button "Reopen invoice"."""
from nicegui import ui

from winedb.db import connect
from winedb.invoices import closed_invoices
from winedb.ui.columns import column_chooser
from winedb.ui.labels import label
from winedb.ui.tabs import MENU, on_activated, open_tab

NO_CUSTOMER = "(no customer)"


def _rows() -> list[dict]:
    conn = connect()
    try:
        rows = closed_invoices(conn)
    finally:
        conn.close()
    return [{**r, "customer_name": r["customer_name"] or NO_CUSTOMER, "invoice_date": (r["invoice_date"] or "")[:10],
             "is_deleted": "Yes" if r["is_deleted"] else ""} for r in rows]


@ui.page("/invoices/closed")
def closed_invoices_page():
    with ui.header().classes("items-center"):
        ui.label("Closed invoices").classes("text-xl font-bold")
        ui.space()
        ui.link("Main menu", MENU)

    ui.label("Pick an invoice and open it. Its Invoice screen has the buttons \"Reopen invoice\" and \"Copy invoice\".").classes("text-sm")
    open_button = ui.button("Open invoice", on_click=lambda: open_tab(f"/invoice/{table.selected[0]['invoice_id']}",
                                                                      f"Invoice {table.selected[0]['invoice_id']}"))
    open_button.props("no-caps").disable()
    search = ui.input("Filter the list").props("clearable dense").classes("w-80")
    columns = [{"name": c, "label": label(c), "field": c, "align": "left", "sortable": True}
               for c in ("invoice_id", "customer_id", "customer_name", "invoice_date", "is_deleted")]
    table = ui.table(columns=columns, row_key="invoice_id", selection="single", pagination=15, rows=_rows())
    table.classes("w-full").props("dense").mark("list").bind_filter_from(search, "value")
    column_chooser(table, "closed_invoices")
    table.on_select(lambda e: open_button.set_enabled(bool(e.selection)))

    def reload() -> None:
        """The closed invoices again, when the tab is shown again (an invoice reopened in another tab)."""
        chosen = {r["invoice_id"] for r in table.selected}
        table.rows = _rows()
        table.selected = [r for r in table.rows if r["invoice_id"] in chosen]
        open_button.set_enabled(bool(table.selected))

    on_activated(reload)
