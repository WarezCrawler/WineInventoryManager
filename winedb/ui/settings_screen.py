"""Settings screen (version 1.x, item 3; replaces the Access form fSettings). It edits settings.json in the data
folder (settings.py): the three invoice texts, the PDF folder, the logo and the colour of the heading bar."""
from nicegui import ui

from winedb.settings import KEYS, load_settings, settings_path, update_settings
from winedb.validation import ValidationError

# (key, caption, help, multi-line)
FIELDS = (
    ("invoice_address", "Invoice: company address", "Printed at the bottom of each invoice.", True),
    ("invoice_bank_details", "Invoice: bank details", "Printed at the bottom of each invoice.", True),
    ("invoice_payment_terms", "Invoice: payment terms", "Printed at the bottom of each invoice.", True),
    ("invoice_pdf_folder", "Invoice PDF folder",
     "The folder must exist. Empty: the folder \"invoices\" in the data folder.", False),
    ("logo_file", "Logo file (.png or .svg)",
     "A full path, or a file name in the data folder. Empty: no logo.", False),
    ("header_colour", "Colour of the heading bar (#RRGGBB)",
     "For example the background colour of the logo. Empty: the standard blue. Used from the next start.", False),
)
assert {f[0] for f in FIELDS} == set(KEYS)


@ui.page("/settings")
def settings_page():
    with ui.header().classes("items-center"):
        ui.label("Advanced settings").classes("text-xl font-bold")
        ui.space()
        ui.link("Main menu", "/")
    try:
        stored = load_settings()
    except ValueError as e:              # a broken file is never overwritten (every file in the data folder is protected)
        ui.label(f"The settings cannot be read: {e}").classes("text-negative")
        return

    with ui.column().classes("w-[44rem] max-w-full"):
        with ui.row():                   # layout (owner): the buttons above the form
            save = ui.button("Save").props("no-caps")
            undo = ui.button("Undo").props("no-caps flat")
            ui.button("Back", on_click=lambda: ui.navigate.to("/")).props("no-caps flat")
        ui.label(f"File: {settings_path()}").classes("text-xs opacity-70")
        problems = ui.label("").classes("text-negative")
        inputs = {}
        for key, caption, help_text, multi in FIELDS:
            field = (ui.textarea if multi else ui.input)(caption, value=stored[key]).props("outlined").classes("w-full")
            field.mark(key)
            ui.label(help_text).classes("text-xs opacity-70 -mt-2")
            inputs[key] = field

    def on_save() -> None:
        nonlocal stored
        changes = {k: f.value or "" for k, f in inputs.items() if (f.value or "") != stored[k]}
        if not changes:
            ui.notify("Nothing is changed.")
            return
        try:
            stored = update_settings(changes)
        except ValidationError as e:
            problems.text = " ".join(e.problems)
            return
        except ValueError as e:
            problems.text = str(e)
            return
        problems.text = ""
        for k, f in inputs.items():
            f.value = stored[k]
        note = " The colour of the heading bar changes at the next start." if "header_colour" in changes else ""
        ui.notify("The settings are saved." + note, type="positive")

    def on_undo() -> None:
        for k, f in inputs.items():
            f.value = stored[k]
        problems.text = ""

    save.on_click(on_save)
    undo.on_click(on_undo)
