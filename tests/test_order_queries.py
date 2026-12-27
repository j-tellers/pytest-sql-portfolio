import psycopg

from northwind_tests.queries import lookup_products_for_order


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
