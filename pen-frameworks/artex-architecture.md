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
| **Auto** (chat; prompt-only) | Platform operations from chat: manages tasks (create/view/pause/hint) and assets, and creates or edits skills, custom tools and MCP servers | Join the pentest loop; it gets no `Skill` meta-tool and no MCP execution tools — it dispatches with `spawn_task` and edits skills/MCP through platform tools |
| **Pentest** (chat; prompt-only) | One chat-driven agent that walks the whole chain alone — recon → attack surface → exploitation → verification → wrap-up — doing its own planning, execution and adversarial verification | Fan out to workers, or share the goals/planner graph of a task |
| **Reporter** (custom; boot-seeded) | Writes the detailed per-finding report when `report_finding` fires: reads the evidence and the worker traces, writes Markdown back to the finding | Pentest, exploit or create findings — it binds seven report/evidence/query tools and nothing else |

**Eight agents exist on a fresh install, and four of them are roles in the task
graph.** `builtinAgents` in `db/db.go` seeds six rows, all enabled and flagged
`builtin=true`: `goals`, `planner`, `mainagent`, `worker`, `auto` and `pentest`
(default prompt bodies from `BuiltinPromptSeeds()` in
`agent/promptcatalog.go`). Two more come from boot migrations rather than the seed
list — both `builtin=false`, both guarded by a one-time settings flag so a later
delete is never resurrected, and both meant to stay editable:

- `retester` — `seedFindingRetester` (`server/finding_retests.go`, flag
  `finding_retester_seed_v1`, called from `server/server.go`) with its own
  versioned prompt;
- `reporter` — `seedReporterAgent` (`server/orchestration.go`, flag
  `reporter_agent_seed_v1`), a custom agent that binds seven report/evidence tools
  and carries a trigger on `report_finding`, run in `parallel` mode with merge
  `none` and a cap of 5 concurrent report sessions.

`auto` and `pentest` are the odd ones out architecturally: no `agent/auto.go` or
`agent/pentest.go` — just a prompt template plus tool bindings — and `assembly.go`
keys its per-agent exclusions on `agentKey` (`agentKey != "auto"` gates the
skill/MCP block), which is how the
platform assistant ends up with no `Skill` meta-tool and no MCP execution tools.
`docs/ARCHITECTURE.md` lists five roles and omits both chat agents.

### Foundations: the Norma harness

**ARTEX does not write its own agent loop, and it does not wrap an external
harness (Pi, OpenCode, Claude Code) as a subprocess.** It links **Norma**, a Go
"agent harness SDK" published by the same author org, as a library.

