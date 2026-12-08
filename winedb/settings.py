"""App configuration in settings.json, in the data folder, not in the database.
The database holds master data and transactions only.

All user data is in one folder, the data folder (config.data_dir()): the database, settings.json, the logo
and, by default, the invoice PDFs. The build keeps the whole folder (build.ps1), and a backup is a copy of it. The hidden columns of the lists are in
columns.json in the same folder (see the end of this module).

Keys:
  invoice_address, invoice_bank_details, invoice_payment_terms   text printed on invoices (English names of the
                                                                 Access tSettings entries)
  invoice_pdf_folder   folder where invoice PDFs are saved; empty = the folder "invoices" in the data folder
  logo_file            the company logo, a .png or .svg file; a name alone is looked up in the data folder
  header_colour        the background colour of the heading bar on every screen, as #RRGGBB or #RGB (for
                       example the background of the logo); empty = the standard blue. Read at start.
  backup_folder        folder for database backups (backup.py); empty = the folder "backups" in the data folder
"""
import json
import os
import re
import shutil
from pathlib import Path

from winedb.config import app_dir, data_dir

KEYS = ("invoice_address", "invoice_bank_details", "invoice_payment_terms", "invoice_pdf_folder", "logo_file",
        "header_colour", "backup_folder")
LOGO_TYPES = (".png", ".svg")


def settings_path() -> Path:
    """settings.json: WINE_SETTINGS_PATH if set, otherwise in the data folder."""
    env = os.environ.get("WINE_SETTINGS_PATH")
    return Path(env) if env else data_dir() / "settings.json"


def load_settings(path: Path | str | None = None) -> dict[str, str]:
    """All known keys; a missing file gives empty values. Unknown keys in the file are kept."""
    path = Path(path) if path is not None else settings_path()
    values = {k: "" for k in KEYS}
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            raise ValueError(f"{path} is not valid JSON: {e}") from e
        if not isinstance(data, dict):
            raise ValueError(f"{path} must contain a JSON object")
        values.update({k: ("" if v is None else str(v)) for k, v in data.items()})
    return values


def save_settings(values: dict[str, str], path: Path | str | None = None) -> None:
    """Write the file in one step (a crash cannot leave half a file)."""
    path = Path(path) if path is not None else settings_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(values, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def has_values(path: Path | str | None = None) -> bool:
    path = Path(path) if path is not None else settings_path()
    return path.exists() and any(v for v in load_settings(path).values())


def logo_path(settings: dict) -> Path | None:
    """The logo file from the setting `logo_file`, or None if it is not set, does not exist or is not a .png
    or .svg file. A name without a folder is looked up in the data folder."""
    name = (settings.get("logo_file") or "").strip().strip('"')
    if not name:
        return None
    path = Path(name)
    if not path.is_absolute():
        path = data_dir() / path
    return path if path.suffix.lower() in LOGO_TYPES and path.is_file() else None


def header_colours(settings: dict) -> tuple[str, str] | None:
    """(background, text) of the heading bar from the setting `header_colour`, or None for the standard colours
    (not set, or not a colour in the form #RRGGBB or #RGB). The text is dark on a light background and white
    on a dark one, so it can always be read."""
    value = (settings.get("header_colour") or "").strip()
    if not re.fullmatch(r"#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})", value):
        return None
    digits = value[1:] if len(value) == 7 else "".join(c * 2 for c in value[1:])
    red, green, blue = (int(digits[i:i + 2], 16) for i in (0, 2, 4))
    light = 0.299 * red + 0.587 * green + 0.114 * blue > 150          # perceived brightness, 0 to 255
    return f"#{digits.upper()}", ("#333333" if light else "#FFFFFF")


def _setting_problem(key: str, value: str) -> str | None:
    """The problem with one setting, or None. Empty is always allowed: it means the standard behaviour."""
    if not value:
        return None
    if key == "invoice_pdf_folder" and not Path(value).is_dir():
        return f"The PDF folder does not exist: {value}. Create it first, or leave the field empty."
    if key == "backup_folder" and not Path(value).is_dir():
        return f"The backup folder does not exist: {value}. Create it first, or leave the field empty."
    if key == "logo_file":
        if Path(value).suffix.lower() not in LOGO_TYPES:
            return "The logo must be a .png or .svg file."
        if logo_path({"logo_file": value}) is None:
            return f"The logo file does not exist: {value}. A name without a folder is looked up in the data folder."
    if key == "header_colour" and header_colours({"header_colour": value}) is None:
        return "Enter the heading colour as #RRGGBB or #RGB, for example #7B1E3A, or leave it empty."
    return None


def update_settings(changes: dict[str, str], path: Path | str | None = None) -> dict[str, str]:
    """Change settings from the settings screen and return all settings. Only the changed values are checked
    (validate on write), every problem is reported at once, and nothing is written if there is a problem. The
    other values in the file, also unknown keys, are kept."""
    from winedb.validation import ValidationError
    current = load_settings(path)
    clean = {}
    for key, value in changes.items():
        if key not in KEYS:
            raise ValueError(f"Unknown setting: {key}")
        clean[key] = (value or "").strip().strip('"') if key in ("invoice_pdf_folder", "logo_file", "header_colour",
                                                                 "backup_folder") \
            else (value or "").strip()
    problems = [p for p in (_setting_problem(k, v) for k, v in clean.items() if v != current[k]) if p]
    if problems:
        raise ValidationError(problems)
    values = {**current, **clean}
    save_settings(values, path)
    return values


def move_old_files() -> list[str]:
    """Move the files that earlier versions kept next to the program into the data folder (once, at start):
    settings.json, and logo.png, which then becomes the setting `logo_file`. A file is moved only if the data
    folder does not have it yet, so nothing is overwritten. Returns what was moved."""
    moved = []
    old_settings, new_settings = app_dir() / "settings.json", settings_path()
    if old_settings.is_file() and not new_settings.exists() and not os.environ.get("WINE_SETTINGS_PATH"):
        new_settings.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(old_settings, new_settings)
        moved.append(f"{old_settings} -> {new_settings}")
    old_logo, new_logo = app_dir() / "logo.png", data_dir() / "logo.png"
    if old_logo.is_file() and not new_logo.exists():
        new_logo.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(old_logo, new_logo)
        moved.append(f"{old_logo} -> {new_logo}")
        values = load_settings()
        if not values["logo_file"]:
            save_settings({**values, "logo_file": "logo.png"})
    return moved


# --- The columns the user hid in each list (data\columns.json; owner, 2026-11-28) ---
#
# The file holds the hidden columns per list, so a column that a later version adds is shown. It is user data,
# in the data folder, kept by the build like every file there.

def columns_path() -> Path:
    return data_dir() / "columns.json"


def _read_columns() -> dict:
    """The file as a dictionary; a missing file is empty. A broken file raises ValueError (it is never
    overwritten: every file in the data folder is protected)."""
    path = columns_path()
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        raise ValueError(f"{path} cannot be read: {e}") from e
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object")
    return data


def hidden_columns(table: str) -> list[str]:
    """The columns the user hid in this list; none if the file is missing or cannot be read (a screen must
    always open)."""
    try:
        entry = _read_columns().get(table)
    except ValueError:
        return []
    hidden = entry.get("hidden") if isinstance(entry, dict) else None
    return [str(n) for n in hidden] if isinstance(hidden, list) else []


def save_hidden_columns(table: str, hidden: list[str]) -> None:
    """Remember the hidden columns of this list. The other lists in the file are kept. Written in one step."""
    data = _read_columns()
    data[table] = {"hidden": sorted(set(hidden))}
    save_settings(data, columns_path())
