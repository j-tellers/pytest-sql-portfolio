import subprocess
from collections.abc import Generator
from contextlib import closing
from pathlib import Path

import psycopg
import pytest
from dotenv import dotenv_values

# Compose reads this same committed file to create the database, so the tests and the container cannot disagree on connection settings.
DEFAULTS_FILE = (
    Path(__file__).resolve().parents[1] / "environment" / "test-defaults.conf"
)
COMPOSE_FILE = Path(__file__).resolve().parents[1] / "environment" / "compose.yml"


@pytest.fixture(scope="session", autouse=True)
def database_environment(request: pytest.FixtureRequest) -> Generator[None]:
    # This dedicated Compose project is disposable; resetting it gives each run a fresh Northwind baseline.
    compose = [
        "docker",
        "compose",
        "-p",
        "northwind-db",
        "-f",
        str(COMPOSE_FILE),
    ]
    terminal = request.config.get_terminal_writer()
    terminal.line("Starting database...")
    subprocess.run([*compose, "down", "--volumes"], check=True)
    try:
        # The health check waits for the initialization marker, not just for PostgreSQL to accept connections.
        subprocess.run([*compose, "up", "-d", "--wait"], check=True)
        yield
    finally:
        terminal.line("\nStopping database...")
        subprocess.run([*compose, "down", "--volumes"], check=True)


def _connect() -> psycopg.Connection:
    # dotenv_values only returns the file's values, so environment variables and local .env files cannot redirect the suite.
    settings = dotenv_values(DEFAULTS_FILE)
    return psycopg.connect(
        host=settings["NORTHWIND_TEST_HOST"],
        port=settings["NORTHWIND_TEST_PORT"],
        dbname=settings["POSTGRES_DB"],
        user=settings["POSTGRES_USER"],
        password=settings["POSTGRES_PASSWORD"],
        connect_timeout=5,
    )


@pytest.fixture
def read_only_db() -> Generator[psycopg.Connection]:
    # Read-only mode makes PostgreSQL reject any write, so a query test cannot change the seed data by mistake.
    # closing() closes the connection even when the test fails, and closing without a commit discards any open transaction.
    with closing(_connect()) as connection:
        connection.read_only = True
        yield connection
        connection.rollback()


@pytest.fixture
def writable_db() -> Generator[psycopg.Connection]:
    # Writes are allowed but never committed; the explicit rollback shows reviewers that test data is never saved to the seed database.
    # closing() closes the connection even when the test fails, and closing without a commit discards the test's writes.
    with closing(_connect()) as connection:
        yield connection
        connection.rollback()


@pytest.fixture
def commit_cleanup() -> Generator[set[int]]:
    # A commit test owns every row it registers, and teardown must remove only those registered IDs after the commit succeeds.
    registered_ids: set[int] = set()
    yield registered_ids

    if not registered_ids:
        return

    category_ids = list(registered_ids)
    with closing(_connect()) as connection:
        connection.execute(
            "DELETE FROM categories WHERE category_id = ANY(%(category_ids)s)",
            {"category_ids": category_ids},
        )
        connection.commit()

    # A fresh connection proves cleanup committed rather than only deleting rows inside another transaction.
    with closing(_connect()) as connection:
        remaining_ids = [
            row[0]
            for row in connection.execute(
                "SELECT category_id FROM categories "
                "WHERE category_id = ANY(%(category_ids)s)",
                {"category_ids": category_ids},
            ).fetchall()
        ]
    if remaining_ids:
        raise RuntimeError(
            f"Committed test-owned categories remained after cleanup: "
            f"{sorted(remaining_ids)!r}"
        )