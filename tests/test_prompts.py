"""Smoke test that the bundled prompt registry loads and contains expected keys."""

from __future__ import annotations

from arcs.prompts import PromptRegistry, load_prompts


def test_default_registry_has_all_sections() -> None:
    registry = PromptRegistry.default()
    for section in ("Question", "Code", "Test", "General"):
        assert isinstance(registry.section(section), dict)


def test_load_prompts_returns_dict_of_dicts() -> None:
    data = load_prompts()
    assert isinstance(data, dict)
    assert "General" in data
    assert isinstance(data["General"], dict)
    assert "align" in data["General"]
