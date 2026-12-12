"""Render a GitHub Actions job summary from JUnit results and coverage JSON.

Reads the files written by `pytest --junitxml` and `coverage json`, then appends
Markdown to $GITHUB_STEP_SUMMARY (or writes it to --out). Missing inputs are a loud
failure: a summary that silently omits tests or coverage would hide a broken CI step.
"""

from __future__ import annotations

import argparse
import json
import sys
import tomllib
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass
class Case:
    """One test case as reported by JUnit."""

    name: str
    suite: str
    status: str  # passed | failed | skipped
    seconds: float


def load_junit(path: Path) -> list[Case]:
    """Flatten <testsuites>/<testsuite>/<testcase> into cases, keeping failures."""
    root = ET.parse(path).getroot()
    suites = [root] if root.tag == "testsuite" else list(root.iter("testsuite"))
    cases: list[Case] = []
    for suite in suites:
        for case in suite.findall("testcase"):
            status = "passed"
            if case.find("failure") is not None or case.find("error") is not None:
                status = "failed"
            elif case.find("skipped") is not None:
                status = "skipped"
            cases.append(
                Case(
                    name=case.get("name", "?"),
                    suite=case.get("classname", "unknown"),
                    status=status,
                    seconds=float(case.get("time", "0") or 0),
                )
            )
    return cases


def load_coverage(path: Path) -> dict[str, Any]:
    """Read coverage.py's JSON report; its shape is a stable public contract."""
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or "totals" not in data:
        raise ValueError("coverage report has no 'totals'")
    return data


def load_floor(path: Path) -> float | None:
    """Read [tool.coverage.report].fail_under when the config is available."""
    try:
        parsed = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError):
        return None
    floor = parsed.get("tool", {}).get("coverage", {}).get("report", {}).get("fail_under")
    return float(floor) if isinstance(floor, (int, float)) else None


def pct(value: float | None) -> str:
    """Format a coverage percentage."""
    return f"{value:.2f}%" if value is not None else "n/a"


def test_section(cases: list[Case]) -> list[str]:
    """Totals, the per-suite table and the collapsed list of executed tests."""
    passed = sum(1 for case in cases if case.status == "passed")
    failed = sum(1 for case in cases if case.status == "failed")
    skipped = sum(1 for case in cases if case.status == "skipped")
    total_seconds = sum(case.seconds for case in cases)
    icon = "✅" if failed == 0 else "❌"

    lines = [
        "## Python tests",
        "",
        f"{icon} **{passed} passed**, **{failed} failed**, **{skipped} skipped** — {total_seconds:.2f}s",
        "",
    ]
    suites: dict[str, list[Case]] = {}
    for case in cases:
        suites.setdefault(case.suite, []).append(case)
    lines += ["| Suite | Tests | Failed | Skipped |", "| --- | --- | --- | --- |"]
    for suite in sorted(suites):
        group = suites[suite]
        lines.append(
            f"| `{suite}` | {len(group)} "
            f"| {sum(1 for c in group if c.status == 'failed')} "
            f"| {sum(1 for c in group if c.status == 'skipped')} |"
        )
    lines += ["", "<details><summary>All executed tests</summary>", ""]
    lines += ["| Test | Result | Time |", "| --- | --- | --- |"]
    for case in sorted(cases, key=lambda c: (c.suite, c.name)):
        mark = {"passed": "✅", "failed": "❌", "skipped": "⏭"}[case.status]
        lines.append(f"| `{case.name}` | {mark} {case.status} | {case.seconds:.2f}s |")
    lines += ["", "</details>", ""]
    return lines


def coverage_section(coverage: dict[str, Any], floor: float | None) -> list[str]:
    """Headline coverage, the per-file table and the total row."""
    totals = coverage["totals"]
    covered = totals.get("percent_covered")
    floor_text = f" (floor {floor:.0f}%)" if floor is not None else ""
    lines = ["## Coverage", "", f"**{pct(covered)}** lines{floor_text}"]
    if totals.get("num_branches"):
        branch_cov = 100 * totals.get("covered_branches", 0) / totals["num_branches"]
        lines[-1] += f" · **{pct(branch_cov)}** branches"
    lines += ["", "| File | Lines | Branches | Cover |", "| --- | --- | --- | --- |"]
    for name in sorted(coverage.get("files", {})):
        summary = coverage["files"][name].get("summary", {})
        branches = (
            f"{summary.get('covered_branches', 0)}/{summary.get('num_branches', 0)}"
            if summary.get("num_branches")
            else "—"
        )
        lines.append(
            f"| `{name}` | {summary.get('covered_lines', 0)}/{summary.get('num_statements', 0)} "
            f"| {branches} | {pct(summary.get('percent_covered'))} |"
        )
    lines.append(
        f"| **Total** | {totals.get('covered_lines', 0)}/{totals.get('num_statements', 0)} "
        f"| {totals.get('covered_branches', 0)}/{totals.get('num_branches', 0)} "
        f"| **{pct(covered)}** |"
    )
    lines.append("")
    return lines


def render(cases: list[Case], coverage: dict[str, Any], floor: float | None) -> str:
    """Build the complete Markdown summary."""
    return "\n".join(test_section(cases) + coverage_section(coverage, floor))


def build_parser() -> argparse.ArgumentParser:
    """CLI."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--junit", type=Path, required=True)
    parser.add_argument("--coverage", type=Path, required=True)
    parser.add_argument("--config", type=Path, default=Path("pyproject.toml"))
    parser.add_argument("--out", type=Path, help="append to this file instead of stdout")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Entry point; returns a shell exit code and never masks a test failure."""
    args = build_parser().parse_args(argv)
    try:
        cases = load_junit(args.junit)
        coverage = load_coverage(args.coverage)
    except (OSError, ValueError, ET.ParseError) as exc:
        print(f"error: cannot build job summary: {exc}", file=sys.stderr)
        return 2
    markdown = render(cases, coverage, load_floor(args.config))
    if args.out:
        with args.out.open("a", encoding="utf-8") as handle:
            handle.write(markdown)
    else:
        sys.stdout.write(markdown)
    return 0


if __name__ == "__main__":
    sys.exit(main())
