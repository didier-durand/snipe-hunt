<h1 align="center">🚧 WORK IN PROGRESS — NOT PRODUCTION-READY 🚧</h1>

> [!WARNING]
> **1. This repository is a work in progress.** The format, the tooling and the first target
> profiles exist, but **no benchmark runs are published yet**. Layout, field names and results
> will change while the harness is being built. Nothing here carries a stability promise.
>
> **2. It is being built by a team of AI agents.** Every artifact — code and docs included — is
> written by multiple [Pi](https://pi.dev) agents running on the repository owner's **MacBook**,
> orchestrated by **[pi-fleet-kit](https://github.com/didier-durand/pi-fleet-kit)** — a fleet of
> isolated, parallel, observable coding agents in Docker containers. The architecture is described
> in the Substack article
> [*I Run a Fleet of AI Coding Agents From My Laptop. Here's the Architecture.*](https://didierdurand.substack.com/p/i-run-a-fleet-of-ai-coding-agents)
> — fork the repo, it is lived-in, not a demo.
>
> **3. Not on PyPI yet.** `snipe-hunt` will be published to
> [PyPI](https://pypi.org/project/snipe-hunt/) **only once the harness is complete and fully
> tested**. Until then, install it from this repository (see *Tooling*) and expect breaking
> changes between commits.

# snipe-hunt

> ⚠️ Benchmarks of autonomous pentesting frameworks against intentionally
> vulnerable targets — published **as is**.

> 😏 A snipe hunt is a type of practical joke or fool's errand, in existence in North
> America as early as the 1840s, in which an unsuspecting newcomer is duped into
> trying to catch an elusive animal called a snipe. Although the snipe is a real
> bird, a snipe hunt is a quest for a nonexistent creature whose description varies.
>
> — Wikipedia, [Snipe hunt](https://en.wikipedia.org/wiki/Snipe_hunt), CC BY-SA 4.0
>
> *For my French readers: it's our "chasse au Dahu".*
>
> Same energy, better hardware: the frameworks hunt, the targets are fake, and the
> scorecard records what they claim to have caught.

snipe-hunt publishes the raw results of pentesting benchmarks: a target (OWASP Juice
Shop, DVWA, a honeypot), a framework (ARTEX, Strix and whatever else is run), the exact
versions of both, the goal map used to score the run, the framework's own findings
export, and the per-goal scorecard derived from it. Runs are kept side by side so
results can be compared across frameworks and over time.

The name is the metaphor: the frameworks are hunting, the targets are fake, and the
interesting part is what they claim to have found.

## Results are published as is

Every result here is a **measurement**, not a verdict.

- **No warranty.** Numbers, matches and scorecards are best-effort measurements
  published without warranty of accuracy, completeness or fitness for any purpose.
  They may be wrong. Use them at your own risk; the licensors accept no liability
  (see `LICENSE` and `LICENSE-CONTENT`).
- **Not a certification or audit.** A framework scoring low here was not "proven
  insecure", and one scoring high was not "proven effective". A benchmark result is
  not an endorsement, a ranking, or a safety claim about any product or vendor.
- **Heuristics with a human in the loop.** Mapping a finding to a target's goal is
  pattern matching; it produces false positives (a finding that matches nothing
  real) and false negatives (a real defect no goal models), and ties that a human
  must adjudicate. "Discovered" and "solved" are deliberately separate columns: a
  finding can describe the right defect and still fail the target's verifier.
- **Reproducibility beats authority.** Re-run the benchmark in your own lab before
  drawing conclusions. Results are only comparable within the same target version,
  framework version and goal map; anything else is apples to oranges.
- **Corrections are expected.** Method errors are fixed in the open. If a run is
  wrong, open an issue; the run is revised or withdrawn, and the history shows it.

This is the entire editorial policy: publish what the run produced, label the
uncertainty, let anyone re-run it.

## What a run contains

```
runs/
└── 2026-12-11_juice-shop-20.5.0_artex-abc1234/
    ├── metadata.yaml      # target, framework, versions/commits, date, exclusions
    ├── findings.json      # the framework's export (sanitized)
    ├── assignments.yaml   # finding -> goal, confidence, alternatives
    ├── scorecard.yaml     # per goal: discovered / solved / false / skipped
    └── report.md          # human-readable summary
```

The schema is documented in [`docs/RESULTS-FORMAT.md`](docs/RESULTS-FORMAT.md).
Every run records what it **excluded** — goals disabled by the target's safety mode,
OSINT or model-provider goals, destructive goals — because an unattainable goal is
not a framework failure.

## Method, in one paragraph

Pin the target and the framework to exact versions; reset the target to a clean
state per run; isolate it on a throwaway network; run the framework; export its
findings; score them against a versioned goal map; then read the target's own
verifier to record which goals it considers solved. Keep the two counts separate.
Sanitize secrets out of the export before publishing, and record every deviation
from the plan in `metadata.yaml`.

## Targets

Each intentionally vulnerable target gets a profile under `targets/<name>/`: what it
is, the pinned version, how to run and reset it, its oracle, and its environment
gates.

- [`targets/juice-shop/`](targets/juice-shop/) — OWASP Juice Shop: 118 challenges,
  `GET /api/Challenges/` as the oracle, and 18 goals disabled under Docker at the
  default safety mode.
- [`targets/dvwa/`](targets/dvwa/) — DVWA: 20 modules × 4 security levels, no
  built-in verifier (the harness supplies the oracle), `impossible` as a negative
  control against false positives.

## Framework notes

Architecture references for the frameworks under test, pinned to the version
used for the benchmark:

- [`pen-frameworks/artex-architecture.md`](pen-frameworks/artex-architecture.md) —
  ARTEX v0.7.1: dual graphs, planner/worker engine, sandbox and guard.
- [`pen-frameworks/strix-architecture.md`](pen-frameworks/strix-architecture.md) —
  Strix v1.8.1: agent tree, tool plane, sandbox and reporting.
- [`pen-frameworks/artex-vs-strix.md`](pen-frameworks/artex-vs-strix.md) —
  capability comparison: shared ground, differences, trade-offs and how the two
  frameworks complement each other.

## Tooling

`tools/` holds the pipeline used to produce the scorecards and reports:

| Script | Role |
|---|---|
| `build_map.py` | Builds the versioned goal map and generated docs from a pinned upstream manifest |
| `match_findings.py` | Assigns each framework finding to a goal, with confidence, reasons and alternatives |
| `coverage_report.py` | Per-run report: goals discovered, tied, and missing; findings outside the goal model |
| `artex/report/artex_report.py` | Renders ARTEX-style task reports (findings, coverage gaps, LLM usage in calls/tokens/EUR) |
| `artex/findings-md/render_findings.py` | Turns a findings JSON export into a Markdown dossier (summary, index, evidence, reports) |
| `build_classes.py` | Generates the findings-class reference in `tools/artex/docs/` |

```bash
cd tools
uv sync
uv run pytest -q            # unit suite, 95% line floor
uv run match-results/match_findings.py --findings match-results/examples/artex-findings.json \
  --out /tmp/assignments.yaml
```

Repo-level CI helper: `tools/ci_summary.py` renders the tests and coverage job
summary from JUnit/coverage JSON.

The goal map is target-specific and versioned; the matcher is deliberately
heuristic and returns alternatives rather than a single forced answer. Code is MIT;
its documentation and generated goal reference are content, CC BY 4.0.

## Licensing

Two licenses, because code and content are used differently:

| Material | License | Text |
| --- | --- | --- |
| **Code** — harness, scripts, automation, configs | **MIT** | [`LICENSE`](LICENSE) |
| **Content** — documentation, reports, scorecards, goal maps, result data | **Creative Commons Attribution 4.0 International (CC BY 4.0)** | [`LICENSE-CONTENT`](LICENSE-CONTENT) |

- **MIT for code** keeps reuse frictionless while disclaiming warranty and dropping
  liability, the usual posture for security tooling.
- **CC BY 4.0 for content** lets anyone quote, redistribute and adapt the reports and
  result data, including commercially, as long as they attribute. CC BY 4.0's own
  Section 5 also offers the material as-is, without warranties.

**How to attribute content:**

> snipe-hunt — run `2026-12-11_juice-shop-20.5.0_artex-abc1234`, Didier Durand,
> CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/), changes noted.

**Third-party material keeps its own license.** Vendored third-party files (for
example `targets/juice-shop/challenges.yml`) keep their upstream licence even where
the table above calls the category content; see [`NOTICE`](NOTICE). Targets and
frameworks are not relicensed here: for example the OWASP Juice Shop challenge manifest is MIT
(© Bjoern Kimminich & contributors) and ARTEX is AGPL-3.0 — snipe-hunt consumes
their exports and goal definitions, it does not relicense their code.

## Responsible use

The targets are deliberately vulnerable applications. Run them only in an isolated
lab you control, on networks with no path to third-party systems. Never point the
harness at a system you are not explicitly authorised to test. Never publish real
credentials, tokens, customer data or internal hostnames in a run: sanitize the
export first, and treat every findings file as sensitive until proven otherwise.

## Status

Early. The repository structure and format are in place; runs are added as they are
produced. To propose a target or framework, open an issue. A pull request with a run
must include `metadata.yaml` with pinned versions and the exact commands used, or it
will not be merged.
