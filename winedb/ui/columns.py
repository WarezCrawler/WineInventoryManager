"""The column chooser of the lists (owner, 2026-11-28): a "Columns" button in the top bar of a list shows or
hides its columns. The choice is remembered per list in data\\columns.json (settings.hidden_columns())."""
from nicegui import ui

from winedb.clipboard_text import decimal_separator, passes_filter, rows_as_text
from winedb.settings import hidden_columns, save_hidden_columns


def column_chooser(table: ui.table, key: str) -> None:
    """Add the chooser to `table`. `key` names the list in columns.json. The first column (the number of the
    row) is always shown, so a row can still be picked."""
    names = [c["name"] for c in table.columns]
    always = names[0]
    hidden = set(hidden_columns(key)) & set(names) - {always}

    def apply() -> None:
        table.props["visible-columns"] = [n for n in names if n not in hidden]

    def toggle(name: str, shown: bool) -> None:
        if shown:
            hidden.discard(name)
        else:
            hidden.add(name)
        apply()
        try:
            save_hidden_columns(key, sorted(hidden))
        except (OSError, ValueError) as e:
            ui.notify(f"The column choice is not saved: {e}", type="warning")

    def copy_rows() -> None:
        """Copy the rows that pass the filter, with the shown columns, to paste into Excel."""
        shown = [c for c in table.columns if c["name"] not in hidden]
        rows = [r for r in table.rows if passes_filter(r, [c["field"] for c in shown], table.filter)]
        ui.clipboard.write(rows_as_text(shown, rows, decimal=decimal_separator()))
        ui.notify(f"{len(rows)} rows are copied. Paste them into Excel.", type="positive")

    with table.add_slot("top-right"):
        ui.button("Copy", icon="content_copy", on_click=copy_rows).props("flat dense no-caps").mark(f"copy-{key}") \
            .tooltip("Copy the rows (as filtered) with the shown columns, to paste into Excel")
        with ui.button("Columns", icon="view_column").props("flat dense no-caps").mark(f"columns-{key}"):
            with ui.menu(), ui.column().classes("gap-0 p-2"):
                for column in table.columns:
                    if column["name"] != always:
                        ui.checkbox(column["label"], value=column["name"] not in hidden,
                                    on_change=lambda e, name=column["name"]: toggle(name, e.value)) \
                            .props("dense").mark(f"column-{key}-{column['name']}")
    apply()
