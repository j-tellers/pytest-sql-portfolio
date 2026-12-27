from datetime import date
from pathlib import Path
from typing import Any

import psycopg
import pytest

from northwind_tests.data import load_json_cases
from northwind_tests.queries import (
    lookup_customer_order_counts,
    lookup_orders_in_date_range,
    lookup_products_for_order,
)


DATE_BOUNDARY_CASES_FILE = (
    Path(__file__).parent / "data" / "date_boundary_cases.json"
)


def test_lookup_products_for_order(db_connection: psycopg.Connection) -> None:
    # These exact tuples come from the independent step 1b order-detail and product snapshot.
    expected = [
        (10248, 11, "Queso Cabrales"),
        (10248, 42, "Singaporean Hokkien Fried Mee"),
        (10248, 72, "Mozzarella di Giovanni"),
    ]

    with db_connection.cursor() as cursor:
        cursor.execute("SET TRANSACTION READ ONLY")

    result = lookup_products_for_order(db_connection, 10248)

    # Sorting compares the complete collection without relying on SQL row order.
    # Sorting lists also retains duplicate rows, unlike converting the result to a set.
    assert sorted(result) == sorted(expected), (
        f"Unexpected product result for order 10248: {result!r}"
    )


def test_lookup_customer_order_counts(db_connection: psycopg.Connection) -> None:
    # These exact counts come from manually counting the independently listed baseline order records.
    # This test also verifies the complete two-group result, not only the total across both customers.
    expected = [
        ("ALFKI", 6),
        ("ANATR", 4),
    ]

    with db_connection.cursor() as cursor:
        cursor.execute("SET TRANSACTION READ ONLY")

    result = lookup_customer_order_counts(db_connection, ("ALFKI", "ANATR"))

    # Sorting compares both customer groups without assuming SQL row order.
    # Sorting lists retains duplicate rows, unlike converting the result to a set or dictionary.
    assert sorted(result) == sorted(expected), (
        f"Unexpected customer order counts: {result!r}"
    )


@pytest.mark.parametrize(
    "case",
    load_json_cases(DATE_BOUNDARY_CASES_FILE, id_field="case_id"),
)
def test_lookup_orders_in_date_range(
    db_connection: psycopg.Connection,
    case: dict[str, Any],
) -> None:
    customer_id = case["customer_id"]

    # JSON stores dates as strings; convert them to date objects for the query and comparison.
    start_date = date.fromisoformat(case["start_date"])
    end_date = date.fromisoformat(case["end_date"])

    # These expected rows come from the independent step 1b order snapshot.
    expected = [
        (order_id, date.fromisoformat(order_date))
        for order_id, order_date in case["expected"]
    ]

    # The read-only transaction makes the test's baseline-preservation intent explicit.
    with db_connection.cursor() as cursor:
        cursor.execute("SET TRANSACTION READ ONLY")

    result = lookup_orders_in_date_range(
        connection=db_connection,
        customer_id=customer_id,
        start_date=start_date,
        end_date=end_date,
    )

    # Sorting compares complete results without assuming SQL row order.
    # Sorting retains duplicate rows, unlike conversion to a set or dictionary.
    assert sorted(result) == sorted(expected), (
        f"Unexpected date-boundary result for {customer_id} "
        f"from {start_date} through {end_date}: {result!r}"
    )
