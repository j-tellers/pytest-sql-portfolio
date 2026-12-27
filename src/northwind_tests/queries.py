from datetime import date

import psycopg


def lookup_categories_by_name(
    connection: psycopg.Connection,
    category_name: str,
) -> list[tuple[int, str]]:
    # Bind the name as a value, not SQL text.
    # Return every match because Northwind does not enforce category-name uniqueness.
    params = {"category_name": category_name}
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT category_id, category_name "
            "FROM categories "
            "WHERE category_name = %(category_name)s "
            "ORDER BY category_id, category_name",
            params,
        )
        return cursor.fetchall()


def lookup_products_for_order(
    connection: psycopg.Connection,
    order_id: int,
) -> list[tuple[int, int, str]]:
    # Bind the order ID as a value so no caller input becomes SQL text.
    # Preserve each matching order-detail row so duplicate detail rows remain visible to the test.
    params = {"order_id": order_id}
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT od.order_id, p.product_id, p.product_name "
            "FROM order_details AS od "
            "JOIN products AS p ON p.product_id = od.product_id "
            "WHERE od.order_id = %(order_id)s",
            params,
        )
        return cursor.fetchall()


def lookup_customer_order_counts(
    connection: psycopg.Connection,
    customer_ids: tuple[str, str],
) -> list[tuple[str, int]]:
    # Bind both customer IDs so neither value becomes SQL text.
    # The inner join counts matching order rows and groups by customer ID.
    params = {"first_customer_id": customer_ids[0], "second_customer_id": customer_ids[1]}
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT c.customer_id, COUNT(o.order_id) AS order_count "
            "FROM customers AS c "
            "JOIN orders AS o ON o.customer_id = c.customer_id "
            "WHERE c.customer_id IN "
            "(%(first_customer_id)s, %(second_customer_id)s) "
            "GROUP BY c.customer_id "
            "ORDER BY c.customer_id",
            params,
        )
        return cursor.fetchall()


def lookup_orders_in_date_range(
    connection: psycopg.Connection,
    customer_id: str,
    start_date: date,
    end_date: date,
) -> list[tuple[int, date]]:
    # Bind customer and both date bounds so the range comparison remains an inclusive SQL boundary.
    params = {
        "customer_id": customer_id,
        "start_date": start_date,
        "end_date": end_date,
    }
    with connection.cursor() as cursor:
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
    # This test-defined date check (not a Northwind constraint) reports only orders with both dates known and an early shipment.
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
