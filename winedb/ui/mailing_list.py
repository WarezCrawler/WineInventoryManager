"""Mailing list (version 1.x, item 2; replaces the Access form fKunder_Mailliste). Access showed the addresses
in one text box, separated by ";", for the user to copy into the address field of an email. This screen does
the same, with a button that copies them, and lists the customers below."""
from nicegui import ui

from winedb.db import connect
from winedb.masterdata import mailing_addresses, mailing_list
from winedb.ui.columns import column_chooser
from winedb.ui.labels import label

SEPARATOR = "; "


@ui.page("/mailing-list")
def mailing_list_page():
    conn = connect()
    try:
        customers = mailing_list(conn)
    finally:
        conn.close()
    addresses = mailing_addresses(customers)
    text = SEPARATOR.join(addresses)

    with ui.header().classes("items-center"):
        ui.label("Mailing list").classes("text-xl font-bold")
        ui.space()
        ui.link("Main menu", "/")

    with ui.column().classes("w-full max-w-4xl"):
        with ui.row():                       # layout (owner): the buttons above the form
            copy = ui.button("Copy addresses", icon="content_copy").props("no-caps")
            ui.button("Back", on_click=lambda: ui.navigate.to("/")).props("no-caps flat")
        ui.label(f"{len(addresses)} addresses from {len(customers)} customers: on the mailing list, not hidden, "
                 "with an email address. Paste them into the Bcc field of an email.").classes("text-sm")
        ui.textarea("Addresses", value=text).props("readonly outlined autogrow").classes("w-full").mark("addresses")
        columns = [{"name": c, "label": label(c), "field": c, "align": "left", "sortable": True}
                   for c in ("customer_id", "customer_name", "email")]
        table = ui.table(columns=columns, rows=customers, row_key="customer_id", pagination=20)
        table.classes("w-full").props("dense").mark("list")
        column_chooser(table, "mailing_list")

    def on_copy() -> None:
        ui.clipboard.write(text)
        ui.notify(f"{len(addresses)} addresses are copied.", type="positive")

    copy.on_click(on_copy)
    if not addresses:
        copy.disable()
