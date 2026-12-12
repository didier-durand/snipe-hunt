"""Class reference: inventory coverage, linking and generation."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

import build_classes


def test_every_class_has_a_definition() -> None:
    """The document never ships a class without an explanation."""
    inventory = build_classes.class_inventory()
    missing = sorted(set(inventory) - set(build_classes.DEFINITIONS))
    assert missing == []


def test_every_class_is_an_h3_anchor_with_an_index_link() -> None:
    """Headings are the class slug; the index links to the same anchor."""
    inventory = build_classes.class_inventory()
    text = build_classes.render(inventory)
    for name in inventory:
        assert f"### {name}" in text
        assert f"[{name}](#{name})" in text


def test_known_classes_are_present_and_mapped() -> None:
    """A map class and an observed-only synonym both appear."""
    inventory = build_classes.class_inventory()
    assert "sql-injection" in inventory
    assert "xss-persisted" in inventory
    assert inventory["sql-injection"].goals


def test_main_writes_the_document(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The generator writes to the configured output path."""
    target = tmp_path / "classes.md"
    monkeypatch.setattr(build_classes, "OUT", target)
    assert build_classes.main() == 0
    text = target.read_text(encoding="utf-8")
    assert text.startswith("# ARTEX findings — Class reference")
    assert "## How the matcher uses the class" in text


def test_cwe_mentions_are_linked_to_mitre() -> None:
    """Every CWE in the document points at its MITRE definition."""
    text = build_classes.render(build_classes.class_inventory())
    assert "[CWE-89](https://cwe.mitre.org/data/definitions/89.html)" in text
    assert "[CWE-79](https://cwe.mitre.org/data/definitions/79.html)" in text
    # no bare, unlinked CWE-N left in the document
    assert not re.search(r"(?<!\[)CWE-\d+\]", text)
