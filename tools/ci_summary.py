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


def progress_bar(value: float | None, width: int = 14) -> str:
    """A unicode progress bar for a percentage."""
    filled = 0 if value is None else max(0, min(width, round(value / 100 * width)))
    return "█" * filled + "░" * (width - filled)


def coverage_icon(value: float | None, floor: float | None) -> str:
    """Traffic light for a coverage figure, honouring the configured floor."""
    if value is None:
        return "⚪"
    if floor is not None and value < floor:
        return "🔴"
    if value >= 90:
        return "🟢"
    if value >= 75:
        return "🟡"
    return "🔴"


def area_of(name: str) -> str:
    """First path segment, so coverage can be grouped per tool."""
    parts = name.split("/")
    return parts[0] if len(parts) > 1 else "(root)"


def missing_count(value: Any) -> int:
    """Coverage JSON reports missing lines as a list (or a count in some versions)."""
    if isinstance(value, list):
        return len(value)
    return value if isinstance(value, int) else 0


def suite_groups(cases: list[Case]) -> dict[str, list[Case]]:
    """Cases grouped by their JUnit classname."""
    groups: dict[str, list[Case]] = {}
    for case in cases:
        groups.setdefault(case.suite, []).append(case)
    return groups


def test_metrics(cases: list[Case]) -> list[str]:
    """Verdict, counters and the explicit failure list."""
    passed = sum(1 for case in cases if case.status == "passed")
    failed = sum(1 for case in cases if case.status == "failed")
    skipped = sum(1 for case in cases if case.status == "skipped")
    total_seconds = sum(case.seconds for case in cases)
    icon, verdict = ("🟢", "PASS") if failed == 0 else ("🔴", "FAIL")
    lines = [
        f"**Verdict:** {icon} **{verdict}** — {len(cases)} tests in {total_seconds:.2f}s",
        "",
        "| Metric | Value |",
        "| --- | --- |",
        f"| 🧮 Total | {len(cases)} |",
        f"| ✅ Passed | {passed} |",
        f"| ❌ Failed | {failed} |",
        f"| ⏭ Skipped | {skipped} |",
        f"| ⏱ Duration | {total_seconds:.2f} s |",
        "",
    ]
    if failed:
        lines += ["### ❌ Failed tests", "", "| Suite | Test |", "| --- | --- |"]
        for case in sorted(cases, key=lambda c: (c.suite, c.name)):
            if case.status == "failed":
                lines.append(f"| `{case.suite}` | `{case.name}` |")
        lines.append("")
    return lines


