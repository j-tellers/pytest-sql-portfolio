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


def test_referenced_category_deletion_is_rejected(
    writable_db: psycopg.Connection,
):
    # PostgreSQL must protect category 1 from deletion because the pinned seed contains twelve products that reference it.
    original_category = queries.get_category_by_id(writable_db, SEED_CATEGORY_ID)
    expected_category = queries.CategoryRow(
        category_id=SEED_CATEGORY_ID,
        category_name=SEED_CATEGORY_NAME,
    )
    assert original_category == expected_category, (
        f"Unexpected seed category before deletion attempt: {original_category!r}"
    )

    original_products = queries.find_products_by_category(
        writable_db,
        SEED_CATEGORY_ID,
    )
    expected_products = [
        queries.ProductRow(1, "Chai", 1, 1),
        queries.ProductRow(2, "Chang", 1, 1),
        queries.ProductRow(24, "Guaraná Fantástica", 1, 1),
        queries.ProductRow(34, "Sasquatch Ale", 1, 0),
        queries.ProductRow(35, "Steeleye Stout", 1, 0),
        queries.ProductRow(38, "Côte de Blaye", 1, 0),
        queries.ProductRow(39, "Chartreuse verte", 1, 0),
        queries.ProductRow(43, "Ipoh Coffee", 1, 0),
        queries.ProductRow(67, "Laughing Lumberjack Lager", 1, 0),
        queries.ProductRow(70, "Outback Lager", 1, 0),
        queries.ProductRow(75, "Rhönbräu Klosterbier", 1, 0),
        queries.ProductRow(76, "Lakkalikööri", 1, 0),
    ]
    assert original_products == expected_products, (
        f"Unexpected pinned products referencing category 1: {original_products!r}"
    )

    writable_db.execute("SAVEPOINT referenced_category_delete_test")
    with pytest.raises(psycopg.errors.ForeignKeyViolation):
        queries.delete_category(writable_db, SEED_CATEGORY_ID)

    # Recover the savepoint before reading so the expected foreign-key violation does not leave the transaction unusable.
    writable_db.execute("ROLLBACK TO SAVEPOINT referenced_category_delete_test")
    writable_db.execute("RELEASE SAVEPOINT referenced_category_delete_test")

    remaining_category = queries.get_category_by_id(writable_db, SEED_CATEGORY_ID)
    assert remaining_category == expected_category, (
        f"Referenced category changed after rejected deletion: {remaining_category!r}"
    )

    remaining_products = queries.find_products_by_category(
        writable_db,
        SEED_CATEGORY_ID,
    )
    assert remaining_products == original_products, (
        "Referenced products changed after rejected category deletion: "
        f"before={original_products!r}, after={remaining_products!r}"
    )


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

    expected = queries.CategoryRow(
        category_id=SEED_CATEGORY_ID,
        category_name=SEED_CATEGORY_NAME,
    )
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
