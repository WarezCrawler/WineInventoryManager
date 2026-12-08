"""Settings screen (version 1.x, item 3; replaces the Access form fSettings). It edits settings.json in the data
folder (settings.py): the three invoice texts, the PDF folder, the logo, the colour of the heading bar and the
backup folder. At the top, the database backup and restore (backup.py; owner, 2026-12-08)."""
from nicegui import run, ui

from winedb.backup import backup_database, backup_folder, database_file, list_backups, restore_backup

from winedb.settings import KEYS, load_settings, settings_path, update_settings
from winedb.validation import ValidationError
from winedb.ui.tabs import MENU, close_tab, restart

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
        ui.link("Main menu", MENU)
    try:
        stored = load_settings()
    except ValueError as e:              # a broken file is never overwritten (every file in the data folder is protected)
        ui.label(f"The settings cannot be read: {e}").classes("text-negative")
        return

    with ui.card().classes("w-[44rem] max-w-full"):
        ui.label("Database backup").classes("text-lg font-bold")
        with ui.row():                   # layout (owner): the buttons above the list
            backup_button = ui.button("Back up the database now", icon="backup").props("no-caps")
            restore_button = ui.button("Restore selected backup", icon="settings_backup_restore")                 .props("no-caps outline color=negative")
        backup_info = ui.label("").classes("text-sm")
        backup_result = ui.label("").classes("text-sm").mark("backup-result")
        backups = ui.table(columns=[{"name": "name", "label": "Backup", "field": "name", "align": "left"},
                                    {"name": "kind", "label": "Kind", "field": "kind", "align": "left"},
                                    {"name": "created", "label": "Created", "field": "created", "align": "left"},
                                    {"name": "size_kb", "label": "Size (KB)", "field": "size_kb", "align": "right"}],
                           rows=[], row_key="name", pagination=5, selection="single")
        backups.classes("w-full").props("dense").mark("backups")

    with ui.column().classes("w-[44rem] max-w-full"):
        ui.label("Settings").classes("text-lg font-bold")
        with ui.row():                   # layout (owner): the buttons above the form
            save = ui.button("Save").props("no-caps")
            undo = ui.button("Undo").props("no-caps flat")
            ui.button("Back", on_click=close_tab).props("no-caps flat")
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
                            "To restore, select a backup in the list and click \"Restore selected backup\".")
        backups.rows = list_backups(folder)
        backups.selected = []
        restore_button.disable()

    def show_result(text: str, ok: bool) -> None:
        backup_result.text = text
        backup_result.classes(replace="text-sm " + ("text-positive" if ok else "text-negative"))

    async def confirm_restore(backup: dict) -> bool:
        """The warning; the restore button works only after the user types "restore" (owner, 2026-12-08)."""
        with ui.dialog().props("persistent") as dialog, ui.card().classes("w-[36rem] max-w-full"):
            ui.label("Restore a backup").classes("text-lg font-bold text-negative")
            ui.label(f"The database is replaced by the backup {backup['name']} ({backup['created']}). Everything "
                     "entered after that backup is lost.")
            ui.label("Just before, the program makes an automatic backup of the database as it is now, so you can "
                     "go back to it.").classes("text-sm")
            typed = ui.input("Type restore to confirm").props("outlined autofocus").classes("w-full").mark("confirm-text")
            with ui.row():
                go = ui.button("Restore", on_click=lambda: dialog.submit(True)).props("no-caps color=negative")                     .mark("confirm-restore")
                ui.button("Cancel", on_click=lambda: dialog.submit(False)).props("no-caps flat").mark("cancel-restore")
            go.disable()
            typed.on_value_change(lambda e: go.set_enabled((e.value or "").strip().lower() == "restore"))
        answer = await dialog
        dialog.delete()
        return bool(answer)

    async def on_restore() -> None:
        if not backups.selected:
            return
        backup = backups.selected[0]
        if not await confirm_restore(backup):
            return
        restore_button.disable()
        backup_button.disable()
        try:
            automatic = await run.io_bound(restore_backup, backup["path"], backup_folder(stored))
        except ValidationError as e:
            show_result(" ".join(e.problems), False)
            return
        except Exception as e:           # for example a locked database: show it, never stop the screen
            show_result(f"The restore failed: {e}. If the database looks wrong, restore the newest automatic backup.",
                        False)
            return
        finally:
            backup_button.enable()
            show_backups()
        ui.notify(f"The backup {backup['name']} is restored. The database as it was is saved as {automatic.name}.",
                  type="positive", close_button="OK", timeout=0)
        await restart()                  # all tabs close; every screen loads the restored data

    async def on_backup() -> None:
        backup_button.disable()
        try:
            target = await run.io_bound(backup_database, backup_folder(stored))
        except ValidationError as e:
            show_result(" ".join(e.problems), False)
            return
        except Exception as e:           # a disk or permission problem: show it, never stop the screen
            show_result(f"The backup failed: {e}", False)
            return
        finally:
            backup_button.enable()
        show_result(f"Saved and checked: {target}", True)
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
    restore_button.on_click(on_restore)
    backups.on_select(lambda e: restore_button.set_enabled(bool(e.selection)))
    show_backups()
