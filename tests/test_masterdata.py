"""Master data read functions on a small hand-made database."""
from winedb.db import connect
from winedb.masterdata import get_item, list_items, list_warehouses


def test_items_sorted_by_code_and_one_item_by_id(tmp_path):
    conn = connect(tmp_path / "t.db")
    conn.execute("INSERT INTO items (item_id, item_code, name, vintage, country) VALUES (2, 'B', 'Vin Å', 2010, 'Frankrig'), (1, 'C', 'X', 2011, NULL)")
    assert [i["item_code"] for i in list_items(conn)] == ["B", "C"]
    assert get_item(conn, 2)["country"] == "Frankrig"   # data stays as it is
    assert get_item(conn, 99) is None


def test_warehouses_sorted_by_id(tmp_path):
    conn = connect(tmp_path / "t.db")
    conn.execute("INSERT INTO warehouses (warehouse_id, warehouse_name) VALUES (2, 'Fridge'), (1, 'Main')")
    assert list_warehouses(conn) == [{"warehouse_id": 1, "warehouse_name": "Main"}, {"warehouse_id": 2, "warehouse_name": "Fridge"}]


# --- Mailing list (version 1.x, item 2) ---

from winedb.masterdata import mailing_addresses, mailing_list  # noqa: E402


def test_mailing_list_has_the_customers_of_the_access_query_trimmed_and_by_name(tmp_path):
    conn = connect(tmp_path / "t.db")
    conn.executescript("""
        INSERT INTO customers (customer_id, customer_name, email, on_mailing_list, is_hidden) VALUES
            (1, 'Bent', 'bent@example.dk ', 1, 0),      -- trailing space in the data: trimmed
            (2, 'Æble', 'aeble@example.dk', 1, NULL),    -- not hidden
            (3, 'anna', 'ANNA@example.dk', 1, 0),
            (4, 'Hidden', 'h@example.dk', 1, 1),         -- hidden: left out
            (5, 'Off', 'off@example.dk', 0, 0),          -- not on the list
            (6, 'Empty', '  ', 1, 0),                    -- no address
            (7, 'None', NULL, 1, 0),
            (8, 'Anna again', 'anna@example.dk', 1, 0);  -- the same address as customer 3
    """)
    customers = mailing_list(conn)
    assert [(c["customer_id"], c["email"]) for c in customers] == [
        (3, "ANNA@example.dk"), (8, "anna@example.dk"), (1, "bent@example.dk"), (2, "aeble@example.dk")]  # Æ after Z
    assert mailing_addresses(customers) == ["ANNA@example.dk", "bent@example.dk", "aeble@example.dk"]
    conn.close()
