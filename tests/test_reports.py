"""Stock report, customer list, Excel export and consistency check (version 1.x)."""
from datetime import date, datetime

import openpyxl
import pytest

from winedb.db import connect
from winedb.invoices import cancel_line, create_header, save_line, set_deleted
from winedb.reports import (EXPORT_COLUMNS, SALE, STOCK_CHANGE, consistency_check, customer_list, export_path,
                            export_rows, stock_report, stock_totals, write_xlsx)


@pytest.fixture
def conn(tmp_path):
    c = connect(tmp_path / "t.db")
    c.executescript("""
        INSERT INTO warehouses (warehouse_id, warehouse_name) VALUES (1, 'Main'), (2, 'Fridge');
        INSERT INTO customers (customer_id, customer_name, postal_code, email, on_mailing_list, is_hidden) VALUES
            (7, 'Bent', 8000, 'b@example.dk', 1, 0), (8, 'anna', 2700, NULL, 0, NULL), (9, 'Hidden', 1000, NULL, 0, 1),
            (10, 'Bent', 2100, NULL, 0, 0);
        INSERT INTO items (item_id, item_code, name, vintage, item_type, is_discontinued) VALUES
            (1, 'A', 'Rosso', 2010, 'Rød', 0), (2, 'B', 'Blanc', 2011, 'Hvid', 0), (3, 'C', 'Gone', 2001, 'Rød', 1),
            (4, 'D', 'Amarone', 2012, 'Rød', 0), (5, 'E', 'Empty', 2013, 'Rød', 0);
        INSERT INTO stock_transactions (stock_line_id, created_at, item_id, warehouse_id, quantity, comment) VALUES
            (1, '2014-01-02 10:00:00', 1, 1, 24, 'Purchase'), (2, '2014-01-02 10:00:00', 2, 2, 6, NULL),
            (3, NULL, 3, 1, 5, NULL), (4, '2014-02-01 00:00:00', 4, 1, -1, 'Broken'),
            (5, '2014-02-01 00:00:00', 5, 1, 3, NULL), (6, '2014-02-02 00:00:00', 5, 1, -3, NULL);
    """)
    yield c
    c.close()


def line(item_id=1, quantity=2, **fields):
    return {"item_id": item_id, "warehouse_id": 1, "quantity": quantity, "sales_price": 100, "vat_rate": 0.25,
            "discount": 0, "cost_price": 50, **fields}


@pytest.fixture
def sales(conn):
    kept = create_header(conn, 7, warehouse_id=1, invoice_date="2014-03-01")
    save_line(conn, kept, line(quantity=2))
    cancel_line(conn, kept, save_line(conn, kept, line(quantity=9)))       # cancelled: left out
    deleted = create_header(conn, 8)
    save_line(conn, deleted, line(quantity=4))                            # deleted invoice: left out
    set_deleted(conn, deleted, True)
    return conn, kept


def test_stock_report_is_the_access_report_by_warehouse_type_name(sales):
    conn, _ = sales
    rows = stock_report(conn)
    # Stock other than 0 (item 5 is 0), negative stock shown (item 4), discontinued with stock shown (item 3).
    assert [(r["warehouse_name"], r["item_type"], r["name"], r["quantity"]) for r in rows] == [
        ("Fridge", "Hvid", "Blanc", 6), ("Main", "Rød", "Amarone", -1), ("Main", "Rød", "Gone", 5),
        ("Main", "Rød", "Rosso", 22)]
    assert [r["is_discontinued"] for r in rows] == [0, 0, 1, 0]
    assert stock_totals(rows) == [("Fridge", 6), ("Main", 26)]


def test_stock_report_can_include_the_lines_with_stock_0(sales):
    conn, _ = sales
    conn.executescript("""
        INSERT INTO items (item_id, item_code, name, vintage, item_type, is_discontinued) VALUES
            (6, 'F', 'Never moved', 2015, 'Rød', NULL), (7, 'G', 'Old empty', 2000, 'Rød', 1),
            (8, 'H', 'Old never moved', 2000, 'Rød', 1);
        INSERT INTO stock_transactions (item_id, warehouse_id, quantity) VALUES (7, 1, 4), (7, 1, -4);
    """)
    rows = stock_report(conn, include_zero=True)
    # Stock 0 of a discontinued item (7 and 8) is never shown.
    assert [(r["warehouse_name"], r["name"], r["quantity"]) for r in rows] == [
        ("Fridge", "Blanc", 6), ("Main", "Amarone", -1), ("Main", "Empty", 0), ("Main", "Gone", 5),
        ("Main", "Rosso", 22), ("(no stock movements)", "Never moved", 0)]   # no movements: last, no warehouse
    assert rows[-1]["warehouse_id"] is None
    assert stock_totals(rows) == [("Fridge", 6), ("Main", 26)]            # the totals do not change


def test_customer_list_has_the_customers_that_are_not_hidden_by_name_and_postal_code(conn):
    assert [(c["customer_id"], c["customer_name"]) for c in customer_list(conn)] == [
        (8, "anna"), (10, "Bent"), (7, "Bent")]
    assert set(customer_list(conn)[0]) == {"customer_id", "customer_name", "address", "postal_code", "city", "phone",
                                           "email", "on_mailing_list"}


def test_export_has_one_row_per_movement_and_counted_line(sales):
    conn, kept = sales
    rows = export_rows(conn)
    assert [r["change_type"] for r in rows] == [STOCK_CHANGE] * 6 + [SALE]
    sale = rows[-1]
    assert (sale["quantity"], sale["invoice_id"], sale["customer_name"], sale["amount_ex_vat"], sale["invoice_date"]) == (
        -2, kept, "Bent", 160.0, "2014-03-01")
    first = rows[0]
    assert (first["source_id"], first["date"], first["name"], first["warehouse_name"], first["quantity"]) == (
        1, "2014-01-02", "Rosso", "Main", 24)
    assert rows[2]["date"] is None and rows[2]["is_discontinued"] == 1


def test_consistency_check_passes_and_finds_a_difference(sales):
    conn, _ = sales
    checks = consistency_check(conn)
    assert [c["ok"] for c in checks] == [True, True, True]
    assert checks[0]["detail"] == "6 movements + 3 lines − 2 left out" and checks[1]["found"] == 32   # all wines, also discontinued
    rows = export_rows(conn)[:-1]                                         # an export that misses a row
    assert [c["ok"] for c in consistency_check(conn, rows)] == [False, False, False]


def test_excel_file_has_headings_numbers_and_dates(sales, tmp_path):
    conn, _ = sales
    target = write_xlsx(export_rows(conn), tmp_path / "out" / "export.xlsx")
    sheet = openpyxl.load_workbook(target).active
    assert [c.value for c in sheet[1]] == [h for _, h in EXPORT_COLUMNS]
    assert sheet.max_row == 8 and sheet.freeze_panes == "A2"
    assert sheet["C2"].value.date() == date(2014, 1, 2) and sheet["R2"].value == 24
    assert sheet["C4"].value is None and sheet["O4"].value == "Yes"       # no date; discontinued
    assert not (tmp_path / "out" / "export.xlsx.tmp").exists()


def test_export_file_name_is_in_the_data_folder_with_the_time(monkeypatch, tmp_path):
    monkeypatch.setenv("WINE_DB_PATH", str(tmp_path / "data" / "wine.db"))
    assert export_path(datetime(2026, 12, 8, 17, 5, 9)) == (
        tmp_path / "data" / "exports" / "Wine inventory 2026-12-08 170509.xlsx")