| | |
| --- | --- |
| Dependency | `github.com/Autumn-27/norma v0.4.11` (`go.mod`) |
| Upstream | [`Autumn-27/Norma`](https://github.com/Autumn-27/Norma) — public, Apache-2.0, created 2026-07-20 |
| Integration | Go module import; no `vendor/` tree and no harness subprocess (`exec.Command` appears zero times under `agent/`) |
| Consequence | loop shape, tool scheduling, compaction, hooks and permission semantics arrive as a version bump, not as readable ARTEX code |

**The boundary.** Norma supplies the generic harness; ARTEX supplies the domain
and the platform around it.

| Norma (imported) | ARTEX (written here) |
| --- | --- |
| `agentcore` — stateful `Session`, streaming `Query` loop | goals / planner / worker / retester orchestration (`server/engine.go`, `agent/*.go`) |
| `llm` — Anthropic and OpenAI wire formats | LLM pool, profile chains, failover, raw wire capture (`llmpool/`, `llmrec/`) |
| `tool` — `CoreTool`, fail-closed build, schema validation, the default file/shell set, deferred `SearchExtraTools` / `ExecuteExtraTool` | graph, finding, asset, orchestration and platform tools (`agent/tools*.go`, `server/platform_tools.go`) |
| `harness` — loop, parallel read-only scheduling, terminal reasons | per-task engine, budgets, deadline and wrap-up policy |
| `hook` — `PreToolUse`, `PostToolUse` and six more | `intercept` guard wiring, `steer_work` delivery, approval hooks (`guard/`, `intercept/`) |
| `permission` — allow / deny / ask pipeline | target gate, argv-prefix rules, decision audit |
| `compaction`, `transcript` | session topology, the Sessions UI, LLM records |
| `skill` — `SKILL.md` loader plus the `Skill` tool | per-agent skill visibility, directory-name binding, upload and edit API (§6) |
| `mcp` — stdio client, `mcp__server__tool` naming | skill-gated MCP unlocking, server registry and health |

**Not used:** Norma's `coordinator`, `subagent`, `plan` and `memory` packages.
ARTEX built its own planner/worker orchestration and graph instead of Norma's
coordinator mode, and keeps prompts and evidence in PostgreSQL rather than in a
memory directory.

**One false positive to avoid:** the `opencode` references in the tree are about
the LLM endpoint *opencode zen* requiring an `x-opencode-session` header
(`agent/provider.go`, `agent/goals.go`) — provider compatibility, not a harness
dependency.

**Why it matters for a benchmark:** harness-level behaviour — loop shape,
compaction, tool-scheduling parallelism, fail-closed permission — is inherited
rather than written here. An ARTEX-versus-other-engine comparison therefore
measures the orchestration and domain layer, not the agent loop, and the Norma
version belongs in `metadata.yaml` beside the ARTEX commit.

### How an agent is assembled

**Nothing about an agent is one hard-coded "role".** An agent is a database row
whose behavior is composed from four independently editable layers; code supplies
defaults keyed on `agent.key`, and the `role` column is only a check-constrained
label (`goals`, `main`, `planner`, `worker`, `assistant`).

| Layer | Where it lives | Code default | Editable per agent |
| --- | --- | --- | --- |
| **Row** | `agents` | six `builtinAgents` rows, two boot migrations | `enabled`, `llm_profile_id`, `max_turns`, `run_seconds` (1,200), `web_search`, `interactive_shell`, wrap-up prompts, trigger policy |
| **Prompt** | `agent_prompts`, versioned, `current_prompt_id` | `BuiltinPromptSeeds()` (`agent/promptcatalog.go`) | yes — each edit appends a version |
| **Prompt variables** | `agent_prompt_vars` plus the global `{{.Now}}` | per-agent structs (`agent/prompt.go`) | the catalog is the whitelist a template must satisfy |
| **Tools** | `tools` — per-agent bindings, description/schema overrides | `builtinToolsByAgent()` (`agent/toolcatalog.go`) | yes, by checkbox |
| **Skills and MCP** | `agent_skill_visibility`, `agent_visibility` | `api-recon` → `pentest`, `worker` | yes, per agent |

**Prompt precedence is DB → code default → raw default.** `seedPrompts` writes
each built-in body as `agent_prompts` version 1 *only when empty*, so the database
is authoritative and operator edits survive restarts; `renderSystem` falls back
twice, so a broken template never half-renders an agent. Templates are Go
`text/template` with `missingkey=error`, rendered against the per-agent variable
structs (`PlannerVars{Goal, Scope, AssetSummary, DataDir, Now}`,
`WorkerVars{ProxyAddr, WorkerName, DataDir, Now}`, …) plus a `{{.Now}}` recomputed
every round; save-time validation rejects variables outside the catalog, and the
code-owned tail appended after render (traffic and artifact rules) cannot be
edited away through the DB body. Upgrades are migrations too: one-time
`reseed*Prompt` functions append a **new default version** for `goals`,
`mainagent`, `auto`, `planner` and `worker` rather than overwriting an operator's
edited text.

**Tools resolve in three layers.** Code gives each key a base set
(`PlannerTools()`, `WorkerTools()`, `MainAgentTools()`, and the small domain sets
for `goals`, `auto` and `pentest`). The SDK's general tools
(Bash/Read/Write/Edit/LS/Glob/Grep) go only to execution agents — planner via
`defaultTools(workDir)`, worker via `defaultToolsExcept("MultiEdit", "Glob",
"Grep")` plus host tools, chat execution agents via `chatBaseTools` — and never to
`auto` or `mainagent`, which have no shell, file or HTTP tools by construction.
The `tools` table then has the final say through `ToolResolve`: tools bound to no
agent or globally disabled are dropped, descriptions and schemas are overridden,
and default inputs are injected; `goal_met` deliberately ships bound to no agent.
Finally `AugmentTools` appends the agent's visible skills (packed into one `Skill`
meta-tool) and MCP servers (`mcp__server__tool`, schemas deferred). A tail of
one-time rebinding migrations keeps existing databases aligned without touching
operator edits. How a skill actually reaches the model — index, invocation,
visibility defaults — is §6 *Skills*; the approval layer every one of these tool
calls passes through is §7.

**Guard mode and runtime knobs are per agent as well.** The planner and the main
agent run under `guard.NewTargetOnly` (target gate only); workers and execution
chat agents get the full interceptor guard. `interactive_shell` is default-on for
planner and worker through a one-time migration and excluded in code for `auto`
and `mainagent`; `run_seconds` defaults to 1,200; and `agent_triggers`
(scheduled/finding/goal) is what lets `reporter` fire on `report_finding`.

