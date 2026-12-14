# ⚖️ ARTEX vs Strix — what is shared, what differs, and how they fit together

> **Pinned to:** ARTEX **v0.7.1** (BaaRai line, `6479ed70`) and Strix **v1.8.1**
> (`0ac7e0e`). “Strix” below means the open-source CLI unless Strix Cloud is
> named explicitly; cloud-only features are not assumed. The detailed references are
> [`artex-architecture.md`](artex-architecture.md) and
> [`strix-architecture.md`](strix-architecture.md).
>
> “Identical” below means **the same capability at the functional level**, not
> shared code. These are independent projects with different languages,
> runtimes and data models. Where a capability exists in both but behaves
> differently, it is listed under differences, not under parity.

## 1. 🎯 Positioning in one table

| Question | ARTEX | Strix |
| --- | --- | --- |
| **Primary form** | Self-hosted server platform with a web console | Local CLI with a TUI, headless mode and a local viewer |
| **Typical target** | Deployed web apps, hosts, services and multi-asset scopes | Source repositories, local code, URLs, IPs, API specs and pull-request diffs |
| **Orchestration** | Fixed roles over an event-driven graph: goals → planner → worker pool | One root agent and a dynamically spawned tree of specialist agents |
| **State** | PostgreSQL: dual asset/exploration graphs | Run directory: JSON artifacts + SQLite agent sessions |
| **Isolation** | Per-task worker container + per-task egress proxy | One Docker sandbox per scan, shared by all agents |
| **Evidence** | Recording MITM proxy, evidence store, findings bound to captured exchanges, retest agent | Caido proxy, per-finding PoC/evidence in reports, SARIF and coverage artifacts |
| **Best fit** | Scoped, auditable black-box/grey-box engagements | Developer-first white-box reviews and CI/PR security testing |
| **Licence** | AGPL-3.0 | Apache-2.0 |

## 2. 🤝 Where they are functionally identical

These are the capabilities a user can expect from both, even though the
implementation is unrelated.

| Capability | ARTEX implementation | Strix implementation |
| --- | --- | --- |
| **Autonomous, LLM-driven testing** | Goals decomposer, planner and workers drive the run; no scripted checklist | Root agent decomposes the task and spawns children; no fixed pipeline |
| **Real tools against the target** | Bash in a worker container, HTTP/WebFetch, Nmap, Nuclei, SQLMap, Playwright, web search | Shell in a Docker sandbox, Kali-style toolchain, Python, Caido, `agent-browser`, web search |
| **Goal/scan decomposition** | Explicit goal nodes and intent frontier | Root task + `create_agent` subtasks; todos and threat model |
| **Concurrent work** | N worker loops per task (3 by default) | Multiple child agents running asynchronously |
| **Container isolation** | Per-task worker, non-root, read-only rootfs, dropped capabilities | Per-scan Docker sandbox; commands never execute on the host |
| **HTTP interception with a proxy** | Recording MITM proxy with generated CA on `:8788` | Caido sidecar in the sandbox, with proxy tools and replay |
| **Browser-based testing** | Seeded-but-disabled Playwright MCP tool (`browser`), plus a `playwright-cli` skill and scripted Playwright under Bash; private headless browser per run, optional shared browser and session-capture extension | `agent-browser`/Chromium driven through the shell — no dedicated browser tool — with per-agent session isolation |
| **Structured findings** | Severity, class, confidence, status, proof level, asset references, evidence, report | Per-finding Markdown with severity, description, impact, PoC, evidence and remediation |
| **Coverage tracking** | Asset coverage ledger and coverage graph; in-scope assets marked tested/untested | `coverage.json` with agent-reported and machine-observed entries, outcomes and gaps |
| **Skill/playbook injection** | `skills/<name>/SKILL.md`, loaded per role | Markdown skills loaded per agent, up to five, grouped by category |
| **MCP integration** | Remote MCP servers over HTTP/SSE | Local `stdio` and remote HTTP MCP servers, namespaced tools |
| **Provider-agnostic LLM layer** | Anthropic, OpenAI-compatible endpoints, Ollama; profile chains | LiteLLM routes across OpenAI, Anthropic, Google, Bedrock, Azure, OpenRouter, local models |
| **Budgets and limits** | Task/intent token and turn budgets; forced wrap-up; noise governor | Per-agent turn limit (default 500), USD budget, provider-quota pause |
| **Resumable runs** | Pause/resume, task archives, restart recovery | `--resume` restores the agent graph and every non-terminal SDK session |
| **Human steering** | Main agent chat, hints, per-intent pause/cancel, `steer_work`, approvals | TUI messages to agents, `wait_for_user`, optional action approvals |
| **Findings deduplication** | Database dedup plus duplicate search | Dedupe pass, with a separately configurable dedupe model |
| **Machine-readable output** | Markdown, CSV and JSON reports; REST API | Markdown, CSV, JSON, SARIF; run record; viewer API |

