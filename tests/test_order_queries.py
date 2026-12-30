import json
from collections import Counter
from datetime import date
from pathlib import Path

import psycopg
import pytest

from database import queries

DATE_BOUNDARY_CASES_FILE = (
    Path(__file__).parent / "data" / "date_boundary_cases.json"
)


def _load_date_boundary_cases() -> list[object]:
    cases = json.loads(DATE_BOUNDARY_CASES_FILE.read_text(encoding="utf-8"))
    params: list[object] = []
    for case in cases:
        expected = [
            queries.DatedOrderRow(
                order_id=row["order_id"],
                order_date=date.fromisoformat(row["order_date"]),
            )
            for row in case["expected"]
        ]
        params.append(
            pytest.param(
                case["customer_id"],
                date.fromisoformat(case["start_date"]),
                date.fromisoformat(case["end_date"]),
                expected,
                id=case["case_id"],
            )
        )
    return params


def test_lookup_products_for_order(read_only_db: psycopg.Connection):
    # Order 10248 has three line items, so the join must return exactly these three products.
    # A wrong join key or filter would add, drop, or duplicate products, and the comparison reports which rows differ.
    expected = [
        queries.OrderProductRow(
            order_id=10248,
            product_id=11,
            product_name="Queso Cabrales",
        ),
        queries.OrderProductRow(
            order_id=10248,
            product_id=42,
            product_name="Singaporean Hokkien Fried Mee",
        ),
        queries.OrderProductRow(
            order_id=10248,
            product_id=72,
            product_name="Mozzarella di Giovanni",
        ),
    ]

    result = queries.find_order_products(read_only_db, 10248)

    # The query has no ORDER BY, so compare row counts rather than list order; a duplicated product still fails.
    assert Counter(result) == Counter(expected), (
        f"Unexpected products for order 10248: {result!r}"
    )


def test_lookup_customer_order_counts(read_only_db: psycopg.Connection):
    # Count orders for two customers in one query to confirm the result is grouped per customer, not combined into one total.
    # ALFKI has 6 orders and ANATR has 4 in the seed data, so a wrong join, filter, or grouping changes these counts.
    expected = [
        queries.CustomerOrderCountRow(customer_id="ALFKI", order_count=6),
        queries.CustomerOrderCountRow(customer_id="ANATR", order_count=4),
    ]

    result = queries.count_orders_by_customer(read_only_db, ("ALFKI", "ANATR"))

    assert result == expected, f"Unexpected customer order counts: {result!r}"


def test_lookup_customer_order_counts_including_zero(
    read_only_db: psycopg.Connection,
):
    # ALFKI's six source orders are 10643, 10692, 10702, 10835, 10952, and 11011; FISSA has no order rows.
    # The left join must retain FISSA, and counting the nullable order key must report zero rather than one.
    expected = [
        queries.CustomerOrderCountRow(customer_id="ALFKI", order_count=6),
        queries.CustomerOrderCountRow(customer_id="FISSA", order_count=0),
    ]

    result = queries.count_orders_including_zero_by_customer(
        read_only_db,
        ("ALFKI", "FISSA"),
    )

    # Compare multiplicities without depending on result order, and ensure no extra customer groups are returned.
    assert Counter(result) == Counter(expected), (
        f"Unexpected customer order counts including zero: {result!r}"
    )


@pytest.mark.parametrize(
    ("customer_id", "start_date", "end_date", "expected"),
    _load_date_boundary_cases(),
)
def test_lookup_orders_in_date_range(
    read_only_db: psycopg.Connection,
    customer_id: str,
    start_date: date,
    end_date: date,
    expected: list[queries.DatedOrderRow],
):
    # ALFKI has orders on 1997-10-03 and 1997-10-13 and none in between, so each case checks one range endpoint.
    # A query using < or > instead of <= or >= would drop an endpoint order and fail the matching case.
    result = queries.find_orders_in_date_range(
        connection=read_only_db,
        customer_id=customer_id,
        start_date=start_date,
        end_date=end_date,
    )

    assert result == expected, (
        f"Unexpected date-boundary result for {customer_id} "
        f"from {start_date} through {end_date}: {result!r}"
    )
