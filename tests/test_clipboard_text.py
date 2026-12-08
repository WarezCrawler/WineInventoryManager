"""The text of the Copy button of the lists (owner, 2026-12-08)."""
from winedb.clipboard_text import passes_filter, rows_as_text

COLUMNS = [{"name": "open", "label": "Edit", "field": "open"}, {"name": "id", "label": "No.", "field": "id"},
           {"name": "name", "label": "Name", "field": "name"}, {"name": "amount", "label": "Amount", "field": "amount"}]
ROWS = [{"id": 1, "name": "Æble\tØrsted", "amount": 160.0}, {"id": 2, "name": "Bent\nline 2", "amount": 12.5},
        {"id": 3, "name": None, "amount": None}]


def test_rows_are_tab_separated_with_a_heading_and_without_the_icon_column():
    assert rows_as_text(COLUMNS, ROWS, decimal=",") == (
        "No.\tName\tAmount\r\n1\tÆble Ørsted\t160\r\n2\tBent line 2\t12,5\r\n3\t\t\r\n")


def test_the_filter_works_as_on_screen():
    assert rows_as_text(COLUMNS, ROWS, "ørsted").splitlines() == ["No.\tName\tAmount", "1\tÆble Ørsted\t160"]
    assert passes_filter(ROWS[1], ["id", "name"], "") and not passes_filter(ROWS[2], ["id", "name"], "x")
