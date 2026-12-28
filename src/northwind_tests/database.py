import json
import subprocess
from collections.abc import Callable, Generator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import psycopg

from .config import ConnectionSettings, load_connection_settings


PROJECT_ROOT = Path(__file__).resolve().parents[2]


class DatabaseTargetError(RuntimeError):
    pass


class CleanupError(RuntimeError):
    pass


class OwnedRowsError(RuntimeError):
    pass


@contextmanager
def rollback_connection() -> Generator[psycopg.Connection]:
    # Verify both the Compose service and the connected database before use; neither check alone establishes the target.
    settings = load_connection_settings()
    verify_compose_target(PROJECT_ROOT)
    connection = open_connection(settings)
    try:
        yield connection
    finally:
        # Rollback cannot undo an explicit commit or work done on another connection.
        try:
            try:
                connection.rollback()
            except psycopg.Error as exc:
                raise CleanupError(f"Rollback failed: {type(exc).__name__}") from exc
        finally:
            try:
                connection.close()
            except psycopg.Error as exc:
                raise CleanupError(f"Connection close failed: {type(exc).__name__}") from exc


@contextmanager
def owned_rows_transaction(
    find_owned_rows: Callable[[psycopg.Connection], list[tuple[Any, ...]]],
) -> Generator[psycopg.Connection]:
    # Tests supply fixed IDs because the inspected Northwind tables generate none; refuse to write if any are already in use.
    # This availability check does not make concurrent runs safe, so the suite supports one run at a time.
    ids_were_available = False
    try:
        with rollback_connection() as connection:
            existing_rows = find_owned_rows(connection)
            if existing_rows:
                raise OwnedRowsError(f"Test-owned IDs are already in use: {existing_rows!r}")
            ids_were_available = True
            yield connection
    finally:
        # A fresh connection proves the rollback removed the owned rows, including after an ordinary test failure.
        # Skip this check when setup found existing rows, because those rows belong to someone else.
        if ids_were_available:
            with rollback_connection() as connection:
                remaining_rows = find_owned_rows(connection)
                if remaining_rows:
                    raise OwnedRowsError(f"Test-owned rows remain after rollback: {remaining_rows!r}")


def verify_compose_target(project_root: Path) -> None:
    # Check the dedicated service and endpoint; a database name alone cannot establish the target.
    compose_file = project_root / "environment" / "compose.yml"
    command = [
        "docker",
        "compose",
        "-p",
        "pytest-sql-portfolio-step1",
        "--env-file",
        str(project_root / "environment" / "test-defaults.conf"),
        "-f",
        str(compose_file),
        "ps",
        "--format",
        "json",
        "postgres",
    ]
    try:
        result = subprocess.run(
            command,
            cwd=project_root,
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired) as exc:
        raise DatabaseTargetError(
            "Could not verify the dedicated Docker Compose target."
        ) from exc
    if result.returncode != 0:
        raise DatabaseTargetError(
            "The dedicated Docker Compose target is unavailable or mismatched."
        )
    if not result.stdout.strip():
        raise DatabaseTargetError(
            "The dedicated Docker Compose target is unavailable."
        )

    # Compose versions may return either one JSON object or a JSON array.
    try:
        payload = json.loads(result.stdout)
        services = payload if isinstance(payload, list) else [payload]
    except json.JSONDecodeError as exc:
        raise DatabaseTargetError(
            "Docker returned an unreadable Compose target status."
        ) from exc
    if len(services) != 1:
        raise DatabaseTargetError(
            "Expected exactly one dedicated PostgreSQL Compose service."
        )
    service = services[0]
    if (
        service.get("Service") != "postgres"
        or str(service.get("State")).lower() != "running"
        or str(service.get("Health")).lower() != "healthy"
    ):
        raise DatabaseTargetError(
            "The dedicated PostgreSQL Compose service is not running and healthy."
        )

    publishers = service.get("Publishers") or []
    loopback_endpoint = any(
        publisher.get("URL") == "127.0.0.1"
        and publisher.get("TargetPort") == 5432
        and publisher.get("PublishedPort") == 55432
        for publisher in publishers
    )
    if not loopback_endpoint:
        raise DatabaseTargetError(
            "The dedicated service is not published on 127.0.0.1:55432."
        )


def open_connection(settings: ConnectionSettings) -> psycopg.Connection:
    try:
        connection = psycopg.connect(
            host=settings.host,
            port=settings.port,
            dbname=settings.database,
            user=settings.user,
            password=settings.password,
            connect_timeout=5,
        )
    except psycopg.Error as exc:
        raise DatabaseTargetError(
            "Could not connect to the dedicated northwind_test database."
        ) from exc

    try:
        verify_database_target(connection)
    except psycopg.Error as exc:
        connection.close()
        raise DatabaseTargetError(
            "Could not verify the dedicated database initialization."
        ) from exc
    except Exception:
        connection.close()
        raise
    return connection


def verify_database_target(connection: psycopg.Connection) -> None:
    with connection.cursor() as cursor:
        cursor.execute("SELECT current_database(), current_user")
        database, user = cursor.fetchone()
        if (database, user) != ("northwind_test", "northwind_test"):
            raise DatabaseTargetError(
                "The connection is not to the expected dedicated database and user."
            )
        # The marker follows initialization; server readiness alone does not establish a loaded seed.
        cursor.execute(
            "SELECT count(*) FROM portfolio_control.initialization "
            "WHERE initialized"
        )
        marker_count = cursor.fetchone()[0]
        if marker_count != 1:
            raise DatabaseTargetError(
                "Northwind initialization is incomplete or the marker is missing."
            )
