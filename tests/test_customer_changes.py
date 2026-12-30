import psycopg

from database import queries

CUSTOMER_ID = "FISSA"
CUSTOMER_NAME = "FISSA Fabrica Inter. Salchichas S.A."


def test_delete_customer_removes_seed_customer(
    writable_db: psycopg.Connection,
):
    # Confirm that the selected seed row exists before deletion and that its exact company name proves the lookup selected FISSA.
    original = queries.get_customer_by_id(writable_db, CUSTOMER_ID)
    assert original == queries.CustomerRow(
        customer_id=CUSTOMER_ID,
        company_name=CUSTOMER_NAME,
    ), (
        f"Unexpected original customer: {original!r}"
    )

    # Deleting FISSA proves that the customer-change code removes only the requested seed row.
    # FISSA has no referencing seed orders or customer-demographic links, so this deletion should succeed.
    queries.delete_customer(writable_db, CUSTOMER_ID)
    result = queries.get_customer_by_id(writable_db, CUSTOMER_ID)

    # The lookup must return None after deletion so the test fails if FISSA remains or the wrong row is deleted.
    assert result is None, f"Deleted customer is still present: {result!r}"
