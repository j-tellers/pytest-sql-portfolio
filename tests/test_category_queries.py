import psycopg
import pytest

from database import queries, test_setup

DUPLICATE_CATEGORY_NAME = "QA Same Name"
FIRST_CATEGORY_ID = 32010
SECOND_CATEGORY_ID = 32011


def test_baseline_category(read_only_db: psycopg.Connection):
    # Category 1 is the Beverages seed row, so any other result means the ID lookup returned the wrong row or column.
    result = queries.get_category_by_id(read_only_db, category_id=1)

    expected = queries.CategoryRow(category_id=1, category_name="Beverages")
    assert result == expected, f"Unexpected category 1: {result!r}"


# Two names match exactly one seed category each, and a name with no match must return an empty list instead of an error.
@pytest.mark.parametrize(
    ("category_name", "expected"),
    [
        pytest.param(
            "Beverages",
            [queries.CategoryRow(category_id=1, category_name="Beverages")],
            id="beverages",
        ),
        pytest.param(
            "Condiments",
            [queries.CategoryRow(category_id=2, category_name="Condiments")],
            id="condiments",
        ),
        pytest.param("QA Missing", [], id="not-found"),
    ],
)
def test_lookup_categories_by_name(
    read_only_db: psycopg.Connection,
    category_name: str,
    expected: list[queries.CategoryRow],
):
    result = queries.find_categories_by_name(read_only_db, category_name)

    # Compare the whole list so a missing, extra, or misordered row fails the test.
    assert result == expected, (
        f"Unexpected category lookup result for {category_name!r}: "
        f"{result!r}"
    )


def test_lookup_categories_by_name_returns_every_duplicate(
    writable_db: psycopg.Connection,
):
    # Insert two test-owned categories with the same name so the lookup proves it can return more than one exact match.
    test_setup.insert_category(
        writable_db,
        category_id=FIRST_CATEGORY_ID,
        category_name=DUPLICATE_CATEGORY_NAME,
    )
    test_setup.insert_category(
        writable_db,
        category_id=SECOND_CATEGORY_ID,
        category_name=DUPLICATE_CATEGORY_NAME,
    )

    # A single lookup must show both rows and no baseline or extra category sharing this test-only name.
    result = queries.find_categories_by_name(
        writable_db,
        DUPLICATE_CATEGORY_NAME,
    )

    expected = [
        queries.CategoryRow(
            category_id=FIRST_CATEGORY_ID,
            category_name=DUPLICATE_CATEGORY_NAME,
        ),
        queries.CategoryRow(
            category_id=SECOND_CATEGORY_ID,
            category_name=DUPLICATE_CATEGORY_NAME,
        ),
    ]
    # Sorting copies of the result and expectation makes the assertion independent of database row order.
    assert sorted(result, key=lambda row: row.category_id) == sorted(
        expected,
        key=lambda row: row.category_id,
    ), (
        f"Unexpected duplicate-name lookup result: {result!r}"
    )