What is genuinely common is the **shape of the loop**: observe, decide, execute
with real tools, record evidence, repeat until a stopping condition. Both also
treat the model as replaceable and the sandbox as mandatory.

## 3. 🔀 Where they differ

### 3.1 Runtime and deployment

| Dimension | ARTEX | Strix |
| --- | --- | --- |
| Language / stack | Go backend, Next.js 16/React 19 console, PostgreSQL 16 | Python ≥ 3.12, OpenAI Agents SDK, LiteLLM, Docker SDK |
| Packaging | One Go binary with embedded UI; panel + runner + worker + egress images | Python package `strix-agent`, installed by script/pipx/uv; sandbox image pulled on first run |
| Required services | PostgreSQL; Docker for sandbox mode | Docker; no database server |
| Multi-user model | Server with JWT auth, setup token, roles and audit | Local CLI; managed cloud is a separate product |
| State location | PostgreSQL, with migrations and encrypted secret columns | `strix_runs/<run>/`: artifacts, `.state/agents.json`, `.state/agents.db` |
| Operating model | Long-lived panel; tasks created through UI/API | One process per scan; results written to a run directory |

### 3.2 Orchestration and planning

| Dimension | ARTEX | Strix |
| --- | --- | --- |
| Who plans | A dedicated **planner role** is the only intent generator | The **root LLM** plans and decides when to spawn children |
| Unit of work | An **intent** claimed by exactly one worker | A **child agent** with a task, skills and optional inherited context |
| Topology | Fixed role set: goals, planner, workers, main agent, retester | Arbitrary tree: root, children, grandchildren; no fixed roster |
| Wake-up logic | Graph change (debounced) plus planner heartbeat | Each agent runs its own SDK turn loop; parent waits or continues |
| Work ordering | Planner keeps a cross-wake-up todolist so multi-step chains stay ordered | Parent delegates through `create_agent` and coordinates with messages/`wait_for_agents` |
| Specialisation | Role and tool bindings | Skill selection per child (guidance: 1–3, max 5) |
| Determinism | Higher: role boundaries, graph state and explicit frontier make runs easier to replay | Lower: topology and decomposition are model decisions, so two runs can differ substantially |
| Parallelism | Worker pool size is a server setting | Child count is model-driven; parallel tool calls are off by default |
| Stopping | `prove_goal` closes goals; the last met goal completes the task | Root must call `finish_scan` with a non-empty executive report |

The practical consequence: ARTEX constrains *who may do what* and records the
constraint in the graph; Strix constrains *where code runs* and lets the model
shape the team.

### 3.3 🛡️ Scope, safety and audit

| Dimension | ARTEX | Strix |
| --- | --- | --- |
| Network scope | Target gate with host/port/IP pins, company/task scope, per-task egress allowlist, deny rules, DNS re-check at dial time | Target selection in the prompt and the container boundary; no equivalent per-task egress allowlist |
| Command control | String, regex and argv-prefix intercept rules; built-in destructive-command rules; LLM judge; human approval; audited decisions | Optional model-based action approvals (`auto`/`ask`, timeout policy); otherwise the agent runs commands in the sandbox |
| Approval ergonomics | Rich: per-task rules, always-allow denylist, turbo mode, approval history | Lighter: enabled by configuration; in non-interactive `ask` mode a timeout decides |
| Sandbox granularity | One worker **and one egress proxy per task** | One sandbox **per scan**, shared by root and all children |
| Secret handling | AES-256-GCM per-column encryption, key directory, redacted startup config | API keys in environment/config; sandbox receives what the run needs |
| Prompt-injection defense | Nonce-tagged untrusted output framing, on by default | Tool output bounding/spill; scope and system-prompt rules |
| Audit trail | Activity log, intercept history, approval actor/source, graph lineage | Agent graph, run record, logs, per-finding reports; less formal approval audit |
| Asset model | Shared company asset graph with containment and coverage | No persistent asset graph; targets and discovered surfaces live in the run |

