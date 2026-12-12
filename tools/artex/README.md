# artex

ARTEX-specific tooling and documentation.

| Path | Purpose |
|---|---|
| `report/` | Renders ARTEX-style task reports from a task + findings (Markdown, LLM usage) |
| `findings-md/` | Turns a raw ARTEX findings JSON export into a readable Markdown dossier |
| `docs/artex-findings-classes.md` | The `vulnclass` vocabulary: one linkable section per class |

Shared project and gates live one level up (`tools/pyproject.toml`); run any tool
with `uv run artex/<tool>/<script>.py` from `tools/`.
