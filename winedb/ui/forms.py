"""Shared parts of the master data screens (design doc §6.6; step 10): a list with a filter, an edit panel,
problems marked at the fields, and the confirmation dialog.

A screen is described by its fields; `master_screen()` builds the list, the panel and the buttons. The data
functions (winedb.masterdata) do the checks; this module only shows their result."""
import logging
from collections.abc import Callable
from dataclasses import dataclass

from nicegui import ui

from winedb.db import connect
from winedb.ui.columns import column_chooser
from winedb.ui.labels import label
from winedb.validation import ValidationError

log = logging.getLogger(__name__)


@dataclass
class Field:
    """One input of an edit panel. `kind`: text, suggest (text that suggests the values in the data), whole,
    number, flag, textarea. `suggest` returns the suggestions (called with a connection)."""
    name: str
    caption: str = ""
    kind: str = "text"
    suggest: Callable | None = None
    default: object = None


@dataclass
class Flag:
    """The "Delete" of a screen, as Access did it: a flag that hides the row and can be undone."""
    name: str                       # the column, for example is_discontinued
    show_caption: str               # the check box that also lists the flagged rows
    delete_caption: str             # the button that sets the flag
    restore_caption: str            # the button that removes it
    flagged_text: str               # shown on the panel of a flagged row
    question: str                   # the confirmation, with {id}
    done: str                       # the message after the flag is set, with {id}
    undone: str                     # the message after the flag is removed, with {id}
    set: Callable                   # set(conn, row_id, bool)


@dataclass
class Screen:
    title: str
    noun: str                       # "item", "customer", "warehouse"
    key: str                        # the id column
    columns: list[str]              # the list columns
    fields: list[Field]
    load: Callable                  # load(conn, include_flagged) -> rows
    get: Callable                   # get(conn, row_id) -> row
    save: Callable                  # save(conn, values, row_id) -> row_id
    flag: Flag | None = None
    no_delete_text: str = ""        # shown when the screen has no delete
    extra: Callable | None = None   # extra(): builds more UI below the panel; returns show(row_id or None)
    list_key: str | None = None     # the name of the list in columns.json; None = "<noun>_list"
    rows: list | None = None        # the layout: rows of field names, 3 columns (a field alone spans the row);
                                    # None = all fields in 2 columns. Toggle fields are in the button row.


class ToggleButton:
    """A yes/no field shown as a button that switches it on and off and shows the state (owner, 2026-11-28).
    The value is saved with Save, like the other fields."""

    def __init__(self, caption: str, name: str):
        self.caption, self._value, self._handlers = caption, False, []
        self.button = ui.button(on_click=lambda: self._set(not self._value)).mark(f"toggle-{name}")
        self.button.tooltip("Click to switch. Saved with Save.")
        self.props = self.button.props          # the problem marks work on every field the same way
        self._show()

    @property
    def value(self) -> bool:
        return self._value

    @value.setter
    def value(self, value) -> None:
        self._set(bool(value))

    def on_value_change(self, handler) -> None:
        self._handlers.append(handler)

    def _set(self, value: bool) -> None:
        self._value = value
        self._show()
        for handler in self._handlers:
            handler(None)

    def _show(self) -> None:
        on = self._value
        self.button.text = self.caption if on else f"Not {self.caption.lower()}"
        self.button.props(f"no-caps icon={'lock' if on else 'lock_open'} {'unelevated' if on else 'outline'}",
                          remove="unelevated outline icon")


def clear_mark(element) -> None:
    element.props.pop("error", None)
    element.props.pop("error-message", None)


def show_problems(error: ValidationError, inputs: dict, summary, what: str) -> None:
    """Show why an action failed: in red at each field concerned, in the summary line and in a pop-up."""
    for element in inputs.values():
        clear_mark(element)
    for name, message in error.fields.items():
        if name in inputs:
            inputs[name].props["error"] = True
            inputs[name].props["error-message"] = message
    summary.text = " ".join(error.problems)
    ui.notify(f"{what}: {summary.text}", type="negative", multi_line=True)


def watch_marks(inputs: dict) -> None:
    """A field loses its red mark when the user changes it."""
    for element in inputs.values():
        element.on_value_change(lambda _, element=element: clear_mark(element))


async def confirm(question: str, yes: str, marker: str) -> bool:
    """Ask before an action. The buttons have the markers <marker>-yes and <marker>-no (for the tests)."""
    with ui.dialog() as dialog, ui.card():
        ui.label(question)
        with ui.row():
            ui.button(yes, on_click=lambda: dialog.submit(True)).props("no-caps").mark(f"{marker}-yes")
            ui.button("Cancel", on_click=lambda: dialog.submit(False)).props("no-caps flat").mark(f"{marker}-no")
    answer = await dialog
    dialog.delete()
    return bool(answer)