This is the largest architectural gap. ARTEX treats **network scope as a
first-class, enforced object**; Strix treats the **container as the isolation
boundary** and keeps scope mostly in the prompt and target list.

### 3.4 🧾 Evidence and reporting

| Dimension | ARTEX | Strix |
| --- | --- | --- |
| Traffic capture | Recording MITM proxy with generated CA; body archive; replay; rewrite rules | Caido proxy; request list, sitemap, replay and HTTPQL through proxy tools |
| Evidence binding | Finding → evidence snapshot and traffic references; evidence survives traffic retention | Finding report carries PoC/evidence text and reproduction; no separate evidence store with the same retention semantics |
| Verification | POE level, verification status, verbatim evidence quotes checked against the bound exchange | PoC-based validation by the agent; report quality depends on the agent's evidence |
| Retest | Dedicated retester agent with `reproduced` / `fixed` / `inconclusive` and a negative control | No dedicated retest agent in the open-source CLI; a new scan or agent can re-check. Strix Cloud exposes cloud-side retest commands |
| Coverage semantics | Asset-centric: which in-scope assets were tested, with linked intents/findings | Ledger-centric: which surfaces were reviewed, with agent-reported vs machine-observed entries and gaps |
| Report formats | Markdown, CSV, JSON; per-finding and task reports; notifications | Markdown per finding, CSV/JSON index, SARIF, executive report, coverage JSON, run record |
| CI integration | REST/API automation; no native SARIF/PR integration in the core | Native headless mode, `--fail-on`, SARIF upload, diff-scoped PR scans |
| Notifications | Email, webhook, Telegram, Slack, Teams, Feishu, DingTalk, WeCom | Not a core reporting feature; CI/cloud handles distribution |

### 3.5 Models, cost and context

| Dimension | ARTEX | Strix |
| --- | --- | --- |
| Model selection | Ordered profile chain per task; failover on quota/billing; optional multi-LLM worker rotation | One model per scan, plus optional effort-ranked models for children |
| Provider breadth | Anthropic, OpenAI-compatible, Ollama | Broad LiteLLM catalogue, including Vertex, Bedrock, Azure, OpenRouter, Vercel AI Gateway |
| Cost control | Token/turn budgets per task and per intent; planner estimates; wrap-up reserve | Per-agent turn cap and USD budget; pause or stop policy |
| Context strategy | Compaction, planner todolist, cross-worker trace search | Compaction with buffer/keep/summary settings; output spill to workspace |
| Usage recording | Per-task/session token accounting and raw LLM wire capture | Per-agent/scan usage, cost and run record |

### 3.6 Target coverage

| Target type | ARTEX | Strix |
| --- | --- | --- |
| Deployed web app | Strong: scoped, proxied, multi-asset, evidence-heavy | Strong: browser, proxy, PoC validation |
| Network/host/service | Strong: Nmap shim, asset graph, egress scope | Possible: tools in sandbox, but no asset graph or egress policy |
| Source repository / local code | Supported through skills and optional Ghidra, but not the core workflow | First-class: whitebox, AST/SAST triage, diff scope |
| API specification | Possible | First-class: OpenAPI/Swagger/Postman, declared base URLs |
| Pull-request diff | Not native | Native `--scope-mode diff` and CI integration |
| Multi-tenant / team platform | Native server | Cloud product, not the open-source CLI |

### 3.7 Licensing and embedding

ARTEX is **AGPL-3.0**; Strix is **Apache-2.0**. That difference matters if a team
wants to embed a framework in a proprietary product or offer it as a network
service. It is a legal consideration, not a technical ranking; consult counsel
for the specific use.

## 4. 💪 Strengths and weaknesses

The weaknesses below are **trade-offs of the design**, not claims that the tool
is defective.

### ARTEX

