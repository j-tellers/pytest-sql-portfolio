from collections import Counter
from decimal import Decimal

import psycopg

from database import queries, test_setup


def test_category_inventory_report_for_seed_categories(
    read_only_db: psycopg.Connection,
):
    # These seed categories have five, six, and seven products, so they exercise both sides of the product-count boundary.
    expected = [
        queries.CategoryInventoryRow(
            category_id=5,
            product_count=7,
            known_stock_count=7,
            stock_total=308,
            stock_average=Decimal("44"),
            stock_minimum=21,
            stock_maximum=104,
            stock_status="stocked",
        ),
        queries.CategoryInventoryRow(
            category_id=6,
            product_count=6,
            known_stock_count=6,
            stock_total=165,
            stock_average=Decimal("27.5"),
            stock_minimum=0,
            stock_maximum=115,
            stock_status="stocked",
        ),
        queries.CategoryInventoryRow(
            category_id=7,
            product_count=5,
            known_stock_count=5,
            stock_total=100,
            stock_average=Decimal("20"),
            stock_minimum=4,
            stock_maximum=35,
            stock_status="low",
        ),
    ]
    category_ids = [5, 6, 7]

    # The complete report checks each aggregate and includes category 6 exactly at the sufficient-stock threshold.
    result = queries.summarize_category_inventory(
        read_only_db,
        category_ids=category_ids,
        minimum_products=0,
        sufficient_stock_threshold=165,
    )
    assert Counter(result) == Counter(expected), (
        f"Unexpected inventory report for seed categories: {result!r}"
    )

    # A minimum of six retains the exact-count category and excludes the category with five products.
    result = queries.summarize_category_inventory(
        read_only_db,
        category_ids=category_ids,
        minimum_products=6,
        sufficient_stock_threshold=165,
    )
    assert Counter(result) == Counter([expected[0], expected[1]]), (
        f"Unexpected inventory report for minimum product count 6: {result!r}"
    )

    result = queries.summarize_category_inventory(
        read_only_db,
        category_ids=category_ids,
        minimum_products=8,
        sufficient_stock_threshold=165,
    )
    assert result == [], (
        f"Inventory report should be empty above the largest product count: {result!r}"
    )

    result = queries.summarize_category_inventory(
        read_only_db,
        category_ids=[],
        minimum_products=0,
        sufficient_stock_threshold=165,
    )
    assert result == [], (
        f"An empty category-ID selection must not create synthetic groups: {result!r}"
    )


def test_category_inventory_report_with_unknown_and_empty_stock(
    writable_db: psycopg.Connection,
):
    # Controlled categories distinguish a known zero mixed with NULL, all unknown stock, and no products.
    test_setup.insert_category_inventory(writable_db)
    expected = [
        queries.CategoryInventoryRow(
            category_id=32100,
            product_count=2,
            known_stock_count=1,
            stock_total=0,
            stock_average=Decimal("0"),
            stock_minimum=0,
            stock_maximum=0,
            stock_status="low",
        ),
        queries.CategoryInventoryRow(
            category_id=32102,
            product_count=1,
            known_stock_count=0,
            stock_total=None,
            stock_average=None,
            stock_minimum=None,
            stock_maximum=None,
            stock_status="unknown",
        ),
        queries.CategoryInventoryRow(
            category_id=32103,
            product_count=0,
            known_stock_count=0,
            stock_total=None,
            stock_average=None,
            stock_minimum=None,
            stock_maximum=None,
            stock_status="empty",
        ),
    ]

    # The left join must retain the empty category, and NULL aggregates must remain distinct from known zero.
    result = queries.summarize_category_inventory(
        writable_db,
        category_ids=[32100, 32102, 32103],
        minimum_products=0,
        sufficient_stock_threshold=10,
    )
    assert Counter(result) == Counter(expected), (
        f"Unexpected inventory report for controlled edge cases: {result!r}"
    )
