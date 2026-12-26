from collections.abc import Iterator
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


@pytest.fixture
def db_connection() -> Iterator[psycopg.Connection]:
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
        # Attempt close even if rollback fails, and surface errors.
        rollback_error = None
        close_error = None
        try:
            connection.rollback()
        except Exception as exc:
            rollback_error = exc
        try:
            connection.close()
        except Exception as exc:
            close_error = exc

        if rollback_error is not None:
            pytest.fail(
                f"Fixture rollback failed: {type(rollback_error).__name__}",
            )
        if close_error is not None:
            pytest.fail(
                f"Fixture connection close failed: {type(close_error).__name__}",
            )
