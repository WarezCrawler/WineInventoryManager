"""Stock change screen (design doc §6.2, replaces the Access form fVinlager_Change)."""
from nicegui import ui

from winedb.db import connect
from winedb.masterdata import get_item, list_warehouses
from winedb.stock import add_movement, movement_history, on_hand, wines_for_stock_change
from winedb.ui.columns import column_chooser
from winedb.ui.labels import label
from winedb.validation import ValidationError, now_text
from winedb.ui.tabs import MENU, close_tab, on_activated

DETAIL_COLUMNS = ("name", "vintage", "producer", "country", "bottle_size", "item_type")
# The history (owner, 2026-12-08): every movement and sale, 20 to a page, with the stock after each one.
HISTORY_COLUMNS = ("created_at", "movement_kind", "quantity", "stock_after", "invoice_id", "comment")
HISTORY_RIGHT = ("quantity", "stock_after", "invoice_id")


def _item_text(item: dict) -> str:
    """The text of a wine in the wine picker: code, name and vintage, then type and size, then a
    marker if the wine is discontinued."""
    extra = ", ".join(str(item[c]) for c in ("item_type", "bottle_size") if item[c])
    text = f"{item['item_code']} – {item['name']} {item['vintage']}" + (f" ({extra})" if extra else "")
    return text + (" (discontinued)" if item.get("is_discontinued") else "")


def _whole_number(value) -> int | float | None:
    return int(value) if isinstance(value, float) and value.is_integer() else value


def stock_change_form(wine_id: int | None = None, warehouse_id: int | None = None) -> None:
    """The stock change form: the buttons, the fields, the stock now and the latest movements. `wine_id` and
    `warehouse_id` are chosen at the start, if the pickers offer them."""
    conn = connect()
    try:
        items = wines_for_stock_change(conn)
        warehouses = list_warehouses(conn)
    finally:
        conn.close()

    # Layout (owner): the buttons, then the form, then the list.
    with ui.card().classes("w-full"):
        with ui.row():
            save = ui.button("Save").props("no-caps").mark("stock-save")
            ui.button("Cancel", on_click=close_tab).props("no-caps flat").mark("stock-close")
        problems = ui.label("").classes("text-negative")
        with ui.row().classes("w-full no-wrap items-start gap-8"):
            with ui.column().classes("w-[34rem]"):
                wine = ui.select({i["item_id"]: _item_text(i) for i in items}, label="Item (type the code or the name)",
                                 with_input=True, clearable=True).classes("w-full").mark("stock-item")
                details = ui.label("").classes("text-sm opacity-80")
                warehouse = ui.select({w["warehouse_id"]: w["warehouse_name"] or f"Warehouse {w['warehouse_id']}" for w in warehouses},
                                      label=label("warehouse_id"),
                                      value=warehouses[0]["warehouse_id"] if len(warehouses) == 1 else None)                    .classes("w-full").mark("stock-warehouse")
            with ui.column().classes("w-[34rem]"):
                quantity = ui.number(label="Quantity (negative to remove stock)", step=1, precision=0)                    .classes("w-full").mark("stock-quantity")
                comment = ui.input(label("comment")).classes("w-full").mark("stock-comment")
                date = ui.input(f"{label('created_at')} (YYYY-MM-DD HH:MM:SS)", value=now_text()).classes("w-full")
        stock_now = ui.label("").classes("font-bold")

    ui.label("Movements of this item in this warehouse, newest first").classes("text-lg font-bold")
    ui.label("The stock changes and the sales on invoices, with the stock after each one. Lines of deleted "
             "invoices and cancelled lines do not count.").classes("text-sm opacity-80")
    columns = [{"name": c, "label": label(c), "field": c, "align": "right" if c in HISTORY_RIGHT else "left"}
               for c in HISTORY_COLUMNS]
    history = ui.table(columns=columns, rows=[], row_key="key", pagination=20).props("dense").classes("w-full")        .mark("stock-history")
    column_chooser(history, "stock_movements")

    def refresh() -> None:
        """Show the item details, the stock now and after the change, and the movements."""
        conn = connect()
        try:
            item = get_item(conn, wine.value) if wine.value is not None else None
            details.text = " · ".join(f"{label(c)}: {item[c]}" for c in DETAIL_COLUMNS if item[c] is not None) if item else ""
            if item is None or warehouse.value is None:
                stock_now.text, history.rows = "", []
                return
            current = on_hand(conn, wine.value, warehouse.value)
            rows = movement_history(conn, wine.value, warehouse.value)
        finally:
            conn.close()
        change = _whole_number(quantity.value)
        after = f"; after this change: {current + change}" if isinstance(change, int) else ""
        stock_now.text = f"On-hand stock: {current}{after}"
        history.rows = rows

    def save_change() -> None:
        conn = connect()
        try:
            add_movement(conn, wine.value, warehouse.value, _whole_number(quantity.value), comment.value,
                         (date.value or "").strip())
        except ValidationError as e:
            problems.text = " ".join(e.problems)
            return
        finally:
            conn.close()
        problems.text = ""
        ui.notify("The stock change is saved.", type="positive")
        quantity.value, comment.value, date.value = None, "", now_text()
        refresh()

    for field in (wine, warehouse, quantity):
        field.on_value_change(lambda _: refresh())
    save.on_click(save_change)
    if wine_id in wine.options:
        wine.value = wine_id
    if warehouse_id in warehouse.options:
        warehouse.value = warehouse_id
    refresh()
    on_activated(refresh)                              # the stock again when the tab is shown again


@ui.page("/stock-change")
def stock_change_page(wine_id: int | None = None, warehouse_id: int | None = None):
    """`/stock-change?wine_id=10&warehouse_id=1` opens with that item and warehouse chosen (the edit icon of the
    stock report opens it so, in a tab)."""
    with ui.header().classes("items-center"):
        ui.label("Stock change").classes("text-xl font-bold")
        ui.space()
        ui.link("Mass stock registration", "/stock-mass")
        ui.link("Stock report", "/stock-report")
        ui.link("Main menu", MENU)
    stock_change_form(wine_id, warehouse_id)
