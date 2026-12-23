# Copyright 2026 Carlos Rodrigues
# SPDX-License-Identifier: Apache-2.0
"""Form description derived from a Pydantic model.

``gummybear add`` and ``gummybear serve`` both build their inputs from this, so
a field added to the model appears in the prompts and in the web form.
"""

from __future__ import annotations

import datetime as dt
import types
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import Enum
from typing import Any, Literal, Union, get_args, get_origin

from pydantic import BaseModel
from pydantic.fields import FieldInfo

from gummybear.models import VALUE_HELP

Kind = Literal["text", "textarea", "select", "checkbox", "multiselect", "lines", "date"]


@dataclass(frozen=True)
class Choice:
    value: str
    label: str


@dataclass(frozen=True)
class FormField:
    name: str  # dotted for nested models, for example human_oversight.level
    label: str
    kind: Kind
    required: bool
    help: str = ""
    choices: tuple[Choice, ...] = ()
    default: Any = None


def _unwrap_optional(annotation: Any) -> tuple[Any, bool]:
    origin = get_origin(annotation)
    if origin in (Union, types.UnionType):
        args = [a for a in get_args(annotation) if a is not type(None)]
        if len(args) == 1:
            return args[0], True
    return annotation, False


def _choices(name: str, enum: type[Enum]) -> tuple[Choice, ...]:
    help_for = VALUE_HELP.get(name, {})
    choices = []
    for member in enum:
        value = str(member.value)
        hint = help_for.get(value)
        choices.append(Choice(value, f"{value}: {hint}" if hint else value))
    return tuple(choices)


def _plain_default(info: FieldInfo) -> Any:
    if info.is_required():
        return None
    value = info.get_default(call_default_factory=True)
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, list):
        return [v.value if isinstance(v, Enum) else v for v in value]
    return value


def form_fields(model: type[BaseModel], prefix: str = "") -> list[FormField]:
    """The inputs needed to fill ``model``, in field order."""
    fields: list[FormField] = []
    for field_name, info in model.model_fields.items():
        name = f"{prefix}{field_name}"
        annotation, optional = _unwrap_optional(info.annotation)
        label = info.title or field_name.replace("_", " ").capitalize()
        help_text = info.description or ""
        required = info.is_required() and not optional
        default = _plain_default(info)
        extra = info.json_schema_extra if isinstance(info.json_schema_extra, dict) else {}

        if isinstance(annotation, type) and issubclass(annotation, BaseModel):
            fields.extend(form_fields(annotation, prefix=f"{name}."))
            continue

        kind: Kind
        choices: tuple[Choice, ...] = ()
        if isinstance(annotation, type) and issubclass(annotation, Enum):
            kind, choices = "select", _choices(name, annotation)
        elif annotation is bool:
            kind, required = "checkbox", False
        elif annotation is dt.date:
            kind = "date"
        elif get_origin(annotation) is list:
            (item,) = get_args(annotation)
            required = False
            if isinstance(item, type) and issubclass(item, Enum):
                kind, choices = "multiselect", _choices(name, item)
            else:
                kind = "lines"
        elif extra.get("widget") == "textarea":
            kind = "textarea"
        else:
            kind = "text"
        fields.append(FormField(name, label, kind, required, help_text, choices, default))
    return fields


def _set(data: dict[str, Any], dotted: str, value: Any) -> None:
    *parents, last = dotted.split(".")
    for part in parents:
        data = data.setdefault(part, {})
    data[last] = value


def _get(data: Mapping[str, Any], dotted: str) -> Any:
    current: Any = data
    for part in dotted.split("."):
        if not isinstance(current, Mapping) or part not in current:
            return None
        current = current[part]
    return current


def parse_submission(
    fields: Sequence[FormField], single: Mapping[str, str], multi: Mapping[str, Sequence[str]]
) -> dict[str, Any]:
    """Turn submitted form values into the nested data the model validates.

    ``single`` holds the last value per input name, ``multi`` every value.
    Empty optional inputs are left out so that the model defaults apply.
    """
    data: dict[str, Any] = {}
    for form_field in fields:
        raw = single.get(form_field.name, "").replace("\r\n", "\n")
        if form_field.kind == "checkbox":
            _set(data, form_field.name, form_field.name in single)
        elif form_field.kind == "multiselect":
            _set(data, form_field.name, [v for v in multi.get(form_field.name, []) if v])
        elif form_field.kind == "lines":
            _set(data, form_field.name, [line.strip() for line in raw.splitlines() if line.strip()])
        elif raw.strip():
            _set(data, form_field.name, raw.strip())
    return data


def form_values(fields: Sequence[FormField], data: Mapping[str, Any]) -> dict[str, Any]:
    """Current value per input name, from plain model data, for rendering a form."""
    values: dict[str, Any] = {}
    for form_field in fields:
        value = _get(data, form_field.name)
        if value is None:
            value = form_field.default
        if form_field.kind == "lines":
            value = "\n".join(value or [])
        elif form_field.kind == "multiselect":
            value = list(value or [])
        elif form_field.kind == "checkbox":
            value = bool(value)
        elif value is None:
            value = ""
        else:
            value = str(value)
        values[form_field.name] = value
    return values
