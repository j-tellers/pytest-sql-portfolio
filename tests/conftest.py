from collections.abc import Iterator

import pytest
import psycopg

from northwind_tests.database import rollback_connection


@pytest.fixture
def db_connection() -> Iterator[psycopg.Connection]:
    # Each test gets its own verified connection, which is rolled back and closed after the test.
    with rollback_connection() as connection:
        yield connection
