from datetime import date

from funnel_diag.analysis import analyze_period
from funnel_diag.models import DiagnosisKind, PeriodSettings, PeriodType, PeriodWindow, StepSnapshot


def snap(step_id, name, value):
    return StepSnapshot(
        funnel_id="f",
        period_type="weekly",
        period_start=date(2026, 7, 1),
        period_end=date(2026, 7, 7),
        step_id=step_id,
        step_name=name,
        value=value,
    )


def test_top_of_funnel_traffic_driven_when_all_steps_drop_uniformly():
    result = analyze_period(
        PeriodWindow(PeriodType.WEEKLY, date(2026, 7, 8), date(2026, 7, 14), "WoW"),
        [snap(1, "A", 850), snap(2, "B", 425), snap(3, "C", 212.5)],
        [snap(1, "A", 1000), snap(2, "B", 500), snap(3, "C", 250)],
        PeriodSettings(),
    )

    assert result.diagnosis.kind is DiagnosisKind.TOP_OF_FUNNEL_TRAFFIC_DRIVEN


def test_step_efficiency_driven_when_one_conversion_rate_drops():
    result = analyze_period(
        PeriodWindow(PeriodType.WEEKLY, date(2026, 7, 8), date(2026, 7, 14), "WoW"),
        [snap(1, "A", 1000), snap(2, "B", 300), snap(3, "C", 150)],
        [snap(1, "A", 1000), snap(2, "B", 500), snap(3, "C", 250)],
        PeriodSettings(conversion_threshold_pp=2, uniformity_tolerance_pct=5),
    )

    assert result.diagnosis.kind is DiagnosisKind.STEP_EFFICIENCY_DRIVEN
    assert 2 in result.diagnosis.problem_step_ids
