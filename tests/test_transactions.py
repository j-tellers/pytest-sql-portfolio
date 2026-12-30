import psycopg

from db import queries, test_setup

CATEGORY_ID = 32012
CATEGORY_NAME = "QA Commit"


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
