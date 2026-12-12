# artex-report

Render **ARTEX-style penetration-test reports as Markdown** from a task description
plus its findings. It reproduces the formatting rules of the ARTEX `report` package
(`report/report.go`, `report/findings.go`), so the output looks like what the
reporter agent produces — useful offline, in CI, or when only findings were kept.

## Why this format

ARTEX's reporter writes one report per finding from the captured evidence (repro
steps, evidence, PoC, root cause, fix). Its `report` package then merges that into a
deliverable: header with task/goal/timestamp, a summary, findings sorted by severity,
each with proof-strength metadata and a fenced PoC, then coverage gaps with their
completeness caveat. The findings export adds a summary variant, a standalone
one-file-per-vulnerability form, and a "no vulnerabilities confirmed" line rather
than an empty section — deliberate, so a clean run reads as a claim, not an omission.

## Usage

```bash
cd tools
uv venv --python 3.12 .venv && uv sync          # shared project for every tool here

uv run artex-report/artex_report.py --input artex-report/examples/task-demo.yaml \
  --out artex-report/examples/task-demo.report.md
uv run artex-report/artex_report.py --input artex-report/examples/task-demo.yaml   # stdout
uv run artex-report/artex_report.py --input findings.json --mode summary --out summary.md
uv run artex-report/artex_report.py --input findings.json --mode single --out-dir findings/
uv run artex-report/artex_report.py --input findings.json --split    # report + per-finding files
```

| Flag | Meaning |
|---|---|
| `--mode task` | one task: header, summary, findings, coverage gaps (default) |
| `--mode summary` | many findings/tasks: severity count table + details |
| `--mode single` | one Markdown file per finding, ARTEX-safe filenames (`critical_SQL_injection_101.md`) |
| `--split` | also writes the per-finding files next to a task/summary report |
| `--generated-at` | freeze the timestamp (reproducible output for diffs) |
| `--quiet` | drop input-quality warnings |

> If `usage:` present but empty/unusable, the run warns (`usage: no ledger, by_model,
> by_agent or totals — section skipped`) rather than emitting a zeroed cost table.

Input may be YAML or JSON; `task` and `findings` are the only required keys. The
schema is documented by `examples/task-demo.yaml`.

## LLM usage (calls, tokens, cost)

Add a top-level `usage:` block and the report gains an `## LLM usage` section — run
totals, budget state, and per-model / per-agent breakdowns. Three input shapes, in
precedence order:

1. **`ledger:`** — ARTEX `llm_usage` rows verbatim (one row per completion call):
   `model`, `worker` (aliased to `agent`), `profile_name`, `calls`, `input_tokens`,
   `output_tokens`, `cache_read`, `cache_write`, `latency_ms`, `status: ok|error`.
   Exactly what the always-on metering ledger records, so a table export drops in
   unmodified.
2. **`by_model:` / `by_agent:`** — pre-aggregated rollups, when the raw ledger is gone.
3. **`totals:`** — bare numbers only, when nothing else survived.

```yaml
usage:
  currency: EUR                  # default; anything else prints as "USD 1.23"
  duration_seconds: 1596         # -> "Run time: 26m 36s"
  turns: 38                      # planner rounds / turns
  budget_tokens: 2000000         # ARTEX_TASK_BUDGET_TOKENS; renders % used + state
  pricing:                       # EUR per 1M tokens, as on an ARTEX LLM profile
    openrouter/deepseek-v4.1-flash: {input_per_m: 0.27, output_per_m: 1.10, cache_read_per_m: 0.07}
  ledger:
    - {model: "openrouter/deepseek-v4.1-flash", worker: worker, calls: 168,
       input_tokens: 1420000, output_tokens: 74000, cache_read: 640000, latency_ms: 3400}
```

Cost mirrors ARTEX's ledger: `input_tokens` is **inclusive** of `cache_read`, so only
fresh input `(input - cache_read)` is billed at the input price, cache reads at
`cache_read_per_m`, and `cache_write` at `cache_write_per_m` (both falling back to the
input price). An explicit per-row `cost_eur` always wins. No `pricing` and no
`cost_eur` ⇒ costs are omitted, never guessed — and a partly priced batch says so
instead of printing a total that silently excludes models.

A finding may also carry its own `usage:` block; it renders as
`- **LLM usage (this finding)**: 31 calls, 268,000 in / 14,100 out tokens, €0.11`.

Section placement is additive: ARTEX's order (`header → summary → findings → coverage`)
is untouched, and `## LLM usage` comes last so existing diffs stay stable.

## Quality behaviour

Missing proof-strength facts are **not invented**: `confidence`, `verification`,
`evidence_version` render only when supplied. A finding without a `report` block
still appears (so a confirmed vuln is never dropped), and the run prints
`warning: finding 102: missing section 'evidence'` to stderr — the same
warn-but-write rule ARTEX applies to `update_finding_report`.

## Tests and gates

```bash
cd tools
uv run pylint artex-report/artex_report.py artex-report/tests/test_artex_report.py
uv run mypy artex-report
uv run ruff format --check .
uv run pytest -q        # includes artex-report/tests, counted in the 95% floor
```

The renderer is covered by unit tests: sorting (including the year-1 edge case that
`datetime.timestamp()` used to crash), fencing, every report mode, usage parsing and
cost maths (fresh input vs cache), coverage rendering, filenames and the CLI exit
codes. CI runs the same commands.
