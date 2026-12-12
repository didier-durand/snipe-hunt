"""Render an ARTEX findings JSON export as a readable Markdown dossier.

The export is a list of finding records (or an object wrapping one under
`findings`/`data`). The renderer sorts by severity, adds a summary and an index,
then one section per finding with its quality metadata, evidence and the
reporter-written detailed report.
"""

# pylint: disable=duplicate-code  # fence/shift helpers are deliberately local:
# the tools are independent, and sharing a package would couple their releases.
from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable

SEVERITIES = ("critical", "high", "medium", "low", "info")
RANK = {name: rank for rank, name in enumerate(SEVERITIES)}
SAFE_CHARS = re.compile(r"[^0-9A-Za-z._-]+")
MAX_FILENAME_BYTES = 120


def severity_rank(value: str | None) -> int:
    """Rank a severity, unknown/absent last."""
    return RANK.get((value or "").strip().lower(), len(SEVERITIES))


def found_at(finding: dict[str, Any]) -> str:
    """ISO timestamp used for ordering; absent sorts oldest."""
    raw = str(finding.get("ts") or "")
    try:
        return datetime.fromisoformat(raw.replace("Z", "+00:00")).isoformat()
    except ValueError:
        return ""


def sort_findings(findings: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """Severity descending, then most recent first."""
    newest = sorted(findings, key=found_at, reverse=True)
    return sorted(newest, key=lambda finding: severity_rank(finding.get("severity")))


def one_line(text: Any, limit: int = 90) -> str:
    """Collapse whitespace and cut at a word boundary with an ellipsis."""
    collapsed = " ".join(str(text or "").split())
    if len(collapsed) <= limit:
        return collapsed
    cut = collapsed[:limit].rsplit(" ", 1)[0]
    return cut.rstrip(".,;:—- ") + "…"


def class_label(finding: dict[str, Any]) -> str:
    """Short class for the index: first phrase before '/' or a CWE parenthesis."""
    raw = str(finding.get("vulnclass") or "").strip()
    short = re.split(r"\s*[/;]|\s*\(", raw, maxsplit=1)[0]
    return one_line(short or "—", 42)


def finding_title(finding: dict[str, Any]) -> str:
    """Readable title: name -> summary first sentence -> class -> Untitled."""
    name = str(finding.get("name") or "").strip()
    if name:
        return one_line(name, 100)
    summary = str(finding.get("summary") or "").strip()
    if summary:
        return one_line(summary.split(". ")[0], 100)
    vulnclass = str(finding.get("vulnclass") or "").strip()
    if vulnclass:
        return one_line(vulnclass, 100)
    return f"Untitled finding #{finding.get('id', '?')}"


def fence(text: str) -> str:
    """Code fence longer than any backtick run inside the evidence."""
    longest = run = 0
    for char in text:
        run = run + 1 if char == "`" else 0
        longest = max(longest, run)
    marker = "`" * max(3, longest + 1)
    return f"{marker}\n{text}\n{marker}\n"


def shift_headings(text: str, offset: int = 1) -> str:
    """Nest a report's own headings under the finding section."""
    lines = []
    for line in text.splitlines():
        match = re.match(r"^(#{1,6})\s+(.*)$", line)
        if match:
            level = min(len(match.group(1)) + offset, 6)
            lines.append("#" * level + " " + match.group(2))
        else:
            lines.append(line)
    return "\n".join(lines)


def assets_line(finding: dict[str, Any]) -> str:
    """One bullet line listing assets, when the export carries them."""
    assets = finding.get("assets") or []
    rendered = [
        f"{asset.get('type', 'asset')} {asset.get('label', '')}".strip() for asset in assets if isinstance(asset, dict)
    ]
    return f"- **Assets**: {', '.join(rendered)}\n" if rendered else ""


def bindings_block(finding: dict[str, Any]) -> str:
    """Related traffic evidence as an itemised list."""
    bindings = finding.get("traffic_bindings") or []
    if not bindings:
        return ""
    lines = ["\n**Related traffic evidence**\n\n"]
    for binding in bindings:
        snapshot = binding.get("snapshot") or {}
        note = str(binding.get("note") or "").strip()
        lines.append(
            f"- #{binding.get('id')} · role {binding.get('role', '?')} · "
            f"`{snapshot.get('method', '?')} {snapshot.get('url', '?')}` "
            f"· status {snapshot.get('status', '?')}"
        )
        if note:
            lines.append(f"  {note}")
        lines.append("\n")
    return "".join(lines)


def metadata_bullets(finding: dict[str, Any]) -> str:
    """Quality and provenance bullets, printed only when the export carries them."""
    lines = [
        f"- **ID**: {finding.get('finding_id') or finding.get('id')}",
        f"- **Class**: {finding.get('vulnclass') or 'n/a'}",
        f"- **Status**: {finding.get('status') or 'pending'}",
        f"- **Report stage**: {finding.get('report_state') or 'none'}",
    ]
    if finding.get("poe_level") not in (None, ""):
        lines.append(f"- **Proof-of-exploit level**: {finding['poe_level']}")
    if finding.get("verification_status"):
        note = str(finding.get("verification_note") or "").strip()
        lines.append(f"- **Verification**: {finding['verification_status']}" + (f" — {note}" if note else ""))
    if finding.get("evidence_version") not in (None, ""):
        stale = " (stale: report predates the evidence)" if finding.get("report_stale") else ""
        lines.append(f"- **Evidence version**: {finding['evidence_version']}{stale}")
    if finding.get("task_description") or finding.get("task_id"):
        lines.append(
            f"- **Task**: {finding.get('task_description') or '(unnamed)'} (id {finding.get('task_id') or '?'})"
        )
    if finding.get("ts"):
        lines.append(f"- **Found at**: {finding['ts']}")
    assets = assets_line(finding)
    if assets:
        lines.append(assets.rstrip())
    if finding.get("traffic_count"):
        lines.append(f"- **Traffic bindings**: {finding['traffic_count']}")
    return "\n".join(line for line in lines if line) + "\n"


def github_slug(text: str) -> str:
    """Approximate GitHub's heading anchor: lowercase, drop punctuation, spaces → '-'."""
    lowered = text.strip().lower()
    return re.sub(r"[^\w\- ]", "", lowered, flags=re.UNICODE).replace(" ", "-")


class Slugger:
    """Assign GitHub-style anchors, suffixing duplicates like GitHub does."""

    # pylint: disable=too-few-public-methods  # one job: unique heading anchors

    def __init__(self) -> None:
        self.seen: dict[str, int] = {}

    def slug(self, text: str) -> str:
        """Return a unique anchor for this heading text."""
        base = github_slug(text)
        count = self.seen.get(base, 0)
        self.seen[base] = count + 1
        return base if count == 0 else f"{base}-{count}"


def finding_heading(index: int, finding: dict[str, Any]) -> str:
    """The section heading text shared by the index link and the section itself."""
    severity = (finding.get("severity") or "info").upper()
    return f"{index}. [{severity}] {finding_title(finding)}"


def finding_section(index: int, finding: dict[str, Any], heading: str | None = None) -> str:
    """One finding: heading, metadata, summary, evidence, report, bindings."""
    out = [f"## {heading or finding_heading(index, finding)}\n\n", metadata_bullets(finding)]
    summary = str(finding.get("summary") or "").strip()
    if summary:
        out.append(f"\n{summary}\n")
    evidence = str(finding.get("evidence") or "").strip()
    if evidence:
        out.append(f"\n**Evidence**\n\n{fence(evidence)}")
    report = str(finding.get("report") or "").strip()
    if report:
        out.append("\n**Detailed report**\n\n" + shift_headings(report, 1) + "\n")
    out.append(bindings_block(finding))
    out.append("\n---\n\n")
    return "".join(out)


def summary_table(findings: list[dict[str, Any]]) -> str:
    """Severity counts plus the task and verification coverage."""
    counts = {severity: 0 for severity in SEVERITIES}
    for finding in findings:
        label = str(finding.get("severity") or "info").lower()
        counts[label] = counts.get(label, 0) + 1
    lines = [
        "## Summary\n\n",
        "| Severity | Findings |\n| --- | --- |\n",
    ]
    for severity in SEVERITIES:
        lines.append(f"| {severity.capitalize()} | {counts.get(severity, 0)} |\n")
    tasks = sorted({(finding.get("task_id"), finding.get("task_description")) for finding in findings})
    lines.append("\n")
    lines.append(f"- **Tasks**: {len(tasks)}\n")
    unverified = sum(1 for finding in findings if str(finding.get("verification_status")) == "unverified")
    lines.append(f"- **Unverified**: {unverified} / {len(findings)}\n")
    bound = sum(1 for finding in findings if finding.get("traffic_count"))
    lines.append(f"- **With bound traffic**: {bound} / {len(findings)}\n\n")
    return "".join(lines)


def index_table(entries: list[tuple[dict[str, Any], int, str, str]]) -> str:
    """One row per finding, linking to its detail section."""
    lines = [
        "## Index\n\n",
        "| # | Severity | Class | Finding | Status |\n",
        "| --- | --- | --- | --- | --- |\n",
    ]
    for finding, index, _heading, slug in entries:
        title = one_line(finding_title(finding), 70).replace("|", "\\|")
        klass = class_label(finding).replace("|", "\\|")
        lines.append(
            f"| {index} | {(finding.get('severity') or 'info').upper()} "
            f"| {klass} | [{title}](#{slug}) | {finding.get('status') or 'pending'} |\n"
        )
    return "".join(lines) + "\n"


def render(findings: list[dict[str, Any]], source: str, title: str, generated_at: datetime) -> str:
    """The complete dossier."""
    ordered = sort_findings(findings)
    out = [
        f"# {title}\n\n",
        f"- **Source**: `{source}`\n",
        f"- **Generated at**: {generated_at:%Y-%m-%d %H:%M:%S}\n",
        f"- **Findings**: {len(ordered)}\n\n",
    ]
    if not ordered:
        out.append("_No findings in this export._\n")
        return "".join(out)
    slugger = Slugger()
    entries = []
    for index, finding in enumerate(ordered, start=1):
        heading = finding_heading(index, finding)
        entries.append((finding, index, heading, slugger.slug(heading)))
    out.append(summary_table(ordered))
    out.append(index_table(entries))
    out.append("## Findings\n\n")
    for finding, index, heading, _slug in entries:
        out.append(finding_section(index, finding, heading))
    return "".join(out)


def safe_filename(finding: dict[str, Any]) -> str:
    """`<severity>_<title>_<id>.md`, capped and stripped of unsafe characters."""
    severity = (finding.get("severity") or "info").lower()
    title = SAFE_CHARS.sub("_", unicodedata.normalize("NFC", finding_title(finding))).strip("._")
    suffix = f"_{finding.get('id', 0)}.md"
    budget = MAX_FILENAME_BYTES - len(suffix)
    prefix = f"{severity}_{title}" if title else severity
    return (prefix[:budget].rstrip("._") if len(prefix) > budget else prefix) + suffix


def write_split(findings: list[dict[str, Any]], out_dir: Path) -> list[Path]:
    """One Markdown file per finding; returns what was written."""
    out_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for finding in sort_findings(findings):
        target = out_dir / safe_filename(finding)
        target.write_text(finding_section(1, finding), encoding="utf-8")
        written.append(target)
    return written


def load_export(path: Path) -> list[dict[str, Any]]:
    """Read the JSON export: a list, or an object under findings/data."""
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, dict):
        if "findings" not in data and "data" not in data:
            raise ValueError("object export must carry a 'findings' or 'data' key")
        data = data.get("findings") or data.get("data") or []
    if not isinstance(data, list):
        raise ValueError("export must be a list of findings")
    return [finding for finding in data if isinstance(finding, dict)]


