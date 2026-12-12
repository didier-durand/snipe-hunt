"""Renderer and CLI tests for the ARTEX-style Markdown report generator."""

# pylint: disable=redefined-outer-name  # pytest injects fixtures by name
# pylint: disable=protected-access  # unit tests exercise the renderer helpers directly

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest
import yaml

import artex_report as ar

NOW = datetime(2026, 12, 11, 10, 0, 0)


@pytest.fixture
def data() -> dict[str, Any]:
    """A task with three findings, coverage and a two-row usage ledger."""
    return {
        "task": {
            "title": "Juice Shop sweep",
            "goal": "find injection bugs",
            "client": "Internal lab",
            "author": "pi-research",
            "scope": "http://juice-shop:3000",
        },
        "assets": {"api": 2, "web": 1},
        "findings": [
            {
                "id": 7,
                "name": "SQL injection",
                "vuln_class": "sqli",
                "severity": "critical",
                "status": "confirmed",
                "report_state": "written",
                "summary": "UNION returns Users",
                "poc": "GET /rest/products/search?q=x' UNION SELECT 1,2--",
                "evidence": "200 OK",
                "confidence": "high",
                "verification": "reproduced twice",
                "evidence_version": 2,
                "found_at": "2026-12-10T13:58:00",
                "usage": {"calls": 12, "input_tokens": 3400, "output_tokens": 210, "cost_eur": 0.05},
                "report": {
                    "overview": "Query built by concatenation.",
                    "impact": "All user hashes leak.",
                    "reproduction": "Send the PoC.",
                    "evidence": "3 rows.",
                    "remediation": "Parameterise.",
                },
            },
            {
                "id": 8,
                "name": "Stored XSS",
                "vuln_class": "xss",
                "severity": "high",
                "status": "pending",
                "report_state": "draft",
                "summary": "Review body persisted",
                "poc": '<iframe src="javascript:alert(`xss`)">',
                "found_at": "2026-12-10T14:12:00",
                "report": {"overview": "Unescaped review."},
            },
            {
                "id": 9,
                "vuln_class": "info-disclosure",
                "severity": "low",
                "status": "confirmed",
                "summary": "Jerry header",
                "found_at": "2026-12-09T09:00:00",
            },
        ],
        "coverage": {
            "completeness": {"state": "partial", "caveat": "budget expired"},
            "entries": 3,
            "gaps": ["GraphQL not enumerated"],
        },
        "usage": {
            "currency": "EUR",
            "duration_seconds": 1596,
            "turns": 38,
            "budget_tokens": 5000,
            "pricing": {"m1": {"input_per_m": 1.0, "output_per_m": 2.0, "cache_read_per_m": 0.5}},
            "ledger": [
                {
                    "model": "m1",
                    "worker": "worker",
                    "calls": 10,
                    "input_tokens": 1000,
                    "output_tokens": 100,
                    "cache_read": 400,
                    "latency_ms": 2000,
                },
                {
                    "model": "m2",
                    "agent": "planner",
                    "profile_name": "p",
                    "calls": 2,
                    "input_tokens": 500,
                    "output_tokens": 50,
                    "status": "error",
                },
            ],
        },
    }


def test_severity_and_defaults() -> None:
    """Unknown severities sort last and blank strings take the fallback."""
    assert ar.severity_rank("critical") == 0
    assert ar.severity_rank("wibble") == 5
    assert ar.severity_rank(None) == 5
    assert ar.nz(" ", "fallback") == "fallback"
    assert ar.nz("value", "fallback") == "value"


def test_fence_grows_past_inner_backticks() -> None:
    """A payload containing ``` must not terminate the block early."""
    assert ar.fence("plain").startswith("```\n")
    assert ar.fence("a ``` b").startswith("````\n")
    assert ar.fence("`````").startswith("``````\n")


def test_finding_title_fallbacks() -> None:
    """name -> class -> Uncategorized."""
    assert ar.finding_title({"name": "N", "vuln_class": "c"}) == "N"
    assert ar.finding_title({"vuln_class": "c"}) == "c"
    assert ar.finding_title({}) == "Uncategorized"