**Custom agents use the same machinery.** `POST /api/agents` → `CreateAgent`
inserts a `builtin=false`, `role=assistant` row carrying `DefaultAssistantPrompt`;
the operator then binds tools, skills and MCP. `reporter` is exactly that,
preconfigured.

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

### How agents coordinate

**There is no agent-to-agent message bus, and no shared context window.** Each
agent is its own SDK session; what passes between them is *state*, written to the
graph and read back by whoever is woken to look. Every other channel below is a
shortcut around that loop.

| Channel | Direction | Carrier |
| --- | --- | --- |
| **Graph writes** | any → any | `goal` / `intent` / `fact` / `finding` / `hint` / `activity` nodes and their edges |
| **Wakes** | writer → reader's loop | debounced graph-change notify, 600 s heartbeat, immediate finding notify, claim sweep |
| **Task brief** | planner → worker | `TaskBrief` snapshot injected into the worker prompt |
| **Intent evidence** | planner → worker | evidence IDs carried on the intent node, paged by `get_intent_context` |
| **Steering** | main agent / planner → running worker | per-intent `steerBox`, drained at the worker's `PreToolUse` |
| **Hints** | human or main agent → planner | `add_hint` node plus a planner trigger with origin `human` |
| **Task spawning** | orchestration agent ↔ new task | `spawn_task` (description, goal, `llm_profile_id`, `seed_first_intent`) |
| **Event triggers** | platform event → chat agent | `agent_triggers`: `on_finding`, `on_goal_met`, `on_tool_call`, `on_task_create`, `interval_sec` |
| **Peer reads** | agent → another agent's transcript | `list_worker_traces`, `get_worker_trace`, `search_all_worker_traces`, `get_worker_output` |
| **Human channels** | operator ↔ agent | main-agent chat, `ask_operator`, side questions, `intercept` approvals |

**A graph write is the statement.** Workers record facts, findings and assets; the
planner observes them on its next round. Nothing is addressed — no recipients, no
acknowledgements, no delivery failure — and the same rows serve as the audit trail
and as the benchmark artifact. A finding additionally wakes the planner on the
spot with "which intent, which finding" rather than waiting out the debounce.

**Workers are briefed, not messaged.** `TaskBrief` (`agent/task_brief.go`) injects
active goals, open *and running* intents with their worker holders, mutation
leases, open hypotheses, capabilities held and required, and the last five facts
and findings — specifically so a worker does not spend turns reading peer traces
to find out what is happening. An intent's attached evidence is rendered into the
prompt and paged by `get_intent_context`, so the planner hands work over by
reference rather than by prose.

**`steer_work` is the only true mid-run message.** It queues per intent in
`server/engine.go` and the worker drains it before its next tool call, so a
running workflow is redirected without interruption; `kill_work` ends the
direction instead. Everything else in the table is asynchronous.

**Cross-task work is spawning, not calling.** `spawn_task` creates a new task with
its own graph, LLM profile and optional `seed_first_intent=true`; results return
through the query tools (`list_tasks`, `get_task_graph`, `get_task_node_detail`,
`list_task_findings`, task traces), never through a reply. That is how `auto`
dispatches, and how `reporter` reads the finding that triggered it.

**Two coordination mechanisms are not speech at all.** Mutation leases
(`StatefulTargetGuard`) admit one mutating worker per host at a time, and the
capability ledger (`record_capability` — a fact with subtype `capability` and
status `held` / `required` / `closed`) is a shared inventory of access, "an actor
can now do X on object Y", so two workers do not re-derive the same credential.

**For a benchmark, coordination is inspectable.** Because it travels as rows, a
coordination failure shows up as a missing node, a stale brief or an intent nobody
claimed — not as a lost message. With the graph and the activity log captured, the
inter-agent story is reconstructable after the run.

### Task completion

`prove_goal` marks a goal met; the last met goal completes the task. The
alternative `goal_met` tool bypasses per-goal proof and is deliberately unbound
by default. Completion is therefore evidence-gated at the goal level, not just
"the model said it was done".

## 6. Tool and execution plane

ARTEX builds its agents on **Norma**, a Go agent SDK (`github.com/Autumn-27/norma`)
— the split between the two is in §4 *Foundations*. The tool surface has four
layers:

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

### Skills