def filter_severity(findings: list[dict[str, Any]], wanted: list[str]) -> list[dict[str, Any]]:
    """Keep only the requested severities (case-insensitive)."""
    if not wanted:
        return findings
    allowed = {value.lower() for value in wanted}
    return [f for f in findings if str(f.get("severity") or "info").lower() in allowed]


def build_parser() -> argparse.ArgumentParser:
    """CLI."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--out", type=Path, help="output .md (default: stdout)")
    parser.add_argument("--split", type=Path, help="also write one .md per finding here")
    parser.add_argument("--title", help="document title (default: derived from tasks)")
    parser.add_argument("--severity", help="comma-separated severities to keep")
    parser.add_argument("--generated-at", help="override timestamp")
    return parser


def default_title(findings: list[dict[str, Any]]) -> str:
    """Title from the task descriptions, falling back to the export itself."""
    tasks = []
    for finding in findings:
        description = str(finding.get("task_description") or "").strip()
        if description and description not in tasks:
            tasks.append(description)
    return "Findings — " + ", ".join(tasks) if tasks else "Findings"


def main(argv: list[str] | None = None) -> int:
    """Entry point; returns a shell exit code."""
    args = build_parser().parse_args(argv)
    generated_at = datetime.fromisoformat(args.generated_at) if args.generated_at else datetime.now()
    try:
        findings = filter_severity(
            load_export(args.input),
            [part.strip() for part in (args.severity or "").split(",") if part.strip()],
        )
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    title = args.title or default_title(findings)
    markdown = render(findings, args.input.name, title, generated_at)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(markdown, encoding="utf-8")
        print(f"wrote {args.out}", file=sys.stderr)
    else:
        sys.stdout.write(markdown)
    if args.split:
        written = write_split(findings, args.split)
        print(f"wrote {len(written)} finding(s) to {args.split}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
