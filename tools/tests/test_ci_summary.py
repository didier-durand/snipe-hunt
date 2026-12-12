"""Job summary renderer: JUnit parsing, aggregation and coverage table."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

import ci_summary

JUNIT = """<?xml version="1.0" encoding="utf-8"?>
<testsuites>
  <testsuite name="suite" tests="3">
    <testcase classname="match-results.tests.test_a" name="test_ok" time="0.10"/>
    <testcase classname="match-results.tests.test_a" name="test_bad" time="0.20">
      <failure message="boom"/>
    </testcase>
    <testcase classname="match-results.tests.test_b" name="test_skip" time="0.00">
      <skipped message="waived"/>
    </testcase>
  </testsuite>
</testsuites>
"""

COVERAGE = {
    "totals": {
        "covered_lines": 96,
        "num_statements": 100,
        "percent_covered": 96.0,
        "covered_branches": 9,
        "num_branches": 10,
    },
    "files": {
        "match-results/a.py": {
            "summary": {
                "covered_lines": 50,
                "num_statements": 50,
                "percent_covered": 100.0,
                "covered_branches": 4,
                "num_branches": 4,
            }
        },
        "match-results/b.py": {
            "summary": {
                "covered_lines": 46,
                "num_statements": 50,
                "percent_covered": 92.0,
                "covered_branches": 5,
                "num_branches": 6,
            }
        },
    },
}


def _write(tmp_path: Path) -> tuple[Path, Path]:
    """Write the fixture JUnit and coverage reports."""
    junit = tmp_path / "junit.xml"
    junit.write_text(JUNIT, encoding="utf-8")
    coverage = tmp_path / "coverage.json"
    coverage.write_text(json.dumps(COVERAGE), encoding="utf-8")
    return junit, coverage


def test_counts_passed_failed_and_skipped(tmp_path: Path) -> None:
    """Each JUnit outcome is counted and a failure flips the headline icon."""
    junit, _ = _write(tmp_path)
    cases = ci_summary.load_junit(junit)
    assert [case.status for case in cases] == ["passed", "failed", "skipped"]
    text = ci_summary.render(cases, COVERAGE, 95)
    assert text.startswith("# 🧪 Python tests & coverage")
    assert "**Verdict:** 🔴 **FAIL** — 3 tests in 0.30s" in text
    assert "| ✅ Passed | 1 |" in text
    assert "| ❌ Failed | 1 |" in text
    assert "| ⏭ Skipped | 1 |" in text


def test_groups_cases_by_suite(tmp_path: Path) -> None:
    """The per-suite table aggregates by classname."""
    junit, _ = _write(tmp_path)
    text = ci_summary.render(ci_summary.load_junit(junit), COVERAGE, 95)
    assert "| `match-results.tests.test_a` | 1 | 1 | 0 | 2 | 🔴 |" in text
    assert "| `match-results.tests.test_b` | 0 | 0 | 1 | 1 | 🟢 |" in text
    assert "### ❌ Failed tests" in text
    assert "| `match-results.tests.test_a` | `test_bad` |" in text


def test_coverage_table_and_floor(tmp_path: Path) -> None:
    """Per-file coverage, totals and the configured floor appear in the summary."""
    junit, _ = _write(tmp_path)
    text = ci_summary.render(ci_summary.load_junit(junit), COVERAGE, 95.0)
    assert "**96.00%** lines · **90.00%** branches — 🟢 floor 95%" in text
    assert "| `match-results/b.py` | 46/50 | 5/6 | 0 | 92.00% | 🔴 |" in text
    assert "| **Total** | 96/100 | 9/10 | 0 | **96.00%** | 🟢 |" in text
    assert "### By area" in text and "### By file" in text


def test_reads_floor_from_pyproject(tmp_path: Path) -> None:
    """fail_under is read from the project config; a missing config means no floor."""
    config = tmp_path / "pyproject.toml"
    config.write_text("[tool.coverage.report]\nfail_under = 95\n", encoding="utf-8")
    assert ci_summary.load_floor(config) == 95.0
    assert ci_summary.load_floor(tmp_path / "missing.toml") is None


def test_appends_to_step_summary(tmp_path: Path) -> None:
    """--out appends, so several steps can share $GITHUB_STEP_SUMMARY."""
    junit, coverage = _write(tmp_path)
    out = tmp_path / "summary.md"
    out.write_text("existing\n", encoding="utf-8")
    assert (
        ci_summary.main(
            [
                "--junit",
                str(junit),
                "--coverage",
                str(coverage),
                "--config",
                str(tmp_path / "none.toml"),
                "--out",
                str(out),
            ]
        )
        == 0
    )
    text = out.read_text(encoding="utf-8")
    assert text.startswith("existing\n")
    assert "## 📊 Coverage" in text


def test_missing_inputs_fail_loudly(tmp_path: Path) -> None:
    """A missing JUnit or coverage file is exit 2, not an empty summary."""
    junit, coverage = _write(tmp_path)
    assert ci_summary.main(["--junit", str(tmp_path / "nope.xml"), "--coverage", str(coverage)]) == 2
    assert ci_summary.main(["--junit", str(junit), "--coverage", str(tmp_path / "nope.json")]) == 2


def test_rejects_a_coverage_file_without_totals(tmp_path: Path) -> None:
    """A wrong JSON shape is rejected rather than rendered as zeroes."""
    bad = tmp_path / "coverage.json"
    bad.write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError):
        ci_summary.load_coverage(bad)


def test_bar_and_icon() -> None:
    """The progress bar and traffic light reflect the percentage and floor."""
    assert ci_summary.progress_bar(0) == "░" * 14
    assert ci_summary.progress_bar(100) == "█" * 14
    assert ci_summary.coverage_icon(96, 95) == "🟢"
    assert ci_summary.coverage_icon(80, 95) == "🔴"  # below the floor
    assert ci_summary.coverage_icon(80, None) == "🟡"
    assert ci_summary.coverage_icon(40, None) == "🔴"
    assert ci_summary.coverage_icon(None, 95) == "⚪"


def test_area_grouping() -> None:
    """Coverage areas are the first path segment."""
    assert ci_summary.area_of("match-results/a.py") == "match-results"
    assert ci_summary.area_of("ci_summary.py") == "(root)"