def test_found_at_parsing() -> None:
    """Datetimes pass through, ISO strings parse, anything else is oldest."""
    assert ar.found_at({"found_at": NOW}) == NOW
    assert ar.found_at({"found_at": "2026-12-01T10:00:00"}) == datetime(2026, 12, 1, 10)
    assert ar.found_at({"found_at": "not-a-date"}) == datetime.min
    assert ar.found_at({}) == datetime.min


def test_sort_is_severity_then_newest() -> None:
    """Critical before high, and within a severity the newest comes first."""
    rows = [
        {"severity": "low", "found_at": "2026-12-02"},
        {"severity": "critical", "found_at": "2026-12-01"},
        {"severity": "critical", "found_at": "2026-12-03"},
    ]
    assert [r["found_at"] for r in ar.sort_findings(rows)] == ["2026-12-03", "2026-12-01", "2026-12-02"]


def test_quality_bullets_only_when_supplied() -> None:
    """Metadata bullets are omitted, never invented."""
    assert ar.quality_bullets({}) == ""
    bullets = ar.quality_bullets(
        {
            "confidence": "high",
            "verification": "ok",
            "evidence_version": 3,
            "usage": {"calls": 4, "input_tokens": 1000, "output_tokens": 50, "cost_eur": 0.031},
        }
    )
    assert "- **Confidence**: high" in bullets
    assert "- **LLM usage (this finding)**: 4 calls, 1,000 in / 50 out tokens, €0.03" in bullets


def test_numeric_coercion() -> None:
    """Ledger counters tolerate strings, blanks and booleans."""
    assert ar._as_int("42") == 42
    assert ar._as_int(None, 7) == 7
    assert ar._as_int("", 7) == 7
    assert ar._as_int(True, 7) == 7
    assert ar._as_int("x") == 0
    assert ar._as_float("1.5") == 1.5
    assert ar._as_float(None) is None
    assert ar._as_float("x") is None


def test_pricing_flat_and_per_model() -> None:
    """Prices can be flat or keyed by model/profile."""
    flat = {"pricing": {"input_per_m": 1.0, "output_per_m": 2.0}}
    assert ar._prices(flat, "m", "") == {"input_per_m": 1.0, "output_per_m": 2.0}
    keyed = {"pricing": {"m1": {"input_per_m": 3.0}, "p": {"input_per_m": 4.0}}}
    assert ar._prices(keyed, "m1", "p") == {"input_per_m": 3.0}
    assert ar._prices(keyed, "unknown", "p") == {"input_per_m": 4.0}
    assert ar._prices({}, "m", "") is None
    assert ar._prices({"pricing": {}}, "m", "") is None


def test_row_cost_bills_fresh_input_only() -> None:
    """Cache read is inside the input count and billed at its own price."""
    config = {"pricing": {"m": {"input_per_m": 1.0, "output_per_m": 10.0, "cache_read_per_m": 0.1}}}
    row = ar.UsageRow(model="m", input_tokens=1000, cache_read=400, output_tokens=10, cache_write=100)
    # fresh 600 * 1 + cache 400 * 0.1 + write 100 * 1 (falls back to input) + out 10 * 10
    assert ar.row_cost(row, config) == pytest.approx((600 + 40 + 100 + 100) / 1_000_000)
    assert ar.row_cost(ar.UsageRow(model="m", cost_eur=2.5), config) == 2.5
    assert ar.row_cost(ar.UsageRow(model="m", input_tokens=100), {}) is None


def test_load_usage_ledger_and_aliases() -> None:
    """ARTEX row names and aliases both populate the model."""
    warnings: list[str] = []
    rows, _ = ar.load_usage(
        {
            "usage": {
                "ledger": [
                    {"model": "m", "worker": "worker", "profile_name": "p", "input_tokens": "10"},
                    {"model": "m", "agent": "planner", "status": "error"},
                    "not-a-row",
                ]
            }
        },
        warnings,
    )
    assert [r.agent for r in rows] == ["worker", "planner"]
    assert rows[0].profile == "p"
    assert rows[0].input_tokens == 10
    assert rows[1].errors == 1
    assert any("non-mapping" in w for w in warnings)


