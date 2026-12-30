"""Northwind queries under test; multi-column results use typed rows."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

import psycopg
from psycopg.rows import class_row


@dataclass(frozen=True)
class CategoryRow:
    category_id: int
    category_name: str


@dataclass(frozen=True)
class ProductRow:
    product_id: int
    product_name: str
    category_id: int | None
    discontinued: int


@dataclass(frozen=True)
class CustomerRow:
    customer_id: str
    company_name: str


@dataclass(frozen=True)
class OrderProductRow:
    order_id: int
    product_id: int
    product_name: str


@dataclass(frozen=True)
class CustomerOrderCountRow:
    customer_id: str
    order_count: int


@dataclass(frozen=True)
class DatedOrderRow:
    order_id: int
    order_date: date


@dataclass(frozen=True)
class CategoryInventoryRow:
    category_id: int
    product_count: int
    known_stock_count: int
    stock_total: int | None
    stock_average: Decimal | None
    stock_minimum: int | None
    stock_maximum: int | None
    stock_status: str


def get_category_by_id(
    connection: psycopg.Connection,
    category_id: int,
) -> CategoryRow | None:
    """Return the category_id and category_name for an ID, or None if it does not exist."""
    params = {"category_id": category_id}
    with connection.cursor(row_factory=class_row(CategoryRow)) as cursor:
        cursor.execute(
            "SELECT category_id, category_name "
            "FROM categories "
            "WHERE category_id = %(category_id)s",
            params,
        )
        return cursor.fetchone()


def get_product_by_id(
    connection: psycopg.Connection,
    product_id: int,
) -> ProductRow | None:
    """Return product_id, product_name, category_id, and discontinued for an ID, or None if absent."""
    params = {"product_id": product_id}
    with connection.cursor(row_factory=class_row(ProductRow)) as cursor:
        cursor.execute(
            "SELECT product_id, product_name, category_id, discontinued "
            "FROM products "
            "WHERE product_id = %(product_id)s",
            params,
        )
        return cursor.fetchone()


def find_products_by_category(
    connection: psycopg.Connection,
    category_id: int,
) -> list[ProductRow]:
    """Return complete product rows for the supplied category, sorted by product ID."""
    params = {"category_id": category_id}
    with connection.cursor(row_factory=class_row(ProductRow)) as cursor:
        cursor.execute(
            "SELECT product_id, product_name, category_id, discontinued "
            "FROM products "
            "WHERE category_id = %(category_id)s "
            "ORDER BY product_id",
            params,
        )
        return cursor.fetchall()


def update_category_name(
    connection: psycopg.Connection,
    category_id: int,
    category_name: str,
) -> None:
    """Update category_name for the supplied category_id."""
    params = {
        "category_id": category_id,
        "category_name": category_name,
    }
    with connection.cursor() as cursor:
        cursor.execute(
            "UPDATE categories "
            "SET category_name = %(category_name)s "
            "WHERE category_id = %(category_id)s",
            params,
        )


def delete_category(
    connection: psycopg.Connection,
    category_id: int,
) -> None:
    """Delete only the category with the supplied category ID."""
    params = {"category_id": category_id}
    with connection.cursor() as cursor:
        cursor.execute(
            "DELETE FROM categories "
            "WHERE category_id = %(category_id)s",
            params,
        )


def get_customer_by_id(
    connection: psycopg.Connection,
    customer_id: str,
) -> CustomerRow | None:
    """Return customer_id and company_name for an ID, or None if it does not exist."""
    params = {"customer_id": customer_id}
    with connection.cursor(row_factory=class_row(CustomerRow)) as cursor:
        cursor.execute(
            "SELECT customer_id, company_name "
            "FROM customers "
            "WHERE customer_id = %(customer_id)s",
            params,
        )
        return cursor.fetchone()


def delete_customer(
    connection: psycopg.Connection,
    customer_id: str,
) -> None:
    """Delete only the customer with the supplied customer ID."""
    params = {"customer_id": customer_id}
    with connection.cursor() as cursor:
        cursor.execute(
            "DELETE FROM customers "
            "WHERE customer_id = %(customer_id)s",
            params,
        )


def find_categories_by_name(
    connection: psycopg.Connection,
    category_name: str,
) -> list[CategoryRow]:
    """Return category_id and category_name rows whose name matches exactly."""
    # Return every match because Northwind does not enforce category-name uniqueness.
    params = {"category_name": category_name}
    with connection.cursor(row_factory=class_row(CategoryRow)) as cursor:
        cursor.execute(
            "SELECT category_id, category_name "
            "FROM categories "
            "WHERE category_name = %(category_name)s "
            "ORDER BY category_id, category_name",
            params,
        )
        return cursor.fetchall()


def find_order_products(
    connection: psycopg.Connection,
    order_id: int,
) -> list[OrderProductRow]:
    """Return order_id, product_id, and product_name for every line item in the order."""
    # Preserve each matching order-detail row so duplicate details remain visible to the test.
    params = {"order_id": order_id}
    with connection.cursor(row_factory=class_row(OrderProductRow)) as cursor:
        cursor.execute(
            "SELECT od.order_id, p.product_id, p.product_name "
            "FROM order_details AS od "
            "JOIN products AS p ON p.product_id = od.product_id "
            "WHERE od.order_id = %(order_id)s",
            params,
        )
        return cursor.fetchall()


def count_orders_by_customer(
    connection: psycopg.Connection,
    customer_ids: Sequence[str],
) -> list[CustomerOrderCountRow]:
    """Return customer_id and order_count rows sorted by customer ID."""
    # The inner join counts matching order rows and groups by customer ID.
    params = {"customer_ids": list(customer_ids)}
    with connection.cursor(row_factory=class_row(CustomerOrderCountRow)) as cursor:
        cursor.execute(
            "SELECT c.customer_id, COUNT(o.order_id) AS order_count "
            "FROM customers AS c "
            "JOIN orders AS o ON o.customer_id = c.customer_id "
            "WHERE c.customer_id = ANY(%(customer_ids)s) "
            "GROUP BY c.customer_id "
            "ORDER BY c.customer_id",
            params,
        )
        return cursor.fetchall()


def count_orders_including_zero_by_customer(
    connection: psycopg.Connection,
    customer_ids: Sequence[str],
) -> list[CustomerOrderCountRow]:
    """Return customer_id and order_count rows, including selected customers with no orders."""
    # Keep the customer filter on the preserved side of the left join and count only matched order keys.
    params = {"customer_ids": list(customer_ids)}
    with connection.cursor(row_factory=class_row(CustomerOrderCountRow)) as cursor:
        cursor.execute(
            "SELECT c.customer_id, COUNT(o.order_id) AS order_count "
            "FROM customers AS c "
            "LEFT JOIN orders AS o ON o.customer_id = c.customer_id "
            "WHERE c.customer_id = ANY(%(customer_ids)s) "
            "GROUP BY c.customer_id "
            "ORDER BY c.customer_id",
            params,
        )
        return cursor.fetchall()


def find_orders_in_date_range(
    connection: psycopg.Connection,
    customer_id: str,
    start_date: date,
    end_date: date,
) -> list[DatedOrderRow]:
    """Return order_id and order_date rows within the inclusive range, sorted by order ID."""
    # The inclusive bounds remain bound values so either endpoint can be asserted independently.
    params = {
        "customer_id": customer_id,
        "start_date": start_date,
        "end_date": end_date,
    }
    with connection.cursor(row_factory=class_row(DatedOrderRow)) as cursor:
        cursor.execute(
            "SELECT order_id, order_date "
            "FROM orders "
            "WHERE customer_id = %(customer_id)s "
            "AND order_date >= %(start_date)s "
            "AND order_date <= %(end_date)s "
            "ORDER BY order_id",
            params,
        )
        return cursor.fetchall()


def find_early_shipped_orders(
    connection: psycopg.Connection,
    customer_id: str,
) -> list[int]:
    """Return the sorted order IDs for the customer whose shipped date is before the order date."""
    # This test-defined date check is not a Northwind constraint and ignores unknown dates.
    params = {"customer_id": customer_id}
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT o.order_id "
            "FROM customers AS c "
            "JOIN orders AS o ON o.customer_id = c.customer_id "
            "WHERE c.customer_id = %(customer_id)s "
            "AND o.order_date IS NOT NULL "
            "AND o.shipped_date IS NOT NULL "
            "AND o.shipped_date < o.order_date "
            "ORDER BY o.order_id",
            params,
        )
        return [row[0] for row in cursor.fetchall()]


def summarize_category_inventory(
    connection: psycopg.Connection,
    category_ids: Sequence[int],
    minimum_products: int,
    sufficient_stock_threshold: int,
) -> list[CategoryInventoryRow]:
    """Summarize selected-category inventory and classify each retained category."""
    params = {
        "category_ids": list(category_ids),
        "minimum_products": minimum_products,
        "sufficient_stock_threshold": sufficient_stock_threshold,
    }
    with connection.cursor(row_factory=class_row(CategoryInventoryRow)) as cursor:
        cursor.execute(
            "WITH inventory AS ( "
            "    SELECT c.category_id, "
            "           COUNT(p.product_id) AS product_count, "
            "           COUNT(p.units_in_stock) AS known_stock_count, "
            "           SUM(p.units_in_stock) AS stock_total, "
            "           AVG(p.units_in_stock) AS stock_average, "
            "           MIN(p.units_in_stock) AS stock_minimum, "
            "           MAX(p.units_in_stock) AS stock_maximum "
            "    FROM categories AS c "
            "    LEFT JOIN products AS p ON p.category_id = c.category_id "
            "    WHERE c.category_id = ANY(%(category_ids)s::integer[]) "
            "    GROUP BY c.category_id "
            "    HAVING COUNT(p.product_id) >= %(minimum_products)s "
            ") "
            "SELECT category_id, "
            "       product_count, "
            "       known_stock_count, "
            "       stock_total, "
            "       stock_average, "
            "       stock_minimum, "
            "       stock_maximum, "
            "       CASE "
            "           WHEN product_count = 0 THEN 'empty' "
            "           WHEN known_stock_count = 0 THEN 'unknown' "
            "           WHEN stock_total >= %(sufficient_stock_threshold)s THEN 'stocked' "
            "           ELSE 'low' "
            "       END AS stock_status "
            "FROM inventory "
            "ORDER BY category_id",
            params,
        )
        return cursor.fetchall()