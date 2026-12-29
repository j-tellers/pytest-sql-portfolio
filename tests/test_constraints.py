import psycopg
import pytest

from db import queries, test_setup

SEED_CATEGORY_ID = 1
SEED_CATEGORY_NAME = "Beverages"
DUPLICATE_CATEGORY_NAME = "QA Duplicate"


def test_category_primary_key_rejects_existing_seed_id(
    writable_db: psycopg.Connection,
):
    # PostgreSQL should reject inserting a second category with the existing seed category ID.
    # This controlled duplicate proves the primary-key constraint is active without assuming category names are unique.
    with pytest.raises(psycopg.errors.UniqueViolation):
        with writable_db.transaction():
            test_setup.insert_category(
                writable_db,
                category_id=SEED_CATEGORY_ID,
                category_name=DUPLICATE_CATEGORY_NAME,
            )

    original = queries.get_category_by_id(writable_db, SEED_CATEGORY_ID)

    # The row is (category_id, category_name); the savepoint recovery must leave the seed row unchanged.
    expected = (SEED_CATEGORY_ID, SEED_CATEGORY_NAME)
    assert original == expected, (
        f"Unexpected category row after duplicate-ID violation: {original!r}"
    )
