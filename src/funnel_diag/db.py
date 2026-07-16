"""Database collection layer."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from urllib.parse import quote_plus

from .credentials import DatabaseCredentials
from .models import DatabaseConfig, DbType, FunnelConfig, FunnelStep, PeriodWindow, StepSnapshot
from .safety import validate_placeholders, validate_readonly_select


class QueryResultError(RuntimeError):
    """Raised when a step query does not return the expected result shape."""


def build_engine(config: DatabaseConfig, credentials: DatabaseCredentials):
    from sqlalchemy import create_engine

    username = quote_plus(credentials.username)
    password = quote_plus(credentials.password)
    host = config.host
    port = config.port
    database = quote_plus(config.database)

    if config.db_type is DbType.MYSQL:
        url = f"mysql+pymysql://{username}:{password}@{host}:{port}/{database}"
        connect_args: dict[str, Any] = {"connect_timeout": config.connect_timeout_seconds}
    elif config.db_type is DbType.POSTGRESQL:
        url = f"postgresql+psycopg2://{username}:{password}@{host}:{port}/{database}"
        connect_args = {"connect_timeout": config.connect_timeout_seconds}
    else:
        raise ValueError(f"unsupported database type: {config.db_type}")

    return create_engine(url, connect_args=connect_args, pool_pre_ping=True)


def collect_snapshots(config: FunnelConfig, engine, window: PeriodWindow) -> list[StepSnapshot]:
    snapshots: list[StepSnapshot] = []
    params = {
        "start_date": window.start_date.isoformat(),
        "end_date": window.end_date.isoformat(),
    }
    for step in config.steps:
        try:
            value = execute_step_query(engine, step, params)
            snapshots.append(
                StepSnapshot(
                    funnel_id=config.funnel_id,
                    period_type=window.period_type.value,
                    period_start=window.start_date,
                    period_end=window.end_date,
                    step_id=step.step_id,
                    step_name=step.step_name,
                    value=value,
                    collected_at=datetime.now(timezone.utc),
                )
            )
        except Exception as exc:  # Keep other steps/reporting alive on one query failure.
            snapshots.append(
                StepSnapshot(
                    funnel_id=config.funnel_id,
                    period_type=window.period_type.value,
                    period_start=window.start_date,
                    period_end=window.end_date,
                    step_id=step.step_id,
                    step_name=step.step_name,
                    value=None,
                    status="error",
                    error=str(exc),
                    collected_at=datetime.now(timezone.utc),
                )
            )
    return snapshots


def execute_step_query(engine, step: FunnelStep, params: dict[str, Any]) -> float:
    from sqlalchemy import text

    validate_readonly_select(step.sql)
    validate_placeholders(step.sql, set(params.keys()))
    with engine.connect() as connection:
        row = connection.execute(text(step.sql), params).mappings().first()
    if row is None:
        raise QueryResultError(f"step {step.step_id} query returned no rows")
    if "value" not in row:
        raise QueryResultError(f"step {step.step_id} query must return a 'value' column")
    value = row["value"]
    if value is None:
        return 0.0
    try:
        return float(value)
    except (TypeError, ValueError) as exc:
        raise QueryResultError(f"step {step.step_id} value column must be numeric") from exc
