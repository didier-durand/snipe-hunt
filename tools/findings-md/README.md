# findings-md

Turns an **ARTEX findings JSON export** into a readable Markdown dossier:
summary table, navigable index, and one section per finding with its quality
metadata, evidence, detailed report and traffic bindings.

```bash
cd tools
uv run findings-md/render_findings.py --input /path/to/findings.json --out dossier.md
uv run findings-md/render_findings.py --input findings.json --split findings/
uv run findings-md/render_findings.py --input findings.json --severity critical,high
```

Input may be a bare JSON list, or an object wrapping it under `findings`/`data`.
Output is sorted critical → info, newest first within a severity.

Per finding the dossier prints: id, class, status, report stage, proof-of-exploit
level, verification status/note, evidence version (and staleness), task, found-at,
assets, traffic-binding count, the summary, fenced evidence, the reporter-written
report (its headings nested one level), and any related traffic evidence.

| Flag | Meaning |
|---|---|
| `--out FILE` | write the dossier (default: stdout) |
| `--split DIR` | also write one `.md` per finding, named `<severity>_<title>_<id>.md` |
| `--title TEXT` | document title (default: derived from the task descriptions) |
| `--severity LIST` | keep only these comma-separated severities |
| `--generated-at` | freeze the timestamp |

Classes are explained, one section each, in
[`pen-frameworks/artex/artex-findings-classes.md`](../../pen-frameworks/artex/artex-findings-classes.md).

**The renderer does not redact.** Evidence and reports can contain credentials,
tokens or customer data; treat the output as sensitive and sanitize before sharing.

Code is MIT; documentation is CC BY 4.0 (see the repository root).
