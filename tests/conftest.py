# Copyright 2026 Carlos Rodrigues
# SPDX-License-Identifier: Apache-2.0
from __future__ import annotations

import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from gummybear.models import RulePack, System
from gummybear.rules.engine import load_packs

ROOT = Path(__file__).resolve().parent.parent
EXAMPLE = ROOT / "examples" / "acme-ai-register"
QUESTIONNAIRES = ROOT / "examples" / "questionnaires"

BASE: dict[str, Any] = {
    "id": "test-system",
    "name": "Test system",
    "description": "A system used in tests.",
    "status": "production",
    "owner": "Test team",
    "business_purpose": "Testing.",
    "role": "deployer",
    "source": "saas_tool",
    "use_area": "none",
    "human_oversight": {"level": "review"},
}

SystemFactory = Callable[..., System]


@pytest.fixture
def make_system() -> SystemFactory:
    def factory(**overrides: Any) -> System:
        return System.model_validate({**BASE, **overrides})

    return factory


@pytest.fixture(scope="session")
def packs() -> list[RulePack]:
    return load_packs(["eu_ai_act"])


@pytest.fixture
def register_dir(tmp_path: Path) -> Path:
    """A writable copy of the example register."""
    target = tmp_path / "acme-ai-register"
    shutil.copytree(EXAMPLE, target)
    return target