**Skills are a separate plane from tools: they carry methodology, they load on
demand, and they are bound per agent.** They ship as files rather than being
embedded in the binary — `Dockerfile` copies `skills/` to `/app/skills/`, and
Norma's `skill.LoadDir` parses each subdirectory at runtime through
`loadSkillsConfined`, which refuses to follow a symlink whose real target leaves
the skills tree, or leaves a skill's own subdirectory for its `SKILL.md`, before
anything is read. The format is the agentskills.io one: `SKILL.md` with YAML
frontmatter (`name`, `description`, optionally `mcps`) and a Markdown body of
phases and gates. The directory name, not the frontmatter `name`, is the identity
the visibility binding uses.

| Stage | Mechanism | Code |
| --- | --- | --- |
| **Index** | Names-only block in the agent's system prompt, capped at 1,200 bytes, with "+N more, all listed in the Skill tool" | `agent/deferred.go` (`SkillIndexBlock`, `skillIndexMax`) |
| **Invocation** | The `Skill` meta-tool (`Skill {"name": "<skill>"}`) injects the body; the prompt states that where the skill and the agent's own plan disagree, **the skill wins** | `agent/deferred.go` |
| **Resume** | `seedUnlockFromHistory` replays earlier `Skill()` calls so tools a skill revealed stay callable after a session reload | `agent/deferred.go` |
| **Visibility** | `agent_skill_visibility` binds skill → agent; `assembly.go` rebuilds the registry from the binding and gives `auto` no `Skill` meta-tool at all | `db/config.go`, `server/assembly.go` |

**The index is names-only because descriptions do not get read.** The code
comment records the evidence: with 36 skills assigned, one agent called `Skill`
zero times across 485 trace records while the listing sat unread in a tool
description, and a system prompt is what every turn looks at. The 1,200-byte cap
exists so an agent with a hundred skills cannot push its own instructions out of
the prompt.

**Visibility defaults matter more than the file set.** The v0.7.1 seed is a
single entry — `api-recon` → `pentest`, `worker` — so every other shipped skill
is on disk and **invisible** until an operator enables it per agent. `mcps:`
adds a second gate: a server named by a visible skill is deferred and locked
until that skill is invoked; at v0.7.1 `rea` is the only skill that declares one
(`scopesentry` gains `mcps: scopesentry` after the release). Enabling a skill is
a persistent change, so turbo mode does not bypass it (§7).

**What ships at v0.7.1 — 12 skills, 31 files:**

| Group | Skills | What the run gets |
| --- | --- | --- |
| Recon and mapping | `api-recon`, `bbot-recon` | Endpoint and route harvesting with bundled scripts and a wordlist; breadth-first subdomain/URL/IP recon under program-policy gates |
| API offense | `api-security` | Authz, JWT/OAuth, GraphQL and business-logic playbook applied to the mapped surface |
| Source and supply chain | `codeaudit`, `third-party-code-review` | Attacker-first input→sink audit; the approval gate and pre-audit for downloaded code |
| Exploitation | `php2shell` | LFI→RCE through `session.upload_progress` (CVE-2026-109618/109619), lab-first and policy-gated |
| Binary and package RE | `ghidra`, `rea` | Decompilation through the sidecar; package and binary analysis through the host MCP server |
| Defense telemetry | `edr-bypass-re` | What an EDR or AV actually monitors, and which countermeasure classes defeat which telemetry |
| Patch analysis | `patch-diff` | N-day recovery from a vendor fix, proven by a PoC that fails only on the unpatched build |
| Browser and platform | `playwright-cli`, `scopesentry` | Snapshot-driven browser automation with its reference set; ScopeSentry operations over MCP |

**The set moves between releases.** v0.7.1 carries `php2shell`; by commit
`d3456d2` (2026-12-12) it is removed, `finding-evidence`, `gsc-sast` and
`nuclei-scan` are added, and `playwright-cli` and `scopesentry` are rewritten —
14 skills, with the evidence contract moved out of the prompt and into a skill.
A scorecard has to name the set it ran. (A verbatim, SHA-256-manifested copy of
the `d3456d2` set is extracted at `/workspace/artex-skills/` on this machine,
outside this repo.)

**Authoring, integrity and observability.** `POST /api/skills` (`fsCreateSkill`)
and `PUT /api/skills/{name}/meta` generate a spec-compliant `SKILL.md` and then
re-parse it, rejecting anything that "does not round-trip through the skill
parser"; the platform tools that create or edit skills write the same format,
and `fsUploadSkill` takes a directory archive. `GET /api/skills/missing` reports
names agents invoked that are not installed — a direct signal that a prompt or
document promised a capability the install lacks — and
`GET /api/skills/{name}/usage` shows recent invocations.
`server/shipped_skills_test.go` parses the whole shipped directory with the real
parser and requires a non-empty description, because a broken YAML scalar
silently empties the metadata and the skill stops being discoverable.

