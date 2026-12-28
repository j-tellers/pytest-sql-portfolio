"""Insert test-owned rows that tests need before running a query; these inserts are setup, not the code under test."""

from collections.abc import Sequence
from datetime import date

import psycopg


def insert_category(
    connection: psycopg.Connection,
    category_id: int,
    category_name: str,
) -> None:
    params = {
        "category_id": category_id,
        "category_name": category_name,
    }
    with connection.cursor() as cursor:
        cursor.execute(
            "INSERT INTO categories (category_id, category_name) "
            "VALUES (%(category_id)s, %(category_name)s)",
            params,
        )


def insert_customer(
    connection: psycopg.Connection,
    customer_id: str,
    company_name: str,
) -> None:
    params = {
        "customer_id": customer_id,
        "company_name": company_name,
    }
    with connection.cursor() as cursor:
        cursor.execute(
            "INSERT INTO customers (customer_id, company_name) "
            "VALUES (%(customer_id)s, %(company_name)s)",
            params,
        )


def insert_orders(
    connection: psycopg.Connection,
    customer_id: str,
    new_orders: Sequence[tuple[int, date | None, date | None]],
) -> None:
    """Insert (order_id, order_date, shipped_date) rows, all belonging to the given customer."""
    params = [
        (order_id, customer_id, order_date, shipped_date)
        for order_id, order_date, shipped_date in new_orders
    ]
    with connection.cursor() as cursor:
        cursor.executemany(
            "INSERT INTO orders (order_id, customer_id, order_date, shipped_date) "
            "VALUES (%s, %s, %s, %s)",
            params,
        )