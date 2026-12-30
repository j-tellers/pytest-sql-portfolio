"""Helpers used by database tests."""

from collections.abc import Generator
from contextlib import contextmanager

import psycopg


@contextmanager
def rollback_savepoint(connection: psycopg.Connection) -> Generator[None]:
    """Discard the enclosed work and recover the transaction, even if it fails."""
    connection.execute("SAVEPOINT test_savepoint")
    try:
        yield
    finally:
        connection.execute("ROLLBACK TO SAVEPOINT test_savepoint")
        connection.execute("RELEASE SAVEPOINT test_savepoint")
