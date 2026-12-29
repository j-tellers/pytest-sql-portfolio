import psycopg
import pytest

from db import queries, test_setup

SEED_CATEGORY_ID = 1
SEED_CATEGORY_NAME = "Beverages"
DUPLICATE_CATEGORY_NAME = "QA Duplicate"
NULL_CATEGORY_ID = 32001
MISSING_CATEGORY_ID = 32000
INVALID_PRODUCT_ID = 32000
INVALID_PRODUCT_NAME = "QA Missing Category"
DISCONTINUED = 0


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


def test_product_foreign_key_rejects_missing_category(
    writable_db: psycopg.Connection,
):
    # A product must reference an existing category, while the null case is intentionally excluded because it does not exercise this foreign key.
    # This controlled insert uses test-owned IDs far outside the seed range and names every required product field.
    writable_db.execute("SAVEPOINT product_foreign_key_test")
    with pytest.raises(psycopg.errors.ForeignKeyViolation):
        test_setup.insert_product(
            writable_db,
            product_id=INVALID_PRODUCT_ID,
            product_name=INVALID_PRODUCT_NAME,
            category_id=MISSING_CATEGORY_ID,
            discontinued=DISCONTINUED,
        )

    # Recovering the savepoint before the query confirms PostgreSQL rejected the row rather than leaving a failed transaction.
    writable_db.execute("ROLLBACK TO SAVEPOINT product_foreign_key_test")
    writable_db.execute("RELEASE SAVEPOINT product_foreign_key_test")
    result = queries.get_product_by_id(writable_db, INVALID_PRODUCT_ID)
    assert result is None, (
        f"Rejected product unexpectedly remained after foreign-key violation: {result!r}"
    )


def test_category_name_rejects_null(
    writable_db: psycopg.Connection,
):
    # PostgreSQL must require a category name even though the test is only attempting to insert a new, test-owned category.
    # This controlled null value uses an ID outside the seed range so the test never depends on replacing or changing Northwind data.
    writable_db.execute("SAVEPOINT category_name_not_null_test")
    with pytest.raises(psycopg.errors.NotNullViolation):
        test_setup.insert_category(
            writable_db,
            category_id=NULL_CATEGORY_ID,
            category_name=None,
        )

    # Roll back to the savepoint and release it so the failed insert is visible in the test but cannot poison the transaction.
    writable_db.execute("ROLLBACK TO SAVEPOINT category_name_not_null_test")
    writable_db.execute("RELEASE SAVEPOINT category_name_not_null_test")
    result = queries.get_category_by_id(writable_db, NULL_CATEGORY_ID)

    # Absence proves PostgreSQL rejected the invalid category after the failed transaction was recovered.
    assert result is None, (
        f"Rejected category unexpectedly remained after not-null violation: {result!r}"
    )
