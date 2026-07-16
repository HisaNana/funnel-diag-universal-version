"""Markdown report rendering for the four report tiers.

No chat/platform delivery happens here - these functions only produce text.
All wording is derived from config-provided names and computed metrics.
"""

from __future__ import annotations

from .models import AnalysisResult, DiagnosisKind, FunnelConfig, PeriodType


def _fmt(value: float | None, suffix: str = "", digits: int = 1) -> str:
    if value is None:
        return "N/A"
    return f"{value:.{digits}f}{suffix}"


def _step_table(result: AnalysisResult, include_conversion: bool, alert_threshold_pct: float = 10.0) -> str:
    header = "| Step | Current | Previous | Change |"
    sep = "|---|---|---|---|"
    if include_conversion:
        header += " Conversion Rate | Conversion Delta (pp) |"
        sep += "---|---|"
    lines = [header, sep]
    for metric in result.step_metrics:
        alert = " [ALERT]" if metric.value_change_pct is not None and abs(metric.value_change_pct) >= alert_threshold_pct else ""
        row = (
            f"| {metric.step_name} | {_fmt(metric.current_value, digits=0)} | "
            f"{_fmt(metric.previous_value, digits=0)} | {_fmt(metric.value_change_pct, '%')}{alert} |"
        )
        if include_conversion:
            row += f" {_fmt(metric.conversion_rate, '%')} | {_fmt(metric.conversion_rate_change_pp, 'pp')} |"
        if metric.data_missing:
            row += " _(data missing for this step; conclusions based on remaining steps)_"
        lines.append(row)
    return "\n".join(lines)


def render_daily_report(config: FunnelConfig, result: AnalysisResult) -> str:
    alerts = [
        m for m in result.step_metrics
        if m.value_change_pct is not None and abs(m.value_change_pct) >= config.periods.alert_threshold_pct
    ]
    lines = [
        f"# {config.funnel_name} - Daily Report ({result.period.comparison_label})",
        "",
        _step_table(result, include_conversion=False, alert_threshold_pct=config.periods.alert_threshold_pct),
        "",
    ]
    if alerts:
        names = ", ".join(m.step_name for m in alerts)
        lines.append(f"Attention: {names} moved beyond the configured alert threshold. No attribution in daily reports.")
    else:
        lines.append("No step exceeded the configured alert threshold today.")
    return "\n".join(lines)


def render_weekly_report(config: FunnelConfig, result: AnalysisResult) -> str:
    lines = [
        f"# {config.funnel_name} - Weekly Report ({result.period.comparison_label})",
        "",
        _step_table(result, include_conversion=True, alert_threshold_pct=config.periods.alert_threshold_pct),
        "",
    ]
    if result.diagnosis:
        lines.append(f"**Diagnosis:** {result.diagnosis.summary}")
    return "\n".join(lines)


def render_monthly_report(config: FunnelConfig, result: AnalysisResult) -> str:
    lines = [
        f"# {config.funnel_name} - Monthly Report ({result.period.comparison_label})",
        "",
        f"Overall conversion rate: {_fmt(result.overall_conversion_rate, '%')} "
        f"(previous: {_fmt(result.previous_overall_conversion_rate, '%')})",
        "",
        _step_table(result, include_conversion=True, alert_threshold_pct=config.periods.alert_threshold_pct),
        "",
    ]
    if result.diagnosis:
        lines.append(f"**Diagnosis:** {result.diagnosis.summary}")
        lines.append("")

    lines.append("## Attribution")
    if result.attribution and result.attribution.contributions:
        lines.append("| Dimension | Matched Checks | Estimated Contribution |")
        lines.append("|---|---|---|")
        for contribution in result.attribution.contributions:
            lines.append(
                f"| {contribution.dimension_name} | {', '.join(contribution.matched_check_ids)} | "
                f"{contribution.contribution_share * 100:.0f}% |"
            )
    else:
        lines.append("No configured attribution dimension crossed its threshold this period.")

    lines.append("")
    lines.append("## Recommendations")
    lines.append(_generic_recommendations(result))
    return "\n".join(lines)


def render_quarterly_report(config: FunnelConfig, result: AnalysisResult, monthly_breakdown: list[AnalysisResult] | None = None) -> str:
    base = render_monthly_report(config, result)
    lines = [base, "", "## Structural vs. One-off Judgment"]

    if monthly_breakdown:
        changes = [m.overall_conversion_rate for m in monthly_breakdown if m.overall_conversion_rate is not None]
        if len(changes) >= 2 and all(b - a <= 0 for a, b in zip(changes, changes[1:])):
            lines.append("Overall conversion rate declined in each successive month within the quarter - pattern appears structural.")
        else:
            lines.append("Monthly overall conversion rate did not decline consistently - pattern appears one-off rather than structural.")
    else:
        lines.append("Insufficient monthly breakdown data to determine structural vs. one-off pattern.")

    lines.append("")
    lines.append("## Root Cause Chain")
    if result.diagnosis and result.diagnosis.kind is DiagnosisKind.STEP_EFFICIENCY_DRIVEN:
        step_names = ", ".join(
            m.step_name for m in result.step_metrics if m.step_id in result.diagnosis.problem_step_ids
        )
        lines.append(f"Overall decline -> concentrated in step(s) [{step_names}] -> see matched attribution dimensions above for likely drivers.")
    elif result.diagnosis and result.diagnosis.kind is DiagnosisKind.TOP_OF_FUNNEL_TRAFFIC_DRIVEN:
        lines.append("Overall decline -> uniform drop across all steps -> top-of-funnel traffic change -> see traffic-dimension attribution above.")
    else:
        lines.append("Root cause chain inconclusive from available data; manual review recommended.")

    lines.append("")
    lines.append("## Prioritized Recommendations")
    lines.append("- **P0 (short-term, actionable now):** " + _generic_recommendations(result))
    lines.append("- **P1 (medium/long-term, structural):** Review the affected dimension's underlying data source and configuration for recurring drivers.")
    return "\n".join(lines)


def _generic_recommendations(result: AnalysisResult) -> str:
    if not result.diagnosis:
        return "Insufficient data to generate a recommendation."
    if result.diagnosis.kind is DiagnosisKind.STEP_EFFICIENCY_DRIVEN:
        return "Investigate the flagged step(s) for changes in experience, configuration, or upstream dependencies."
    if result.diagnosis.kind is DiagnosisKind.TOP_OF_FUNNEL_TRAFFIC_DRIVEN:
        return "Investigate top-of-funnel acquisition channels for volume or mix changes."
    return "Review both traffic and step-level signals before concluding on a single root cause."


_RENDERERS = {
    PeriodType.DAILY: render_daily_report,
    PeriodType.WEEKLY: render_weekly_report,
    PeriodType.MONTHLY: render_monthly_report,
    PeriodType.QUARTERLY: render_quarterly_report,
}


def render_report(config: FunnelConfig, result: AnalysisResult) -> str:
    renderer = _RENDERERS[result.period.period_type]
    return renderer(config, result)
