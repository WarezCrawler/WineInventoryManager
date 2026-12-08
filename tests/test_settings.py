import pytest

from winedb import settings
from winedb.settings import KEYS, has_values, load_settings, logo_path, move_old_files, save_settings, settings_path


def test_missing_file_gives_empty_known_keys(tmp_path):
    values = load_settings(tmp_path / "settings.json")
    assert set(values) == set(KEYS) and not any(values.values())
    assert not has_values(tmp_path / "settings.json")


def test_save_and_load_round_trip_with_special_characters(tmp_path):
    path = tmp_path / "sub" / "settings.json"
    save_settings({"invoice_address": "Æble\nÅrhus", "invoice_pdf_folder": "C:\Faktura\\"}, path)
    values = load_settings(path)
    assert values["invoice_address"] == "Æble\nÅrhus" and values["invoice_pdf_folder"] == "C:\Faktura\\"
    assert has_values(path) and not list(path.parent.glob("*.tmp"))


def test_invalid_json_is_reported_not_ignored(tmp_path):
    (tmp_path / "settings.json").write_text("{not json", encoding="utf-8")
    with pytest.raises(ValueError, match="not valid JSON"):
        load_settings(tmp_path / "settings.json")


def test_path_can_be_overridden(monkeypatch, tmp_path):
    monkeypatch.setenv("WINE_SETTINGS_PATH", str(tmp_path / "x.json"))
    assert settings_path() == tmp_path / "x.json"


def test_settings_are_in_the_data_folder(monkeypatch, tmp_path):
    monkeypatch.delenv("WINE_SETTINGS_PATH", raising=False)
    monkeypatch.setenv("WINE_DB_PATH", str(tmp_path / "data" / "wine_inventory.db"))
    assert settings_path() == tmp_path / "data" / "settings.json"
    assert "logo_file" in KEYS


def test_logo_is_a_png_or_svg_named_in_the_settings(monkeypatch, tmp_path):
    monkeypatch.setenv("WINE_DB_PATH", str(tmp_path / "wine.db"))
    for name in ("logo.png", "logo.SVG", "logo.jpg"):
        (tmp_path / name).write_bytes(b"x")
    assert logo_path({"logo_file": "logo.png"}) == tmp_path / "logo.png"          # a name: in the data folder
    assert logo_path({"logo_file": " logo.SVG "}) == tmp_path / "logo.SVG"
    assert logo_path({"logo_file": str(tmp_path / "logo.png")}) == tmp_path / "logo.png"   # a full path
    assert logo_path({"logo_file": "logo.jpg"}) is None                           # only .png and .svg
    assert logo_path({"logo_file": "missing.png"}) is None
    assert logo_path({"logo_file": ""}) is None and logo_path({}) is None


def test_old_files_next_to_the_program_move_into_the_data_folder(monkeypatch, tmp_path):
    program = tmp_path / "program"
    program.mkdir()
    monkeypatch.setattr(settings, "app_dir", lambda: program)
    monkeypatch.delenv("WINE_SETTINGS_PATH", raising=False)
    monkeypatch.setenv("WINE_DB_PATH", str(program / "data" / "wine_inventory.db"))
    save_settings({"invoice_address": "Firm", "invoice_pdf_folder": "C:/pdf"}, program / "settings.json")
    (program / "logo.png").write_bytes(b"png")
    assert len(move_old_files()) == 2
    data = program / "data"
    assert not (program / "settings.json").exists() and not (program / "logo.png").exists()
    values = load_settings(data / "settings.json")
    assert (values["invoice_address"], values["invoice_pdf_folder"], values["logo_file"]) == ("Firm", "C:/pdf", "logo.png")
    assert (data / "logo.png").read_bytes() == b"png"
    assert move_old_files() == []                                               # once only


def test_the_move_never_overwrites_a_file_in_the_data_folder(monkeypatch, tmp_path):
    program = tmp_path / "program"
    (program / "data").mkdir(parents=True)
    monkeypatch.setattr(settings, "app_dir", lambda: program)
    monkeypatch.delenv("WINE_SETTINGS_PATH", raising=False)
    monkeypatch.setenv("WINE_DB_PATH", str(program / "data" / "wine_inventory.db"))
    save_settings({"invoice_address": "old"}, program / "settings.json")
    save_settings({"invoice_address": "new", "logo_file": "mine.svg"}, program / "data" / "settings.json")
    (program / "logo.png").write_bytes(b"old logo")
    move_old_files()
    assert load_settings(program / "data" / "settings.json")["invoice_address"] == "new"
    assert (program / "settings.json").exists()                                 # left where it is
    assert load_settings(program / "data" / "settings.json")["logo_file"] == "mine.svg"   # a set logo stays


