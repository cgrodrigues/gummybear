# Copyright 2026 Carlos Rodrigues
# SPDX-License-Identifier: Apache-2.0
"""Reading and writing the register: a folder of YAML files in a git repository."""

from __future__ import annotations

import calendar
import datetime as dt
from dataclasses import dataclass, field
from enum import Enum
from io import StringIO
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ValidationError
from ruamel.yaml import YAML
from ruamel.yaml.comments import CommentedMap
from ruamel.yaml.error import YAMLError

from gummybear.models import RegisterConfig, System
from gummybear.rules.engine import Classification, classify, load_packs

CONFIG_FILE = "gummybear.yaml"
SYSTEMS_DIR = "systems"


class RegisterError(Exception):
    """The register folder is missing or cannot be used."""


@dataclass(frozen=True)
class Issue:
    """One validation problem, tied to a file and, where known, a field."""

    path: Path
    location: str
    message: str

    def __str__(self) -> str:
        where = f" [{self.location}]" if self.location else ""
        return f"{self.path}{where}: {self.message}"


@dataclass
class Register:
    root: Path
    config: RegisterConfig
    systems: list[System] = field(default_factory=list)
    issues: list[Issue] = field(default_factory=list)

    @property
    def systems_dir(self) -> Path:
        return self.root / SYSTEMS_DIR

    def get(self, system_id: str) -> System | None:
        return next((s for s in self.systems if s.id == system_id), None)

    def classify_all(self) -> dict[str, Classification]:
        packs = load_packs(self.config.rule_packs, self.root)
        return {s.id: classify(s, packs) for s in self.systems}


def issues_from(exc: ValidationError, path: Path) -> list[Issue]:
    return [
        Issue(path, ".".join(str(part) for part in error["loc"]), error["msg"]) for error in exc.errors()
    ]


def _safe_load(path: Path) -> Any:
    return YAML(typ="safe").load(path.read_text(encoding="utf-8"))


def load_system_file(path: Path) -> tuple[System | None, list[Issue]]:
    """Read and validate one system file."""
    try:
        raw = _safe_load(path)
    except (OSError, YAMLError) as exc:
        return None, [Issue(path, "", f"cannot read YAML: {exc}")]
    if not isinstance(raw, dict):
        return None, [Issue(path, "", "the file must contain a YAML mapping")]
    try:
        system = System.model_validate(raw)
    except ValidationError as exc:
        return None, issues_from(exc, path)
    if system.id != path.stem:
        return None, [Issue(path, "id", f"id '{system.id}' must equal the file name '{path.stem}'")]
    return system, []


def load_register(root: Path) -> Register:
    """Load the config and every system file. Problems are collected, not raised."""
    if not root.is_dir():
        raise RegisterError(f"register folder not found: {root}. Create one with `gummybear init`.")
    issues: list[Issue] = []
    config = RegisterConfig()
    config_path = root / CONFIG_FILE
    if config_path.is_file():
        try:
            config = RegisterConfig.model_validate(_safe_load(config_path) or {})
        except ValidationError as exc:
            issues.extend(issues_from(exc, config_path))
        except YAMLError as exc:
            issues.append(Issue(config_path, "", f"cannot read YAML: {exc}"))
    register = Register(root=root, config=config, issues=issues)
    if register.systems_dir.is_dir():
        for path in sorted(register.systems_dir.glob("*.y*ml")):
            system, found = load_system_file(path)
            register.issues.extend(found)
            if system is not None:
                register.systems.append(system)
    return register


# --- Writing ---------------------------------------------------------------


def _plain(value: Any) -> Any:
    """Turn model or YAML values into plain YAML data. Dates stay dates."""
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, BaseModel):
        return to_yaml_data(value)
    if isinstance(value, dict):
        return {str(k): _plain(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [_plain(v) for v in value]
    return value


def to_yaml_data(model: BaseModel) -> dict[str, Any]:
    """Model as plain data in field order, without unset optional values."""
    data: dict[str, Any] = {}
    for name in type(model).model_fields:
        value = getattr(model, name)
        if value is None:
            continue
        data[name] = _plain(value)
    return data


def _round_trip() -> YAML:
    yaml = YAML()
    yaml.preserve_quotes = True
    yaml.width = 4096
    yaml.indent(mapping=2, sequence=4, offset=2)
    return yaml


def _merge(target: CommentedMap, new: dict[str, Any]) -> None:
    """Update ``target`` in place so that untouched keys keep their text and comments."""
    for key in [k for k in target if k not in new]:
        del target[key]
    for key, value in new.items():
        if key in target:
            current = target[key]
            if isinstance(value, dict) and isinstance(current, CommentedMap):
                _merge(current, value)
            elif _plain(current) != value:
                target[key] = value
        else:
            target[key] = value


def dump_system(system: System, existing_text: str | None = None) -> str:
    """YAML text for a system.

    With ``existing_text`` the file is edited in round-trip mode: only values
    that changed are rewritten, so comments and key order survive and the git
    diff stays small. Values that equal the model default are not added.
    """
    yaml = _round_trip()
    data = to_yaml_data(system)
    document: CommentedMap
    if existing_text:
        loaded = yaml.load(existing_text)
        document = loaded if isinstance(loaded, CommentedMap) else CommentedMap()
        defaults = _field_defaults()
        new = {k: v for k, v in data.items() if k in document or defaults.get(k, object()) != v}
        _merge(document, new)
    else:
        document = CommentedMap(data)
    buffer = StringIO()
    yaml.dump(document, buffer)
    return buffer.getvalue()


def _field_defaults() -> dict[str, Any]:
    defaults: dict[str, Any] = {}
    for name, info in System.model_fields.items():
        if not info.is_required():
            defaults[name] = _plain(info.get_default(call_default_factory=True))
    return defaults


def system_path(root: Path, system_id: str) -> Path:
    return root / SYSTEMS_DIR / f"{system_id}.yaml"


def save_system(root: Path, system: System) -> Path:
    """Write a system file, keeping the existing text where values did not change."""
    path = system_path(root, system.id)
    path.parent.mkdir(parents=True, exist_ok=True)
    existing = path.read_text(encoding="utf-8") if path.is_file() else None
    path.write_text(dump_system(system, existing), encoding="utf-8")
    return path


def months_ago(today: dt.date, months: int) -> dt.date:
    """The date ``months`` calendar months before ``today``."""
    index = today.year * 12 + (today.month - 1) - months
    year, month0 = divmod(index, 12)
    last_day = calendar.monthrange(year, month0 + 1)[1]
    return dt.date(year, month0 + 1, min(today.day, last_day))


def review_overdue(system: System, today: dt.date, period_months: int) -> bool:
    """True when the system was never reviewed or not within the review period."""
    if system.last_reviewed is None:
        return True
    return system.last_reviewed < months_ago(today, period_months)
