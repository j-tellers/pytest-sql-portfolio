import psycopg

from database import queries, test_setup

CATEGORY_ID = 32000
CATEGORY_NAME = "QA Created"
SEED_CATEGORY_ID = 1
SEED_CATEGORY_NAME = "Beverages"
UPDATED_CATEGORY_NAME = "QA Updated"
OTHER_CATEGORY_ID = 2
OTHER_CATEGORY_NAME = "Condiments"


def test_insert_category_reads_back_supplied_values(
    writable_db: psycopg.Connection,
):
    # Insert a category, then read it back in the same transaction to confirm the database stored exactly the supplied values.
    # The fixture rolls back the insert afterward, so the seed data is never changed.
    test_setup.insert_category(
        writable_db,
        category_id=CATEGORY_ID,
        category_name=CATEGORY_NAME,
    )

    result = queries.get_category_by_id(writable_db, CATEGORY_ID)

    expected = queries.CategoryRow(
        category_id=CATEGORY_ID,
        category_name=CATEGORY_NAME,
    )
    assert result == expected, f"Unexpected inserted category: {result!r}"


def test_update_category_name_preserves_category_id(
    writable_db: psycopg.Connection,
):
    # Confirm the seed category starts with its known name so the test proves the update changes an existing value.
    # The fixture rolls back the update afterward, keeping the seed category available to other tests.
    original = queries.get_category_by_id(writable_db, SEED_CATEGORY_ID)
    assert original == queries.CategoryRow(
        category_id=SEED_CATEGORY_ID,
        category_name=SEED_CATEGORY_NAME,
    ), (
        f"Unexpected original category: {original!r}"
    )

    queries.update_category_name(
        writable_db,
        category_id=SEED_CATEGORY_ID,
        category_name=UPDATED_CATEGORY_NAME,
    )
    result = queries.get_category_by_id(writable_db, SEED_CATEGORY_ID)

    expected = queries.CategoryRow(
        category_id=SEED_CATEGORY_ID,
        category_name=UPDATED_CATEGORY_NAME,
    )
    assert result == expected, f"Unexpected updated category: {result!r}"

    # A different seed category must stay unchanged, catching an update that is not limited to the requested ID.
    other = queries.get_category_by_id(writable_db, OTHER_CATEGORY_ID)
    assert other == queries.CategoryRow(
        category_id=OTHER_CATEGORY_ID,
        category_name=OTHER_CATEGORY_NAME,
    ), (
        f"Unexpected other category: {other!r}"
    )