def run_write(action: Callable, inputs: dict, summary, what: str):
    """Run a write function with a connection. Return its result, or None after the problem is shown. An
    unexpected error is shown too, never only written to the log."""
    conn = connect()
    try:
        return action(conn)
    except ValidationError as e:
        show_problems(e, inputs, summary, what)
    except Exception as e:  # noqa: BLE001  (never fail without a message)
        log.exception("%s", what)
        show_problems(ValidationError([f"Unexpected error: {e}"]), inputs, summary, what)
    finally:
        conn.close()
    return None


def make_input(f: Field, suggestions: list[str]):
    caption = f.caption or label(f.name)
    if f.kind == "flag":
        return ui.checkbox(caption)
    if f.kind == "whole":
        return ui.number(caption, precision=0).classes("w-full")
    if f.kind == "number":
        return ui.number(caption, format="%.2f").classes("w-full")
    if f.kind == "textarea":
        return ui.textarea(caption).props("autogrow").classes("w-full")
    if f.kind == "suggest":
        return ui.input(caption, autocomplete=suggestions).classes("w-full")
    return ui.input(caption).classes("w-full")


def shown_value(f: Field, value):
    """The value as the input can show it. A number field cannot show an old text value; it shows empty."""
    if f.kind in ("flag", "toggle"):
        return bool(value)
    if f.kind in ("whole", "number"):
        return value if isinstance(value, (int, float)) and not isinstance(value, bool) else None
    return "" if value is None else str(value)


class RecordForm:
    """The edit panel of a master data screen: the buttons, the fields and the `extra` part of the screen
    (for an item: its prices). The master screen shows it above its list; open_record_pane() shows it in a
    pane over another screen.

    `on_changed()` runs after a save or a (un)flag, `on_new()` after the form is cleared for a new row.
    `close` = (caption, handler) adds a close button next to the other buttons."""

    def __init__(self, s: Screen, on_changed: Callable = lambda: None, on_new: Callable = lambda: None,
                 close: tuple[str, Callable] | None = None):
        self.s, self.on_changed, self.on_new = s, on_changed, on_new
        self.state = {"id": None, "stored": {}, "unshown": set()}
        conn = connect()
        try:
            suggestions = {f.name: f.suggest(conn) if f.suggest else [] for f in s.fields}
        finally:
            conn.close()

        # Layout (owner): the buttons, then the form, then the list.
        with ui.card().classes("w-full"):
            self.panel_title = ui.label("").classes("text-lg font-bold")
            with ui.row().classes("items-center"):
                ui.button("Save", on_click=self.on_save).props("no-caps").mark("save")
                ui.button(f"New {s.noun}", on_click=self.new_row).props("no-caps flat")
                ui.button("Undo", on_click=lambda: self.load_row(self.state["id"]) if self.state["id"] else self.new_row())\
                    .props("no-caps flat")
                self.flag_button = ui.button("", on_click=self.on_flag).props("no-caps flat color=negative").mark("flag") \
                    if s.flag else None
                if close:
                    ui.button(close[0], on_click=close[1]).props("no-caps flat").mark("close-pane")
                if s.no_delete_text:
                    ui.label(s.no_delete_text).classes("text-sm opacity-70")
                inputs = {f.name: ToggleButton(f.caption or label(f.name), f.name) for f in s.fields if f.kind == "toggle"}
            self.problems = ui.label("").classes("text-negative")
            self.flag_text = ui.label("").classes("font-bold text-warning")
            by_name = {f.name: f for f in s.fields if f.kind != "toggle"}
            if s.rows:
                assert sorted(n for row in s.rows for n in row) == sorted(by_name), "every field must be in a row"
                with ui.grid(columns=3).classes("w-full gap-x-6"):
                    for row in s.rows:
                        for name in row:
                            inputs[name] = make_input(by_name[name], suggestions[name])
                            if len(row) == 1:
                                inputs[name].classes("col-span-3")
                        for _ in range(3 - len(row) if len(row) > 1 else 0):
                            ui.element("div")                       # keeps the next row starting in column 1
            else:
                with ui.grid(columns=2).classes("w-full gap-x-6"):
                    for f in by_name.values():
                        inputs[f.name] = make_input(f, suggestions[f.name])
        self.inputs = inputs
        self.show_extra = s.extra() if s.extra else None
        watch_marks(inputs)

    def set_values(self, row: dict) -> None:
        self.state["unshown"] = set()
        for f in self.s.fields:
            value = row.get(f.name, f.default)
            shown = shown_value(f, value)
            if f.kind in ("whole", "number") and value is not None and shown is None:
                self.state["unshown"].add(f.name)     # keep the old value unless the user types a new one
            self.inputs[f.name].value = shown
        self.problems.text = ""
        for element in self.inputs.values():
            clear_mark(element)

    def values(self) -> dict:
        result = {}
        for f in self.s.fields:
            value = self.inputs[f.name].value
            if f.name in self.state["unshown"] and value is None:
                value = self.state["stored"].get(f.name)
            result[f.name] = value
        return result

    def new_row(self) -> None:
        self.state["id"], self.state["stored"] = None, {}
        self.on_new()
        self.panel_title.text = f"New {self.s.noun}"
        self.flag_text.text = ""
        self.set_values({})
        if self.flag_button:
            self.flag_button.disable()
        if self.show_extra:
            self.show_extra(None)

    def load_row(self, row_id) -> None:
        s = self.s
        conn = connect()
        try:
            row = s.get(conn, row_id)
        finally:
            conn.close()
        if row is None:
            self.new_row()
            return
        self.state["id"], self.state["stored"] = row_id, row
        self.panel_title.text = f"{s.noun.capitalize()} {row_id}"
        self.set_values(row)
        if s.flag:
            flagged = bool(row.get(s.flag.name))
            self.flag_text.text = s.flag.flagged_text if flagged else ""
            self.flag_button.text = s.flag.restore_caption if flagged else s.flag.delete_caption
            self.flag_button.enable()
        if self.show_extra:
            self.show_extra(row_id)

    def on_save(self) -> None:
        s = self.s
        row_id = run_write(lambda conn: s.save(conn, self.values(), self.state["id"]), self.inputs, self.problems,
                           f"The {s.noun} is not saved")
        if row_id is None:
            return
        ui.notify(f"{s.noun.capitalize()} {row_id} is saved.", type="positive")
        self.on_changed()
        self.load_row(row_id)                          # stays on the row, so a new item can get its prices

    async def on_flag(self) -> None:
        s, row_id = self.s, self.state["id"]
        flagged = bool(self.state["stored"].get(s.flag.name))
        if not flagged and not await confirm(s.flag.question.format(id=row_id), s.flag.delete_caption, "flag"):
            return
        if run_write(lambda conn: s.flag.set(conn, row_id, not flagged) or True, self.inputs, self.problems,
                     f"The {s.noun} is not changed") is None:
            return
        ui.notify((s.flag.undone if flagged else s.flag.done).format(id=row_id), type="positive")
        self.on_changed()
        self.load_row(row_id)


