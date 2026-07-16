from dataclasses import replace
from datetime import date

from funnel_diag.analysis import analyze_period
from funnel_diag.attribution import evaluate_attribution
from funnel_diag.config import load_funnel_config
from funnel_diag.models import PeriodSettings, PeriodType, PeriodWindow, StepSnapshot
from funnel_diag.reporting import render_report


def test_monthly_report_includes_attribution_table():
    config = load_funnel_config("configs/example-funnel.yaml")
    current = [
        StepSnapshot("example_registration", "monthly", date(2026, 7, 1), date(2026, 7, 31), 1, "Landing Page Visits", 800),
        StepSnapshot("example_registration", "monthly", date(2026, 7, 1), date(2026, 7, 31), 2, "Form Opens", 300),
        StepSnapshot("example_registration", "monthly", date(2026, 7, 1), date(2026, 7, 31), 3, "Form Submissions", 150),
        StepSnapshot("example_registration", "monthly", date(2026, 7, 1), date(2026, 7, 31), 4, "Completed Registrations", 75),
    ]
    previous = [
        StepSnapshot("example_registration", "monthly", date(2026, 6, 1), date(2026, 6, 30), 1, "Landing Page Visits", 1000),
        StepSnapshot("example_registration", "monthly", date(2026, 6, 1), date(2026, 6, 30), 2, "Form Opens", 500),
        StepSnapshot("example_registration", "monthly", date(2026, 6, 1), date(2026, 6, 30), 3, "Form Submissions", 250),
        StepSnapshot("example_registration", "monthly", date(2026, 6, 1), date(2026, 6, 30), 4, "Completed Registrations", 125),
    ]
    result = analyze_period(
        PeriodWindow(PeriodType.MONTHLY, date(2026, 7, 1), date(2026, 7, 31), "MoM"),
        current,
        previous,
        config.periods,
    )
    result = result.__class__(
        period=result.period,
        step_metrics=result.step_metrics,
        overall_conversion_rate=result.overall_conversion_rate,
        previous_overall_conversion_rate=result.previous_overall_conversion_rate,
        diagnosis=result.diagnosis,
        attribution=evaluate_attribution(config.attribution_dimensions, list(result.step_metrics)),
    )

    report = render_report(config, result)

    assert "Monthly Report" in report
    assert "## Attribution" in report
    assert "Traffic" in report
    assert "Conversion" in report


def test_daily_report_uses_configured_alert_threshold():
    config = load_funnel_config("configs/example-funnel.yaml")
    high_threshold_config = replace(
        config,
        periods=PeriodSettings(
            timezone=config.periods.timezone,
            alert_threshold_pct=20,
            conversion_threshold_pp=config.periods.conversion_threshold_pp,
            uniformity_tolerance_pct=config.periods.uniformity_tolerance_pct,
        ),
    )
    current = [
        StepSnapshot("example_registration", "daily", date(2026, 7, 16), date(2026, 7, 16), 1, "Landing Page Visits", 850),
        StepSnapshot("example_registration", "daily", date(2026, 7, 16), date(2026, 7, 16), 2, "Form Opens", 510),
    ]
    previous = [
        StepSnapshot("example_registration", "daily", date(2026, 7, 15), date(2026, 7, 15), 1, "Landing Page Visits", 1000),
        StepSnapshot("example_registration", "daily", date(2026, 7, 15), date(2026, 7, 15), 2, "Form Opens", 600),
    ]
    result = analyze_period(
        PeriodWindow(PeriodType.DAILY, date(2026, 7, 16), date(2026, 7, 16), "DoD"),
        current,
        previous,
        high_threshold_config.periods,
    )

    report = render_report(high_threshold_config, result)

    assert "-15.0% [ALERT]" not in report
    assert "No step exceeded the configured alert threshold today." in report
