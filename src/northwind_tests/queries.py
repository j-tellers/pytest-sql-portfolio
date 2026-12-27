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
