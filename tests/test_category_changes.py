import psycopg

from northwind_tests.database import owned_rows_transaction, rollback_connection


CATEGORY_ID = 32000
CATEGORY_NAME = "QA Created"


def _read_categories(connection: psycopg.Connection) -> list[tuple[int, str]]:
    with connection.cursor() as cursor:
        cursor.execute("SELECT category_id, category_name FROM categories ORDER BY category_id")
        return cursor.fetchall()


def _find_owned_category(connection: psycopg.Connection) -> list[tuple[int, str]]:
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT category_id, category_name FROM categories WHERE category_id = %s",
            (CATEGORY_ID,),
        )
        return cursor.fetchall()


def test_insert_category_reads_back_supplied_values() -> None:
    # The helper refuses to write if the ID is taken, rolls back, and confirms the owned row is gone from a fresh connection.
    with owned_rows_transaction(_find_owned_category) as connection:
        # Snapshot every category in the same transaction before the insert so the comparison below covers the whole table.
        baseline_categories = _read_categories(connection)

        with connection.cursor() as cursor:
            cursor.execute(
                "INSERT INTO categories (category_id, category_name) VALUES (%s, %s)",
                (CATEGORY_ID, CATEGORY_NAME),
            )

        created_category = _find_owned_category(connection)
        assert created_category == [(CATEGORY_ID, CATEGORY_NAME)], (
            f"Unexpected inserted category: {created_category!r}"
        )

    # The helper only checks the owned row, so also confirm the rollback left every baseline category unchanged.
    with rollback_connection() as connection:
        categories_after_rollback = _read_categories(connection)
    assert categories_after_rollback == baseline_categories, (
        "Category rows changed after the test transaction rolled back"
    )