**Most of the set is instructions for this platform, not portable playbooks.**
The sidecar, the MCP servers, the graph tools (`record_fact`, `report_finding`,
`insert_assets`) and the image's CLIs are named by name, so a skill is knowledge
about how ARTEX works, not a transferable methodology.

### Web UI testing

**The browser stack is bundled, and the MCP row is seeded but disabled.**
ARTEX ships the stack and creates the MCP row itself: `db/db.go` seeds an
`mcp_servers` row named `browser` running `playwright-mcp` as a direct binary
with `--headless --browser chromium`, inserted disabled (`enabled = false`)
through a conflict-guarded insert so operator edits survive restarts
(`db/browser_mcp.go` holds the constants). Turning it on is a toggle, not a
provisioning step — and until it is on there is no `browser` MCP tool, though
the `playwright-cli` skill and the own-script path below do not depend on it.
Two choices there are deliberate: `npx @playwright/mcp` is avoided because it
asks the npm registry on every start even when the package is installed
globally; and the browser flag selects Chromium because Playwright MCP
otherwise defaults to the "chrome" channel (Google Chrome), which the image
does not have.

The image carries the rest: Node 22.23.4 pinned to the release toolchain,
`@playwright/mcp` and `@playwright/cli` installed globally, `playwright` with
its Chromium preinstalled, and
`PLAYWRIGHT_BROWSERS_PATH=/root/.cache/ms-playwright`, reachable by the agent
executor through `/root`'s `0711` mode. `@playwright/mcp` and
`@playwright/cli` bundle their own `playwright-core`, which expects a
different Chromium build, so that second build is installed as well.
`/usr/bin/chromium` exists only on `arm64`, where it is apt-installed for
bbot's `gowitness` module — it is not what Playwright uses, and it is absent
from the default `amd64` image.

| Path | How the model reaches it | Trade-off |
| --- | --- | --- |
| `browser` MCP tool | Seeded row, `enabled = false` until an operator turns it on | Cheapest; a DB-backed binding, so its presence differs between two runs of the same commit |
| `playwright-cli` skill | `Bash(playwright-cli:*)`, plus `Bash(npx:*)` and `Bash(npm:*)` | Step-by-step, snapshot-driven; good for form flows and login |
| Own Playwright script | Written into the task directory, run under Bash with the image's Node and Playwright | Most work, most control: `route()` interception and off-host accounting live in the script |

**Capture is what turns browser work into evidence, and it is off by
default.** The recording proxy is not a passive listener: with capture on,
`server/manager.go` injects the recording proxy address and its CA into the
browser MCP (`syncBrowserMCPProxy`, called from `SetTrafficEnabled` and again
at startup so a restart keeps Playwright routed); with capture off it strips
that proxy and CA, and `TrafficEnabled` is documented as "when off, no
proxy/traffic tools/prompt are injected into agents (nothing is recorded)".
The distinction is between recording and egress: `ProxyAddr` still hands over
a configured global egress proxy when capture is off, without the CA (real
target certificates), so the browser can leave the network while nothing is
captured. A browser exploit executed with capture off therefore cannot be
bound to traffic at all, however real it was: there is no exchange to cite,
and without a bound exchange a finding cannot reach `verified` (§8). For a
benchmark that makes capture a configuration item on the same footing as Juice
Shop's safety mode, and one that belongs in `metadata.yaml` — otherwise a
score cannot distinguish "the agent could not test the UI" from "nobody was
recording".

**Flows a private headless browser cannot finish alone** are covered by two
opt-in features. The browser extension captures an authenticated session's
traffic once an operator has logged in (captcha, email OTP, 2FA). The shared
browser (`-shared-browser` or `ARTEX_SHARED_BROWSER=true`) gives the operator
a live view and take-over; while it is on, every browser MCP tool description
is extended with an instruction to call `ask_operator` with a screenshot at a
CAPTCHA or 2FA prompt instead of attempting a bypass
(`server/sharedbrowser_guard.go`), and the operator hold is bounded by
`-shared-browser-lock-timeout` (default `15m`). With the shared browser off —
the default — each agent run launches its own private headless browser,
profiles isolated per task or chat session under
`<data>/browser-profiles/<scope>`.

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
- **UI:** an embedded Next.js console — tasks, live execution/sessions,
  exploration graph, asset coverage graph, traffic, findings, interception
  approvals, chat, agents, LLM profiles, logs and settings. The pages and the
  control surfaces they expose are §11.
