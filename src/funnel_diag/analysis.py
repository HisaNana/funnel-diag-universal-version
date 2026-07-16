"""Conversion-rate metrics and step-problem diagnosis."""

from __future__ import annotations

from statistics import mean, pstdev

from .models import (
    AnalysisResult,
    Diagnosis,
    DiagnosisKind,
    PeriodSettings,
    PeriodWindow,
    StepMetric,
    StepSnapshot,
)


def _value_or_none(snapshot: StepSnapshot | None) -> float | None:
    if snapshot is None or snapshot.status != "ok":
        return None
    return snapshot.value


def _pct_change(current: float | None, previous: float | None) -> float | None:
    if current is None or previous is None or previous == 0:
        return None
    return (current - previous) / previous * 100.0


def compute_step_metrics(
    current_snapshots: list[StepSnapshot], previous_snapshots: list[StepSnapshot]
) -> list[StepMetric]:
    previous_by_step = {s.step_id: s for s in previous_snapshots}
    current_sorted = sorted(current_snapshots, key=lambda s: s.step_id)

    metrics: list[StepMetric] = []
    prev_current_value: float | None = None
    prev_previous_value: float | None = None

    for snapshot in current_sorted:
        previous_snapshot = previous_by_step.get(snapshot.step_id)
        current_value = _value_or_none(snapshot)
        previous_value = _value_or_none(previous_snapshot)

        conversion_rate = None
        previous_conversion_rate = None
        if prev_current_value not in (None, 0) and current_value is not None:
            conversion_rate = current_value / prev_current_value * 100.0
        if prev_previous_value not in (None, 0) and previous_value is not None:
            previous_conversion_rate = previous_value / prev_previous_value * 100.0

        conversion_rate_change_pp = None
        if conversion_rate is not None and previous_conversion_rate is not None:
            conversion_rate_change_pp = conversion_rate - previous_conversion_rate

        metrics.append(
            StepMetric(
                step_id=snapshot.step_id,
                step_name=snapshot.step_name,
                current_value=current_value,
                previous_value=previous_value,
                value_change_pct=_pct_change(current_value, previous_value),
                conversion_rate=conversion_rate,
                previous_conversion_rate=previous_conversion_rate,
                conversion_rate_change_pp=conversion_rate_change_pp,
                data_missing=current_value is None or previous_value is None,
            )
        )
        prev_current_value = current_value if current_value is not None else prev_current_value
        prev_previous_value = previous_value if previous_value is not None else prev_previous_value

    return metrics


def compute_overall_conversion_rate(metrics: list[StepMetric]) -> tuple[float | None, float | None]:
    if not metrics:
        return None, None
    first, last = metrics[0], metrics[-1]
    overall = None
    previous_overall = None
    if first.current_value not in (None, 0) and last.current_value is not None:
        overall = last.current_value / first.current_value * 100.0
    if first.previous_value not in (None, 0) and last.previous_value is not None:
        previous_overall = last.previous_value / first.previous_value * 100.0
    return overall, previous_overall


def diagnose(metrics: list[StepMetric], settings: PeriodSettings) -> Diagnosis | None:
    usable = [m for m in metrics if not m.data_missing and m.value_change_pct is not None]
    if not usable:
        return Diagnosis(
            kind=DiagnosisKind.MIXED_OR_UNCERTAIN,
            problem_step_ids=(),
            summary="Insufficient data to diagnose this period; some steps are missing values.",
        )

    changes = [m.value_change_pct for m in usable]
    if all(abs(c) < 1e-9 for c in changes):
        return Diagnosis(
            kind=DiagnosisKind.NO_SIGNIFICANT_CHANGE,
            problem_step_ids=(),
            summary="No significant change detected across funnel steps this period.",
        )

    pp_flagged = [
        m for m in usable
        if m.conversion_rate_change_pp is not None
        and abs(m.conversion_rate_change_pp) >= settings.conversion_threshold_pp
    ]

    spread = pstdev(changes) if len(changes) > 1 else 0.0
    uniform = spread <= settings.uniformity_tolerance_pct

    if pp_flagged and not uniform:
        problem_ids = tuple(m.step_id for m in pp_flagged)
        names = ", ".join(m.step_name for m in pp_flagged)
        return Diagnosis(
            kind=DiagnosisKind.STEP_EFFICIENCY_DRIVEN,
            problem_step_ids=problem_ids,
            summary=(
                f"Decline concentrated in step(s) [{names}] with conversion-rate change "
                f"beyond the configured {settings.conversion_threshold_pp}pp threshold."
            ),
        )

    if uniform and not pp_flagged:
        avg_change = mean(changes)
        return Diagnosis(
            kind=DiagnosisKind.TOP_OF_FUNNEL_TRAFFIC_DRIVEN,
            problem_step_ids=(),
            summary=(
                f"All steps moved by a similar magnitude (avg {avg_change:.1f}%), "
                "indicating a top-of-funnel traffic change rather than an internal step issue."
            ),
        )

    return Diagnosis(
        kind=DiagnosisKind.MIXED_OR_UNCERTAIN,
        problem_step_ids=tuple(m.step_id for m in pp_flagged),
        summary="Both traffic-level and step-efficiency signals are present; manual review recommended.",
    )


def analyze_period(
    period: PeriodWindow,
    current_snapshots: list[StepSnapshot],
    previous_snapshots: list[StepSnapshot],
    settings: PeriodSettings,
) -> AnalysisResult:
    metrics = compute_step_metrics(current_snapshots, previous_snapshots)
    overall, previous_overall = compute_overall_conversion_rate(metrics)
    diagnosis = diagnose(metrics, settings)
    return AnalysisResult(
        period=period,
        step_metrics=tuple(metrics),
        overall_conversion_rate=overall,
        previous_overall_conversion_rate=previous_overall,
        diagnosis=diagnosis,
        attribution=None,
    )
