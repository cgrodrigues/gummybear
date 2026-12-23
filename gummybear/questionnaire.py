# Copyright 2026 Carlos Rodrigues
# SPDX-License-Identifier: Apache-2.0
"""Draft answers to a questionnaire, taken from the register.

A question maps to one or more register fields. When a field is empty for a
system the question becomes a gap. Nothing is guessed.
"""

from __future__ import annotations

import csv
import datetime as dt
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from io import StringIO
from pathlib import Path
from typing import Any

from pydantic import ValidationError
from ruamel.yaml import YAML
from ruamel.yaml.error import YAMLError

from gummybear.models import Question, Questionnaire, QuestionnaireScope, RulePack, Status, System
from gummybear.register import to_yaml_data
from gummybear.rules.engine import INDICATIVE, Classification, classify, lookup


class QuestionnaireError(Exception):
    """The questionnaire file cannot be read or is not valid."""


@dataclass(frozen=True)
class Answer:
    system_id: str
    system_name: str
    question: Question
    text: str  # empty when the question is a gap
    missing: tuple[str, ...]  # the mapped fields that have no value

    @property
    def is_gap(self) -> bool:
        return bool(self.missing)


def load_questionnaire(path: Path) -> Questionnaire:
    try:
        raw = YAML(typ="safe").load(path.read_text(encoding="utf-8"))
    except (OSError, YAMLError) as exc:
        raise QuestionnaireError(f"cannot read questionnaire {path}: {exc}") from exc
    try:
        return Questionnaire.model_validate(raw)
    except ValidationError as exc:
        raise QuestionnaireError(f"invalid questionnaire {path}:\n{exc}") from exc


def system_facts(system: System, classification: Classification) -> dict[str, Any]:
    """The values a ``maps_to`` expression can read: the fields plus the classification."""
    facts = to_yaml_data(system)
    facts["classification"] = {
        "tier": classification.tier.value,
        "articles": list(classification.articles),
        "rules": [r.rule.id for r in classification.matched],
        "obligations": [f"{o.text} ({o.article})" for o in classification.obligations],
    }
    return facts


def _is_empty(value: Any) -> bool:
    return value is None or value == "" or value == [] or value == {}


def _format(value: Any) -> str:
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if isinstance(value, list):
        return "; ".join(_format(v) for v in value)
    if isinstance(value, dt.date):
        return value.isoformat()
    if isinstance(value, Mapping):
        return "; ".join(f"{k}: {_format(v)}" for k, v in value.items())
    text = str(value)
    return text.replace("_", " ") if " " not in text else text


def answer_question(question: Question, system: System, facts: Mapping[str, Any]) -> Answer:
    parts: list[str] = []
    missing: list[str] = []
    for field_path in question.fields:
        value = lookup(facts, field_path)
        if _is_empty(value):
            missing.append(field_path)
        else:
            parts.append(_format(value))
    text = "" if missing else " | ".join(parts)
    return Answer(system.id, system.name, question, text, tuple(missing))


def answer_questionnaire(
    questionnaire: Questionnaire,
    systems: Sequence[System],
    packs: Sequence[RulePack],
    include_retired: bool = False,
) -> list[Answer]:
    """One answer per system and question, in register and questionnaire order."""
    answers: list[Answer] = []
    for system in systems:
        if system.status is Status.RETIRED and not include_retired:
            continue
        facts = system_facts(system, classify(system, packs))
        answers.extend(answer_question(q, system, facts) for q in questionnaire.questions)
    return answers


def render_markdown(questionnaire: Questionnaire, answers: Sequence[Answer], organisation: str) -> str:
    lines = [
        f"# {questionnaire.title}",
        "",
        f"Draft answers for {organisation}, taken from the AI register by gummybear.",
        "Review them before you send them. Questions the register cannot answer are",
        "listed under Gaps. They were not guessed.",
        "",
        f"> {INDICATIVE}",
        "",
    ]
    if questionnaire.description:
        lines += [questionnaire.description.strip(), ""]
    gaps = [a for a in answers if a.is_gap]
    lines += ["## Answers", ""]
    if questionnaire.scope is QuestionnaireScope.SYSTEM:
        seen: dict[str, list[Answer]] = {}
        for answer in answers:
            seen.setdefault(answer.system_id, []).append(answer)
        for group in seen.values():
            lines += [f"### {group[0].system_name}", ""]
            for answer in group:
                reply = "*Gap. See below.*" if answer.is_gap else answer.text
                lines += [f"**{answer.question.id}. {answer.question.text}**", "", reply, ""]
    else:
        for question in questionnaire.questions:
            lines += [f"### {question.id}. {question.text}", ""]
            for answer in (a for a in answers if a.question.id == question.id):
                reply = "*gap*" if answer.is_gap else answer.text
                lines.append(f"- **{answer.system_name}:** {reply}")
            lines.append("")
    lines += ["## Gaps", ""]
    if gaps:
        lines += ["| System | Question | Missing in the register |", "|---|---|---|"]
        for gap in gaps:
            fields = ", ".join(f"`{m}`" for m in gap.missing)
            system = f"{gap.system_name} (`{gap.system_id}`)"
            lines.append(f"| {system} | {gap.question.id}. {gap.question.text} | {fields} |")
    else:
        lines.append("None. Every question was answered from the register.")
    return "\n".join(lines) + "\n"


def render_csv(questionnaire: Questionnaire, answers: Sequence[Answer]) -> str:
    buffer = StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(
        [
            "questionnaire",
            "system_id",
            "system_name",
            "question_id",
            "question",
            "status",
            "answer",
            "missing_fields",
        ]
    )
    for a in answers:
        writer.writerow(
            [
                questionnaire.id,
                a.system_id,
                a.system_name,
                a.question.id,
                a.question.text,
                "gap" if a.is_gap else "answered",
                a.text,
                ", ".join(a.missing),
            ]
        )
    return buffer.getvalue()
