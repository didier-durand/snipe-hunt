"""Render ARTEX-style Markdown pentest reports from a task plus its findings.

Mirrors the rendering rules of the ARTEX `report` package (`report/report.go`
and `report/findings.go`): severity-ordered findings, name -> class ->
"Uncategorized" title fallback, fence growing past backticks inside evidence,
and an explicit "no vulnerabilities" line instead of an empty section.

Input is YAML or JSON (see README.md and examples/task-demo.yaml).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable

import yaml

SEVERITY_ORDER = ("critical", "high", "medium", "low", "info")
SEVERITY_RANK = {name: rank for rank, name in enumerate(SEVERITY_ORDER)}
REPORT_SECTIONS = ("overview", "impact", "reproduction", "evidence", "remediation")
SAFE_FILENAME_CHARS = re.compile(r"[^0-9A-Za-z._-]+")
MAX_FILENAME_BASE_BYTES = 120

Warnings = list[str]


# --------------------------------------------------------------------------- helpers


def severity_rank(severity: str | None) -> int:
    """Rank a severity label, unknown/absent labels sorting last."""
    return SEVERITY_RANK.get((severity or "").strip().lower(), len(SEVERITY_ORDER))


def nz(value: str | None, default: str) -> str:
    """Return `value` when it is non-blank, else `default` (ARTEX's nz())."""
    return value if value and value.strip() else default


def fence(text: str) -> str:
    """Wrap evidence in a code fence longer than any backtick run inside it."""
    longest = run = 0
    for char in text:
        run = run + 1 if char == "`" else 0
        longest = max(longest, run)
    marker = "`" * max(3, longest + 1)
    return f"{marker}\n{text}\n{marker}\n"


def finding_title(finding: dict[str, Any]) -> str:
    """Readable title: name -> class -> 'Uncategorized'."""
    return nz(finding.get("name"), nz(finding.get("vuln_class"), "Uncategorized"))


def found_at(finding: dict[str, Any]) -> datetime:
    """Parse `found_at` for ordering; unparsable or absent sorts oldest."""
    raw = finding.get("found_at")
    if isinstance(raw, datetime):
        return raw
    if isinstance(raw, str):
        try:
            return datetime.fromisoformat(raw.strip())
        except ValueError:
            return datetime.min
    return datetime.min


def sort_findings(findings: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """Severity descending, then most recent first (ARTEX export order).

    Two stable passes instead of ``-datetime.timestamp()``: timestamps on year-1
    dates (what an absent ``found_at`` becomes) raise on some platforms.
    """
    newest_first = sorted(findings, key=found_at, reverse=True)
    return sorted(newest_first, key=lambda finding: severity_rank(finding.get("severity")))


def quality_bullets(finding: dict[str, Any]) -> str:
    """Proof-strength metadata, printed only when supplied."""
    bullets: list[str] = []
    for key, label in (
        ("confidence", "Confidence"),
        ("verification", "Verification"),
        ("evidence_version", "Evidence version"),
    ):
        value = finding.get(key)
        if value not in (None, ""):
            bullets.append(f"- **{label}**: {value}")
    usage = finding.get("usage")
    if isinstance(usage, dict) and usage:
        parts = [f"{_as_int(usage.get('calls')):,} calls"] if usage.get("calls") else []
        if usage.get("input_tokens") or usage.get("output_tokens"):
            parts.append(
                f"{_as_int(usage.get('input_tokens')):,} in / {_as_int(usage.get('output_tokens')):,} out tokens"
            )
        cost = _as_float(usage.get("cost_eur"))
        if cost is not None:
            parts.append(f"€{cost:.2f}")
        if parts:
            bullets.append(f"- **LLM usage (this finding)**: {', '.join(parts)}")
    return "".join(f"{line}\n" for line in bullets) + ("\n" if bullets else "")


# ------------------------------------------------------------------------ LLM usage


@dataclass
class UsageRow:
    # pylint: disable=too-many-instance-attributes  # one field per llm_usage column
    """One slice of the ARTEX `llm_usage` metering ledger, pre- or post-aggregation."""

    model: str = "(unknown)"
    agent: str = ""
    profile: str = ""
    calls: int = 1
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read: int = 0
    cache_write: int = 0
    latency_ms: int = 0
    errors: int = 0
    cost_eur: float | None = None


def _as_int(value: Any, default: int = 0) -> int:
    """Coerce a ledger counter, tolerating strings and absent keys."""
    if value is None or value == "" or isinstance(value, bool):
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _as_float(value: Any) -> float | None:
    """Coerce a price or cost, returning None when unusable."""
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _prices(config: dict[str, Any], model: str, profile: str) -> dict[str, float] | None:
    """Per-1M-token prices: flat, or keyed by model then by profile name."""
    table = config.get("pricing")
    if not isinstance(table, dict) or not table:
        return None
    if all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in table.values()):
        return {str(k): float(v) for k, v in table.items()}
    for key in (model, profile):
        entry = table.get(key) if key else None
        if isinstance(entry, dict):
            return {str(k): float(v) for k, v in entry.items()}
    return None


def row_cost(row: UsageRow, config: dict[str, Any]) -> float | None:
    """Cost in EUR; explicit `cost_eur` wins, else profile prices are applied.

    Mirrors ARTEX's ledger: cache read is part of the inclusive input count, so
    only fresh input (`input - cache_read`) is billed at the input price.
    """
    if row.cost_eur is not None:
        return row.cost_eur
    prices = _prices(config, row.model, row.profile)
    if not prices:
        return None
    input_price = prices.get("input_per_m", 0.0)
    fresh_input = max(row.input_tokens - row.cache_read, 0)
    total = fresh_input * input_price
    total += row.cache_read * prices.get("cache_read_per_m", input_price)
    total += row.cache_write * prices.get("cache_write_per_m", input_price)
    total += row.output_tokens * prices.get("output_per_m", 0.0)
    return total / 1_000_000


def _ledger_rows(entries: list[Any], warnings: Warnings) -> list[UsageRow]:
    """One row per `llm_usage` ledger entry (ARTEX field names, plus aliases)."""
    rows: list[UsageRow] = []
    for entry in entries:
        if not isinstance(entry, dict):
            warnings.append("usage: skipping a non-mapping ledger row")
            continue
        rows.append(
            UsageRow(
                model=str(entry.get("model") or "(unknown)"),
                agent=str(entry.get("agent") or entry.get("worker") or ""),
                profile=str(entry.get("profile") or entry.get("profile_name") or ""),
                calls=max(_as_int(entry.get("calls"), 1), 1),
                input_tokens=_as_int(entry.get("input_tokens")),
                output_tokens=_as_int(entry.get("output_tokens")),
                cache_read=_as_int(entry.get("cache_read")),
                cache_write=_as_int(entry.get("cache_write")),
                latency_ms=_as_int(entry.get("latency_ms")),
                errors=_as_int(entry.get("errors")) + (1 if entry.get("status") == "error" else 0),
                cost_eur=_as_float(entry.get("cost_eur")),
            )
        )
    return rows


def _rollup_rows(config: dict[str, Any]) -> list[UsageRow]:
    """Rows from pre-aggregated `by_model` / `by_agent` rollups."""
    rows: list[UsageRow] = []
    for key, dimension in (("by_model", "model"), ("by_agent", "agent")):
        entries = config.get(key) or []
        for entry in entries if isinstance(entries, list) else []:
            if not isinstance(entry, dict):
                continue
            fallback = "(unknown)" if dimension == "model" else ""
            rows.append(
                UsageRow(
                    model=str(entry.get("model") or fallback if dimension == "model" else entry.get("model") or ""),
                    agent=str(entry.get("agent") or fallback if dimension == "agent" else entry.get("agent") or ""),
                    profile=str(entry.get("profile") or entry.get("profile_name") or ""),
                    calls=max(_as_int(entry.get("calls"), 1), 1),
                    input_tokens=_as_int(entry.get("input_tokens")),
                    output_tokens=_as_int(entry.get("output_tokens")),
                    cache_read=_as_int(entry.get("cache_read")),
                    cache_write=_as_int(entry.get("cache_write")),
                    latency_ms=_as_int(entry.get("latency_ms")),
                    errors=_as_int(entry.get("errors")),
                    cost_eur=_as_float(entry.get("cost_eur")),
                )
            )
    return rows


def _totals_row(totals: dict[str, Any]) -> UsageRow:
    """A single aggregate row from a bare `usage.totals` block."""
    return UsageRow(
        calls=max(_as_int(totals.get("calls")), 0),
        input_tokens=_as_int(totals.get("input_tokens")),
        output_tokens=_as_int(totals.get("output_tokens")),
        cache_read=_as_int(totals.get("cache_read")),
        cache_write=_as_int(totals.get("cache_write")),
        errors=_as_int(totals.get("errors")),
        latency_ms=_as_int(totals.get("latency_ms")),
        cost_eur=_as_float(totals.get("cost_eur")),
    )


def load_usage(data: dict[str, Any], warnings: Warnings) -> tuple[list[UsageRow], dict[str, Any]]:
    """Build usage rows from a ledger, rollups, or bare totals; return config too."""
    config = data.get("usage") or {}
    if not isinstance(config, dict):
        warnings.append("usage: expected a mapping, got something else")
        return [], {}
    ledger = config.get("ledger") or []
    if isinstance(ledger, list) and ledger:
        return _ledger_rows(ledger, warnings), config
    rows = _rollup_rows(config)
    if rows:
        return rows, config
    totals = config.get("totals")
    if isinstance(totals, dict):
        return [_totals_row(totals)], config
    if config:
        warnings.append("usage: no ledger, by_model, by_agent or totals — section skipped")
    return [], config


def _group(rows: list[UsageRow], key: str, config: dict[str, Any]) -> list[dict[str, Any]]:
    """Roll rows up by model or agent, most tokens first."""
    groups: dict[str, dict[str, Any]] = {}
    for row in rows:
        name = str(getattr(row, key) or "(unknown)")
        group = groups.setdefault(
            name,
            {
                "name": name,
                "calls": 0,
                "input": 0,
                "output": 0,
                "cache": 0,
                "errors": 0,
                "cost": 0.0,
                "unpriced": False,
            },
        )
        group["calls"] += row.calls
        group["input"] += row.input_tokens
        group["output"] += row.output_tokens
        group["cache"] += row.cache_read
        group["errors"] += row.errors
        cost = row_cost(row, config)
        if cost is None:
            group["unpriced"] = True
        else:
            group["cost"] += cost
    return sorted(groups.values(), key=lambda g: g["input"] + g["output"], reverse=True)


def _usage_table(groups: list[dict[str, Any]], heading: str, money: str) -> str:
    """A per-dimension usage table; cost/errors columns only when populated."""
    if not groups:
        return ""
    priced = any(not group["unpriced"] for group in groups)
    errors = any(group["errors"] for group in groups)
    header = [heading, "Calls", "Input", "Output", "Cache read"]
    if errors:
        header.append("Errors")
    if priced:
        header.append(f"Cost ({money})")
    separator = "| " + " | ".join("---" for _ in header) + " |\n"
    lines = ["| " + " | ".join(header) + " |\n", separator]
    for group in groups:
        cells = [
            str(group["name"]),
            f"{group['calls']:,}",
            f"{group['input']:,}",
            f"{group['output']:,}",
            f"{group['cache']:,}",
        ]
        if errors:
            cells.append(f"{group['errors']:,}")
        if priced:
            cells.append("—" if group["unpriced"] else f"{group['cost']:.2f}")
        lines.append("| " + " | ".join(cells) + " |\n")
    return "".join(lines) + "\n"


def _duration(seconds: int) -> str:
    """Human duration, e.g. 2676 -> '44m 36s'."""
    minutes, secs = divmod(max(seconds, 0), 60)
    hours, minutes = divmod(minutes, 60)
    if hours:
        return f"{hours}h {minutes:02d}m {secs:02d}s"
    return f"{minutes}m {secs:02d}s"


def _usage_aggregates(rows: list[UsageRow], config: dict[str, Any]) -> dict[str, Any]:
    """Sums needed for the totals bullets, with priced calls kept separate."""
    billed = [row_cost(row, config) for row in rows]
    weighted = [row for row in rows if row.latency_ms and row.calls]
    return {
        "calls": sum(row.calls for row in rows),
        "input": sum(row.input_tokens for row in rows),
        "output": sum(row.output_tokens for row in rows),
        "cache_read": sum(row.cache_read for row in rows),
        "cache_write": sum(row.cache_write for row in rows),
        "errors": sum(row.errors for row in rows),
        "priced": [cost for cost in billed if cost is not None],
        "unpriced": len(billed) - len([cost for cost in billed if cost is not None]),
        "latency_total": sum(row.latency_ms * row.calls for row in weighted),
        "latency_calls": sum(row.calls for row in weighted) or 1,
    }


def _usage_totals_lines(rows: list[UsageRow], config: dict[str, Any]) -> list[str]:
    """The bullet list of run totals (calls, tokens, cache, cost, latency, budget)."""
    agg = _usage_aggregates(rows, config)
    money = str(config.get("currency") or "EUR")
    symbol = "€" if money.upper() == "EUR" else f"{money} "
    used = agg["input"] + agg["output"]
    lines = [f"- **Calls**: {agg['calls']:,}"]
    if agg["errors"]:
        lines[-1] += f" ({agg['errors']:,} failed)"
    lines.append(f"- **Tokens**: {agg['input']:,} in / {agg['output']:,} out (total {used:,})")
    if agg["cache_read"] or agg["cache_write"]:
        lines.append(
            f"- **Cache**: {agg['cache_read']:,} read, {agg['cache_write']:,} written (included in the input count)"
        )
    if agg["priced"]:
        line = f"- **Cost**: {symbol}{sum(agg['priced']):.2f}"
        if agg["unpriced"]:
            line += " — partially priced, unpriced models excluded"
        lines.append(line)
    if agg["latency_calls"] > 1:
        lines.append(f"- **Average latency**: {agg['latency_total'] / agg['latency_calls'] / 1000:.1f} s")
    if config.get("turns") not in (None, ""):
        lines.append(f"- **Planner rounds / turns**: {config['turns']}")
    seconds = _as_int(config.get("duration_seconds"))
    if seconds:
        lines.append(f"- **Run time**: {_duration(seconds)}")
    budget = _as_int(config.get("budget_tokens"))
    if budget:
        state = "over budget" if used > budget else "within budget"
        lines.append(f"- **Token budget**: {used:,} of {budget:,} ({used / budget * 100:.0f}%) — {state}")
    return [f"{line}\n" for line in lines]


def usage_section(rows: list[UsageRow], config: dict[str, Any]) -> str:
    """Render `## LLM usage`: totals, budget, and per-model / per-agent rollups."""
    if not rows:
        return ""
    money = str(config.get("currency") or "EUR")
    out = ["## LLM usage\n\n", *_usage_totals_lines(rows, config), "\n"]
    out.append(_usage_table(_group(rows, "model", config), "Model", money))
    if any(row.agent for row in rows):
        out.append(_usage_table(_group(rows, "agent", config), "Agent", money))
    return "".join(out) + "\n"


def detailed_report(finding: dict[str, Any], heading_level: int, warnings: Warnings) -> str:
    """Render the reporter-written five sections, warning on any that are missing."""
    sections = finding.get("report") or {}
    if not isinstance(sections, dict) or not sections:
        warnings.append(f"finding {finding.get('id', '?')}: no detailed report")
        return ""
    out = ["\n" + "#" * heading_level + " Detailed Report\n\n"]
    for name in REPORT_SECTIONS:
        body = str(sections.get(name) or "").strip()
        if body:
            out.append(f"{'#' * (heading_level + 1)} {name.capitalize()}\n\n{body}\n\n")
        else:
            warnings.append(f"finding {finding.get('id', '?')}: missing section '{name}'")
    return "".join(out)


def coverage_section(coverage: dict[str, Any], warnings: Warnings) -> str:
    """Render the optional coverage ledger with its completeness caveat."""
    if not coverage:
        return ""
    completeness = coverage.get("completeness") or {}
    lines = ["## Coverage gaps\n\n"]
    if isinstance(completeness, dict) and completeness.get("state"):
        caveat = nz(str(completeness.get("caveat") or ""), "no caveat recorded")
        lines.append(f"- **Completeness**: {completeness['state']}. {caveat}\n")
        if not completeness.get("caveat"):
            warnings.append("coverage: completeness stated without a caveat")
    gaps = list(coverage.get("gaps") or [])
    lines.append(f"- Ledger entries: {coverage.get('entries', 0)}, open gaps: {len(gaps)}\n")
    for gap in gaps:
        lines.append(f"- {str(gap).strip()}\n")
    return "".join(lines) + "\n"


def safe_filename(severity: str, title: str, finding_id: Any) -> str:
    """`<severity>_<title>_<id>.md`, stripped of unsafe characters and capped."""
    label = nz(severity.lower(), "info")
    base_part = SAFE_FILENAME_CHARS.sub("_", unicodedata.normalize("NFC", title)).strip("._")
    prefix = f"{label}_{base_part}" if base_part else label
    suffix = f"_{finding_id}"
    budget = MAX_FILENAME_BASE_BYTES - len(suffix)
    if len(prefix) > budget:
        prefix = prefix[:budget].rstrip("._")
    return f"{prefix or 'finding_1'}{suffix}.md"


# ------------------------------------------------------------------------- renderers


def _task_summary(
    task: dict[str, Any], generated_at: datetime, findings: list[dict[str, Any]], assets: dict[str, Any]
) -> list[str]:
    """Report title block plus the summary counts."""
    out = [
        f"# Penetration Test Report — {nz(task.get('title'), 'Unnamed task')}\n\n",
        f"- **Task goal**: {nz(task.get('goal'), '(unspecified)')}\n",
        f"- **Generated at**: {generated_at:%Y-%m-%d %H:%M:%S}\n",
    ]
    for key, label in (("client", "Client"), ("author", "Author"), ("scope", "Scope")):
        if task.get(key):
            out.append(f"- **{label}**: {task[key]}\n")
    out.append("\n## Summary\n\n")
    out.append(f"- Confirmed findings: **{len(findings)}**\n")
    if assets:
        rendered = ", ".join(f"{kind} {count}" for kind, count in sorted(assets.items()))
        out.append(f"- Assets: {rendered}\n")
    return out


def _finding_block(index: int, finding: dict[str, Any], warnings: Warnings) -> str:
    """One finding: severity heading, summary, proof bullets, fenced PoC, report."""
    out = [
        f"### {index}. [{nz(finding.get('severity'), 'info').upper()}] {finding_title(finding)}\n\n",
        f"{str(finding.get('summary') or '').strip()}\n\n",
        quality_bullets(finding),
    ]
    poc = str(finding.get("poc") or "").strip()
    if poc:
        out.append(f"**PoC / Evidence:**\n\n{fence(poc)}")
    out.append(detailed_report(finding, 4, warnings))
    return "".join(out)


def task_report(data: dict[str, Any], generated_at: datetime, warnings: Warnings) -> str:
    """ARTEX task report: header, summary, findings, coverage, LLM usage."""
    task = data.get("task") or {}
    findings = sort_findings(data.get("findings") or [])
    out = _task_summary(task, generated_at, findings, data.get("assets") or {})
    out.append("\n## Findings\n\n")
    if not findings:
        out.append("_No vulnerabilities confirmed this time._\n\n")
    out.extend(_finding_block(i, f, warnings) for i, f in enumerate(findings, start=1))
    coverage = data.get("coverage") or task.get("coverage") or {}
    out.append(coverage_section(coverage, warnings))
    usage_rows, usage_config = load_usage(data, warnings)
    out.append(usage_section(usage_rows, usage_config))
    return "".join(out)


def summary_report(data: dict[str, Any], generated_at: datetime, warnings: Warnings) -> str:
    """Multi-task findings summary with a per-severity count table."""
    findings = sort_findings(data.get("findings") or [])
    counts: dict[str, int] = {sev: 0 for sev in SEVERITY_ORDER}
    for finding in findings:
        label = nz(finding.get("severity"), "info").lower()
        counts[label] = counts.get(label, 0) + 1
    out = [
        "# Vulnerability Findings Summary Report\n\n",
        f"- **Generated at**: {generated_at:%Y-%m-%d %H:%M:%S}\n",
        f"- **Total findings**: {len(findings)}\n\n## Summary\n\n",
        "| Severity | Count |\n| --- | --- |\n",
    ]
    for severity in SEVERITY_ORDER:
        out.append(f"| {severity.capitalize()} | {counts.get(severity, 0)} |\n")
    out.append("\n")
    if not findings:
        out.append("_No matching vulnerabilities._\n")
        return "".join(out)
    out.append("## Vulnerability Details\n\n")
    for index, finding in enumerate(findings, start=1):
        out.append(f"### {index}. [{nz(finding.get('severity'), 'info').upper()}] {finding_title(finding)}\n\n")
        for key, label in (
            ("vuln_class", "Class"),
            ("status", "Status"),
            ("report_state", "Report stage"),
            ("task", "Task"),
        ):
            if finding.get(key):
                out.append(f"- **{label}**: {finding[key]}\n")
        out.append(f"- **Found at**: {finding.get('found_at') or '(unknown)'}\n")
        out.append(quality_bullets(finding))
        summary = str(finding.get("summary") or "").strip()
        if summary:
            out.append(f"{summary}\n\n")
        evidence = str(finding.get("evidence") or "").strip()
        if evidence:
            out.append(f"**Evidence:**\n\n{fence(evidence)}")
        out.append(detailed_report(finding, 3, warnings))
        out.append("---\n\n")
    usage_rows, usage_config = load_usage(data, warnings)
    out.append(usage_section(usage_rows, usage_config))
    return "".join(out)


def single_finding(finding: dict[str, Any], generated_at: datetime, warnings: Warnings) -> str:
    """Standalone one-finding Markdown, as packaged by the findings export."""
    out = [f"# [{nz(finding.get('severity'), 'info').upper()}] {finding_title(finding)}\n\n"]
    for key, label in (
        ("vuln_class", "Class"),
        ("severity", "Severity"),
        ("status", "Status"),
        ("report_state", "Report stage"),
        ("task", "Task"),
    ):
        value = finding.get(key) or ("info" if key == "severity" else "n/a")
        out.append(f"- **{label}**: {value}\n")
    out.append(f"- **Found at**: {finding.get('found_at') or '(unknown)'}\n")
    out.append(f"- **Generated at**: {generated_at:%Y-%m-%d %H:%M:%S}\n")
    out.append(quality_bullets(finding))
    summary = str(finding.get("summary") or "").strip()
    if summary:
        out.append(f"## Summary\n\n{summary}\n\n")
    evidence = str(finding.get("evidence") or "").strip()
    if evidence:
        out.append(f"## Evidence\n\n{fence(evidence)}")
    out.append(detailed_report(finding, 3, warnings))
    return "".join(out)


# ------------------------------------------------------------------------------- CLI


def load_input(path: Path) -> dict[str, Any]:
    """Load YAML or JSON input and require the two top-level keys."""
    raw = path.read_text(encoding="utf-8")
    data = json.loads(raw) if path.suffix.lower() == ".json" else yaml.safe_load(raw)
    if not isinstance(data, dict):
        raise ValueError(f"{path}: top level must be a mapping")
    data.setdefault("task", {})
    data.setdefault("findings", [])
    if not isinstance(data["findings"], list):
        raise ValueError(f"{path}: 'findings' must be a list")
    return data


def render(data: dict[str, Any], mode: str, generated_at: datetime, warnings: Warnings) -> str:
    """Dispatch to the requested renderer."""
    renderers = {
        "task": task_report,
        "summary": summary_report,
    }
    return renderers[mode](data, generated_at, warnings)


def write_single_findings(
    data: dict[str, Any], out_dir: Path, generated_at: datetime, warnings: Warnings
) -> list[Path]:
    """Write one Markdown file per finding plus an index of what was written."""
    out_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for finding in sort_findings(data["findings"]):
        name = safe_filename(str(finding.get("severity") or ""), finding_title(finding), finding.get("id", 0))
        target = out_dir / name
        target.write_text(single_finding(finding, generated_at, warnings), encoding="utf-8")
        written.append(target)
    return written


def build_parser() -> argparse.ArgumentParser:
    """CLI definition."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--input", type=Path, required=True, help="YAML/JSON task + findings")
    parser.add_argument("--out", type=Path, help="output .md path (default: stdout)")
    parser.add_argument("--mode", choices=("task", "summary", "single"), default="task", help="report shape")
    parser.add_argument("--out-dir", type=Path, help="directory for --mode single")
    parser.add_argument("--split", action="store_true", help="also write one .md per finding")
    parser.add_argument("--generated-at", help="override timestamp, e.g. 2026-12-10T14:30:00")
    parser.add_argument("--quiet", action="store_true", help="suppress input-quality warnings")
    return parser


def _emit(args: argparse.Namespace, data: dict[str, Any], generated_at: datetime, warnings: Warnings) -> None:
    """Write the requested report(s) to file, directory, or stdout."""
    if args.mode == "single":
        out_dir = args.out_dir or Path("findings")
        written = write_single_findings(data, out_dir, generated_at, warnings)
        print(f"wrote {len(written)} finding(s) to {out_dir}", file=sys.stderr)
    else:
        text = render(data, args.mode, generated_at, warnings)
        if args.out:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(text, encoding="utf-8")
            print(f"wrote {args.out}", file=sys.stderr)
        else:
            sys.stdout.write(text)
    if args.split:
        out_dir = args.out_dir or Path("findings")
        written = write_single_findings(data, out_dir, generated_at, warnings)
        print(f"wrote {len(written)} finding(s) to {out_dir}", file=sys.stderr)


def main(argv: list[str] | None = None) -> int:
    """Entry point; returns a shell exit code."""
    args = build_parser().parse_args(argv)
    generated_at = datetime.fromisoformat(args.generated_at) if args.generated_at else datetime.now()
    warnings: Warnings = []
    try:
        _emit(args, load_input(args.input), generated_at, warnings)
    except (OSError, ValueError, yaml.YAMLError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if warnings and not args.quiet:
        for warning in dict.fromkeys(warnings):
            print(f"warning: {warning}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