| Strengths | Costs / weaknesses |
| --- | --- |
| **Enforced scope and egress**: target pins, per-task allowlist, deny rules, DNS re-check at dial time. An out-of-scope connection is a recorded refusal, not an invisible mistake. | Heavy operational footprint: PostgreSQL, panel, runner, worker image, egress image, Docker socket holder. More to install, monitor and upgrade. |
| **Evidence with receipts**: traffic capture, evidence store, finding bindings, quote checks and retests. A claimed finding can be checked against the exchange. | More moving parts and LLM calls: planning rounds, judge calls, worker runs. Cost and latency are higher than a single-agent loop. |
| **Deterministic orchestration**: fixed roles, explicit intents, graph lineage and coverage ledger make runs easier to explain and replay. | Fixed roles are less flexible for tasks that need a novel decomposition, especially source-code review or PR diffing. |
| **Server-grade control plane**: web UI, REST/SSE, multi-user auth, task archives, notifications, audit history. | Default human-in-the-loop controls can block autonomous progress unless scope, rules and turbo are configured deliberately. |
| **Asset-centric coverage**: reusable company asset graph, containment, tested/untested marking. | Core orientation is deployed assets, not repository/diff whitebox analysis; code review depends on skills rather than native flow. |
| **Retest loop**: dedicated retester with a negative control, and automatic `Fixed` transition on a fixed verdict. | AGPL-3.0 constrains proprietary embedding and some network-service business models. |

### Strix

| Strengths | Costs / weaknesses |
| --- | --- |
| **Very low setup cost**: install the CLI, provide a model key, point it at a target; Docker is the only infrastructure requirement. | One sandbox per scan, shared by all agents; isolation is coarser than ARTEX's per-task worker + egress proxy. |
| **Excellent whitebox and diff workflow**: source targets, AST/SAST triage, API specs, `--scope-mode diff`, SARIF and CI `--fail-on`. | No equivalent network allowlist, target gate or per-task egress policy; scope enforcement is prompt- and target-list-based. |
| **Dynamic specialisation**: the root can invent the team it needs and spawn children with focused skills and effort-ranked models. | Model-driven topology is less reproducible; two runs can differ in agent count, decomposition and cost. |
| **Developer-friendly artifacts**: per-finding Markdown, JSON/CSV, SARIF, executive report and a local viewer. | Lighter approval and audit model: optional action approvals, no formal approval history comparable to ARTEX's. |
| **Broad provider and tool coverage**: LiteLLM routes, Kali-style toolbelt, Caido, MCP, skills. | No persistent asset graph, no formal evidence store and no dedicated retest agent in the open-source CLI; the multi-user control plane and retest workflows are Strix Cloud, not the CLI. |
| **Apache-2.0**: easier to embed, modify and redistribute in commercial contexts. | The open-source CLI is not the managed platform; cloud-only capabilities (autofix, PR review, dashboards) are separate. |

## 5. 🧩 How they complement each other

They are not interchangeable, and that is their main advantage. A practical
division of labour follows the software lifecycle.

```mermaid
flowchart LR
  PR["Pull request"] --> S1["Strix quick/diff<br/>SARIF + fail-on"]
  S1 -->|"block or annotate"| PR
  S1 -->|"finding needs runtime proof"| A1["ARTEX scoped assessment<br/>staging / deployed app"]
  A1 -->|"evidence + exploit chain"| FIX["Fix"]
  S1 -->|"root cause in code"| S2["Strix deep whitebox"]
  S2 --> FIX
  FIX --> A2["ARTEX retester<br/>reproduced / fixed / inconclusive"]
  A2 --> DONE["Verified fix"]
```

### 5.1 Lifecycle split

1. **Every PR:** Strix `--scan-mode quick --scope-mode diff` in CI, upload SARIF,
   `--fail-on high`. It is cheap enough to run continuously and produces
   code-scoped results.
2. **Before release / on staging:** ARTEX against the deployed application with a
   pinned scope and egress allowlist. This catches runtime issues a diff cannot:
   authentication flows, deployed configuration, multi-service interactions and
   exploit chains.
3. **Explaining a runtime finding:** point Strix at the repository and the
   implicated area. Its whitebox skills and code navigation are better suited to
   finding the root cause and the affected call sites.
4. **After the fix:** ARTEX retester re-runs the original PoC with a negative
   control and records `fixed`, `reproduced` or `inconclusive`. A green CI run is
   not the same as a verified fix.

### 5.2 Finding-level reconciliation

Both export structured findings, so they can be reconciled without merging their
runtimes:

- ARTEX: JSON/CSV findings with asset references, evidence and traffic IDs.
- Strix: `vulnerabilities.json`, per-finding Markdown and SARIF.

A shared goal map (the approach in this repository) lets both outputs be scored
against the same target goals. Useful rules:

| Pattern | Interpretation |
| --- | --- |
| Both frameworks reach the same goal | High confidence; compare the evidence, not just the label |
| ARTEX-only, with a captured exchange | Runtime-specific issue or a path Strix's code review did not reach |
| Strix-only, with source location and PoC | Code-level issue that the deployed assessment did not exercise |
| Same class, different endpoint/asset | Likely two findings, not a duplicate; do not collapse by title alone |
| One says “fixed”, the other still reproduces | Treat as unresolved until the difference in environment, version or preconditions is explained |

