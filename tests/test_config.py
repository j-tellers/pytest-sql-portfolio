import pytest

from northwind_tests import config


@pytest.fixture
def defaults_file(tmp_path, monkeypatch):
    # Mutate a temporary copy so invalid-setting tests cannot alter the shared database defaults.
    defaults = tmp_path / "test-defaults.conf"
    defaults.write_text(
        config.DEFAULTS_FILE.read_text(encoding="utf-8"), encoding="utf-8"
    )
    monkeypatch.setattr(config, "DEFAULTS_FILE", defaults)
    return defaults


def test_ignores_local_env_and_process_environment(
    tmp_path, monkeypatch, defaults_file
) -> None:
    # Conflicting local and process values must not redirect the test target.
    expected = config.load_connection_settings()
    (tmp_path / ".env").write_text(
        "NORTHWIND_TEST_HOST=unrelated.example\n", encoding="utf-8"
    )
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("NORTHWIND_TEST_HOST", "unrelated.example")
    monkeypatch.setenv("POSTGRES_PASSWORD", "unrelated-value")

    assert config.load_connection_settings() == expected


def test_unsafe_default_is_rejected(defaults_file) -> None:
    contents = defaults_file.read_text(encoding="utf-8").replace(
        "NORTHWIND_TEST_HOST=127.0.0.1",
        "NORTHWIND_TEST_HOST=unrelated.example",
    )
    defaults_file.write_text(contents, encoding="utf-8")
    with pytest.raises(config.ConfigurationError, match="loopback"):
        config.load_connection_settings()


def test_empty_password_is_rejected(defaults_file) -> None:
    lines = defaults_file.read_text(encoding="utf-8").splitlines()
    lines = [
        "POSTGRES_PASSWORD=" if line.startswith("POSTGRES_PASSWORD=") else line
        for line in lines
    ]
    defaults_file.write_text("\n".join(lines), encoding="utf-8")
    with pytest.raises(config.ConfigurationError, match="POSTGRES_PASSWORD"):
        config.load_connection_settings()


@pytest.mark.parametrize(
    "contents",
    ["NOT_A_SETTING", "SETTING=one\nSETTING=two", "SETTING=${OTHER}"],
    ids=["malformed", "duplicate", "interpolation"],
)
def test_invalid_defaults_fail_closed(defaults_file, contents) -> None:
    defaults_file.write_text(contents, encoding="utf-8")
    with pytest.raises(config.ConfigurationError, match="Invalid database defaults"):
        config.load_connection_settings()


def test_missing_defaults_fail_closed(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(config, "DEFAULTS_FILE", tmp_path / "test-defaults.conf")

    with pytest.raises(config.ConfigurationError, match="Could not read"):
        config.load_connection_settings()
