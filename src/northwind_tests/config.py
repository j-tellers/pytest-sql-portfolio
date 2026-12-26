import re
from dataclasses import dataclass
from pathlib import Path


DEFAULTS_FILE = (
    Path(__file__).resolve().parents[2] / "environment" / "test-defaults.conf"
)


class ConfigurationError(RuntimeError):
    pass


@dataclass(frozen=True)
class ConnectionSettings:
    host: str
    port: int
    database: str
    user: str
    password: str


def load_connection_settings() -> ConnectionSettings:
    # Use the same defaults as Compose; ignore process environment and local .env files.
    try:
        lines = DEFAULTS_FILE.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeError) as exc:
        raise ConfigurationError("Could not read the database defaults file.") from exc

    # Accept only simple KEY=value entries; reject duplicates and interpolation.
    defaults: dict[str, str] = {}
    for line_number, line in enumerate(lines, start=1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        key, separator, value = line.partition("=")
        key, value = key.strip(), value.strip()
        if (
            not separator
            or not re.fullmatch(r"[A-Z_][A-Z0-9_]*", key)
            or not re.fullmatch(r"[A-Za-z0-9_.-]*", value)
            or key in defaults
        ):
            raise ConfigurationError(
                f"Invalid database defaults file at line {line_number}."
            )
        defaults[key] = value
    required = (
        "NORTHWIND_TEST_HOST",
        "NORTHWIND_TEST_PORT",
        "POSTGRES_DB",
        "POSTGRES_USER",
        "POSTGRES_PASSWORD",
    )
    missing = [
        name for name in required if not defaults.get(name, "").strip()
    ]
    if missing:
        raise ConfigurationError(
            "Missing required database settings: " + ", ".join(missing)
        )

    # Loopback and database identity reduce accidental targeting; other target checks still apply.
    host = defaults["NORTHWIND_TEST_HOST"].strip()
    if host not in {"127.0.0.1", "localhost"}:
        raise ConfigurationError(
            "NORTHWIND_TEST_HOST must be a loopback host: 127.0.0.1 or localhost."
        )
    if host == "localhost":
        host = "127.0.0.1"

    port_text = defaults["NORTHWIND_TEST_PORT"].strip()
    try:
        port = int(port_text)
    except ValueError as exc:
        raise ConfigurationError(
            "NORTHWIND_TEST_PORT must be an integer from 1 through 65535."
        ) from exc
    if not 1 <= port <= 65535:
        raise ConfigurationError(
            "NORTHWIND_TEST_PORT must be an integer from 1 through 65535."
        )

    database = defaults["POSTGRES_DB"].strip()
    user = defaults["POSTGRES_USER"].strip()
    password = defaults["POSTGRES_PASSWORD"]
    if database != "northwind_test":
        raise ConfigurationError(
            "POSTGRES_DB must be northwind_test."
        )
    if user != "northwind_test":
        raise ConfigurationError("POSTGRES_USER must be northwind_test.")
    if port != 55432:
        raise ConfigurationError(
            "NORTHWIND_TEST_PORT must be the dedicated loopback port 55432."
        )

    return ConnectionSettings(
        host=host,
        port=port,
        database=database,
        user=user,
        password=password,
    )