def test_suites(groups: dict[str, list[Case]]) -> list[str]:
    """One row per test module with pass/fail counters."""
    lines = [
        "### By test module",
        "",
        "| Suite | ✅ | ❌ | ⏭ | Total | Status |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for suite in sorted(groups):
        group = groups[suite]
        failures = sum(1 for case in group if case.status == "failed")
        lines.append(
            f"| `{suite}` | {sum(1 for c in group if c.status == 'passed')} "
            f"| {failures} | {sum(1 for c in group if c.status == 'skipped')} "
            f"| {len(group)} | {'🔴' if failures else '🟢'} |"
        )
    lines.append("")
    return lines


def test_details(groups: dict[str, list[Case]], total: int) -> list[str]:
    """Collapsed list of every test, grouped by module."""
    lines = [
        f"<details><summary>Individual results ({total} tests, grouped by module)</summary>",
        "",
    ]
    for suite in sorted(groups):
        lines += [f"**`{suite}`**", "", "| Test | Result | Time |", "| --- | --- | --- |"]
        for case in sorted(groups[suite], key=lambda c: c.name):
            mark = {"passed": "✅", "failed": "❌", "skipped": "⏭"}[case.status]
            lines.append(f"| `{case.name}` | {mark} {case.status} | {case.seconds:.2f}s |")
        lines.append("")
    lines += ["</details>", ""]
    return lines


def test_section(cases: list[Case]) -> list[str]:
    """All test reporting, assembled from the focused helpers."""
    groups = suite_groups(cases)
    return test_metrics(cases) + test_suites(groups) + test_details(groups, len(cases))


def coverage_headline(totals: dict[str, Any], floor: float | None) -> list[str]:
    """Overall percentage, branch ratio and progress bar."""
    covered = totals.get("percent_covered")
    branch_cov = (
        100 * totals.get("covered_branches", 0) / totals["num_branches"] if totals.get("num_branches") else None
    )
    floor_text = f"floor {floor:.0f}%" if floor is not None else "no floor configured"
    return [
        "## 📊 Coverage",
        "",
        f"**{pct(covered)}** lines · **{pct(branch_cov)}** branches — {coverage_icon(covered, floor)} {floor_text}",
        "",
        f"`{progress_bar(covered)}` {pct(covered)}",
        "",
    ]


def coverage_areas(files: dict[str, Any], floor: float | None) -> list[str]:
    """Coverage rolled up by first path segment."""
    areas: dict[str, dict[str, int]] = {}
    for name, payload in files.items():
        summary = payload.get("summary", {})
        bucket = areas.setdefault(area_of(name), {"covered": 0, "total": 0, "branches": 0, "branch_total": 0})
        bucket["covered"] += summary.get("covered_lines", 0)
        bucket["total"] += summary.get("num_statements", 0)
        bucket["branches"] += summary.get("covered_branches", 0)
        bucket["branch_total"] += summary.get("num_branches", 0)
    lines = ["### By area", "", "| Area | Lines | Branches | Coverage |", "| --- | --- | --- | --- |"]
    for area_name, numbers in sorted(areas.items()):
        area_pct = 100 * numbers["covered"] / numbers["total"] if numbers["total"] else None
        branches = f"{numbers['branches']}/{numbers['branch_total']}" if numbers["branch_total"] else "—"
        lines.append(
            f"| `{area_name}` | {numbers['covered']}/{numbers['total']} | {branches} "
            f"| {coverage_icon(area_pct, floor)} {pct(area_pct)} |"
        )
    lines.append("")
    return lines


def coverage_files(files: dict[str, Any], totals: dict[str, Any], floor: float | None) -> list[str]:
    """Per-file coverage table with missing-line counts."""
    lines = [
        "### By file",
        "",
        "| File | Lines | Branches | Missing | Coverage | |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for name in sorted(files):
        summary = files[name].get("summary", {})
        branches = (
            f"{summary.get('covered_branches', 0)}/{summary.get('num_branches', 0)}"
            if summary.get("num_branches")
            else "—"
        )
        value = summary.get("percent_covered")
        lines.append(
            f"| `{name}` | {summary.get('covered_lines', 0)}/{summary.get('num_statements', 0)} "
            f"| {branches} | {missing_count(summary.get('missing_lines'))} "
            f"| {pct(value)} | {coverage_icon(value, floor)} |"
        )
    lines.append(
        f"| **Total** | {totals.get('covered_lines', 0)}/{totals.get('num_statements', 0)} "
        f"| {totals.get('covered_branches', 0)}/{totals.get('num_branches', 0)} "
        f"| {missing_count(totals.get('missing_lines'))} "
        f"| **{pct(totals.get('percent_covered'))}** "
        f"| {coverage_icon(totals.get('percent_covered'), floor)} |"
    )
    lines.append("")
    return lines


def coverage_section(coverage: dict[str, Any], floor: float | None) -> list[str]:
    """Overall coverage, a per-tool rollup and the per-file table."""
    totals = coverage["totals"]
    files = coverage.get("files", {})
    return coverage_headline(totals, floor) + coverage_areas(files, floor) + coverage_files(files, totals, floor)


def render(cases: list[Case], coverage: dict[str, Any], floor: float | None) -> str:
    """Build the complete Markdown summary."""
    return "\n".join(["# 🧪 Python tests & coverage", ""] + test_section(cases) + coverage_section(coverage, floor))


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
