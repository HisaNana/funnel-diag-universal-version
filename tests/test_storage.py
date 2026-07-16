from datetime import date

from funnel_diag.models import StepSnapshot
from funnel_diag.storage import LocalJsonStorage


def test_local_storage_round_trip(tmp_path):
    storage = LocalJsonStorage(tmp_path)
    snapshot = StepSnapshot(
        funnel_id="f",
        period_type="daily",
        period_start=date(2026, 7, 16),
        period_end=date(2026, 7, 16),
        step_id=1,
        step_name="A",
        value=10,
    )

    storage.save_config("f", {"funnel_id": "f"})
    storage.append_snapshots("f", [snapshot])
    report_path = storage.save_report("f", "daily", "r1", "# report")

    assert storage.load_config("f") == {"funnel_id": "f"}
    loaded = storage.load_snapshots("f")
    assert len(loaded) == 1
    assert loaded[0].value == 10
    assert report_path.exists()
