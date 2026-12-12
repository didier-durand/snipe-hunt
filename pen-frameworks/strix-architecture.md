# Strix — architecture and components

> **Pinned to:** Strix **v1.8.1**, commit
> [`0ac7e0e`](https://github.com/usestrix/strix/tree/0ac7e0ee646a00a29edbd771ef265141e39dc207),
> released 2026-12-11. Package `strix-agent`, Apache-2.0, Python ≥ 3.12.
> Facts below were checked against the v1.8.1 tree (`strix/`, `docs/`,
> `pyproject.toml`), not only the README.

## 1. What Strix is

Strix is a command-line security-assessment agent. `strix --target …` starts a
Docker sandbox, renders a scan task, and runs a **tree of LLM agents** inside that
sandbox until the root agent calls `finish_scan`. The output is a run directory
containing one structured report per finding, an executive report, CSV/JSON
indexes, a SARIF file and a coverage ledger.

It is best understood as **an orchestrator around a sandboxed coding/security
agent**, not a fixed pipeline of scanners:

- One agent template (a single system prompt and one factory) is instantiated for
  the root and for every child; there is no hard-coded roster of recon /
  exploitation / reporting agents.
- Planning is model-driven. The root decomposes work itself and can spawn
  specialists through the `create_agent` tool.
- The sandbox supplies the tools: Kali-style CLI utilities, a shell, a browser,
  Python, and Caido for HTTP capture/replay.
- Reporting is a first-class tool surface (`create_vulnerability_report`,
  coverage ledger, SARIF), not post-processing of terminal output.

## 2. Process topology

```mermaid
flowchart TB
  CLI["strix CLI / TUI / headless"] --> RUN["run_strix_scan<br/>strix/core/runner.py"]
  CLOUD["strix cloud CLI"] -.->|"managed API"| RUN
  RUN --> RD["run dir<br/>strix_runs/&lt;scan&gt;"]
  RUN --> SB["Docker sandbox session<br/>strix-sandbox image"]
  SB --> CAIDO["Caido proxy<br/>127.0.0.1:48080 in container"]
  SB --> ROOT["Root SandboxAgent<br/>OpenAI Agents SDK"]
  ROOT -->|"create_agent"| C1["Child agent"]
  ROOT -->|"create_agent"| C2["Child agent"]
  C1 -->|"create_agent"| C3["Grandchild"]
  ROOT --> TOOLS["Shell / files / browser / Python /<br/>proxy / report / notes / skills / MCP"]
  C1 --> TOOLS
  C2 --> TOOLS
  ROOT --> LLM["LiteLLM route<br/>OpenAI, Anthropic, Google,<br/>OpenRouter, Bedrock, Azure, local"]
  VIEWER["strix view<br/>React dashboard"] --> RD
```

| Layer | Implementation | Responsibility |
| --- | --- | --- |
| **Interface** | `strix/interface/` | CLI parsing, TUI (Go/Bubble Tea sidecar), headless mode, local viewer, cloud CLI, update check |
| **Runner** | `strix/core/runner.py` (`run_strix_scan`) | Owns the run: sandbox bring-up, model resolution, agent construction, budget hooks, reporting lifecycle |
| **Agent runtime** | `strix/core/execution.py`, `strix/core/agents.py` | Per-agent turn loop, retries, compaction, mailbox, status, snapshots, resume |
| **Agent factory** | `strix/agents/factory.py` | Builds `SandboxAgent` instances with prompt, tools, skills, capabilities |
| **Tool plane** | `strix/tools/` | Report, coverage, notes, todo, threat model, proxy, MCP, agent graph, web search, finish |
| **Sandbox** | `strix/runtime/` + `agents.sandbox` | Docker session, workspace, Caido bootstrap, backend registry |
| **LLM layer** | `strix/config/models.py`, `strix/llm/` | Provider routing, model capabilities, retries, context compaction, usage/cost |
| **Reporting** | `strix/report/` | Per-finding Markdown, CSV/JSON, SARIF, executive report, coverage, dedupe, run index |
| **Skills** | `strix/skills/` | Markdown playbooks loaded per agent (`load_skill`) |

## 3. Scan lifecycle

```mermaid
sequenceDiagram
  autonumber
  participant CLI as CLI
  participant R as run_strix_scan
  participant D as Docker
  participant A as Root agent
  participant C as Child agents
  participant F as Files

  CLI->>R: targets, mode, instructions, budgets
  R->>F: create strix_runs/<scan>/ (state, logs)
  R->>D: create sandbox + workspace + Caido
  R->>A: root task (scope, targets, constraints)
  A->>A: recon / test with shell, browser, proxy
  A->>C: create_agent(task, skills, effort)
  C->>A: agent_finish(completion report)
  A->>F: create_vulnerability_report per finding
  A->>F: finish_scan(executive summary)
  R->>F: CSV, JSON, SARIF, coverage, run record
```

1. **Input resolution.** Targets may be repositories, local directories, URLs,
   IP addresses, OpenAPI/Swagger files, Postman exports or live Postman
   collections. `--target-list` adds one target per non-comment line. Instructions
   can come from `--instruction` or `--instruction-file`; workspace files are
   copied into the sandbox as data, not scope.
2. **Scope selection.** `--scope-mode auto|diff|full` and `--diff-base` decide
   whether a code target is reviewed as a full repository or as a pull-request
   diff. In CI/headless runs, `auto` enables diff scope.
3. **Sandbox bring-up.** `session_manager.create_or_reuse` creates the container,
   materializes the workspace, starts Caido and sets proxy environment variables
   for in-container commands.
4. **Root task construction.** `core/inputs.py` renders the target list, scope
   constraints, user instructions and workspace files into the root task.
5. **Agent construction.** `build_strix_agent` renders the system prompt for the
   chosen scan mode and whitebox/blackbox state, selects tools and skills, and
   attaches `Filesystem` and `Shell` capabilities.
6. **Agent loop.** `run_agent_loop` runs each agent's SDK turn loop with context
   compaction, transient-error retries, budget hooks and session persistence.
7. **Termination.** The root must call `finish_scan` with non-empty executive
   summary, methodology, technical analysis and recommendations. Children call
   `agent_finish`, which posts a structured completion report to the parent.
8. **Artifact write.** `ReportState._save_artifacts` writes the run outputs even
   after a partial or interrupted run.

## 4. Agent graph and orchestration

### One template, dynamic tree

`build_strix_agent` is the only agent factory. It creates an OpenAI Agents SDK
`SandboxAgent` with:

- `instructions` from `agents/prompts/system_prompt.jinja` plus the scope prompt;
- a base tool list (see §5);
- the `create_agent` tool, which any agent can use to spawn a child;
- `finish_scan` for the root or `agent_finish` for children;
- `Filesystem` and `Shell` capabilities bound to the sandbox session.

There is **no fixed four-agent pipeline** in the code. The root starts the tree;
children can spawn their own children, producing an arbitrary-depth tree. The
`create_agent` prompt pushes the model to check `view_agent_graph` first, avoid
duplicate specialists, and keep one to three related skills per child.

### Coordinator state

`AgentCoordinator` (`strix/core/agents.py`) is the single owner of:

- parent/child edges, names, statuses (`running`, `waiting`, `completed`,
  `stopped`, `crashed`, `failed`, `budget_paused`);
- per-agent SDK sessions, asyncio tasks, wake events and mailboxes;
- resume snapshots (`agents.json`) and the agents' SQLite session database;
- scan-wide budget stop/pause state and provider-quota pause.

Messages are appended to the target's SDK session and interrupt the target's
active turn. Completion reports are delivered to the parent's inbox with the
child's authoritative filed-report IDs, so the parent does not have to trust the
child's prose.

### Context inheritance and effort

- `inherit_context=True` (the default) seeds a child with the parent's turn
  history as background.
- `skills` selects up to five Markdown skills; the guidance prefers one to three.
- `STRIX_EFFORT_LLMS` defines an ordered set of models by effort. When set, a
  spawning agent picks an `effort` level and the child runs on the corresponding
  model, without seeing the model names.
- `subagent_turn_limits` can impose soft turn limits by skill; agents are warned
  before the limit but not forcibly stopped.

### Resume

The runner writes `agents.json` and `agents.db` under the run directory. `--resume`
restores the coordinator graph, every non-terminal agent's session and the run's
state (todos, notes, test objects, coverage, threat models), then respawns
subagents. A scan can therefore survive a crash or an operator pause without
losing its LLM history.

## 5. Tool plane

The base tool list is assembled in `agents/factory.py` from `_BASE_TOOLS`, with
role-specific substitutions:

| Group | Tools |
| --- | --- |
| **Reasoning / planning** | `think`, `create_todo`, `list_todos`, `update_todo`, `mark_todo_done`, `mark_todo_pending`, `delete_todo` |
| **Knowledge** | `load_skill`, `create_note`, `list_notes`, `get_note`, `update_note`, `delete_note`, `get_threat_model`, `save_threat_model`, `amend_threat_model` |
| **Coverage** | `record_coverage`, `update_coverage`, `list_coverage` |
| **Reporting** | `create_vulnerability_report`, `create_dependency_report`, `update_vulnerability_report`, `delete_vulnerability_report`, `list_reports`, `get_report` |
| **HTTP proxy** | `list_requests`, `view_request`, `repeat_request`, `list_sitemap`, `view_sitemap_entry`, `scope_rules` |
| **Web** | `web_search`, `web_get_contents` |
| **MCP** | `list_mcps`, `search_mcp_tools`, `get_mcp_tool_schema`, `describe_mcp`, `call_mcp` |
| **Agent graph** | `view_agent_graph`, `send_message_to_agent`, `wait_for_agents`, `create_agent`, `stop_agent`, `agent_finish` |
| **Lifecycle** | `finish_scan` (root only) |

`Filesystem` and `Shell` capabilities add file read/write/edit and
`exec_command` inside the sandbox. There is no dedicated browser tool: the image
ships the `agent-browser` CLI (npm package driving Chromium) and an always-loaded
`tooling/agent_browser` skill; the agent invokes it through the shell, using a
per-agent `--session` to avoid sharing a browser with concurrent agents.

Tool results are bounded before entering history. Oversized output is truncated,
spilled to `/workspace/.tool-output/<id>.txt` in the sandbox, and the model gets a
head/tail preview plus the path to read with its own file tools. This is a
deliberate defense against context flooding from verbose scanners.

### MCP

MCP servers are configured in `~/.strix/mcp-servers.json` (or supplied
programmatically). They are **not** registered as individual agent tools; every
agent reaches them on demand through the five MCP tools. Connections are
namespaced, and server failures are fail-open for the scan.

### Skills

The built-in skills are Markdown playbooks grouped by category:
`vulnerabilities`, `frameworks`, `technologies`, `protocols`, `tooling`, `cloud`,
`reconnaissance`, `coordination`, `scan_modes`, `analysis` and `custom`.
`load_skill` injects a skill into the current agent's prompt; `create_agent`
preloads the skills a child needs. Custom skill directories can be added with
`--skills-dir` or an environment variable, and a same-path skill overrides the
built-in one.

## 6. Sandbox runtime

- **Docker is the only registered backend** (`strix/runtime/backends.py`); the
  registry supports additional backends, but the shipped default is Docker.
- The image is configurable through `STRIX_IMAGE`; at v1.8.1 the settings default
  is `ghcr.io/usestrix/strix-sandbox:1.4.2`, while the released CLI version is
  independent.
- `StrixDockerSandboxClient` adds `NET_ADMIN` / `NET_RAW` and a
  `host.docker.internal` gateway mapping. The sdk `Manifest` is materialized into
  the container by `session.start()`.
- Local code targets are bind-mounted read-write (with `.git`, `.agents` and
  `.codex` protected read-only); remote targets are uploaded or cloned into the
  workspace. Extra files travel as a tar archive rooted at `/workspace`.
- **Caido** runs as an in-container sidecar on `127.0.0.1:48080`. The runtime
  logs in as a guest, creates a temporary project, and exposes a host-side SDK
  client. Proxy environment variables point shell/browser traffic at Caido;
  `STRIX_DISABLE_PROXY=1` turns that off.
- The sandbox is where all target interaction happens: shell commands, Python
  exploit scripts, browser sessions and HTTP requests. The host runs only the CLI,
  the runner and the harness.

## 7. LLM and context layer

- **Routing:** LiteLLM plus the OpenAI Agents SDK, with direct routes for
  providers such as OpenAI, Anthropic, Google Vertex, Bedrock, Azure, OpenRouter,
  Vercel AI Gateway, and local OpenAI-compatible endpoints.
- **Configuration:** `STRIX_LLM` (model), `LLM_API_KEY`, `LLM_API_BASE`,
  `STRIX_REASONING_EFFORT` (default `high`), optional input/output/cached-token
  prices, prompt caching, parallel tool calls, and forced tool choice.
- **API dialect:** the runner decides between Responses-style and
  Chat-Completions tool schemas per model, and between strict and non-strict
  schemas, because providers differ in what they accept.
- **Turn budget:** `--max-turns` defaults to **500 per agent**; each agent is
  warned as it approaches the limit and force-stopped at it.
- **Cost budget:** `--max-budget` (USD) stops the scan cleanly at the limit with
  graduated warnings. With `budget_policy="pause"`, agents park before their next
  LLM call instead of stopping; a provider quota/credit rejection pauses the scan
  under either policy, preserving sessions for resume.
- **Retries:** transient model errors are retried up to five times with
  exponential backoff; context-overflow errors trigger compaction (up to two
  compactions per cycle), with a configurable buffer, keep-token floor and
  summary size.
- **Images:** if the model does not accept images, image content is scrubbed from
  the session and the model is told to use `snapshot -i` instead.
- **Usage:** a report hook tracks turns, tokens and cost per agent and scan; the
  run record and viewer expose them.

## 8. Reporting and artifacts

Each run writes under `strix_runs/<run-name>/`:

| Artifact | Content |
| --- | --- |
| `vulnerabilities/<id>.md` | One structured report per finding: title, severity, CVSS/CWE/OWASP where supplied, description, impact, affected assets, reproduction steps, PoC, evidence, remediation |
| `vulnerabilities.csv` | Index: id, title, severity, timestamp, file |
| `vulnerabilities.json` | Full structured finding list |
| `findings.sarif` | SARIF 2.1.0 for GitHub code scanning / CI upload |
| `penetration_test_report.md` | Executive report written by `finish_scan` |
| `coverage.json` | Coverage ledger with `agent_reported` and `machine_observed` entries kept separate, plus gaps and `complete` status |
| `run.json` | Run record: status, targets, model, usage, timings, MCP roster |
| `.state/agents.json`, `.state/agents.db` | Coordinator snapshot and per-agent SDK sessions for resume |
| `strix.log` | Scan log |

Reporting behavior worth noting:

- Findings are filed **during** the scan by agents, not reconstructed at the end;
  the report state persists incrementally so a crash still leaves partial results.
- A dedupe pass can merge duplicate findings, using a separate LLM configuration
  (`STRIX_DEDUPE_MODEL`) when configured.
- SARIF entries without a safe code location use a synthetic anchor rather than
  dropping the finding; unsafe paths are filtered and counted.
- In headless mode, exit code `2` means findings were reported (optionally only at
  or above `--fail-on <severity>`); `0` means clean, including lower-severity
  findings below the threshold.

## 9. Interfaces and integrations

| Interface | What it provides |
| --- | --- |
| **CLI** (`strix`) | Targets, instructions, scan mode, scope mode, budgets, MCP config, workspace files, resume, headless |
| **TUI** | Interactive run: live agent graph, findings, tool output, steering |
| **`strix view`** | Local React dashboard over a run directory: findings, agent map, past runs; binds to loopback with a tokened link |
| **`strix cloud`** | Managed API client: start scans, list vulnerabilities, download artifacts; JSON output when piped |
| **CI/CD** | Headless mode, `--fail-on`, SARIF upload, GitHub Actions integration and diff-scoped PR scans |
| **Coding agents** | Nine `SKILL.md` skills installable with `npx skills add usestrix/strix` for Claude Code, Cursor, Codex and compatible agents |
| **MCP** | stdio or HTTP servers with namespaced tools and per-server allowlists |

Scan modes are methodology prompts, not different engines:

- **quick** — time-boxed, breadth over depth, prioritizes auth bypass, access
  control, RCE, SQLi, SSRF and exposed secrets;
- **standard** — systematic recon, business-logic analysis, full surface;
- **deep** (default) — exhaustive recon, AST/SAST triage, chaining and edge cases;
- **diff** — a separate scoped methodology for PR/commit review, selected through
  `--scope-mode`, not through `--scan-mode`.

## 10. Safety, scope and limits

- **Target scope is explicit.** The root task names the targets; diff scope
  narrows code review; API specs authorize their declared base URLs. There is no
  built-in network allowlist comparable to ARTEX's per-task egress proxy — the
  sandbox is the isolation boundary.
- **Action approvals are optional.** `STRIX_ACTION_APPROVALS` enables a
  model-based pre-execution check (`auto` or `ask`, with a timeout policy). In
  non-interactive mode an `ask` approval cannot reach a human and falls back to
  the timeout policy (default block).
- **Human interaction** is available through `wait_for_user`, but only when an
  interactive interface is attached.
- **Docker is mandatory** in the shipped runtime; commands and browser traffic
  are confined to the container. There is no supported host-execution mode.
- **Telemetry** is on by default (PostHog/Scarf) and can be disabled with
  `STRIX_TELEMETRY=0`.
- **No target verifier.** Strix validates findings with PoCs and evidence, but it
  does not know the target's ground-truth goal state; "found" and "solved" remain
  different questions.

## 11. What this means for a benchmark

**Strengths to measure:**

- Findings are structured per report, with severity, evidence and reproduction,
  and a machine-readable index plus SARIF.
- The coverage ledger explicitly separates what agents claimed from what the
  runtime observed, and reports gaps when a skill was carried but its risk class
  was never accounted for.
- Agent topology, tool calls, token/cost usage and per-agent status are persisted,
  so a run can be audited after the fact.
- Diff-scoped mode makes PR-oriented comparisons meaningful.

**Costs and confounders:**

- The agent is model-driven: results depend on the model, reasoning effort,
  skills and prompt, not just the framework version.
- Root and children consume turns independently; the default 500-turn limit is
  per agent, not per scan.
- Docker image pull and sandbox startup add fixed overhead; a large toolbelt
  increases the chance of noisy or duplicate work.
- Without a network allowlist, isolation depends on the container and on the
  operator's target selection; scope enforcement is prompt-and-tool based rather
  than a separate egress policy.

**What it is not:** a fixed scanner pipeline, a compliance oracle, or a
replacement for a target's own verifier. It is an orchestration layer for
sandboxed, tool-using LLM agents.

## Sources

1. Strix v1.8.1 README — <https://github.com/usestrix/strix/blob/v1.8.1/README.md>
2. Architecture and lifecycle — [`strix/core/runner.py`](https://github.com/usestrix/strix/blob/v1.8.1/strix/core/runner.py), [`strix/core/execution.py`](https://github.com/usestrix/strix/blob/v1.8.1/strix/core/execution.py), [`strix/core/agents.py`](https://github.com/usestrix/strix/blob/v1.8.1/strix/core/agents.py)
3. Agent factory and tool list — [`strix/agents/factory.py`](https://github.com/usestrix/strix/blob/v1.8.1/strix/agents/factory.py), [`strix/agents/prompts/system_prompt.jinja`](https://github.com/usestrix/strix/blob/v1.8.1/strix/agents/prompts/system_prompt.jinja)
4. Agent graph tools — [`strix/tools/agents_graph/tools.py`](https://github.com/usestrix/strix/blob/v1.8.1/strix/tools/agents_graph/tools.py)
5. Sandbox runtime — [`strix/runtime/session_manager.py`](https://github.com/usestrix/strix/blob/v1.8.1/strix/runtime/session_manager.py), [`strix/runtime/caido_bootstrap.py`](https://github.com/usestrix/strix/blob/v1.8.1/strix/runtime/caido_bootstrap.py)
6. Configuration and budgets — [`strix/config/settings.py`](https://github.com/usestrix/strix/blob/v1.8.1/strix/config/settings.py), [`strix/interface/cli_args.py`](https://github.com/usestrix/strix/blob/v1.8.1/strix/interface/cli_args.py)
7. Reporting — [`strix/report/writer.py`](https://github.com/usestrix/strix/blob/v1.8.1/strix/report/writer.py), [`strix/report/sarif.py`](https://github.com/usestrix/strix/blob/v1.8.1/strix/report/sarif.py), [`strix/report/coverage.py`](https://github.com/usestrix/strix/blob/v1.8.1/strix/report/coverage.py)
8. Docs — <https://github.com/usestrix/strix/blob/v1.8.1/docs/usage/scan-modes.mdx>, <https://github.com/usestrix/strix/blob/v1.8.1/docs/tools/sandbox.mdx>, <https://github.com/usestrix/strix/blob/v1.8.1/docs/usage/cli.mdx>