def test_load_usage_rollups_and_totals() -> None:
    """by_model, by_agent and bare totals are accepted."""
    rows, _ = ar.load_usage({"usage": {"by_model": [{"model": "m", "calls": 2}]}}, [])
    assert rows[0].model == "m" and rows[0].calls == 2
    rows, _ = ar.load_usage({"usage": {"by_agent": [{"agent": "judge"}]}}, [])
    assert rows[0].agent == "judge"
    rows, _ = ar.load_usage({"usage": {"totals": {"calls": 3, "input_tokens": 7}}}, [])
    assert (rows[0].calls, rows[0].input_tokens) == (3, 7)


def test_load_usage_warns_on_unusable_configs() -> None:
    """A non-mapping or empty-of-numbers usage block is reported, not rendered."""
    warnings: list[str] = []
    assert ar.load_usage({"usage": ["x"]}, warnings)[0] == []
    assert any("expected a mapping" in w for w in warnings)
    warnings = []
    assert ar.load_usage({"usage": {"budget_tokens": 10}}, warnings)[0] == []
    assert any("section skipped" in w for w in warnings)


def test_group_and_table_render_cost_and_errors() -> None:
    """Rollups sort by tokens; tables add cost/error columns only when populated."""
    config = {"pricing": {"m": {"input_per_m": 1.0, "output_per_m": 1.0}}}
    rows = [
        ar.UsageRow(model="m", calls=2, input_tokens=10, output_tokens=1, errors=1),
        ar.UsageRow(model="u", calls=1, input_tokens=99),
    ]
    groups = ar._group(rows, "model", config)
    assert groups[0]["name"] == "u"
    table = ar._usage_table(groups, "Model", "EUR")
    assert "| Errors |" in table and "| Cost (EUR) |" in table
    assert "| u | 1 | 99 | 0 | 0 | 0 | — |" in table
    assert ar._usage_table([], "Model", "EUR") == ""


def test_duration_formatting() -> None:
    """Minutes and hours are rendered human-readably."""
    assert ar._duration(2676) == "44m 36s"
    assert ar._duration(3725) == "1h 02m 05s"
    assert ar._duration(-5) == "0m 00s"


def test_usage_section_totals_and_budget() -> None:
    """Totals include cache, cost, latency, turns, run time and budget state."""
    rows = [
        ar.UsageRow(
            model="m", agent="w", calls=2, input_tokens=1000, output_tokens=100, cache_read=400, latency_ms=1000
        ),
        ar.UsageRow(model="m", agent="p", calls=1, input_tokens=900, output_tokens=100, latency_ms=3000),
    ]
    config = {
        "pricing": {"m": {"input_per_m": 1.0, "output_per_m": 1.0, "cache_read_per_m": 0.1}},
        "turns": 3,
        "duration_seconds": 65,
        "budget_tokens": 1500,
    }
    text = ar.usage_section(rows, config)
    assert "- **Calls**: 3" in text
    assert "1,900 in / 200 out" in text
    assert "- **Cache**: 400 read, 0 written" in text
    assert "- **Average latency**: 1.7 s" in text
    assert "- **Planner rounds / turns**: 3" in text
    assert "- **Run time**: 1m 05s" in text
    assert "2,100 of 1,500 (140%) — over budget" in text
    assert "| Agent |" in text
    assert ar.usage_section([], config) == ""


def test_usage_section_partial_pricing_and_currency() -> None:
    """Unpriced rows are flagged and a non-EUR currency is spelled out."""
    rows = [ar.UsageRow(model="priced", input_tokens=1), ar.UsageRow(model="free", input_tokens=1)]
    config = {"currency": "USD", "pricing": {"priced": {"input_per_m": 1.0}}}
    text = ar.usage_section(rows, config)
    assert "USD 0.00" in text
    assert "partially priced" in text


