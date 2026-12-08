"""Settings screen (version 1.x, item 3; replaces the Access form fSettings). It edits settings.json in the data
folder (settings.py): the three invoice texts, the PDF folder, the logo, the colour of the heading bar and the
backup folder. At the top, the database backup (backup.py; owner, 2026-12-08)."""
from nicegui import run, ui

from winedb.backup import backup_database, backup_folder, database_file, list_backups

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
    ("backup_folder", "Backup folder",
     "Where \"Back up the database now\" saves the copies. The folder must exist. A folder outside the program folder "
     "(for example in Dropbox) also protects against the loss of the disk. Empty: the folder \"backups\" in the data "
     "folder.", False),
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

    with ui.card().classes("w-[44rem] max-w-full"):
        ui.label("Database backup").classes("text-lg font-bold")
        backup_button = ui.button("Back up the database now", icon="backup").props("no-caps")
        backup_info = ui.label("").classes("text-sm")
        backup_result = ui.label("").classes("text-sm").mark("backup-result")
        backups = ui.table(columns=[{"name": "name", "label": "Backup", "field": "name", "align": "left"},
                                    {"name": "created", "label": "Created", "field": "created", "align": "left"},
                                    {"name": "size_kb", "label": "Size (KB)", "field": "size_kb", "align": "right"}],
                           rows=[], row_key="name", pagination=5).classes("w-full").props("dense").mark("backups")

    with ui.column().classes("w-[44rem] max-w-full"):
        ui.label("Settings").classes("text-lg font-bold")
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

    def show_backups() -> None:
        folder = backup_folder(stored)
        backup_info.text = (f"Copies the database ({database_file()}) to {folder}. The program can stay open. "
                            f"To restore a backup: close the program, move {database_file().name} out of the data "
                            f"folder, copy the backup into it and rename the copy to {database_file().name}.")
        backups.rows = list_backups(folder)

    async def on_backup() -> None:
        backup_button.disable()
        try:
            target = await run.io_bound(backup_database, backup_folder(stored))
        except ValidationError as e:
            backup_result.text = " ".join(e.problems)
            backup_result.classes(replace="text-sm text-negative")
            return
        except Exception as e:           # a disk or permission problem: show it, never stop the screen
            backup_result.text = f"The backup failed: {e}"
            backup_result.classes(replace="text-sm text-negative")
            return
        finally:
            backup_button.enable()
        backup_result.text = f"Saved and checked: {target}"
        backup_result.classes(replace="text-sm text-positive")
        ui.notify("The database is backed up.", type="positive")
        show_backups()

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
        show_backups()                   # the backup folder may have changed

    def on_undo() -> None:
        for k, f in inputs.items():
            f.value = stored[k]
        problems.text = ""

    save.on_click(on_save)
    undo.on_click(on_undo)
    backup_button.on_click(on_backup)
    show_backups()