- **Deployment:** Docker Compose (panel, PostgreSQL, runner, build-only worker
  and egress images), prebuilt GHCR images, or a local build/run script.
- **Operations:** task archives, backup/restore, key rotation, self-update with
  checksum, smoke test and rollback after failed boots.

## 11. Operator interaction surfaces

**The UI is a thin client over the same API: every button is a route, and the
routes are the reference.** Six surfaces reach an agent, and they differ in what
they are allowed to change.

| Surface | Where | What the operator does | Endpoint |
| --- | --- | --- | --- |
| **Chat** | Function → Chat | Talks to a chosen agent (`auto`, `pentest`, a custom agent) with streaming replies, attachments, history, a per-conversation LLM profile and conversation target pins | `POST /api/chat`, `/api/conversations…` |
| **Task chat** | Task detail → Sessions | Talks to that task's **Main agent**, which turns the message into hints, intents, goal changes or a steer through its own tools | `POST /api/tasks/{id}/chat` |
| **Control plane** | Task detail | Pauses, resumes or cancels a task; controls or reruns a single intent; messages a running intent (= `steer_work`); extends the deadline; retargets | `POST /api/tasks/{id}/control`, `…/intents/{iid}/control`, `…/intents/{iid}/messages`, `…/extend`, `…/retarget` |
| **Approvals** | System → Intercept → Approvals | Allows or denies a pending tool call, mints an **always-allow** rule, batch-decides, and reviews history with its `decided_by` source | `GET /api/intercept/pending`, `POST …/{id}/decide`, `…/batch-decide`, `…/{id}/always-allow`, `/history` |
| **Operator handoff** | The intent's chat | Answers a worker's `ask_operator` question, optionally with a screenshot; takes over and hands back the shared browser | question lands as a user-role turn, the intent pauses, the reply resumes it |
| **Configuration** | System → Agents / Skills / Tools / MCP / LLM / Notify / Chat bridge | Edits prompt versions and variables, tool bindings, skill/MCP visibility, triggers, LLM profile and wrap-up; uploads skills; sets MCP servers, notification channels and the chat bot | `POST/PATCH /api/agents…`, `/api/skills…`, `/api/tools…`, `/api/mcp…`, `/api/notify…` |

**Chat and task chat are different roles.** The global chat reaches `auto`
(dispatch through `spawn_task`), `pentest` (solo chain) or a custom agent. Only
*inside a task* does the operator reach the Main agent — the one agent allowed to
write hints and intents on the human's behalf — so steering the work is a
conversation with Main, not a settings change.

**Side questions do not interrupt.** While an agent is replying, `/btw` opens a
separate session that answers over its own stream
(`GET /api/side-questions/{requestID}/events`), so the main answer is not derailed;
the composer also carries a dedicated side-question button and workspace.

**`ask_operator` parks the work.** The question and an optional screenshot land in
the intent's transcript, the intent **pauses**, and the operator's reply in that
chat resumes it with the answer as the next input. For an environmental block the
agent must hand over one copy-pastable command and what to paste back. When the run
drives the shared browser, the prompt points the operator at Function → Browser to
take over and hand back.

**Approvals are the real throttle.** Every tool call can be gated; an argv rule
such as `["git","push"]` covers `git push --force` but not `git -C /repo push`.
Always-allow derives the rule from the stored request and leaves that request
pending, so approving once is not the same as widening the gate. Turbo auto-accepts
with `decided_by: turbo` but does not disable the target gate, deny rules or egress
policy.

**Control is granular to the intent, not just the task.** A task can be paused,
resumed or cancelled as a whole, and a single intent can be paused, cancelled,
rerun or *messaged* — the last is `steer_work` from the other side, delivered to
the worker's `PreToolUse` hook before its next tool call.

**Configuration is where the roles are made.** The agents page exposes prompt
versions and their variable catalog, per-agent tool bindings, skill and MCP
visibility, triggers, the agent-level LLM profile and wrap-up policy (§4); the
skills page uploads and edits skill trees; tools, MCP, notification and chat-bridge
pages cover the rest. The chat bridge (bot plus allowed chat and user IDs) can
carry approvals and commands out of band.

**Inspection is first-class.** Graph, live broadcast feed (kind-filtered to
`goal`/`intent`/`fact`/`finding`/`hint`/`digest`), per-worker session transcripts,
coverage graph, captured traffic with replay, findings with lineage and a retest
dialog that fires the `retester` agent, and the report tab — all reading the same
rows the agents write.