def open_pane(build: Callable, on_close: Callable = lambda: None) -> None:
    """Open a pane (a wide dialog) over the current screen (owner, 2026-12-08: a record opened from a list or
    a report opens in a pane, so closing the pane returns to the list). `build(close)` builds the content;
    `close()` closes the pane. Escape and a click outside the pane also close it. `on_close()` runs after
    the pane is closed, for example to reload the list."""
    with ui.dialog().props("full-width") as dialog, ui.card().classes("w-full").mark("pane"):
        build(dialog.close)

    def closed(e) -> None:
        if not e.value:
            on_close()
            dialog.delete()

    dialog.on_value_change(closed)
    dialog.open()


def open_record_pane(s: Screen, row_id, on_close: Callable = lambda: None) -> None:
    """Open the record `row_id` of a master data screen in a pane, with its full edit panel."""
    def build(close) -> None:
        RecordForm(s, close=("Close", close)).load_row(row_id)
    open_pane(build, on_close)


def master_screen(s: Screen, open_id=None, links: tuple[tuple[str, str], ...] = ()) -> None:
    """Build a master data screen: header, edit panel (RecordForm), filter and list. `open_id` loads that row
    into the form at once; `links` are extra (caption, page) links in the header."""
    with ui.header().classes("items-center"):
        ui.label(s.title).classes("text-xl font-bold")
        ui.space()
        for caption, page in links:
            ui.link(caption, page)
        ui.link("Main menu", "/")

    form = RecordForm(s, on_changed=lambda: refresh_grid(), on_new=lambda: setattr(grid, "selected", []))

    with ui.row().classes("items-center gap-6"):
        search = ui.input("Filter the list").props("clearable dense").classes("w-80")
        show_flagged = ui.checkbox(s.flag.show_caption) if s.flag else None
    columns = [{"name": c, "label": "No." if c == s.key else label(c), "field": c, "align": "left", "sortable": True}
               for c in s.columns]
    grid = ui.table(columns=columns, rows=[], row_key=s.key, selection="single", pagination=12).props("dense").mark("list")
    grid.classes("w-full").bind_filter_from(search, "value")
    column_chooser(grid, s.list_key or f"{s.noun}_list")

    def flagged_rows(rows):
        flags = [f.name for f in s.fields if f.kind in ("flag", "toggle")] + ([s.flag.name] if s.flag else [])
        return [{**r, **{c: ("Yes" if r.get(c) else "") for c in flags if c in r}} for r in rows]

    def refresh_grid() -> None:
        conn = connect()
        try:
            grid.rows = flagged_rows(s.load(conn, bool(show_flagged.value) if show_flagged else False))
        finally:
            conn.close()

    if show_flagged:
        show_flagged.on_value_change(lambda _: refresh_grid())
    grid.on_select(lambda e: form.load_row(e.selection[0][s.key]) if e.selection else None)
    refresh_grid()
    form.new_row()
    if open_id is not None:
        form.load_row(open_id)                         # an unknown id leaves the form empty (new row)
        if form.state["id"] is not None:
            grid.selected = [r for r in grid.rows if r[s.key] == open_id]
