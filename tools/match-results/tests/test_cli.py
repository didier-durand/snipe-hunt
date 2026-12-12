"""Matcher CLI behaviour: exit codes and the --out contract."""

from __future__ import annotations

from pathlib import Path

import pytest

import match_findings

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "artex-findings.json"
BUNDLED_MAP = Path(__file__).resolve().parents[1] / "juice-shop-vuln-map.yaml"


def test_writes_assignments_and_reports_counts(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """A real export assigns, writes YAML and prints the tally to stderr."""
    out = tmp_path / "assignments.yaml"
    code = match_findings.main(["--findings", str(EXAMPLE), "--map", str(BUNDLED_MAP), "--out", str(out)])
    assert code == 0
    text = out.read_text(encoding="utf-8")
    assert "assignments:" in text
    assert "summary:" in text
    assert "assigned 6/7" in capsys.readouterr().err


def test_missing_findings_file_exits_two(tmp_path: Path) -> None:
    """Unreadable input is exit 2 with an error, never a traceback."""
    assert match_findings.main(["--findings", str(tmp_path / "nope.json")]) == 2


def test_malformed_json_exits_two(tmp_path: Path) -> None:
    """Invalid JSON is a handled error."""
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    assert match_findings.main(["--findings", str(bad)]) == 2


def test_default_tie_gap_is_five_points() -> None:
    """The default tie band matches the coverage report's band."""
    args = match_findings.build_parser().parse_args(["--findings", "x"])
    assert args.tie == 0.05


def test_bad_map_exits_two(tmp_path: Path) -> None:
    """A map without goals is rejected."""
    bad_map = tmp_path / "map.yaml"
    bad_map.write_text("version: 1\n", encoding="utf-8")
    assert match_findings.main(["--findings", str(EXAMPLE), "--map", str(bad_map)]) == 2