Do not merge counts directly: an ARTEX “finding” is an evidence-bound runtime
record, while a Strix finding may be a source-level candidate with a PoC. The
scoring layer should keep *discovered* and *verified/solved* separate.

### 5.3 Borrowing controls across the boundary

- **For Strix users who need ARTEX-like scope:** run Strix behind a network
  policy outside the tool (egress proxy/firewall, dedicated network namespace) and
  treat the container as untrusted. Do not assume the prompt enforces scope.
- **For ARTEX users who need Strix-like CI:** add a separate Strix PR job for
  SARIF and diff review; keep ARTEX for the deployed assessment. Trying to make
  ARTEX behave like a PR linter loses its graph/evidence advantages.
- **Methodology transfer:** both use Markdown skills/playbooks, but the formats
  and loading rules differ; treat skills as portable *knowledge*, not as
  drop-in packages.
- **Model and budget parity:** if comparing results, pin the same model and a
  comparable budget. ARTEX's planner/judge calls and Strix's child agents spend
  tokens in different places.

### 5.4 Choosing one, for a single engagement

| If the job is… | Prefer | Why |
| --- | --- | --- |
| “Review this PR for security regressions” | Strix | Native diff scope, SARIF, fast local setup |
| “Assess this deployed multi-service scope with audit-grade evidence” | ARTEX | Target gate, egress allowlist, evidence store, retest |
| “Find the root cause of this runtime finding” | Strix | Whitebox/code navigation and source-aware skills |
| “Prove the finding is fixed” | ARTEX | Dedicated retester with negative control |
| “Run unattended in CI” | Strix | Headless mode, exit codes, SARIF |
| “Run a multi-user, self-hosted pentest platform” | ARTEX | Panel, auth, PostgreSQL, task/asset model |

## 6. 🧪 Benchmarking them without fooling yourself

A head-to-head score is only meaningful when the task and the controls match.
For this repository’s goal-map approach:

1. **Same target version, same goal map, same model family, comparable budget.**
   Record both versions and the exact mode.
2. **Match the surface.** ARTEX on a deployed Juice Shop is a black-box/grey-box
   run; Strix on the Juice Shop repository is a whitebox run. Those are different
   benchmarks even with the same goal map.
3. **Separate discovered from solved.** Both can report a plausible finding; only
   the target’s verifier (or a human) says whether the goal is solved.
4. **Record scope controls.** An ARTEX run with turbo mode, no target gate or an
   open egress policy is not the same run as a gated one. A Strix run has no
   per-task egress policy; record that as a property of the run, not a silent
   difference.
5. **Count cost.** ARTEX spends on planner rounds and judge calls; Strix spends
   on root/child turns. Token and wall-clock numbers belong in the metadata.
6. **Do not rank frameworks from one target.** A framework optimised for code
   review and one optimised for scoped runtime evidence will trade places
   depending on the target and the mode.

## 7. 🏁 Bottom line

- **Shared:** the autonomous loop, real tools, sandboxing, HTTP capture,
  structured findings, coverage, skills, MCP and provider-agnostic models.
- **ARTEX is the control plane**: explicit scope, enforced egress, graph state,
  evidence binding and retest. It is heavier and more deterministic.
- **Strix is the developer tool**: fast, code-first, diff-aware, CI-native and
  model-flexible. It is lighter on network control and formal evidence.
- **Complementary, not competing:** Strix for the code and the PR, ARTEX for the
  deployed system and the proof, then ARTEX again to verify the fix. Reconciling
  both through one goal map gives a stronger result than either alone.

## Sources

1. [ARTEX architecture](artex-architecture.md) — pinned ARTEX v0.7.1 details and source links.
2. [Strix architecture](strix-architecture.md) — pinned Strix v1.8.1 details and source links.
3. ARTEX v0.7.1 — <https://github.com/BaaRai/ARTEX/tree/v0.7.1>
4. Strix v1.8.1 — <https://github.com/usestrix/strix/tree/v1.8.1>
5. Strix scan modes and CLI — <https://github.com/usestrix/strix/blob/v1.8.1/docs/usage/scan-modes.mdx>, <https://github.com/usestrix/strix/blob/v1.8.1/docs/usage/cli.mdx>
