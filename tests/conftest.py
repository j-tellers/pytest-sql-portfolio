from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager
from pathlib import Path

import pytest
import psycopg

from northwind_tests.config import ConfigurationError, load_connection_settings
from northwind_tests.database import (
    DatabaseTargetError,
    open_connection,
    verify_compose_target,
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]


@contextmanager
def _rollback_connection() -> Iterator[psycopg.Connection]:
    try:
        settings = load_connection_settings()
    except ConfigurationError as exc:
        pytest.fail(str(exc))

    # Verify both the Compose service and the connected database before a test can use the fixture; neither check alone establishes the target.
    try:
        verify_compose_target(PROJECT_ROOT)
        connection = open_connection(settings)
    except DatabaseTargetError as exc:
        pytest.fail(str(exc))

    try:
        yield connection
    finally:
        # Rollback cannot undo a test's explicit commit or work on another connection.
        try:
            try:
                connection.rollback()
            except psycopg.Error as exc:
                pytest.fail(f"Fixture rollback failed: {type(exc).__name__}")
        finally:
            try:
                connection.close()
            except psycopg.Error as exc:
                pytest.fail(f"Fixture connection close failed: {type(exc).__name__}")


@pytest.fixture
def rollback_connection() -> Callable[[], AbstractContextManager[psycopg.Connection]]:
    return _rollback_connection


@pytest.fixture
def db_connection(
    rollback_connection: Callable[[], AbstractContextManager[psycopg.Connection]],
) -> Iterator[psycopg.Connection]:
    with rollback_connection() as connection:
        yield connection
