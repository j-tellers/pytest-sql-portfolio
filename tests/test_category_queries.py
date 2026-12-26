import pytest
import psycopg

from northwind_tests.queries import lookup_categories_by_name


def test_baseline_category(db_connection) -> None:
    params = {"category_id": 1}
    with db_connection.cursor() as cursor:
        cursor.execute("SET TRANSACTION READ ONLY")
        cursor.execute(
            "SELECT category_id, category_name FROM categories "
            "WHERE category_id = %(category_id)s",
            params,
        )
        result = cursor.fetchone()

    assert result == (1, "Beverages"), f"Unexpected category 1: {result!r}"


# Expected rows were checked against the pinned source and a separate baseline snapshot.
@pytest.mark.parametrize(
    ("category_name", "expected"),
    [
        pytest.param("Beverages", [(1, "Beverages")], id="beverages"),
        pytest.param("Condiments", [(2, "Condiments")], id="condiments"),
        pytest.param("QA Missing", [], id="not-found"),
    ],
)
def test_lookup_categories_by_name(
    db_connection: psycopg.Connection,
    category_name: str,
    expected: list[tuple[int, str]],
) -> None:
    result = lookup_categories_by_name(db_connection, category_name)

    # Compare complete results: an unexpected extra row must fail, even though category names are not unique.
    assert result == expected, (
        f"Unexpected category lookup result for {category_name!r}: "
        f"{result!r}"
    )
