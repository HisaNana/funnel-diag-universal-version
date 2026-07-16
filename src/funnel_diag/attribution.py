"""Pluggable attribution rule evaluation.

Rule types are intentionally generic: threshold_pct, threshold_pp, and
ratio_change. Business meaning comes entirely from the configured dimension
names, check names, and thresholds.
"""

from __future__ import annotations

from .models import (
    AttributionCheck,
    AttributionDimension,
    AttributionResult,
    CheckType,
    ContributionEstimate,
    StepMetric,
)


def _metric_value(check: AttributionCheck, metrics: list[StepMetric]) -> float | None:
    metrics_by_step = {m.step_id: m for m in metrics}
    target = metrics_by_step.get(check.step_id) if check.step_id is not None else None

    if check.metric == "step_value_change_pct":
        if target is None:
            return None
        return target.value_change_pct
    if check.metric == "conversion_rate_change_pp":
        if target is not None:
            return target.conversion_rate_change_pp
        flagged = [m.conversion_rate_change_pp for m in metrics if m.conversion_rate_change_pp is not None]
        return max(flagged, key=abs) if flagged else None
    return None


def _check_matches(check: AttributionCheck, metrics: list[StepMetric]) -> bool:
    value = _metric_value(check, metrics)
    if value is None:
        return False
    if check.type in (CheckType.THRESHOLD_PCT, CheckType.RATIO_CHANGE):
        return abs(value) >= abs(check.threshold)
    if check.type is CheckType.THRESHOLD_PP:
        return abs(value) >= abs(check.threshold)
    return False


def evaluate_attribution(
    dimensions: tuple[AttributionDimension, ...], metrics: list[StepMetric]
) -> AttributionResult:
    matched: list[tuple[AttributionDimension, list[str]]] = []
    for dimension in dimensions:
        matched_checks = [check.id for check in dimension.checks if _check_matches(check, metrics)]
        if matched_checks:
            matched.append((dimension, matched_checks))

    if not matched:
        return AttributionResult(contributions=())

    total = len(matched)
    contributions = tuple(
        ContributionEstimate(
            dimension_id=dimension.id,
            dimension_name=dimension.name,
            matched_check_ids=tuple(check_ids),
            contribution_share=1.0 / total,
        )
        for dimension, check_ids in matched
    )
    return AttributionResult(contributions=contributions)