def test_detailed_report_warnings() -> None:
    """Missing report blocks and sections warn but still render."""
    warnings: list[str] = []
    assert ar.detailed_report({}, 3, warnings) == ""
    assert any("no detailed report" in w for w in warnings)
    warnings = []
    text = ar.detailed_report({"id": 1, "report": {"overview": "o"}}, 3, warnings)
    assert "#### Overview" in text
    assert any("missing section 'impact'" in w for w in warnings)


def test_coverage_section_and_caveat_warning() -> None:
    """Completeness is stated with its caveat; gaps are listed."""
    warnings: list[str] = []
    assert ar.coverage_section({}, warnings) == ""
    text = ar.coverage_section({"completeness": {"state": "partial"}, "entries": 4, "gaps": ["g1"]}, warnings)
    assert "**Completeness**: partial. no caveat recorded" in text
    assert "open gaps: 1" in text
    assert any("without a caveat" in w for w in warnings)


def test_safe_filename_strips_and_truncates() -> None:
    """Filenames are safe, keep the id suffix and cap the base length."""
    assert ar.safe_filename("critical", "SQL injection / Users", 7) == "critical_SQL_injection_Users_7.md"
    assert ar.safe_filename("", "", 1) == "info_finding_1.md" or ar.safe_filename("", "", 1) == "info_1.md"
    long_name = ar.safe_filename("high", "x" * 300, 9)
    assert long_name.endswith("_9.md") and len(long_name) <= 130


def test_task_report_full(data: dict[str, Any]) -> None:
    """The task report orders findings, fences PoCs and appends coverage + usage."""
    warnings: list[str] = []
    text = ar.task_report(data, NOW, warnings)
    assert "# Penetration Test Report — Juice Shop sweep" in text
    assert "- **Client**: Internal lab" in text
    assert "Assets: api 2, web 1" in text
    assert "### 1. [CRITICAL] SQL injection" in text
    assert "### 2. [HIGH] Stored XSS" in text
    assert "**PoC / Evidence:**" in text
    assert "## Coverage gaps" in text
    assert "## LLM usage" in text
    assert "Parameterise." in text
    assert warnings  # the high finding has only an overview section


def test_task_report_empty_and_coverage_from_task() -> None:
    """No findings prints the explicit line; coverage may sit under task."""
    text = ar.task_report(
        {"task": {"title": "empty", "coverage": {"entries": 0}}},
        NOW,
        [],
    )
    assert "_No vulnerabilities confirmed this time._" in text
    assert "## Coverage gaps" in text


def test_task_report_accepts_extra_evidence_list() -> None:
    """A finding may carry `evidence` without a detailed report and still render."""
    data = {"task": {"title": "t"}, "findings": [{"id": 1, "name": "n", "severity": "low", "evidence": "raw bytes"}]}
    text = ar.task_report(data, NOW, [])
    assert "### 1. [LOW] n" in text
    assert "3 rows." not in text


def test_summary_report_counts_and_empty() -> None:
    """Summary mode renders the severity table and the empty state."""
    data = {
        "findings": [
            {
                "name": "a",
                "severity": "critical",
                "vuln_class": "x",
                "status": "confirmed",
                "summary": "s",
                "evidence": "e",
                "report": {"overview": "o"},
            },
            {"name": "b", "severity": "high"},
        ]
    }
    text = ar.summary_report(data, NOW, [])
    assert "| Critical | 1 |" in text
    assert "| High | 1 |" in text
    assert "## Vulnerability Details" in text
    assert ar.summary_report({"findings": []}, NOW, []).endswith("_No matching vulnerabilities._\n")


def test_single_finding_is_standalone() -> None:
    """Single mode uses defaults for missing fields and fences evidence."""
    text = ar.single_finding({"id": 1, "summary": "s", "evidence": "e"}, NOW, [])
    assert text.startswith("# [INFO] Uncategorized")
    assert "- **Severity**: info" in text
    assert "## Evidence" in text