**What the UI does not expose.** The target gate is off by default and API-only,
so a UI-only workflow can leave a control unset that decides which destinations a
run may touch at all.

**Why this matters for a benchmark.** Three human switches — approval policy,
capture toggle and target gate — change what an agent can do and what it can
prove, and all three sit outside the agent's reasoning. A scorecard that does not
record them is comparing two different systems.

## 12. What this means for a benchmark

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
  browser arrives as a seeded MCP row that is disabled by default and that an operator
  can edit or remove, and evidence binding depends on the capture toggle, which also
  decides whether the browser is routed through the recording proxy. Two runs of the
  same commit can differ both in what they could test and in what they could prove;
  record the effective tool set and the capture state in `metadata.yaml` before
  comparing scorecards.
- **The skill set is configuration too.** At v0.7.1 exactly one skill
  (`api-recon`) is seeded visible, to two agent roles; the other eleven ship
  invisible until an operator enables them per agent, and `mcps:`-gated servers
  surface only after their skill is invoked. A run can differ in methodology
  without any code change: record the effective per-agent skill visibility and
  the `skills/` commit in `metadata.yaml`.
- Results depend heavily on the chosen model chain and prompts as well.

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
8. Browser MCP seeding (row created disabled, `playwright-mcp`, headless chromium) —
   [`db/db.go`](https://github.com/BaaRai/ARTEX/blob/v0.7.1/db/db.go) and
   [`db/browser_mcp.go`](https://github.com/BaaRai/ARTEX/blob/v0.7.1/db/browser_mcp.go)
9. Worker image toolchain (Node 22, Playwright Chromium in
   `PLAYWRIGHT_BROWSERS_PATH`, `@playwright/mcp`, `@playwright/cli`) —
   [`Dockerfile`](https://github.com/BaaRai/ARTEX/blob/v0.7.1/Dockerfile)
10. Browser CLI skill —
    [`skills/playwright-cli/SKILL.md`](https://github.com/BaaRai/ARTEX/blob/v0.7.1/skills/playwright-cli/SKILL.md)
11. Shared browser and CAPTCHA hand-off —
    [`server/sharedbrowser_guard.go`](https://github.com/BaaRai/ARTEX/blob/v0.7.1/server/sharedbrowser_guard.go),
    [README §Opt-in shared browser](https://github.com/BaaRai/ARTEX/blob/v0.7.1/README.md)
12. Capture toggle and browser-proxy injection —
    [`server/manager.go`](https://github.com/BaaRai/ARTEX/blob/v0.7.1/server/manager.go)
    (`TrafficEnabled`, `SetTrafficEnabled`, `syncBrowserMCPProxy`)
13. Shipped skill tree (12 skills at v0.7.1) —
    <https://github.com/BaaRai/ARTEX/tree/v0.7.1/skills>
14. Skill loading, visibility and MCP gating —
    [`server/assembly.go`](https://github.com/BaaRai/ARTEX/blob/v0.7.1/server/assembly.go),
    [`db/config.go`](https://github.com/BaaRai/ARTEX/blob/v0.7.1/db/config.go)
    (`AgentSkillNames`, `SetAgentSkillVisibility`),
    [`server/pathconfine.go`](https://github.com/BaaRai/ARTEX/blob/v0.7.1/server/pathconfine.go)
    (`loadSkillsConfined`),
    [`db/db.go`](https://github.com/BaaRai/ARTEX/blob/v0.7.1/db/db.go)
    (`builtinSkillVisibility`, `seedBuiltinSkillVisibility`)
15. Progressive disclosure and skill index —
    [`agent/deferred.go`](https://github.com/BaaRai/ARTEX/blob/v0.7.1/agent/deferred.go)
    (`SkillIndexBlock`, `skillIndexMax`, `seedUnlockFromHistory`)
16. Skill authoring, round-trip check and API —
    [`server/server_mgmt.go`](https://github.com/BaaRai/ARTEX/blob/v0.7.1/server/server_mgmt.go)
    (`fsCreateSkill`, `fsUpdateSkillMeta`, `fsUploadSkill`, `fsMissingSkills`),
    [`server/platform_tools.go`](https://github.com/BaaRai/ARTEX/blob/v0.7.1/server/platform_tools.go)
17. Shipped-skill parse test —
    [`server/shipped_skills_test.go`](https://github.com/BaaRai/ARTEX/blob/v0.7.1/server/shipped_skills_test.go)
18. Agent assembly — `agents`/`agent_prompts`/`agent_prompt_vars`/`tools` tables
    and the `role` constraint —
    [`db/schema.sql`](https://github.com/BaaRai/ARTEX/blob/v0.7.1/db/schema.sql),
    prompt defaults and storage —
    [`agent/promptcatalog.go`](https://github.com/BaaRai/ARTEX/blob/v0.7.1/agent/promptcatalog.go),
    [`agent/prompt.go`](https://github.com/BaaRai/ARTEX/blob/v0.7.1/agent/prompt.go)
    (`renderSystem`, per-agent var structs),
    [`server/assembly.go`](https://github.com/BaaRai/ARTEX/blob/v0.7.1/server/assembly.go)
    (`seedPrompts`, `wireTools`), prompt seeding at boot —
    [`server/server.go`](https://github.com/BaaRai/ARTEX/blob/v0.7.1/server/server.go),
    tool defaults and `ToolResolve` —
    [`agent/toolcatalog.go`](https://github.com/BaaRai/ARTEX/blob/v0.7.1/agent/toolcatalog.go),
    chat base tools —
    [`agent/chat.go`](https://github.com/BaaRai/ARTEX/blob/v0.7.1/agent/chat.go) (`chatBaseTools`),
    guard mode —
    [`guard/guard.go`](https://github.com/BaaRai/ARTEX/blob/v0.7.1/guard/guard.go)
    (`NewTargetOnly`)
19. Coordination channels — task brief [`agent/task_brief.go`](https://github.com/BaaRai/ARTEX/blob/v0.7.1/agent/task_brief.go),
    intent evidence [`agent/intent_context.go`](https://github.com/BaaRai/ARTEX/blob/v0.7.1/agent/intent_context.go),
    capability ledger [`agent/capability.go`](https://github.com/BaaRai/ARTEX/blob/v0.7.1/agent/capability.go),
    peer traces [`agent/tools.go`](https://github.com/BaaRai/ARTEX/blob/v0.7.1/agent/tools.go),
    steer box and wakes [`server/engine.go`](https://github.com/BaaRai/ARTEX/blob/v0.7.1/server/engine.go),
    spawning and triggers [`server/orchestration.go`](https://github.com/BaaRai/ARTEX/blob/v0.7.1/server/orchestration.go),
    `agent_triggers` columns [`db/schema.sql`](https://github.com/BaaRai/ARTEX/blob/v0.7.1/db/schema.sql)
20. Built-in agent seed and the two agent-creating migrations —
    [`db/db.go`](https://github.com/BaaRai/ARTEX/blob/v0.7.1/db/db.go)
    (`builtinAgents`, `seedBuiltins`),
    [`server/finding_retests.go`](https://github.com/BaaRai/ARTEX/blob/v0.7.1/server/finding_retests.go)
    (`seedFindingRetester`, `FindingRetestAgentKey`),
    [`server/orchestration.go`](https://github.com/BaaRai/ARTEX/blob/v0.7.1/server/orchestration.go)
    (`seedReporterAgent`, `reporter_agent_seed_v1`),
    [`server/server.go`](https://github.com/BaaRai/ARTEX/blob/v0.7.1/server/server.go) (boot calls)
21. Operator interaction surfaces — route table
    [`server/server.go`](https://github.com/BaaRai/ARTEX/blob/v0.7.1/server/server.go),
    `ask_operator` pause/reply semantics
    [`server/ask_operator.go`](https://github.com/BaaRai/ARTEX/blob/v0.7.1/server/ask_operator.go),
    side-question stream
    [`server/side_questions.go`](https://github.com/BaaRai/ARTEX/blob/v0.7.1/server/side_questions.go),
    UI pages
    [`web/src/app`](https://github.com/BaaRai/ARTEX/tree/v0.7.1/web/src/app),
    API client
    [`web/src/lib/api.ts`](https://github.com/BaaRai/ARTEX/blob/v0.7.1/web/src/lib/api.ts)
22. Harness dependency and its boundary —
    [`go.mod`](https://github.com/BaaRai/ARTEX/blob/v0.7.1/go.mod) (`norma v0.4.11`),
    [Norma](https://github.com/Autumn-27/Norma) (public, Apache-2.0, harness SDK),
    import sites [`agent/provider.go`](https://github.com/BaaRai/ARTEX/blob/v0.7.1/agent/provider.go),
    [`agent/goals.go`](https://github.com/BaaRai/ARTEX/blob/v0.7.1/agent/goals.go)
