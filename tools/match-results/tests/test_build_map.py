"""Map builder: manifest/curated sync, deterministic rendering, CLI drift failure."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

import build_map


def test_curated_table_covers_exactly_the_manifest() -> None:
    """A challenge added or removed upstream must break the build, not drift."""
    manifest = yaml.safe_load(build_map.MANIFEST.read_text(encoding="utf-8"))
    manifest_keys = {entry["key"] for entry in manifest}
    assert set(build_map.C) == manifest_keys


def test_build_goals_numbers_and_orders_every_goal() -> None:
    """One record per challenge, ids 1..N, classes present."""
    manifest = yaml.safe_load(build_map.MANIFEST.read_text(encoding="utf-8"))
    goals = build_map.build_goals(manifest)
    assert len(goals) == len(manifest)
    assert [g["id"] for g in goals] == list(range(1, len(goals) + 1))
    assert all(g["class"] and g["surface"]["endpoints"] is not None for g in goals)


def test_markdown_starts_with_the_recipe_and_ends_with_sources() -> None:
    """The actionable recipe is at the top; Sources stays last."""
    manifest = yaml.safe_load(build_map.MANIFEST.read_text(encoding="utf-8"))
    markdown = build_map.render_markdown(build_map.build_goals(manifest))
    assert markdown.index("## Assignment recipe") < markdown.index("## How matching works")
    assert markdown.rindex("## Sources") > markdown.index("| 118 |")


def test_findings_reference_documents_every_goal() -> None:
    """The generated reference has one heading per goal."""
    manifest = yaml.safe_load(build_map.MANIFEST.read_text(encoding="utf-8"))
    goals = build_map.build_goals(manifest)
    text = build_map.render_findings_doc(goals)
    assert text.count("\n### ") == len(goals)


def test_main_writes_all_three_outputs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A clean build writes the YAML, the target map and the reference."""
    monkeypatch.setattr(build_map, "OUT_YAML", tmp_path / "map.yaml")
    monkeypatch.setattr(build_map, "OUT_MD", tmp_path / "map.md")
    monkeypatch.setattr(build_map, "OUT_FINDINGS", tmp_path / "FINDINGS.md")
    assert build_map.main() == 0
    assert (tmp_path / "map.yaml").exists()
    assert "Assignment recipe" in (tmp_path / "map.md").read_text(encoding="utf-8")
    assert (tmp_path / "FINDINGS.md").exists()


def test_main_refuses_a_manifest_drift(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """An unknown challenge key aborts with exit 2 before writing anything."""
    manifest = yaml.safe_load(build_map.MANIFEST.read_text(encoding="utf-8"))
    manifest.append(
        {"key": "brandNewChallenge", "name": "New", "category": "Miscellaneous", "difficulty": 1, "description": "x"}
    )
    drifted = tmp_path / "challenges.yml"
    drifted.write_text(yaml.safe_dump(manifest, allow_unicode=True), encoding="utf-8")
    monkeypatch.setattr(build_map, "MANIFEST", drifted)
    monkeypatch.setattr(build_map, "OUT_YAML", tmp_path / "map.yaml")
    assert build_map.main() == 2
    assert not (tmp_path / "map.yaml").exists()
