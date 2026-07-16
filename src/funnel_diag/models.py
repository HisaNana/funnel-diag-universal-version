"""Shared data contracts used across the funnel-diag skill.

Every business-specific value (funnel names, step names, thresholds, SQL
templates, attribution dimension names) comes from a loaded ``FunnelConfig``.
No module outside ``config.py`` should hardcode business vocabulary.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from enum import Enum


class DbType(str, Enum):
    MYSQL = "mysql"
    POSTGRESQL = "postgresql"


class PeriodType(str, Enum):
    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"
    QUARTERLY = "quarterly"


class CheckType(str, Enum):
    THRESHOLD_PCT = "threshold_pct"
    THRESHOLD_PP = "threshold_pp"
    RATIO_CHANGE = "ratio_change"


class DiagnosisKind(str, Enum):
    TOP_OF_FUNNEL_TRAFFIC_DRIVEN = "top_of_funnel_traffic_driven"
    STEP_EFFICIENCY_DRIVEN = "step_efficiency_driven"
    MIXED_OR_UNCERTAIN = "mixed_or_uncertain"
    NO_SIGNIFICANT_CHANGE = "no_significant_change"


@dataclass(frozen=True)
class DatabaseConfig:
    db_type: DbType
    host: str
    port: int
    database: str
    username_env: str
    password_env: str
    connect_timeout_seconds: int = 10
    readonly: bool = True


@dataclass(frozen=True)
class FunnelStep:
    step_id: int
    step_name: str
    sql: str


@dataclass(frozen=True)
class AttributionCheck:
    id: str
    type: CheckType
    metric: str
    threshold: float
    step_id: int | None = None


@dataclass(frozen=True)
class AttributionDimension:
    id: str
    name: str
    checks: tuple[AttributionCheck, ...] = ()


@dataclass(frozen=True)
class PeriodSettings:
    timezone: str = "UTC"
    alert_threshold_pct: float = 10.0
    conversion_threshold_pp: float = 2.0
    uniformity_tolerance_pct: float = 5.0


@dataclass(frozen=True)
class FunnelConfig:
    funnel_id: str
    funnel_name: str
    database: DatabaseConfig
    steps: tuple[FunnelStep, ...]
    periods: PeriodSettings = field(default_factory=PeriodSettings)
    attribution_dimensions: tuple[AttributionDimension, ...] = ()
    version: int = 1


@dataclass(frozen=True)
class PeriodWindow:
    period_type: PeriodType
    start_date: date
    end_date: date
    comparison_label: str
    """Human-readable comparison label, e.g. 'DoD', 'WoW', 'MoM', 'YoY', 'QoQ'."""


@dataclass(frozen=True)
class StepSnapshot:
    funnel_id: str
    period_type: str
    period_start: date
    period_end: date
    step_id: int
    step_name: str
    value: float | None
    status: str = "ok"
    """'ok' or 'error'."""
    error: str | None = None
    collected_at: datetime | None = None


@dataclass(frozen=True)
class StepMetric:
    step_id: int
    step_name: str
    current_value: float | None
    previous_value: float | None
    value_change_pct: float | None
    conversion_rate: float | None
    previous_conversion_rate: float | None
    conversion_rate_change_pp: float | None
    data_missing: bool = False


@dataclass(frozen=True)
class Diagnosis:
    kind: DiagnosisKind
    problem_step_ids: tuple[int, ...]
    summary: str


@dataclass(frozen=True)
class ContributionEstimate:
    dimension_id: str
    dimension_name: str
    matched_check_ids: tuple[str, ...]
    contribution_share: float
    """Normalized 0..1 estimate of how much this dimension explains the change."""


@dataclass(frozen=True)
class AttributionResult:
    contributions: tuple[ContributionEstimate, ...]
    manual_notes: tuple[str, ...] = ()


@dataclass(frozen=True)
class AnalysisResult:
    period: PeriodWindow
    step_metrics: tuple[StepMetric, ...]
    overall_conversion_rate: float | None
    previous_overall_conversion_rate: float | None
    diagnosis: Diagnosis | None
    attribution: AttributionResult | None
