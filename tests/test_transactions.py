import psycopg
import pytest

from database import queries, test_setup

CATEGORY_ID = 32012
CATEGORY_NAME = "QA Commit"
SEED_CATEGORY_ID = 1
SEED_CATEGORY_NAME = "Beverages"
ROLLED_BACK_CATEGORY_NAME = "QA Rollback"
OWNED_PRODUCT_ID = 32012
OWNED_PRODUCT_NAME = "QA Rolled Back Product"
DISCONTINUED = 0


def test_committed_category_is_visible_to_independent_connection(
    writable_db: psycopg.Connection,
    read_only_db: psycopg.Connection,
    commit_cleanup: set[int],
):
    # Separate fixture connections prove transaction visibility rather than only reading the writer's own insert.
    test_setup.insert_category(
        writable_db,
        category_id=CATEGORY_ID,
        category_name=CATEGORY_NAME,
    )

    # Register only after the insert succeeds, so fixture cleanup can never delete an ID that was never owned by this test.
    commit_cleanup.add(CATEGORY_ID)

    before_commit = queries.get_category_by_id(read_only_db, CATEGORY_ID)
    assert before_commit is None, (
        f"Independent reader saw uncommitted category {CATEGORY_ID}: "
        f"{before_commit!r}"
    )

    writable_db.commit()

    # Under PostgreSQL's default READ COMMITTED isolation, this statement gets a fresh snapshot and can see the writer's commit.
    after_commit = queries.get_category_by_id(read_only_db, CATEGORY_ID)

    expected = queries.CategoryRow(
        category_id=CATEGORY_ID,
        category_name=CATEGORY_NAME,
    )
    assert after_commit == expected, (
        f"Independent reader did not see committed category: "
        f"{after_commit!r}"
    )


def test_constraint_failure_rolls_back_category_and_product_writes(
    writable_db: psycopg.Connection,
    read_only_db: psycopg.Connection,
):
    # The seed category keeps its original name while the writer updates it and adds a related, test-owned product.
    # A second insert using the owned product ID creates a confirmed primary-key failure after both writes have started.
    try:
        queries.update_category_name(
            writable_db,
            category_id=SEED_CATEGORY_ID,
            category_name=ROLLED_BACK_CATEGORY_NAME,
        )
        test_setup.insert_product(
            writable_db,
            product_id=OWNED_PRODUCT_ID,
            product_name=OWNED_PRODUCT_NAME,
            category_id=SEED_CATEGORY_ID,
            discontinued=DISCONTINUED,
        )

        with pytest.raises(psycopg.errors.UniqueViolation):
            test_setup.insert_product(
                writable_db,
                product_id=OWNED_PRODUCT_ID,
                product_name="QA Duplicate Primary Key",
                category_id=SEED_CATEGORY_ID,
                discontinued=DISCONTINUED,
            )
    finally:
        # PostgreSQL treats the constraint failure as an aborted statement; rolling back removes every write in the transaction.
        writable_db.rollback()

    # Read fresh state through a separate connection rather than from the writer that performed the failed transaction.
    category = queries.get_category_by_id(read_only_db, SEED_CATEGORY_ID)
    expected_category = queries.CategoryRow(
        category_id=SEED_CATEGORY_ID,
        category_name=SEED_CATEGORY_NAME,
    )
    assert category == expected_category, (
        f"Seed category changed after constraint failure and rollback: "
        f"{category!r}"
    )

    product = queries.get_product_by_id(read_only_db, OWNED_PRODUCT_ID)
    assert product is None, (
        f"Owned product remained after constraint failure and rollback: "
        f"{product!r}"
    )
