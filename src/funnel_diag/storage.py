"""State storage abstraction and local JSON/JSONL implementation."""

from __future__ import annotations

from dataclasses import asdict
from datetime import date, datetime
import json
from pathlib import Path
from typing import Any, Protocol

from .models import StepSnapshot


class StorageBackend(Protocol):
    def load_config(self, funnel_id: str) -> dict[str, Any] | None: ...
    def save_config(self, funnel_id: str, config: dict[str, Any]) -> None: ...
    def append_snapshots(self, funnel_id: str, snapshots: list[StepSnapshot]) -> None: ...
    def load_snapshots(self, funnel_id: str, period_type: str | None = None, limit: int | None = None) -> list[StepSnapshot]: ...
    def save_report(self, funnel_id: str, period_type: str, report_id: str, markdown: str) -> Path: ...


class LocalJsonStorage:
    def __init__(self, root: str | Path) -> None:
        self.root = Path(root)

    def load_config(self, funnel_id: str) -> dict[str, Any] | None:
        path = self.root / "configs" / f"{funnel_id}.json"
        if not path.exists():
            return None
        return json.loads(path.read_text(encoding="utf-8"))

    def save_config(self, funnel_id: str, config: dict[str, Any]) -> None:
        path = self.root / "configs" / f"{funnel_id}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")

    def append_snapshots(self, funnel_id: str, snapshots: list[StepSnapshot]) -> None:
        if not snapshots:
            return
        path = self.root / "snapshots" / f"{funnel_id}.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fp:
            for snapshot in snapshots:
                fp.write(json.dumps(_snapshot_to_json(snapshot), ensure_ascii=False) + "\n")

    def load_snapshots(self, funnel_id: str, period_type: str | None = None, limit: int | None = None) -> list[StepSnapshot]:
        path = self.root / "snapshots" / f"{funnel_id}.jsonl"
        if not path.exists():
            return []
        snapshots = []
        with path.open(encoding="utf-8") as fp:
            for line in fp:
                line = line.strip()
                if not line:
                    continue
                snapshot = _snapshot_from_json(json.loads(line))
                if period_type is None or snapshot.period_type == period_type:
                    snapshots.append(snapshot)
        if limit is not None:
            return snapshots[-limit:]
        return snapshots

    def save_report(self, funnel_id: str, period_type: str, report_id: str, markdown: str) -> Path:
        safe_report_id = report_id.replace("/", "-").replace(":", "-")
        path = self.root / "reports" / funnel_id / period_type / f"{safe_report_id}.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(markdown, encoding="utf-8")
        return path


def _snapshot_to_json(snapshot: StepSnapshot) -> dict[str, Any]:
    data = asdict(snapshot)
    for key in ("period_start", "period_end"):
        data[key] = data[key].isoformat()
    if data.get("collected_at"):
        data["collected_at"] = data["collected_at"].isoformat()
    return data


def _snapshot_from_json(data: dict[str, Any]) -> StepSnapshot:
    return StepSnapshot(
        funnel_id=data["funnel_id"],
        period_type=data["period_type"],
        period_start=date.fromisoformat(data["period_start"]),
        period_end=date.fromisoformat(data["period_end"]),
        step_id=int(data["step_id"]),
        step_name=data["step_name"],
        value=data.get("value"),
        status=data.get("status", "ok"),
        error=data.get("error"),
        collected_at=datetime.fromisoformat(data["collected_at"]) if data.get("collected_at") else None,
    )
