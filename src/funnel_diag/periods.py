"""Period window calculation."""

from __future__ import annotations

import calendar
from datetime import date, timedelta

from .models import PeriodType, PeriodWindow


def current_and_previous(period_type: PeriodType, anchor: date | None = None) -> tuple[PeriodWindow, PeriodWindow]:
    anchor = anchor or date.today()
    if period_type is PeriodType.DAILY:
        current = PeriodWindow(period_type, anchor, anchor, "DoD")
        previous_day = anchor - timedelta(days=1)
        previous = PeriodWindow(period_type, previous_day, previous_day, "DoD")
        return current, previous

    if period_type is PeriodType.WEEKLY:
        week_start = anchor - timedelta(days=anchor.weekday())
        week_end = week_start + timedelta(days=6)
        prev_start = week_start - timedelta(days=7)
        prev_end = week_start - timedelta(days=1)
        return (
            PeriodWindow(period_type, week_start, week_end, "WoW"),
            PeriodWindow(period_type, prev_start, prev_end, "WoW"),
        )

    if period_type is PeriodType.MONTHLY:
        current_start = anchor.replace(day=1)
        current_end = anchor.replace(day=calendar.monthrange(anchor.year, anchor.month)[1])
        prev_month_year = anchor.year if anchor.month > 1 else anchor.year - 1
        prev_month = anchor.month - 1 if anchor.month > 1 else 12
        prev_start = date(prev_month_year, prev_month, 1)
        prev_end = date(prev_month_year, prev_month, calendar.monthrange(prev_month_year, prev_month)[1])
        return (
            PeriodWindow(period_type, current_start, current_end, "MoM"),
            PeriodWindow(period_type, prev_start, prev_end, "MoM"),
        )

    if period_type is PeriodType.QUARTERLY:
        quarter = (anchor.month - 1) // 3
        start_month = quarter * 3 + 1
        current_start = date(anchor.year, start_month, 1)
        current_end_month = start_month + 2
        current_end = date(anchor.year, current_end_month, calendar.monthrange(anchor.year, current_end_month)[1])
        if quarter == 0:
            prev_year = anchor.year - 1
            prev_start_month = 10
        else:
            prev_year = anchor.year
            prev_start_month = start_month - 3
        prev_end_month = prev_start_month + 2
        prev_start = date(prev_year, prev_start_month, 1)
        prev_end = date(prev_year, prev_end_month, calendar.monthrange(prev_year, prev_end_month)[1])
        return (
            PeriodWindow(period_type, current_start, current_end, "QoQ"),
            PeriodWindow(period_type, prev_start, prev_end, "QoQ"),
        )

    raise ValueError(f"unsupported period type: {period_type}")
