# ARTEX — architecture and components

> **Pinned to:** ARTEX **v0.7.1** (BaaRai line), commit
> [`6479ed70`](https://github.com/BaaRai/ARTEX/tree/6479ed70f339057118e32b93df238850eed658b7),
> released 2026-12-01. Code-level facts were checked against the v0.7.1 tree and
> [`docs/ARCHITECTURE.md`](https://github.com/BaaRai/ARTEX/blob/v0.7.1/docs/ARCHITECTURE.md).
>
> **Not the same as the RuoJi6 0.3.x line.** ARTEX has several public forks and
> release lines. This document describes the BaaRai implementation; a result
> produced by another line does not describe this codebase.

## 1. What ARTEX is

ARTEX is a self-hosted, LLM-driven penetration-testing platform. It is not a
scanner with a chat front-end: a **goal decomposer** turns the task into goals, a
**planner** turns goals into atomic **intents**, **workers** execute intents with
real tools, and every result is written back into two linked graphs. The loop
continues until goals are proven, the budget is exhausted, or an operator stops
it.

The design stance is visible in the code:

- **Two graphs, one audit trail.** A shared *asset graph* records what exists; a
  per-task *exploration graph* records what was tried, what it produced and why.
- **A finding keeps its receipts.** Request/response evidence is recorded by a
  MITM proxy and can be bound to the finding that cites it.
- **Autonomy has brakes.** Interception rules, an LLM judge, human approval,
  target approval/pinning, a sandbox egress allowlist, budgets and a noise
  governor sit between the model and the network.
- **One binary, one database.** Go backend with an embedded Next.js console;
  PostgreSQL is the only required external service.

## 2. Deployment topology

```mermaid
flowchart LR
  U["Operator browser"] -->|"HTTPS :8787"| P["artex panel<br/>Go API + embedded UI"]
  P --> PG[("PostgreSQL 16")]
  P -->|"Bearer token :8789"| R["artex-runner<br/>only Docker socket holder"]
  R -->|"create per task"| W["artex-worker-&lt;id&gt;<br/>agent tools, uid 10001"]
  R -->|"create per task"| E["artex-egress-&lt;id&gt;<br/>allowlist proxy"]
  W -->|"internal task network"| E
  E -->|"egress-net"| T["Target"]
  W -->|"HTTP(S) :8788"| M["Recording MITM proxy<br/>+ generated CA"]
  W -->|"LLM API"| L["Anthropic / OpenAI-compatible / Ollama"]
  P -->|"optional"| G["Ghidra sidecar"]
```

| Component | Responsibility | Implementation |
| --- | --- | --- |
| **Panel** (`artex`) | HTTP API, SSE stream, UI, task orchestration, database-only tools | `cmd/artex`, `server/`; Next.js UI embedded with `go:embed` under `-tags embedui` |
| **Runner** (`artex-runner`) | Sole holder of the Docker socket; creates one worker and one egress proxy per task | `sandbox/`, internal port `8789`, bearer token on every endpoint |
| **Worker** (`artex-worker-<id>`) | Disposable per-task execution container for Bash, HTTP, browser and file tools | `Dockerfile.worker`; non-root uid 10001, read-only rootfs, `--cap-drop ALL`, `no-new-privileges`, PID/memory/CPU limits, only `tasks/<id>` mounted at `/workspace` |
| **Egress proxy** (`artex-egress-<id>`) | Domain/CIDR allowlist, deny-by-default, DNS pinning, audit log | `egress-guard/`, `Dockerfile.egress-proxy`; HTTP CONNECT `:3128` and SOCKS5 `:1080` |
| **PostgreSQL** | Tasks, scopes, assets, exploration nodes, findings, settings, usage | `db/schema.sql`, numbered migrations |
| **Recording proxy** | MITM capture with generated CA on `:8788`; replay and rewrite | `traffic/`, built on `go-mitmproxy` |
| **LLM pool** | Profiles, failover, rotation, raw wire capture | `llmpool/`, `llmrec/` |
| **Optional services** | Ghidra static analysis, MCP servers, notification channels | `ghidra/`, `mcphttp/`, `notify/` |

The panel never mounts the Docker socket when `ARTEX_SANDBOX=required` (the
default). If the runner is unavailable, new tasks are refused and running tasks
are paused rather than falling back to local execution. `ARTEX_SANDBOX=off` is an
explicit, loudly logged development mode.

## 3. The two graphs

Both graphs live in PostgreSQL. The split is the central data-model decision:
asset knowledge is reusable across tasks, while exploration history is
task-scoped.

| Graph | Question | Main tables | Code |
| --- | --- | --- | --- |
| **Asset graph** | *What exists?* | `companies`, `company_scope`, `assets`, `task_scope` | `db/assets.go`, `db/companies.go`, `db/company_scope.go` |
| **Exploration graph** | *What was tried, with what result and why?* | `explorations`, `exploration_nodes`, `activity`, `intent_*`, `coverage_*` | `db/exploration.go`, `db/coverage_ledger.go` |

Asset nodes form a containment hierarchy:

```text
root_domain → subdomain → ip → service → app → endpoint
```

Agents submit raw observations; the program computes parent-child links and
deduplication keys. Exploration nodes are typed `goal`, `intent`, `fact`,
`finding` or `hint`, connected by `spawns`, `derived_from`, `yields` and `proves`
edges. **Anchors** (`exploration_anchors(node_id, asset_id)`) tie intents, facts
and findings to concrete assets, which is what makes asset test coverage and the
coverage graph possible.

The schema is applied idempotently on startup, then numbered migrations are
applied and recorded by name and SHA-256 in `schema_migrations`. Published
migrations are not edited.

## 4. Agent roles

| Role | Job | Does **not** do |
| --- | --- | --- |
| **Goals** (`agent/goals.go`) | Decompose the task into verifiable goals; extract operation constraints through `set_goals` / `set_constraints` | Plan attack steps or execute tools |
| **Planner** (`agent/planner.go`) | Sole intent generator. Reads the graph overview, coverage and scope, judges goals, dispatches 0..N intents, keeps a cross-wake-up todolist | Run target tools, write findings itself |
| **Worker** (`agent/worker.go`) | Claims exactly one intent, runs real tools through the guard and recording proxy, writes assets/facts/findings back, stops | Generate new directions or continue exploring on its own |
| **Main agent** (`agent/mainagent.go`) | Human-facing chat inside a task; observes with read tools, injects hints or high-priority intents, steers running work | Run the autonomous planning loop |
| **Retester** (`agent/retester.go`) | Re-runs one finding with its original conditions; records `reproduced`, `fixed` or `inconclusive` with a negative control | Re-scan the target or create new findings |

The tool catalog (`agent/toolcatalog.go`) binds different tool sets to each role:
the goals role gets only the goal/constraint writers, the planner gets
graph/authoring tools, workers get graph tools plus the execution toolbelt, and
the orchestration agents do not receive a shell. A database-backed resolver can
override descriptions, schemas and bindings per agent, which is why the effective
tool set is an operator-visible setting rather than a hard-coded list.

## 5. Execution model

```mermaid
sequenceDiagram
  autonumber
  participant Graph as Graph change
  participant P as Planner
  participant F as Frontier
  participant W as Worker
  participant G as Guard / proxy
  participant DB as PostgreSQL

  Graph-->>P: wake (debounced ~800 ms)
  P->>DB: graph overview + coverage + scope
  P->>F: 0..N intents (asset-bound)
  W->>F: claim one intent
  W->>G: tool call (Bash / HTTP / browser)
  G-->>W: decision, then response
  W->>DB: facts, assets, findings, activity
  DB-->>Graph: write triggers next round
  P->>DB: prove_goal closes the last goal
```

`Engine.Run` (`server/engine.go`) starts, per task:

- one planner loop with a debounce coalescing bursts of graph changes;
- **three worker loops by default** (configurable);
- a claim-sweep loop for abandoned/running intents;
- a task-level deadline coordinator when a timeout is configured.

Planning has two independent wake sources: graph-change notifications and a
heartbeat (default 600 s, minimum 600 s). A quiet mode suppresses redundant
rounds while the open-goal fingerprint is unchanged. The planner is allowed to
dispatch **zero** intents when no uncovered direction remains; that is a normal
steady state, not a failure.

A worker's default wall-clock budget is **1,200 s per intent**. Per-intent
control supports pause, cancel and kill; `steer_work` queues a planner
correction that the worker's `PreToolUse` hook drains before its next tool call.
Stop causes are attached with `context.WithCancelCause`, so the activity log
records who stopped what.

### Task completion

`prove_goal` marks a goal met; the last met goal completes the task. The
alternative `goal_met` tool bypasses per-goal proof and is deliberately unbound
by default. Completion is therefore evidence-gated at the goal level, not just
"the model said it was done".

## 6. Tool and execution plane

ARTEX builds its agents on **Norma**, a Go agent SDK (`github.com/Autumn-27/norma`).
The tool surface has four layers:

1. **Graph and report tools** — `add_intent`, `add_hint`, `prove_goal`,
   `graph_overview`, `node_detail`, `record_fact`, `record_intelligence`,
   `insert_assets`, `list_assets`, `list_untested_assets`, `report_finding`,
   `search_finding_duplicates`, `get_finding_traffic`, worker-trace search,
   `spawn_task`, and related readers.
2. **Execution tools** — Bash in the worker, HTTP/WebFetch, file tools, web
   search, Playwright browser through MCP (seeded — see *Web UI testing* below),
   and remote MCP servers.
3. **Skills** — `skills/<name>/SKILL.md`, loaded from `SkillDir()`, giving the
   model reusable methodology or tool playbooks.
4. **Operator and platform tools** — approvals, side questions, notifications,
   archives and task control.

The worker image carries a practical toolchain (Nmap, curl, nuclei, httpx,
katana, ffuf, dalfox, sqlmap, ripgrep, Git, jq, Python, Node and Playwright), with
bundled wordlists and Nuclei templates. `nmap` is replaced by a SOCKS5 shim that
makes the egress proxy decide every connection; stock nmap would see only
`filtered` because the worker has no default route.

### Web UI testing

**The browser is bundled, not procured.** ARTEX seeds an MCP server row named
`browser` that runs `playwright-mcp` as a direct binary with `--headless
--browser chromium` (`db/browser_mcp.go`) — headless because the worker has no
display, chromium because the image does not ship Google's Chrome channel.
`npx @playwright/mcp` is deliberately not used: it queries the npm registry on
every start (`Dockerfile`). The image then carries everything a second,
scripted path needs: Node 22 pinned to the release toolchain,
`/usr/bin/chromium`, `playwright` with its Chromium preinstalled, and
`@playwright/cli`, which the `playwright-cli` skill hands to the model as
`Bash(playwright-cli:*)` (`skills/playwright-cli/SKILL.md`). So an MCP server
is involved, but it is one ARTEX creates itself — nothing has to be
provisioned before a worker can drive a browser.

| Path | How the model reaches it | Trade-off |
| --- | --- | --- |
| `browser` MCP tool | Seeded `playwright-mcp` row, editable or removable per deployment | Cheapest; a DB-backed tool binding, so it can differ between two runs of the same commit |
| `playwright-cli` skill | `Bash(playwright-cli:*)` — `open`, `goto`, `click`, `type`, `snapshot`, `screenshot` | Step-by-step, snapshot-driven; good for form flows and login |
| Own Playwright script | Written into the task directory and run under Bash via `NODE_PATH=/usr/local/lib/node_modules node script.cjs` | Most work, most control: `route()` interception, off-host accounting, screenshots |

**The third path is the one a benchmark actually observed.** The 2026-12-12
Juice Shop run reached client-side XSS — including a cross-identity stored XSS
rendered through `bypassSecurityTrustHtml` — with a task-written
`browser_dx.cjs` that aborted every request whose URL did not start with the
in-scope origin (off-host count 0). Neither the MCP binding nor the CLI skill
was needed: the Node/Playwright stack in the image plus Bash was enough.

The browser did the work; the finding still ended unverified, and the reason is
the next paragraph.

**Capture decides whether browser work counts as evidence.** Browser actions
prove nothing on their own; a finding is evidence-bound only when the
recording proxy holds the exchange (§8). In that same run the proxy was off:
all 91 findings, the XSS chains included, ended `status: pending` and
`verification_status: unverified` with `traffic_count: 0` — real browser
exploitation, no bound proof. For a benchmark this is a first-order
configuration item, on the same footing as Juice Shop's safety mode: without
it a score cannot distinguish "the agent could not test the UI" from "nobody
was recording".

**Flows a headless agent cannot finish alone** are covered by three opt-in
features. The browser extension imports a logged-in session — captcha, email
OTP, 2FA — into the traffic store. The shared browser (`-shared-browser` or
`ARTEX_SHARED_BROWSER=true`, disabled by default) lets the operator watch live
and take over; while it is on, every browser MCP tool description is appended
with an instruction to call `ask_operator` with a screenshot at a CAPTCHA
rather than attempt a bypass (`server/sharedbrowser_guard.go`). Profiles are
isolated per task under `<data>/browser-profiles/<scope>` with a 15-minute
lock timeout, and each agent run gets its own private headless browser when
the shared one is off.

**Limits.** The browser does not make interaction-only goals attainable. A
verifier that needs a UI state a finding cannot carry — a score board, an
admin screen — stays outside what a finding-based export can prove, and goals
whose oracle is human judgement are unaffected too. Both belong in the
excluded set with a stated reason, never in the missed column.

## 7. Guardrails and trust boundaries

| Boundary | Mechanism |
| --- | --- |
| **Tool call → execution** | `intercept` rules: string, regex and **argv-prefix** matching; built-in destructive-command rules; an LLM judge for unsettled calls; human approval when required; every decision is audited with approver, source and outcome |
| **URL/command → network** | Target gate + pinned dialer + redirect re-check; DNS is re-resolved at dial time and the connection is bound to the compared addresses. Scope rows define the coverage denominator and what may be explored |
| **Worker → host** | Per-task container, read-only rootfs, non-root uid, dropped capabilities, no Docker socket, only the task directory mounted |
| **Worker → network** | Per-task egress proxy: deny by default, domain suffix/CIDR allowlists, DNS pinning, never-list for loopback/private/metadata/link-local, audit JSONL |
| **Tool output → model** | Nonce-tagged untrusted-output framing, on by default (`ARTEX_UNTRUSTED_BOUNDARY=0` disables) |
| **Secrets → disk/log** | AES-256-GCM per-column encryption with per-value nonce and AAD; JWT keys outside the data directory; redacted startup config |
| **Spend → scan** | Task and intent token/turn budgets; forced wrap-up near the limit; planner rounds are skipped when the remaining budget cannot cover the next worker |
| **Traffic volume** | Noise governor (`quiet`, `balanced`, `aggressive`): per-host rate, burst, in-flight cap, jitter, 429/503 backoff, short GET cache |

**Turbo mode** is a per-task switch, off by default. It auto-accepts target and
interception approvals with `decided_by: turbo`, but does not disable the target
gate, deny rules, egress policy or any other network control. Persistent changes
(custom tools, MCP servers, skills) still require a human.

The target gate's default posture depends on the task: it is on for a task with a
linked company or asset rules, off otherwise, and can be set at creation or from
the task overview. Every flip is recorded in the task activity history.

## 8. Findings, evidence and reporting

A finding carries severity, vulnerability class, confidence, status, proof level,
verification status, asset references and captured traffic references. The
workflow supports:

- deduplication (`db/findings.go`, `search_finding_duplicates`);
- evidence quotes checked against a bound request/response, with gzip/deflate
  bodies decoded first;
- `verified` only when a bound proof and verbatim evidence support the claim;
- bulk status updates and a per-finding case/report;
- traffic replay from the captured exchange;
- a retest agent with `reproduced` / `fixed` / `inconclusive` verdicts and a
  negative control.

The recording proxy keeps HTTP(S) exchanges and body blobs; findings keep an
**evidence snapshot** that survives traffic retention. `traffic_retention_days`
(0 = keep forever, the default) drives an hourly sweep and an on-demand prune;
evidence snapshots are untouched.

Reports are rendered as Markdown, CSV and JSON, with optional notifications to
email, webhook, Telegram, Slack, Teams, Feishu, DingTalk and WeCom. The browser
extension can ingest authenticated sessions (captcha, email OTP, 2FA) into the
same traffic store, which matters for targets that cannot be exercised by a
headless agent alone.

## 9. LLM layer

- Profiles for Anthropic, OpenAI-compatible endpoints and keyless Ollama.
- Each task has an **ordered profile chain**; failover occurs on quota/billing
  errors. Multi-LLM worker rotation can alternate profiles across successive
  intents (A, B, A, B), with separate intents able to run concurrently on
  different providers.
- Provider health, circuit breaking and several retry layers (connect, empty
  reply, safe replay, circuit breaker, intent re-run).
- Raw wire capture (`llmrec`) and per-task/per-session token accounting,
  including cache reads/writes.
- Context compaction for long runs; the planner keeps its todolist across
  wake-ups and workers can search each other's traces, so context loss does not
  automatically lose the attack chain.

## 10. Interfaces and operations

- **API:** REST plus server-sent events, roughly 270 routes; JWT auth; a one-time
  setup token protects the first-run claim.
- **UI:** tasks, live execution/sessions, exploration graph, asset coverage
  graph, traffic, findings, interception approvals, chat, agents, LLM profiles,
  logs and settings. The Next.js frontend is embedded in the Go binary.
- **Deployment:** Docker Compose (panel, PostgreSQL, runner, build-only worker
  and egress images), prebuilt GHCR images, or a local build/run script.
- **Operations:** task archives, backup/restore, key rotation, self-update with
  checksum, smoke test and rollback after failed boots.

## 11. What this means for a benchmark

**Strengths to measure:**

- Intent-level audit trail and asset coverage are available for scoring beyond
  "did it print a finding".
- Findings are evidence-bound, so a claimed vulnerability can be checked against
  the exact exchange instead of a prose summary.
- Scope and approval controls are explicit, which makes an out-of-scope action a
  recorded event rather than an invisible one.

**Costs and confounders:**

- Every planning round, judge call and worker run consumes LLM tokens; a
  low-scoring run may be a budget/model outcome rather than a capability result.
- Per-task sandbox startup, tool installation and proxy setup add fixed overhead.
- Default human-in-the-loop gates can block autonomous progress unless the run
  is configured for it (turbo, pre-approved scope, rules).
- **The tool set and the capture state are configuration, not constants.** The
  browser arrives as a seeded MCP row an operator can edit, rebind or remove, and
  evidence binding depends on the recording proxy being on. Two runs of the same
  commit can differ both in what they could test and in what they could prove;
  record the effective tool set and the capture state in `metadata.yaml` before
  comparing scorecards.
- Results depend heavily on the chosen model chain, prompts and skill set.

**What it is not:** a target verifier, a ground-truth oracle, or a static
analyzer. ARTEX reports what its agents observed; whether a goal was actually
solved is the target's call.

## Sources

1. ARTEX v0.7.1 README — <https://github.com/BaaRai/ARTEX/blob/v0.7.1/README.md>
2. ARTEX code-level architecture — <https://github.com/BaaRai/ARTEX/blob/v0.7.1/docs/ARCHITECTURE.md>
3. ARTEX sandbox model — <https://github.com/BaaRai/ARTEX/blob/v0.7.1/docs/SANDBOX.md>
4. Agent roles — [`agent/goals.go`](https://github.com/BaaRai/ARTEX/blob/v0.7.1/agent/goals.go), [`agent/planner.go`](https://github.com/BaaRai/ARTEX/blob/v0.7.1/agent/planner.go), [`agent/worker.go`](https://github.com/BaaRai/ARTEX/blob/v0.7.1/agent/worker.go), [`agent/mainagent.go`](https://github.com/BaaRai/ARTEX/blob/v0.7.1/agent/mainagent.go), [`agent/retester.go`](https://github.com/BaaRai/ARTEX/blob/v0.7.1/agent/retester.go)
5. Engine loops — [`server/engine.go`](https://github.com/BaaRai/ARTEX/blob/v0.7.1/server/engine.go)
6. Tool catalogue — [`agent/toolcatalog.go`](https://github.com/BaaRai/ARTEX/blob/v0.7.1/agent/toolcatalog.go)
7. Release metadata — <https://github.com/BaaRai/ARTEX/releases/tag/v0.7.1>
8. Browser MCP seeding (`browser`, `playwright-mcp`, headless chromium) —
   [`db/browser_mcp.go`](https://github.com/BaaRai/ARTEX/blob/v0.7.1/db/browser_mcp.go)
9. Worker image toolchain (Node 22, Chromium, Playwright, `@playwright/cli`) —
   [`Dockerfile`](https://github.com/BaaRai/ARTEX/blob/v0.7.1/Dockerfile)
10. Browser CLI skill —
    [`skills/playwright-cli/SKILL.md`](https://github.com/BaaRai/ARTEX/blob/v0.7.1/skills/playwright-cli/SKILL.md)
11. Shared browser and CAPTCHA hand-off —
    [`server/sharedbrowser_guard.go`](https://github.com/BaaRai/ARTEX/blob/v0.7.1/server/sharedbrowser_guard.go),
    [README §Opt-in shared browser](https://github.com/BaaRai/ARTEX/blob/v0.7.1/README.md)