def test_load_input_yaml_json_and_errors(tmp_path: Path) -> None:
    """Both formats load; wrong shapes are rejected with a clear error."""
    yml = tmp_path / "t.yaml"
    yml.write_text("task: {title: t}\nfindings: []\n", encoding="utf-8")
    js = tmp_path / "t.json"
    js.write_text(json.dumps({"findings": []}), encoding="utf-8")
    assert ar.load_input(yml)["task"]["title"] == "t"
    assert ar.load_input(js)["task"] == {}
    bad = tmp_path / "bad.yaml"
    bad.write_text("- 1\n", encoding="utf-8")
    with pytest.raises(ValueError):
        ar.load_input(bad)
    bad_findings = tmp_path / "bad2.yaml"
    bad_findings.write_text("findings: {}\n", encoding="utf-8")
    with pytest.raises(ValueError):
        ar.load_input(bad_findings)


def test_render_dispatch(data: dict[str, Any]) -> None:
    """render() selects task or summary."""
    assert ar.render(data, "task", NOW, []).startswith("# Penetration Test Report")
    assert ar.render(data, "summary", NOW, []).startswith("# Vulnerability Findings Summary Report")


def test_write_single_findings(tmp_path: Path, data: dict[str, Any]) -> None:
    """One file per finding, ordered by severity, named safely."""
    written = ar.write_single_findings(data, tmp_path / "out", NOW, [])
    assert len(written) == 3
    assert written[0].name == "critical_SQL_injection_7.md"
    assert written[0].exists()


def _cli_input(tmp_path: Path, data: dict[str, Any]) -> Path:
    path = tmp_path / "in.yaml"
    path.write_text(yaml.safe_dump(data), encoding="utf-8")
    return path


def test_cli_stdout_and_out_file(tmp_path: Path, data: dict[str, Any], capsys: pytest.CaptureFixture[str]) -> None:
    """The CLI writes to stdout by default and to --out on request."""
    src = _cli_input(tmp_path, data)
    assert ar.main(["--input", str(src), "--generated-at", "2026-12-11T10:00:00"]) == 0
    assert "# Penetration Test Report" in capsys.readouterr().out
    out = tmp_path / "report.md"
    assert ar.main(["--input", str(src), "--out", str(out)]) == 0
    assert out.exists() and "LLM usage" in out.read_text(encoding="utf-8")


def test_cli_single_and_split(tmp_path: Path, data: dict[str, Any]) -> None:
    """Single mode and --split write per-finding files."""
    src = _cli_input(tmp_path, data)
    assert ar.main(["--input", str(src), "--mode", "single", "--out-dir", str(tmp_path / "one")]) == 0
    assert len(list((tmp_path / "one").glob("*.md"))) == 3
    assert (
        ar.main(["--input", str(src), "--split", "--out", str(tmp_path / "r.md"), "--out-dir", str(tmp_path / "two")])
        == 0
    )
    assert len(list((tmp_path / "two").glob("*.md"))) == 3


def test_cli_quiet_and_warnings(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Missing report sections warn on stderr unless --quiet is set."""
    src = tmp_path / "in.yaml"
    src.write_text("task: {title: t}\nfindings: [{id: 1, severity: low}]\n", encoding="utf-8")
    assert ar.main(["--input", str(src), "--out", str(tmp_path / "o.md")]) == 0
    assert "warning: finding 1: no detailed report" in capsys.readouterr().err
    assert ar.main(["--input", str(src), "--quiet", "--out", str(tmp_path / "o2.md")]) == 0
    assert capsys.readouterr().err.count("warning:") == 0


def test_cli_errors_exit_two(tmp_path: Path) -> None:
    """Unreadable or malformed input is a handled exit 2."""
    assert ar.main(["--input", str(tmp_path / "missing.yaml")]) == 2
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    assert ar.main(["--input", str(bad)]) == 2
