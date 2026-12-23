# Copyright 2026 Carlos Rodrigues
# SPDX-License-Identifier: Apache-2.0
"""Gap between a CycloneDX bill of materials and the register.

AI-BOM scanners list what the code contains. This module reads their output
and reports the AI components that no registered system declares.
"""

from __future__ import annotations

import json
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from importlib import resources
from pathlib import Path
from typing import Any

from ruamel.yaml import YAML

from gummybear.models import Status, System

MODEL_TYPE = "machine-learning-model"


class BomError(Exception):
    """The file is not a CycloneDX JSON document."""


@dataclass(frozen=True)
class Component:
    name: str
    version: str
    type: str
    purl: str

    @property
    def key(self) -> str:
        return normalise(self.name)


@dataclass(frozen=True)
class DriftReport:
    ai_components: tuple[Component, ...]
    undeclared: tuple[Component, ...]
    systems_outside_bom: tuple[System, ...]

    @property
    def has_drift(self) -> bool:
        return bool(self.undeclared)


def normalise(name: str) -> str:
    """Comparable form of a package or model name."""
    return name.strip().lower().replace("_", "-")


def known_ai_libraries() -> frozenset[str]:
    text = resources.files("gummybear.data").joinpath("ai_sdks.yaml").read_text(encoding="utf-8")
    data = YAML(typ="safe").load(text)
    return frozenset(normalise(str(name)) for name in data["libraries"])


def _walk(components: Any) -> Iterator[dict[str, Any]]:
    if not isinstance(components, list):
        return
    for component in components:
        if isinstance(component, dict):
            yield component
            yield from _walk(component.get("components"))


def read_bom(path: Path) -> list[Component]:
    """Every component of a CycloneDX JSON file, nested ones included."""
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise BomError(f"cannot read {path}: {exc}") from exc
    if not isinstance(document, dict) or document.get("bomFormat") != "CycloneDX":
        raise BomError(f"{path} is not a CycloneDX JSON file (bomFormat is missing)")
    components = []
    for raw in _walk(document.get("components")):
        name = str(raw.get("name") or "").strip()
        if not name:
            continue
        group = str(raw.get("group") or "").strip()
        full_name = f"{group}/{name}" if group and not name.startswith(group) else name
        components.append(
            Component(
                full_name,
                str(raw.get("version") or ""),
                str(raw.get("type") or ""),
                str(raw.get("purl") or ""),
            )
        )
    return components


def is_ai_component(component: Component, libraries: frozenset[str]) -> bool:
    return component.type == MODEL_TYPE or component.key in libraries


def declared_names(systems: Sequence[System]) -> frozenset[str]:
    """Names declared by the systems that are not retired: components and model."""
    names: set[str] = set()
    for system in systems:
        if system.status is Status.RETIRED:
            continue
        names.update(normalise(c) for c in system.components)
        if system.model:
            names.add(normalise(system.model))
    return frozenset(names)


def find_drift(components: Sequence[Component], systems: Sequence[System]) -> DriftReport:
    libraries = known_ai_libraries()
    ai = tuple(dict.fromkeys(c for c in components if is_ai_component(c, libraries)))
    declared = declared_names(systems)
    undeclared = tuple(c for c in ai if c.key not in declared)
    in_bom = {c.key for c in components}
    outside = tuple(
        s
        for s in systems
        if s.status is not Status.RETIRED
        and not any(normalise(n) in in_bom for n in [*s.components, *([s.model] if s.model else [])])
    )
    return DriftReport(ai, undeclared, outside)