def test_header_colour_with_readable_text():
    from winedb.settings import header_colours
    assert header_colours({"header_colour": "#ffffff"}) == ("#FFFFFF", "#333333")     # the logo background: dark text
    assert header_colours({"header_colour": " #1a3 "}) == ("#11AA33", "#FFFFFF")      # dark green: white text
    assert header_colours({"header_colour": "#5898D4"}) == ("#5898D4", "#FFFFFF")
    for value in ("", "white", "#12345", "123456", None):
        assert header_colours({"header_colour": value}) is None                       # the standard colours
    assert header_colours({}) is None


def test_header_css_is_for_every_screen_and_empty_without_a_colour():
    from winedb.ui.theme import header_css
    css = header_css({"header_colour": "#FFFFFF"})
    assert ".q-header { background-color: #FFFFFF !important; color: #333333 !important;" in css
    assert ".q-header a { color: inherit; }" in css                    # the links in the bar take its text colour
    assert header_css({"header_colour": ""}) == ".q-header a { color: inherit; }\n"   # standard colours


def test_hidden_columns_are_remembered_per_list_in_the_data_folder(monkeypatch, tmp_path):
    from winedb.settings import columns_path, hidden_columns, save_hidden_columns
    monkeypatch.setenv("WINE_DB_PATH", str(tmp_path / "data" / "wine.db"))
    assert columns_path() == tmp_path / "data" / "columns.json"
    assert hidden_columns("invoice_lines") == []                                # no file yet: nothing hidden
    save_hidden_columns("invoice_lines", ["discount", "price_type", "discount"])
    save_hidden_columns("open_invoices", ["customer_id"])
    assert hidden_columns("invoice_lines") == ["discount", "price_type"]         # the other list is kept
    assert hidden_columns("open_invoices") == ["customer_id"]
    save_hidden_columns("open_invoices", [])
    assert hidden_columns("open_invoices") == [] and hidden_columns("invoice_lines") == ["discount", "price_type"]


def test_a_broken_columns_file_is_never_overwritten(monkeypatch, tmp_path):
    from winedb.settings import columns_path, hidden_columns, save_hidden_columns
    monkeypatch.setenv("WINE_DB_PATH", str(tmp_path / "wine.db"))
    columns_path().write_text("{broken", encoding="utf-8")
    assert hidden_columns("invoice_lines") == []                                # the screen still opens
    with pytest.raises(ValueError, match="cannot be read"):
        save_hidden_columns("invoice_lines", ["discount"])
    assert columns_path().read_text(encoding="utf-8") == "{broken"               # protected: left as it is


# --- Settings screen (version 1.x, item 3) ---

from winedb.settings import update_settings  # noqa: E402
from winedb.validation import ValidationError  # noqa: E402


def test_update_checks_only_changed_values_and_keeps_the_rest(monkeypatch, tmp_path):
    monkeypatch.setenv("WINE_DB_PATH", str(tmp_path / "wine.db"))
    path = tmp_path / "settings.json"
    # An old value that breaks a rule (a folder that is gone) never stops a change of another value.
    save_settings({**{k: "" for k in KEYS}, "invoice_pdf_folder": str(tmp_path / "gone"), "extra": "kept"}, path)
    values = update_settings({"invoice_address": " Vej 1\n8000 Århus "}, path)
    assert values["invoice_address"] == "Vej 1\n8000 Århus"
    assert load_settings(path)["extra"] == "kept" and load_settings(path)["invoice_pdf_folder"].endswith("gone")


def test_update_reports_every_problem_and_writes_nothing(monkeypatch, tmp_path):
    monkeypatch.setenv("WINE_DB_PATH", str(tmp_path / "wine.db"))
    path = tmp_path / "settings.json"
    save_settings({k: "" for k in KEYS}, path)
    before = path.read_text(encoding="utf-8")
    with pytest.raises(ValidationError) as e:
        update_settings({"invoice_pdf_folder": str(tmp_path / "missing"), "logo_file": "logo.jpg",
                         "header_colour": "red", "invoice_address": "x"}, path)
    assert len(e.value.problems) == 3
    with pytest.raises(ValidationError, match="does not exist"):
        update_settings({"logo_file": "logo.png"}, path)            # a .png that is not in the data folder
    assert path.read_text(encoding="utf-8") == before


def test_update_accepts_good_and_empty_values(monkeypatch, tmp_path):
    monkeypatch.setenv("WINE_DB_PATH", str(tmp_path / "wine.db"))
    path = tmp_path / "settings.json"
    (tmp_path / "logo.svg").write_text("<svg/>", encoding="utf-8")
    (tmp_path / "pdfs").mkdir()
    values = update_settings({"invoice_pdf_folder": f'"{tmp_path / "pdfs"}"', "logo_file": "logo.svg",
                              "header_colour": "#7b1e3a"}, path)
    assert (values["invoice_pdf_folder"], values["logo_file"], values["header_colour"]) == (
        str(tmp_path / "pdfs"), "logo.svg", "#7b1e3a")
    assert update_settings({"invoice_pdf_folder": "", "logo_file": ""}, path)["logo_file"] == ""
    with pytest.raises(ValueError, match="Unknown setting"):
        update_settings({"colour": "#fff"}, path)
