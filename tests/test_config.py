from pathlib import Path

import pytest

from funnel_diag.config import ConfigError, load_funnel_config, parse_funnel_config


ROOT = Path(__file__).resolve().parents[1]


def test_load_example_config():
    config = load_funnel_config(ROOT / "configs" / "example-funnel.yaml")

    assert config.funnel_id == "example_registration"
    assert len(config.steps) == 4
    assert config.database.username_env == "FUNNEL_DB_USERNAME"


def test_reject_plaintext_secret_field():
    raw = {
        "funnel_id": "x",
        "funnel_name": "X",
        "database": {
            "db_type": "postgresql",
            "host": "localhost",
            "database": "db",
            "username_env": "USER_ENV",
            "password_env": "PASS_ENV",
            "password": "plaintext",
        },
        "steps": [
            {"step_id": 1, "step_name": "A", "sql": "SELECT 1 AS value"},
            {"step_id": 2, "step_name": "B", "sql": "SELECT 1 AS value"},
        ],
    }

    with pytest.raises(ConfigError, match="plaintext"):
        parse_funnel_config(raw)


def test_reject_duplicate_steps():
    raw = {
        "funnel_id": "x",
        "funnel_name": "X",
        "database": {
            "db_type": "postgresql",
            "host": "localhost",
            "database": "db",
            "username_env": "USER_ENV",
            "password_env": "PASS_ENV",
        },
        "steps": [
            {"step_id": 1, "step_name": "A", "sql": "SELECT 1 AS value"},
            {"step_id": 1, "step_name": "B", "sql": "SELECT 1 AS value"},
        ],
    }

    with pytest.raises(ConfigError, match="duplicate"):
        parse_funnel_config(raw)
