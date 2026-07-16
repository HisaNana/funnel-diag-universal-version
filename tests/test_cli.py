from pathlib import Path

from funnel_diag.cli import main


ROOT = Path(__file__).resolve().parents[1]


def test_cli_dry_run_outputs_report(tmp_path, capsys):
    exit_code = main([
        "run",
        "--config-file",
        str(ROOT / "configs" / "example-funnel.yaml"),
        "--period",
        "weekly",
        "--synthetic-snapshots",
        str(ROOT / "tests" / "fixtures" / "snapshots_top_traffic.json"),
        "--state-dir",
        str(tmp_path / ".state"),
        "--anchor-date",
        "2026-07-16",
    ])

    captured = capsys.readouterr()
    assert exit_code == 0
    assert "Weekly Report" in captured.out
    assert "top-of-funnel" in captured.out
    assert list((tmp_path / ".state" / "reports" / "example_registration" / "weekly").glob("*.md"))
