"""Configuration loading and validation."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from .models import (
    AttributionCheck,
    AttributionDimension,
    CheckType,
    DatabaseConfig,
    DbType,
    FunnelConfig,
    FunnelStep,
    PeriodSettings,
)
from .safety import validate_readonly_select


class ConfigError(ValueError):
    """Raised when a funnel configuration is invalid."""


def load_funnel_config(path: str | Path) -> FunnelConfig:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ConfigError("configuration root must be a mapping")
    return parse_funnel_config(data)


def parse_funnel_config(data: dict[str, Any]) -> FunnelConfig:
    funnel_id = _required_str(data, "funnel_id")
    funnel_name = _required_str(data, "funnel_name")
    version = int(data.get("version", 1))

    database = _parse_database(_required_mapping(data, "database"))
    periods = _parse_periods(data.get("periods", {}))
    steps = _parse_steps(data.get("steps"))
    attribution_dimensions = _parse_attribution(data.get("attribution", {}))

    return FunnelConfig(
        funnel_id=funnel_id,
        funnel_name=funnel_name,
        database=database,
        steps=tuple(steps),
        periods=periods,
        attribution_dimensions=tuple(attribution_dimensions),
        version=version,
    )


def _parse_database(raw: dict[str, Any]) -> DatabaseConfig:
    forbidden_secret_fields = {"password", "token", "secret", "connection_url", "dsn"}
    present_forbidden = forbidden_secret_fields.intersection(raw.keys())
    if present_forbidden:
        names = ", ".join(sorted(present_forbidden))
        raise ConfigError(f"database config must not contain plaintext secret fields: {names}")

    try:
        db_type = DbType(_required_str(raw, "db_type"))
    except ValueError as exc:
        raise ConfigError("database.db_type must be 'mysql' or 'postgresql'") from exc

    return DatabaseConfig(
        db_type=db_type,
        host=_required_str(raw, "host"),
        port=int(raw.get("port") or (3306 if db_type is DbType.MYSQL else 5432)),
        database=_required_str(raw, "database"),
        username_env=_required_str(raw, "username_env"),
        password_env=_required_str(raw, "password_env"),
        connect_timeout_seconds=int(raw.get("connect_timeout_seconds", 10)),
        readonly=bool(raw.get("readonly", True)),
    )


def _parse_periods(raw: Any) -> PeriodSettings:
    if raw is None:
        raw = {}
    if not isinstance(raw, dict):
        raise ConfigError("periods must be a mapping")
    return PeriodSettings(
        timezone=str(raw.get("timezone", "UTC")),
        alert_threshold_pct=float(raw.get("alert_threshold_pct", 10.0)),
        conversion_threshold_pp=float(raw.get("conversion_threshold_pp", 2.0)),
        uniformity_tolerance_pct=float(raw.get("uniformity_tolerance_pct", 5.0)),
    )


def _parse_steps(raw: Any) -> list[FunnelStep]:
    if not isinstance(raw, list):
        raise ConfigError("steps must be a list")
    if len(raw) < 2:
        raise ConfigError("at least two funnel steps are required")

    steps: list[FunnelStep] = []
    seen_ids: set[int] = set()
    for item in raw:
        if not isinstance(item, dict):
            raise ConfigError("each step must be a mapping")
        step_id = int(item.get("step_id"))
        if step_id in seen_ids:
            raise ConfigError(f"duplicate step_id: {step_id}")
        seen_ids.add(step_id)
        sql = _required_str(item, "sql")
        validate_readonly_select(sql)
        steps.append(
            FunnelStep(
                step_id=step_id,
                step_name=_required_str(item, "step_name"),
                sql=sql,
            )
        )

    sorted_steps = sorted(steps, key=lambda step: step.step_id)
    if [step.step_id for step in sorted_steps] != [step.step_id for step in steps]:
        raise ConfigError("steps must be ordered by ascending step_id")
    return sorted_steps


def _parse_attribution(raw: Any) -> list[AttributionDimension]:
    if raw in (None, {}):
        return []
    if not isinstance(raw, dict):
        raise ConfigError("attribution must be a mapping")
    dimensions_raw = raw.get("dimensions", [])
    if not isinstance(dimensions_raw, list):
        raise ConfigError("attribution.dimensions must be a list")

    dimensions: list[AttributionDimension] = []
    for dimension_raw in dimensions_raw:
        if not isinstance(dimension_raw, dict):
            raise ConfigError("each attribution dimension must be a mapping")
        checks = []
        for check_raw in dimension_raw.get("checks", []) or []:
            if not isinstance(check_raw, dict):
                raise ConfigError("each attribution check must be a mapping")
            try:
                check_type = CheckType(_required_str(check_raw, "type"))
            except ValueError as exc:
                raise ConfigError(f"unknown attribution check type: {check_raw.get('type')}") from exc
            threshold = check_raw.get("threshold", check_raw.get("threshold_pct", check_raw.get("threshold_pp")))
            if threshold is None:
                raise ConfigError(f"attribution check {check_raw.get('id')} is missing a threshold")
            checks.append(
                AttributionCheck(
                    id=_required_str(check_raw, "id"),
                    type=check_type,
                    metric=_required_str(check_raw, "metric"),
                    threshold=float(threshold),
                    step_id=int(check_raw["step_id"]) if "step_id" in check_raw else None,
                )
            )
        dimensions.append(
            AttributionDimension(
                id=_required_str(dimension_raw, "id"),
                name=_required_str(dimension_raw, "name"),
                checks=tuple(checks),
            )
        )
    return dimensions


def _required_mapping(data: dict[str, Any], key: str) -> dict[str, Any]:
    value = data.get(key)
    if not isinstance(value, dict):
        raise ConfigError(f"{key} must be a mapping")
    return value


def _required_str(data: dict[str, Any], key: str) -> str:
    value = data.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ConfigError(f"{key} is required and must be a non-empty string")
    return value.strip()
