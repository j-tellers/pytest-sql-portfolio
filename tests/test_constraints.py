import psycopg
import pytest

from database import queries, test_helpers, test_setup

SEED_CATEGORY_ID = 1
SEED_CATEGORY_NAME = "Beverages"
DUPLICATE_CATEGORY_NAME = "QA Duplicate"
NULL_CATEGORY_ID = 32001
MISSING_CATEGORY_ID = 32000
INVALID_PRODUCT_ID = 32000
INVALID_PRODUCT_NAME = "QA Missing Category"
DISCONTINUED = 0
AT_LIMIT_CATEGORY_ID = 32020
AT_LIMIT_CATEGORY_NAME = "ABCDEFGHIJKLMNO"
OVER_LIMIT_CATEGORY_ID = 32021
OVER_LIMIT_CATEGORY_NAME = "ABCDEFGHIJKLMNOP"


@pytest.mark.parametrize(
    ("category_id", "category_name", "expected_exception"),
    [
        pytest.param(
            AT_LIMIT_CATEGORY_ID,
            AT_LIMIT_CATEGORY_NAME,
            None,
            id="at-limit",
        ),
        pytest.param(
            OVER_LIMIT_CATEGORY_ID,
            OVER_LIMIT_CATEGORY_NAME,
            psycopg.errors.StringDataRightTruncation,
            id="over-limit",
        ),
    ],
)
def test_category_name_length_boundary(
    writable_db: psycopg.Connection,
    category_id: int,
    category_name: str,
    expected_exception: type[psycopg.Error] | None,
):
    # The 15-character case proves varchar(15) accepts exactly the maximum length and stores the value unchanged.
    # The 16-character case proves PostgreSQL rejects the extra character instead of silently truncating the bound input.
    if expected_exception is None:
        test_setup.insert_category(
            writable_db,
            category_id=category_id,
            category_name=category_name,
        )
        result = queries.get_category_by_id(writable_db, category_id)
        expected = queries.CategoryRow(
            category_id=category_id,
            category_name=category_name,
        )
        assert result == expected, (
            f"Category at the varchar(15) limit changed after insert: "
            f"expected={expected!r}, actual={result!r}"
        )
        return

    # The savepoint recovers the transaction after the expected error and discards the insert if it unexpectedly succeeds.
    with pytest.raises(expected_exception):
        with test_helpers.rollback_savepoint(writable_db):
            test_setup.insert_category(
                writable_db,
                category_id=category_id,
                category_name=category_name,
            )

    result = queries.get_category_by_id(writable_db, category_id)
    assert result is None, (
        f"Rejected over-limit category unexpectedly remained: {result!r}"
    )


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

    with pytest.raises(psycopg.errors.ForeignKeyViolation):
        with test_helpers.rollback_savepoint(writable_db):
            queries.delete_category(writable_db, SEED_CATEGORY_ID)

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
        with test_helpers.rollback_savepoint(writable_db):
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
    with pytest.raises(psycopg.errors.ForeignKeyViolation):
        with test_helpers.rollback_savepoint(writable_db):
            test_setup.insert_product(
                writable_db,
                product_id=INVALID_PRODUCT_ID,
                product_name=INVALID_PRODUCT_NAME,
                category_id=MISSING_CATEGORY_ID,
                discontinued=DISCONTINUED,
            )

    result = queries.get_product_by_id(writable_db, INVALID_PRODUCT_ID)
    assert result is None, (
        f"Rejected product unexpectedly remained after foreign-key violation: {result!r}"
    )


def test_category_name_rejects_null(
    writable_db: psycopg.Connection,
):
    # PostgreSQL must require a category name even though the test is only attempting to insert a new, test-owned category.
    # This controlled null value uses an ID outside the seed range so the test never depends on replacing or changing Northwind data.
    with pytest.raises(psycopg.errors.NotNullViolation):
        with test_helpers.rollback_savepoint(writable_db):
            test_setup.insert_category(
                writable_db,
                category_id=NULL_CATEGORY_ID,
                category_name=None,
            )

    result = queries.get_category_by_id(writable_db, NULL_CATEGORY_ID)

    # Absence proves PostgreSQL rejected the invalid category after the failed transaction was recovered.
    assert result is None, (
        f"Rejected category unexpectedly remained after not-null violation: {result!r}"
    )
