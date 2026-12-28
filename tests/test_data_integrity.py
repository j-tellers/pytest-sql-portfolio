from datetime import date

import psycopg

from northwind_tests.database import owned_rows_transaction
from northwind_tests.queries import find_early_shipped_orders


CUSTOMER_ID = "Q0000"
EARLY_ORDER_ID = 32000
ORDER_IDS = [EARLY_ORDER_ID, 32001, 32002, 32003]


def _find_owned_shipping_rows(connection: psycopg.Connection) -> list[tuple[str, str]]:
    # Report the owned customer and orders by table so availability and cleanup failures name the exact rows.
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT 'customers', customer_id FROM customers WHERE customer_id = %s "
            "UNION ALL "
            "SELECT 'orders', order_id::text FROM orders WHERE order_id = ANY(%s::smallint[])",
            (CUSTOMER_ID, ORDER_IDS),
        )
        return cursor.fetchall()


def _insert_shipping_cases(
    connection: psycopg.Connection,
    customer_id: str,
    orders: list[tuple[int, date | None, date | None]],
) -> None:
    with connection.cursor() as cursor:
        cursor.execute(
            "INSERT INTO customers (customer_id, company_name) VALUES (%s, %s)",
            (customer_id, "Portfolio integrity test customer"),
        )
        cursor.executemany(
            "INSERT INTO orders (order_id, customer_id, order_date, shipped_date) "
            "VALUES (%s, %s, %s, %s)",
            [(order_id, customer_id, ordered, shipped) for order_id, ordered, shipped in orders],
        )


def test_early_shipment_check_flags_only_ship_before_order() -> None:
    order_date = date(1997, 1, 3)
    later_date = date(1997, 1, 4)
    # This test defines its own date check: an order should not ship before it was placed.
    # Northwind has no constraint for this, so the database accepts the bad row we plant below.
    # The other orders cover a valid shipment and two unknown cases, with one missing date each.
    orders = [
        (EARLY_ORDER_ID, order_date, date(1997, 1, 2)),
        (32001, order_date, later_date),
        (32002, None, later_date),
        (32003, order_date, None),
    ]

    with owned_rows_transaction(_find_owned_shipping_rows) as connection:
        _insert_shipping_cases(connection, CUSTOMER_ID, orders)

        # After insertion, verify that the query flags exactly the planted violation.
        # Missing dates are unknown, so neither incomplete order should be flagged.
        result = find_early_shipped_orders(connection, CUSTOMER_ID)
        assert result == [EARLY_ORDER_ID], (
            f"Unexpected early-shipment order IDs for {CUSTOMER_ID!r}: {result!r}"
        )
