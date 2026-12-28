import psycopg

from db import queries, test_setup

CATEGORY_ID = 32000
CATEGORY_NAME = "QA Created"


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

    # The row is (category_id, category_name).
    expected = (CATEGORY_ID, CATEGORY_NAME)
    assert result == expected, f"Unexpected inserted category: {result!r}"
