# Copyright 2026 Carlos Rodrigues
# SPDX-License-Identifier: Apache-2.0
from __future__ import annotations

import csv
from io import StringIO
from pathlib import Path

import pytest

from gummybear.models import Questionnaire, RulePack
from gummybear.questionnaire import (
    QuestionnaireError,
    answer_questionnaire,
    load_questionnaire,
    render_csv,
    render_markdown,
)
from gummybear.register import load_register

from .conftest import EXAMPLE, QUESTIONNAIRES, SystemFactory


@pytest.mark.parametrize("name", ["customer-ai-due-diligence", "internal-ai-system-intake"])
def test_example_questionnaires_load(name: str) -> None:
    form = load_questionnaire(QUESTIONNAIRES / f"{name}.yaml")
    assert form.id == name


def test_answers_come_from_the_register_and_gaps_are_not_guessed(packs: list[RulePack]) -> None:
    register = load_register(EXAMPLE)
    form = load_questionnaire(QUESTIONNAIRES / "customer-ai-due-diligence.yaml")
    answers = answer_questionnaire(form, register.systems, packs)
    assert len(answers) == 8 * len(form.questions)
    by_key = {(a.system_id, a.question.id): a for a in answers}

    tier = by_key[("cv-screening", "Q8")]
    assert tier.text == "deployer | high | Article 6(2) and Annex III, point 4(a); Article 4"
    assert "Article 26(1)" in by_key[("cv-screening", "Q9")].text
    assert by_key[("support-chatbot", "Q5")].text == "personal"

    no_owner = by_key[("marketing-image-generator", "Q2")]
    assert no_owner.is_gap and no_owner.text == "" and no_owner.missing == ("owner",)
    partly = by_key[("cv-screening", "Q4")]
    assert partly.is_gap and partly.missing == ("model",)
    never = by_key[("meeting-transcription", "Q10")]
    assert never.is_gap

    markdown = render_markdown(form, answers, "Acme Biscuits Ltd")
    assert "## Gaps" in markdown and "They were not guessed." in markdown
    assert "| Biscuit Studio image generator (`marketing-image-generator`) | Q2." in markdown
    assert "Indicative classification" in markdown

    rows = list(csv.DictReader(StringIO(render_csv(form, answers))))
    assert len(rows) == len(answers)
    gap_rows = [r for r in rows if r["status"] == "gap"]
    assert len(gap_rows) == sum(1 for a in answers if a.is_gap) > 0
    assert all(r["answer"] == "" and r["missing_fields"] for r in gap_rows)


def test_register_scope_lists_systems_per_question(packs: list[RulePack]) -> None:
    register = load_register(EXAMPLE)
    form = load_questionnaire(QUESTIONNAIRES / "internal-ai-system-intake.yaml")
    markdown = render_markdown(form, answer_questionnaire(form, register.systems, packs), "Acme")
    assert "### I3. Does it interact directly with people?" in markdown
    assert "- **Crumbs, the customer support chatbot:** Yes" in markdown
    assert "- **TalentSieve CV screening:** No" in markdown
    assert "- **TalentSieve CV screening:** *gap*" in markdown  # no components declared


def test_false_and_none_values_are_answers_not_gaps(
    make_system: SystemFactory, packs: list[RulePack]
) -> None:
    form = Questionnaire.model_validate(
        {
            "id": "t",
            "title": "T",
            "questions": [
                {"id": "a", "text": "?", "maps_to": "profiling"},
                {"id": "b", "text": "?", "maps_to": "use_area"},
                {"id": "c", "text": "?", "maps_to": "no_such_field"},
                {"id": "d", "text": "?", "maps_to": "human_oversight"},
            ],
        }
    )
    a, b, c, d = answer_questionnaire(form, [make_system()], packs)
    assert (a.text, b.text) == ("No", "none")
    assert c.is_gap
    assert d.text == "level: review"
    assert "None. Every question" in render_markdown(form, [a, b], "X")


def test_retired_systems_are_left_out_by_default(make_system: SystemFactory, packs: list[RulePack]) -> None:
    form = Questionnaire.model_validate(
        {"id": "t", "title": "T", "questions": [{"id": "a", "text": "?", "maps_to": "name"}]}
    )
    systems = [make_system(), make_system(id="old", status="retired")]
    assert [a.system_id for a in answer_questionnaire(form, systems, packs)] == ["test-system"]
    assert len(answer_questionnaire(form, systems, packs, include_retired=True)) == 2


def test_bad_questionnaire_files(tmp_path: Path) -> None:
    with pytest.raises(QuestionnaireError, match="cannot read"):
        load_questionnaire(tmp_path / "missing.yaml")
    bad = tmp_path / "bad.yaml"
    bad.write_text("id: x\ntitle: y\n", encoding="utf-8")
    with pytest.raises(QuestionnaireError, match="invalid questionnaire"):
        load_questionnaire(bad)
