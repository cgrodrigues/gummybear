# Copyright 2026 Carlos Rodrigues
# SPDX-License-Identifier: Apache-2.0
from __future__ import annotations

from typing import Any

import pytest
from pydantic import ValidationError

from gummybear.models import Check, Questionnaire, RulePack, System

from .conftest import BASE, SystemFactory


def test_minimal_system_is_valid_and_gets_defaults(make_system: SystemFactory) -> None:
    system = make_system()
    assert system.prohibited_practice.value == "none"
    assert system.profiling is False
    assert system.components == []


@pytest.mark.parametrize(
    ("overrides", "fragment"),
    [
        ({"id": "Not A Slug"}, "id"),
        ({"status": "live"}, "status"),
        ({"unknown_field": 1}, "unknown_field"),
        ({"annex_iii_point": "9(z)", "use_area": "employment"}, "not a point of Annex III"),
        ({"annex_iii_point": "4(a)"}, "use_area is 'none'"),
        ({"annex_iii_point": "5(b)", "use_area": "employment"}, "does not belong"),
        ({"annex_iii_exemption": "preparatory_task"}, "annex_iii_exemption is set"),
        ({"affected_people": ["none", "customers"]}, "cannot combine"),
        ({"human_oversight": {"level": "sometimes"}}, "human_oversight"),
        ({"last_reviewed": "yesterday"}, "last_reviewed"),
    ],
)
def test_invalid_systems_are_rejected(overrides: dict[str, Any], fragment: str) -> None:
    with pytest.raises(ValidationError) as caught:
        System.model_validate({**BASE, **overrides})
    assert fragment in str(caught.value)


def test_annex_point_is_normalised_and_blank_text_is_none(make_system: SystemFactory) -> None:
    system = make_system(use_area="employment", annex_iii_point=" 4 (A) ", owner="  ")
    assert system.annex_iii_point == "4(a)"
    assert system.owner is None


def test_check_needs_exactly_one_operator() -> None:
    with pytest.raises(ValidationError):
        Check.model_validate({"field": "role"})
    with pytest.raises(ValidationError):
        Check.model_validate({"field": "role", "equals": "a", "in": ["a"]})


def test_rule_pack_rejects_duplicate_ids() -> None:
    rule = {
        "id": "one",
        "tier": "minimal",
        "title": "t",
        "when": {"field": "role", "equals": "provider"},
        "article": "Article 4",
        "source_url": "https://example.org",
        "applies_from": "2025-02-02",
    }
    pack = {
        "pack": "p",
        "title": "t",
        "verified_on": "2026-01-01",
        "regulations": ["r"],
        "rules": [rule, rule],
    }
    with pytest.raises(ValidationError, match="duplicate rule ids"):
        RulePack.model_validate(pack)


def test_questionnaire_needs_questions() -> None:
    with pytest.raises(ValidationError):
        Questionnaire.model_validate({"id": "q", "title": "t", "questions": []})
