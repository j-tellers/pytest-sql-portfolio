import json
import subprocess
from pathlib import Path

import psycopg

from .config import ConnectionSettings


class DatabaseTargetError(RuntimeError):
    pass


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
