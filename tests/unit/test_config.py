import pytest
from pydantic import ValidationError

from app.core.config import ConfigError, load_settings, main

SETTING_NAMES = [
    "APP_ENV",
    "LOG_LEVEL",
    "DATABASE_URL",
    "RAG_SCHEMA",
    "GEMINI_API_KEY",
    "EMBEDDING_MODEL",
    "EMBEDDING_DIMENSIONS",
    "LLM_MODEL",
    "MONTHLY_BUDGET_USD",
]

DATABASE_URL = "postgresql://rag_ingest:s3cret-pw@db.example.com:5432/postgres"
API_KEY = "test-key-abc123"


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch):
    """Start every test with none of our settings present in the environment."""
    for name in SETTING_NAMES:
        monkeypatch.delenv(name, raising=False)


@pytest.fixture
def minimal_env(monkeypatch):
    """The two required secrets, and nothing else."""
    monkeypatch.setenv("DATABASE_URL", DATABASE_URL)
    monkeypatch.setenv("GEMINI_API_KEY", API_KEY)


def test_minimal_environment_loads_with_defaults(minimal_env):
    settings = load_settings(env_file=None)
    assert settings.app_env == "development"
    assert settings.log_level == "INFO"
    assert settings.rag_schema == "rag_staging"
    assert settings.embedding_model == "gemini-embedding-2"
    assert settings.embedding_dimensions == 1536
    assert settings.llm_model == "gemini-3.5-flash-lite"
    assert settings.monthly_budget_usd == 5.0


def test_missing_secrets_are_named_in_the_error():
    with pytest.raises(ConfigError) as error:
        load_settings(env_file=None)
    message = str(error.value)
    assert "DATABASE_URL: missing" in message
    assert "GEMINI_API_KEY: missing" in message


def test_secret_values_never_appear_in_errors_or_repr(monkeypatch, minimal_env):
    assert API_KEY not in repr(load_settings(env_file=None))
    assert "s3cret-pw" not in repr(load_settings(env_file=None))

    monkeypatch.setenv("DATABASE_URL", "mysql://user:hunter2@host/db")
    with pytest.raises(ConfigError) as error:
        load_settings(env_file=None)
    assert "DATABASE_URL" in str(error.value)
    assert "hunter2" not in str(error.value)


def test_database_url_must_be_postgres(monkeypatch, minimal_env):
    monkeypatch.setenv("DATABASE_URL", "https://example.com")
    with pytest.raises(ConfigError, match="DATABASE_URL"):
        load_settings(env_file=None)


def test_blank_api_key_is_rejected(monkeypatch, minimal_env):
    monkeypatch.setenv("GEMINI_API_KEY", "   ")
    with pytest.raises(ConfigError, match="GEMINI_API_KEY: must not be empty"):
        load_settings(env_file=None)


@pytest.mark.parametrize("schema", ["rag_other", "rag_staging; drop table x", "public", ""])
def test_unknown_schema_names_are_rejected(monkeypatch, minimal_env, schema):
    monkeypatch.setenv("RAG_SCHEMA", schema)
    with pytest.raises(ConfigError, match="RAG_SCHEMA"):
        load_settings(env_file=None)


def test_prod_schema_is_refused_outside_production(monkeypatch, minimal_env):
    monkeypatch.setenv("RAG_SCHEMA", "rag_prod")
    monkeypatch.setenv("APP_ENV", "development")
    with pytest.raises(ConfigError, match="only allowed when APP_ENV=production"):
        load_settings(env_file=None)


def test_production_must_use_the_prod_schema(monkeypatch, minimal_env):
    monkeypatch.setenv("APP_ENV", "production")
    with pytest.raises(ConfigError, match="requires RAG_SCHEMA=rag_prod"):
        load_settings(env_file=None)


def test_production_with_the_prod_schema_is_valid(monkeypatch, minimal_env):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("RAG_SCHEMA", "rag_prod")
    settings = load_settings(env_file=None)
    assert settings.rag_schema == "rag_prod"


@pytest.mark.parametrize("dimensions", ["0", "-5", "5000", "many"])
def test_embedding_dimensions_must_be_sensible(monkeypatch, minimal_env, dimensions):
    monkeypatch.setenv("EMBEDDING_DIMENSIONS", dimensions)
    with pytest.raises(ConfigError, match="EMBEDDING_DIMENSIONS"):
        load_settings(env_file=None)


def test_budget_must_be_positive(monkeypatch, minimal_env):
    monkeypatch.setenv("MONTHLY_BUDGET_USD", "0")
    with pytest.raises(ConfigError, match="MONTHLY_BUDGET_USD"):
        load_settings(env_file=None)


def test_values_can_come_from_an_env_file(tmp_path):
    env_file = tmp_path / ".env"
    env_file.write_text(f"DATABASE_URL={DATABASE_URL}\nGEMINI_API_KEY=from-file\nLOG_LEVEL=DEBUG\n")
    settings = load_settings(env_file=str(env_file))
    assert settings.gemini_api_key.get_secret_value() == "from-file"
    assert settings.log_level == "DEBUG"


def test_environment_variables_override_the_env_file(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text(f"DATABASE_URL={DATABASE_URL}\nGEMINI_API_KEY=from-file\n")
    monkeypatch.setenv("GEMINI_API_KEY", "from-environment")
    settings = load_settings(env_file=str(env_file))
    assert settings.gemini_api_key.get_secret_value() == "from-environment"


def test_settings_are_read_only(minimal_env):
    settings = load_settings(env_file=None)
    with pytest.raises(ValidationError):
        settings.llm_model = "something-else"


def test_check_command_prints_settings_without_secrets(minimal_env, capsys, monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)  # no .env file here
    assert main() == 0
    output = capsys.readouterr().out
    assert "LLM_MODEL" in output
    assert API_KEY not in output
    assert "s3cret-pw" not in output


def test_check_command_fails_with_a_clear_message(capsys, monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)  # no .env file here
    assert main() == 1
    assert "DATABASE_URL: missing" in capsys.readouterr().err
