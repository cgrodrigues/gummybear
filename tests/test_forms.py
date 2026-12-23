# Copyright 2026 Carlos Rodrigues
# SPDX-License-Identifier: Apache-2.0
from __future__ import annotations

import datetime as dt
from enum import StrEnum

from pydantic import BaseModel, Field

from gummybear.forms import form_fields, form_values, parse_submission
from gummybear.models import System


def test_every_model_field_becomes_an_input() -> None:
    fields = {f.name: f for f in form_fields(System)}
    top_level = set(System.model_fields) - {"human_oversight"}
    assert top_level <= set(fields)
    assert {"human_oversight.level", "human_oversight.description"} <= set(fields)
    assert fields["status"].kind == "select" and fields["status"].required
    assert [c.value for c in fields["status"].choices] == ["planned", "pilot", "production", "retired"]
    assert fields["data_categories"].kind == "multiselect"
    assert fields["components"].kind == "lines"
    assert fields["profiling"].kind == "checkbox"
    assert fields["last_reviewed"].kind == "date" and not fields["last_reviewed"].required
    assert fields["description"].kind == "textarea"
    assert fields["owner"].kind == "text" and not fields["owner"].required
    assert fields["prohibited_practice"].default == "none"
    assert "Annex III point 4" in fields["use_area"].choices[3].label


def test_a_new_model_field_needs_no_form_code() -> None:
    class Colour(StrEnum):
        RED = "red"
        BLUE = "blue"

    class Extended(BaseModel):
        name: str
        colour: Colour = Colour.RED
        shades: list[Colour] = Field(default_factory=list)
        since: dt.date | None = None
        active: bool = False

    kinds = {f.name: f.kind for f in form_fields(Extended)}
    assert kinds == {
        "name": "text",
        "colour": "select",
        "shades": "multiselect",
        "since": "date",
        "active": "checkbox",
    }


def test_submission_round_trip() -> None:
    fields = form_fields(System)
    single = {
        "id": " my-system ",
        "name": "My system",
        "owner": "   ",
        "profiling": "true",
        "components": "torch\r\n\r\n  my-model \r\n",
        "human_oversight.level": "review",
        "description": "line one\r\nline two",
    }
    multi = {"data_categories": ["personal", "public"]}
    data = parse_submission(fields, single, multi)
    assert data["id"] == "my-system"
    assert "owner" not in data
    assert data["profiling"] is True and data["interacts_with_people"] is False
    assert data["components"] == ["torch", "my-model"]
    assert data["data_categories"] == ["personal", "public"] and data["affected_people"] == []
    assert data["human_oversight"] == {"level": "review"}
    assert data["description"] == "line one\nline two"

    values = form_values(fields, data)
    assert values["components"] == "torch\nmy-model"
    assert values["owner"] == "" and values["profiling"] is True
    assert values["prohibited_practice"] == "none"
    assert values["human_oversight.level"] == "review"
