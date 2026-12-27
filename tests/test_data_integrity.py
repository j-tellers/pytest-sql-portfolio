from collections.abc import Callable
from contextlib import AbstractContextManager
from datetime import date

import psycopg

from northwind_tests.queries import find_early_shipped_orders


def _shipping_rows_exist(
    connection: psycopg.Connection,
    customer_id: str,
    order_ids: list[int],
) -> bool:
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT EXISTS (SELECT 1 FROM customers WHERE customer_id = %s) "
            "OR EXISTS (SELECT 1 FROM orders WHERE order_id = ANY(%s::smallint[]))",
            (customer_id, order_ids),
        )
        row = cursor.fetchone()
    assert row is not None, "Expected one row from the shipping data existence check"
    return row[0]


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


def test_early_shipment_check_flags_only_ship_before_order(
    rollback_connection: Callable[[], AbstractContextManager[psycopg.Connection]],
) -> None:
    customer_id = "Q0000"
    early_order_id = 32000
    order_date = date(1997, 1, 3)
    later_date = date(1997, 1, 4)
    # This test defines its own date check: an order should not ship before it was placed.
    # Northwind has no constraint for this, so the database accepts the bad row we plant below.
    # The other orders cover a valid shipment and two unknown cases, with one missing date each.
    orders = [
        (early_order_id, order_date, date(1997, 1, 2)),
        (32001, order_date, later_date),
        (32002, None, later_date),
        (32003, order_date, None),
    ]
    order_ids = [order_id for order_id, _, _ in orders]
    ids = f"customer {customer_id!r}, orders {order_ids}"

    ids_available = False
    try:
        with rollback_connection() as connection:
            assert not _shipping_rows_exist(connection, customer_id, order_ids), (
                f"Test IDs are already in use: {ids}"
            )
            ids_available = True
            _insert_shipping_cases(connection, customer_id, orders)

            # After insertion, verify that the query flags exactly the planted violation.
            # Missing dates are unknown, so neither incomplete order should be flagged.
            result = find_early_shipped_orders(connection, customer_id)
            assert result == [early_order_id], (
                f"Unexpected early-shipment order IDs for {customer_id!r}: {result!r}"
            )
    finally:
        # Check from a fresh connection after rollback, even if the test failed after inserting rows.
        if ids_available:
            with rollback_connection() as connection:
                assert not _shipping_rows_exist(connection, customer_id, order_ids), (
                    f"Test rows remain after rollback: {ids}"
                )
