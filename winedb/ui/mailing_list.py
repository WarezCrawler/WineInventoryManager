"""Mailing list (version 1.x, item 2; replaces the Access form fKunder_Mailliste). Access showed the addresses
in one text box, separated by ";", for the user to copy into the address field of an email. This screen does
the same, with a button that copies them, and lists the customers below. Ticking customers in the list
limits the addresses to them (owner, 2026-12-08)."""
from nicegui import ui

from winedb.db import connect
from winedb.masterdata import mailing_addresses, mailing_list
from winedb.ui.columns import column_chooser
from winedb.ui.labels import label
from winedb.ui.tabs import MENU, close_tab

SEPARATOR = "; "


@ui.page("/mailing-list")
def mailing_list_page():
    conn = connect()
    try:
        customers = mailing_list(conn)
    finally:
        conn.close()
    order = {c["customer_id"]: n for n, c in enumerate(customers)}

    with ui.header().classes("items-center"):
        ui.label("Mailing list").classes("text-xl font-bold")
        ui.space()
        ui.link("Main menu", MENU)

    with ui.column().classes("w-full"):
        with ui.row():                       # layout (owner): the buttons above the form
            copy = ui.button("Copy addresses", icon="content_copy").props("no-caps")
            clear = ui.button("Clear the selection", on_click=lambda: select([])).props("no-caps flat")
            ui.button("Back", on_click=close_tab).props("no-caps flat")
        info = ui.label("").classes("text-sm").mark("info")
        text = ui.textarea("Addresses").props("readonly outlined autogrow").classes("w-full").mark("addresses")
        search = ui.input("Filter the list").props("clearable dense").classes("w-80")
        columns = [{"name": c, "label": label(c), "field": c, "align": "left", "sortable": True}
                   for c in ("customer_id", "customer_name", "email")]
        # Tick customers to send to a part of the list only (owner, 2026-12-08); nothing ticked = all of them.
        table = ui.table(columns=columns, rows=customers, row_key="customer_id", pagination=20, selection="multiple")
        table.classes("w-full").props("dense").mark("list").bind_filter_from(search, "value")
        column_chooser(table, "mailing_list")

    def chosen() -> list[dict]:
        """The ticked customers in the order of the list, or all customers if none is ticked."""
        return sorted(table.selected, key=lambda c: order[c["customer_id"]]) if table.selected else customers

    def show() -> None:
        addresses = mailing_addresses(chosen())
        text.value = SEPARATOR.join(addresses)
        if table.selected:
            info.text = (f"{len(addresses)} addresses from the {len(table.selected)} ticked customers. "
                         "Paste them into the Bcc field of an email.")
        else:
            info.text = (f"{len(addresses)} addresses from all {len(customers)} customers: on the mailing list, not "
                         "hidden, with an email address. Tick customers below to use only those. Paste the addresses "
                         "into the Bcc field of an email.")
        copy.set_enabled(bool(addresses))
        clear.set_enabled(bool(table.selected))

    def select(rows: list[dict]) -> None:
        table.selected = rows
        show()

    def on_copy() -> None:
        addresses = mailing_addresses(chosen())
        ui.clipboard.write(SEPARATOR.join(addresses))
        ui.notify(f"{len(addresses)} addresses are copied.", type="positive")

    copy.on_click(on_copy)
    table.on_select(lambda _: show())
    show()
