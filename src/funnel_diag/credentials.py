"""Runtime credential resolution.

Secrets are referenced by environment variable name in config and resolved only
in memory at runtime.
"""

from __future__ import annotations

from dataclasses import dataclass
import os

from .models import DatabaseConfig


class MissingCredentialError(RuntimeError):
    """Raised when a required environment variable is absent."""


@dataclass(frozen=True)
class DatabaseCredentials:
    username: str
    password: str


def resolve_database_credentials(config: DatabaseConfig) -> DatabaseCredentials:
    missing = [name for name in (config.username_env, config.password_env) if not os.environ.get(name)]
    if missing:
        raise MissingCredentialError(
            "missing required credential environment variable(s): " + ", ".join(missing)
        )
    return DatabaseCredentials(
        username=os.environ[config.username_env],
        password=os.environ[config.password_env],
    )
