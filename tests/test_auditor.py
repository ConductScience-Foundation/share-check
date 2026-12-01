"""Unit and CLI tests for share-check."""

from __future__ import annotations

import json
from pathlib import Path

from share_check.auditor import (
    audit_directory,
    init_metadata_scaffold,
    render_markdown_report,
    render_terminal_report,
)
from share_check.cli import main

ROOT = Path(__file__).resolve().parent.parent


def test_strong_example_scores_high_and_honestly_leaves_repo_signals_not_evaluable() -> None:
    report = audit_directory(ROOT / "examples" / "strong_study")
    assert report.local_evaluable_ceiling == 92
    assert report.share_score >= 88
    states = {s.signal_id: s.state for s in report.signals}
    assert states["A1"] == "not_evaluable"
    assert states["A4"] == "not_evaluable"
    assert states["A2"] == "present"
    assert states["A3"] == "present"
    assert states["A5"] == "present"
    assert states["R1"] == "present"
    assert states["R2"] == "present"
    assert states["R3"] == "present"
    assert states["R4"] == "present"
    assert states["R5"] == "present"
    assert len(report.signals) == 25


def test_needs_work_example_flags_proprietary_and_generic_files() -> None:
    report = audit_directory(ROOT / "examples" / "needs_work_study")
    assert report.share_score <= 12
    assert "final_v2_new.xlsx" in report.proprietary_files
    assert "final_v2_new.xlsx" in report.generic_filenames
    states = {s.signal_id: s.state for s in report.signals}
    assert states["A5"] == "absent"
    assert states["R1"] == "absent"
    assert states["R5"] == "absent"


def test_init_metadata_scaffold_raises_score(tmp_path: Path) -> None:
    (tmp_path / "mouse_velocity_trials.csv").write_text("id,vel\n1,3.2\n", encoding="utf-8")
    before = audit_directory(tmp_path)
    created = init_metadata_scaffold(tmp_path)
    assert "datapackage.json" in created
    assert "CITATION.cff" in created

    dp = json.loads((tmp_path / "datapackage.json").read_text(encoding="utf-8"))
    assert dp["resources"][0]["hash"].startswith("sha256:")

    after = audit_directory(tmp_path)
    assert after.share_score > before.share_score
    states = {s.signal_id: s.state for s in after.signals}
    assert states["R3"] == "present"
    assert states["A2"] == "present"
    assert states["A3"] == "present"
    assert states["E4"] == "present"


def test_opaque_zip_without_manifest_fails_r4(tmp_path: Path) -> None:
    (tmp_path / "experiment_archive.zip").write_bytes(b"PK\x03\x04fake")
    report = audit_directory(tmp_path)
    states = {s.signal_id: s.state for s in report.signals}
    assert states["R4"] == "absent"
    assert "experiment_archive.zip" in report.opaque_archives


def test_cli_outputs_json_markdown_and_min_score_gate(tmp_path: Path) -> None:
    json_out = tmp_path / "out.json"
    md_out = tmp_path / "out.md"
    code = main(
        [
            str(ROOT / "examples" / "strong_study"),
            "--json",
            str(json_out),
            "--markdown",
            str(md_out),
            "--min-score",
            "80",
            "--quiet",
        ]
    )
    assert code == 0
    payload = json.loads(json_out.read_text(encoding="utf-8"))
    assert payload["summary"]["share_score"] >= 88
    md = md_out.read_text(encoding="utf-8")
    assert "https://sharescore.org" in md
    assert "SHARE Pre-Deposit Score" in md

    fail_code = main(
        [
            str(ROOT / "examples" / "needs_work_study"),
            "--min-score",
            "50",
            "--quiet",
        ]
    )
    assert fail_code == 1


def test_renderers_contain_expected_sections() -> None:
    report = audit_directory(ROOT / "examples" / "strong_study")
    term = render_terminal_report(report)
    md = render_markdown_report(report)
    assert "SHARE Pre-Deposit Audit" in term
    assert "Bucket Summary" in md
    assert "README Badge Snippet" in md
