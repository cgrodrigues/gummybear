# Copyright 2026 Carlos Rodrigues
# SPDX-License-Identifier: Apache-2.0
from __future__ import annotations

import json
from pathlib import Path

import pytest

from gummybear.drift import BomError, Component, find_drift, normalise, read_bom
from gummybear.register import load_register

from .conftest import EXAMPLE, SystemFactory


def test_example_bom_has_undeclared_components() -> None:
    register = load_register(EXAMPLE)
    report = find_drift(read_bom(EXAMPLE / "bom.cdx.json"), register.systems)
    assert report.has_drift
    assert [c.name for c in report.undeclared] == ["sentence-transformers", "BAAI/bge-small-en-v1.5"]
    assert "fastapi" not in {c.name for c in report.ai_components}
    outside = {s.id for s in report.systems_outside_bom}
    assert {"staff-chat-assistant", "cv-screening"} <= outside
    assert "fraud-scoring" not in outside


def test_declared_by_component_or_model_case_insensitive(make_system: SystemFactory) -> None:
    components = [
        Component("Scikit_Learn", "1.0", "library", ""),
        Component("my-model", "1", "machine-learning-model", ""),
        Component("left-pad", "1", "library", ""),
    ]
    assert find_drift(components, []).undeclared == (components[0], components[1])
    declared = make_system(components=["scikit-learn"], model="My-Model")
    report = find_drift(components, [declared])
    assert not report.has_drift and report.systems_outside_bom == ()
    retired = make_system(components=["scikit-learn"], model="My-Model", status="retired")
    assert len(find_drift(components, [retired]).undeclared) == 2
    assert normalise(" Foo_Bar ") == "foo-bar"


def test_nested_components_are_read(tmp_path: Path) -> None:
    bom = tmp_path / "bom.json"
    bom.write_text(
        json.dumps(
            {
                "bomFormat": "CycloneDX",
                "components": [
                    {
                        "type": "application",
                        "name": "app",
                        "components": [{"type": "library", "name": "openai"}],
                    },
                    {"type": "library"},
                    "junk",
                ],
            }
        ),
        encoding="utf-8",
    )
    assert [c.name for c in read_bom(bom)] == ["app", "openai"]


def test_bad_bom_files(tmp_path: Path) -> None:
    with pytest.raises(BomError, match="cannot read"):
        read_bom(tmp_path / "missing.json")
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    with pytest.raises(BomError, match="cannot read"):
        read_bom(bad)
    bad.write_text('{"components": []}', encoding="utf-8")
    with pytest.raises(BomError, match="not a CycloneDX"):
        read_bom(bad)
