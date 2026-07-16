import os

import pytest

from funnel_diag.credentials import MissingCredentialError, resolve_database_credentials
from funnel_diag.models import DatabaseConfig, DbType


def test_resolve_database_credentials(monkeypatch):
    monkeypatch.setenv("TEST_DB_USER", "user1")
    monkeypatch.setenv("TEST_DB_PASS", "secret1")
    creds = resolve_database_credentials(
        DatabaseConfig(
            db_type=DbType.POSTGRESQL,
            host="localhost",
            port=5432,
            database="db",
            username_env="TEST_DB_USER",
            password_env="TEST_DB_PASS",
        )
    )

    assert creds.username == "user1"
    assert creds.password == "secret1"


def test_missing_credentials_names_env_var_not_secret(monkeypatch):
    monkeypatch.delenv("TEST_DB_USER", raising=False)
    monkeypatch.delenv("TEST_DB_PASS", raising=False)

    with pytest.raises(MissingCredentialError) as exc:
        resolve_database_credentials(
            DatabaseConfig(
                db_type=DbType.POSTGRESQL,
                host="localhost",
                port=5432,
                database="db",
                username_env="TEST_DB_USER",
                password_env="TEST_DB_PASS",
            )
        )

    assert "TEST_DB_USER" in str(exc.value)
    assert "TEST_DB_PASS" in str(exc.value)
