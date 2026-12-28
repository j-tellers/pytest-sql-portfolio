from datetime import date

import psycopg

from db import queries, test_setup

CUSTOMER_ID = "Q0000"
EARLY_ORDER_ID = 32000
VALID_ORDER_ID = 32001
MISSING_ORDER_DATE_ID = 32002
MISSING_SHIPPED_DATE_ID = 32003
CUSTOMER_COMPANY_NAME = "Portfolio integrity test customer"


def test_early_shipment_check_flags_only_ship_before_order(
    writable_db: psycopg.Connection,
):
    order_date = date(1997, 1, 3)
    later_date = date(1997, 1, 4)
    # This test defines its own date check: an order should not ship before it was placed.
    # Northwind has no constraint for this, so the database accepts the bad row we plant below.
    # The other orders confirm the check does not flag a valid shipment or an order missing either date.
    # Each new order is (order_id, order_date, shipped_date).
    new_orders = [
        (EARLY_ORDER_ID, order_date, date(1997, 1, 2)),
        (VALID_ORDER_ID, order_date, later_date),
        (MISSING_ORDER_DATE_ID, None, later_date),
        (MISSING_SHIPPED_DATE_ID, order_date, None),
    ]

    test_setup.insert_customer(
        writable_db,
        customer_id=CUSTOMER_ID,
        company_name=CUSTOMER_COMPANY_NAME,
    )
    test_setup.insert_orders(
        writable_db,
        customer_id=CUSTOMER_ID,
        new_orders=new_orders,
    )

    # Only the planted early shipment should be reported; flagging any other order would mean the check is too broad.
    result = queries.find_early_shipped_orders(writable_db, CUSTOMER_ID)
    assert result == [EARLY_ORDER_ID], (
        f"Unexpected early-shipment order IDs for {CUSTOMER_ID!r}: {result!r}"
    )
