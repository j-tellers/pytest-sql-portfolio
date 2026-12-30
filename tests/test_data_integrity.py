from datetime import date

import psycopg

from database import queries, test_setup

CUSTOMER_ID = "RICSU"
EARLY_ORDER_ID = 32000
MISSING_ORDER_DATE_ID = 32002


def test_early_shipment_check_flags_only_ship_before_order(
    writable_db: psycopg.Connection,
):
    order_date = date(1997, 1, 3)
    # This test defines its own date check: an order should not ship before it was placed.
    # RICSU's seed orders include valid shipments and an order with no shipped date, none of which should be flagged.
    # Northwind has no constraint for this rule, so we add a controlled early shipment and an order with no order date.
    # Each new order is (order_id, order_date, shipped_date).
    new_orders = [
        (EARLY_ORDER_ID, order_date, date(1997, 1, 2)),
        (MISSING_ORDER_DATE_ID, None, date(1997, 1, 4)),
    ]

    test_setup.insert_orders(
        writable_db,
        customer_id=CUSTOMER_ID,
        new_orders=new_orders,
    )

    # Only the planted early shipment should be reported; flagging any seed or null-date order would mean the check is too broad.
    result = queries.find_early_shipped_orders(writable_db, CUSTOMER_ID)
    assert result == [EARLY_ORDER_ID], (
        f"Unexpected early-shipment order IDs for {CUSTOMER_ID!r}: {result!r}"
    )
