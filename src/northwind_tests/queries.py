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
