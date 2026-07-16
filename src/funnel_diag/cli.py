"""Command-line entry points for the funnel-diag skill."""

from __future__ import annotations

import argparse
from dataclasses import replace
from datetime import date, datetime, timezone
import json
from pathlib import Path
import sys
from typing import Any

from .analysis import analyze_period
from .attribution import evaluate_attribution
from .config import load_funnel_config
from .credentials import resolve_database_credentials
from .db import build_engine, collect_snapshots
from .models import PeriodType, StepSnapshot
from .periods import current_and_previous
from .reporting import render_report
from .storage import LocalJsonStorage


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="funnel-diag")
    subparsers = parser.add_subparsers(dest="command", required=True)

    validate = subparsers.add_parser("validate-config", help="Validate a funnel config file")
    validate.add_argument("--config-file", required=True)

    run = subparsers.add_parser("run", help="Collect data and render a report")
    run.add_argument("--config-file", required=True)
    run.add_argument("--period", choices=[p.value for p in PeriodType], required=True)
    run.add_argument("--state-dir", default=".state")
    run.add_argument("--anchor-date", help="YYYY-MM-DD date used to compute period windows")
    run.add_argument("--synthetic-snapshots", help="Optional JSON file for offline dry runs")

    export_state = subparsers.add_parser("export-state", help="Export local state for an external caller to persist")
    export_state.add_argument("--funnel-id", required=True)
    export_state.add_argument("--state-dir", default=".state")

    args = parser.parse_args(argv)

    if args.command == "validate-config":
        load_funnel_config(args.config_file)
        print("config valid")
        return 0

    if args.command == "run":
        return _run(args)

    if args.command == "export-state":
        return _export_state(args)

    parser.error("unknown command")
    return 2


def _run(args: argparse.Namespace) -> int:
    config = load_funnel_config(args.config_file)
    state = LocalJsonStorage(args.state_dir)
    period_type = PeriodType(args.period)
    anchor = date.fromisoformat(args.anchor_date) if args.anchor_date else None
    current_window, previous_window = current_and_previous(period_type, anchor)

    if args.synthetic_snapshots:
        current_snapshots, previous_snapshots = _load_synthetic_snapshots(
            Path(args.synthetic_snapshots), config.funnel_id, period_type.value
        )
    else:
        credentials = resolve_database_credentials(config.database)
        engine = build_engine(config.database, credentials)
        current_snapshots = collect_snapshots(config, engine, current_window)
        previous_snapshots = collect_snapshots(config, engine, previous_window)

    state.append_snapshots(config.funnel_id, current_snapshots + previous_snapshots)

    result = analyze_period(current_window, current_snapshots, previous_snapshots, config.periods)
    attribution = evaluate_attribution(config.attribution_dimensions, list(result.step_metrics))
    result = replace(result, attribution=attribution)
    markdown = render_report(config, result)
    report_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    state.save_report(config.funnel_id, period_type.value, report_id, markdown)
    print(markdown)
    return 0


def _export_state(args: argparse.Namespace) -> int:
    state = LocalJsonStorage(args.state_dir)
    payload = {
        "config": state.load_config(args.funnel_id),
        "snapshots": [snapshot.__dict__ for snapshot in state.load_snapshots(args.funnel_id)],
    }
    print(json.dumps(payload, default=str, ensure_ascii=False, indent=2))
    return 0


def _load_synthetic_snapshots(path: Path, funnel_id: str, period_type: str) -> tuple[list[StepSnapshot], list[StepSnapshot]]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    return (
        [_snapshot_from_dict(funnel_id, period_type, item) for item in raw.get("current", [])],
        [_snapshot_from_dict(funnel_id, period_type, item) for item in raw.get("previous", [])],
    )


def _snapshot_from_dict(funnel_id: str, period_type: str, data: dict[str, Any]) -> StepSnapshot:
    return StepSnapshot(
        funnel_id=funnel_id,
        period_type=period_type,
        period_start=date.fromisoformat(data.get("period_start", "1970-01-01")),
        period_end=date.fromisoformat(data.get("period_end", "1970-01-01")),
        step_id=int(data["step_id"]),
        step_name=str(data["step_name"]),
        value=float(data["value"]) if data.get("value") is not None else None,
        status=str(data.get("status", "ok")),
        error=data.get("error"),
        collected_at=datetime.now(timezone.utc),
    )


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
