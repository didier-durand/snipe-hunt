# match-results

Scores pentest-framework findings against a versioned goal map and reports run
coverage. Two input formats are accepted: the framework's JSON export and the
single-file Markdown summary.

```
build_map.py          builds the goal map + generated docs from the pinned manifest
match_findings.py     finding -> goal assignment with confidence and alternatives
coverage_report.py    per-run coverage: discovered / tied / missing goals
../../targets/juice-shop/challenges.yml   pinned manifest (MIT, see NOTICE)
docs/TOOLS.md         CLI, scoring model, data schema, maintenance
docs/FINDINGS.md      generated reference: every goal, documented
juice-shop-vuln-map.yaml  generated machine map (bundled, matcher input)
examples/             synthetic findings covering a match, a collision, a miss
```

```bash
cd tools/match-results
uv venv --python 3.12 .venv
uv sync
uv run pylint build_map.py match_findings.py coverage_report.py

uv run match_findings.py --findings examples/artex-findings.json --out /tmp/assignments.yaml
uv run coverage_report.py --findings examples/artex-findings.json --out /tmp/coverage.md
```

The bundled `juice-shop-vuln-map.yaml` is generated and committed, so the matcher
works from a fresh clone without rebuilding. `build_map.py` regenerates it and the
docs; CI fails if the committed output differs from a fresh build.

Code is MIT; documentation and the generated map are CC BY 4.0 (see `LICENSE` and
`LICENSE-CONTENT` at the repository root).
