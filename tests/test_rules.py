# Copyright 2026 Carlos Rodrigues
# SPDX-License-Identifier: Apache-2.0
"""Every rule of the EU AI Act pack has at least one positive and one negative case."""

from __future__ import annotations

import datetime as dt
from pathlib import Path
from typing import Any

import pytest

from gummybear.models import AllOf, AnyOf, Check, Not, RulePack, Tier
from gummybear.rules.engine import (
    LEGAL_REVIEW,
    RulePackError,
    classify,
    evaluate,
    explain_lines,
    load_pack,
    load_packs,
    lookup,
)

from .conftest import SystemFactory

Case = tuple[str, dict[str, Any], dict[str, Any]]

# rule id, fields that make it match, fields that do not.
CASES: list[Case] = [
    (
        f"prohibited-{practice.replace('_', '-')}",
        {"prohibited_practice": practice},
        {"prohibited_practice": "none"},
    )
    for practice in [
        "manipulation",
        "exploiting_vulnerabilities",
        "social_scoring",
        "predictive_policing_profiling",
        "facial_scraping",
        "emotion_inference_work_education",
        "biometric_categorisation_sensitive",
        "realtime_remote_biometric_id",
        "non_consensual_intimate_content",
        "csam",
    ]
] + [
    ("high-annex-iii", {"use_area": "employment"}, {"use_area": "none"}),
    (
        "high-annex-iii",
        {"use_area": "employment", "annex_iii_exemption": "preparatory_task", "profiling": True},
        {"use_area": "employment", "annex_iii_exemption": "preparatory_task"},
    ),
    ("high-annex-i", {"annex_i_safety_component": True}, {"annex_i_safety_component": False}),
    (
        "annex-iii-exempt",
        {"use_area": "education", "annex_iii_exemption": "narrow_procedural_task"},
        {"use_area": "education"},
    ),
    (
        "annex-iii-exempt",
        {"use_area": "education", "annex_iii_exemption": "narrow_procedural_task"},
        {"use_area": "education", "annex_iii_exemption": "narrow_procedural_task", "profiling": True},
    ),
    (
        "transparency-interaction",
        {"role": "provider", "interacts_with_people": True},
        {"role": "deployer", "interacts_with_people": True},
    ),
    (
        "transparency-interaction",
        {"role": "provider", "interacts_with_people": True},
        {"role": "provider", "interacts_with_people": False},
    ),
    (
        "transparency-synthetic-content",
        {"role": "provider", "generates_synthetic_content": True},
        {"role": "deployer", "generates_synthetic_content": True},
    ),
    (
        "transparency-emotion-biometric",
        {"role": "deployer", "emotion_or_biometric": True},
        {"role": "provider", "emotion_or_biometric": True},
    ),
    (
        "transparency-deep-fake",
        {"role": "deployer", "publishes_deep_fake_or_public_interest_text": True},
        {"role": "deployer"},
    ),
    ("ai-literacy", {"role": "deployer"}, {"role": "importer"}),
    ("ai-literacy", {"role": "provider"}, {"role": "distributor"}),
]


def _matched(system_fields: dict[str, Any], make_system: SystemFactory, packs: list[RulePack]) -> set[str]:
    return {r.rule.id for r in classify(make_system(**system_fields), packs).matched}


@pytest.mark.parametrize(("rule_id", "positive", "negative"), CASES, ids=[c[0] for c in CASES])
def test_rule_matches_and_does_not_match(
    rule_id: str,
    positive: dict[str, Any],
    negative: dict[str, Any],
    make_system: SystemFactory,
    packs: list[RulePack],
) -> None:
    assert rule_id in _matched(positive, make_system, packs)
    assert rule_id not in _matched(negative, make_system, packs)


def test_every_rule_has_a_case(packs: list[RulePack]) -> None:
    tested = {case[0] for case in CASES}
    assert {rule.id for pack in packs for rule in pack.rules} == tested


def test_every_rule_cites_eur_lex_with_an_anchor(packs: list[RulePack]) -> None:
    base = "https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX:02024R1689-20260727#"
    for pack in packs:
        assert pack.verified_on <= dt.date.today()
        for rule in pack.rules:
            urls = [rule.source_url] + [o.source_url for o in rule.obligations if o.source_url]
            for url in urls:
                assert url.startswith(base), rule.id
                assert url.removeprefix(base).startswith(("art_", "anx_")), rule.id
            assert rule.article.startswith("Article"), rule.id
            assert rule.obligations, rule.id


def test_application_dates_follow_the_amended_article_113(packs: list[RulePack]) -> None:
    dates = {rule.id: rule.applies_from for rule in packs[0].rules}
    assert dates["high-annex-iii"] == dt.date(2027, 12, 2)
    assert dates["high-annex-i"] == dt.date(2028, 8, 2)
    assert dates["transparency-interaction"] == dt.date(2026, 8, 2)
    assert dates["prohibited-social-scoring"] == dt.date(2025, 2, 2)
    assert dates["prohibited-csam"] == dt.date(2026, 12, 2)
    assert dates["ai-literacy"] == dt.date(2025, 2, 2)


def test_tier_is_the_most_severe_and_obligations_add_up(
    make_system: SystemFactory, packs: list[RulePack]
) -> None:
    system = make_system(
        role="deployer",
        use_area="biometrics",
        annex_iii_point="1(c)",
        prohibited_practice="emotion_inference_work_education",
        emotion_or_biometric=True,
    )
    result = classify(system, packs)
    assert result.tier is Tier.PROHIBITED
    assert result.needs_legal_review
    assert [r.rule.tier for r in result.matched] == [
        Tier.PROHIBITED,
        Tier.HIGH,
        Tier.TRANSPARENCY,
        Tier.MINIMAL,
    ]
    assert result.articles[1] == "Article 6(2) and Annex III, point 1(c)"
    articles = {o.article for o in result.obligations}
    assert {"Article 5(1)(f)", "Article 26(2)", "Article 50(3)", "Article 4(1)"} <= articles


def test_obligations_depend_on_the_role(make_system: SystemFactory, packs: list[RulePack]) -> None:
    by_role = {
        role: {o.article for o in classify(make_system(role=role, use_area="employment"), packs).obligations}
        for role in ("provider", "deployer", "importer", "distributor")
    }
    assert "Article 16(a)" in by_role["provider"] and "Article 26(1)" not in by_role["provider"]
    assert "Article 26(1)" in by_role["deployer"] and "Article 16(a)" not in by_role["deployer"]
    assert by_role["importer"] == {"Article 23"}
    assert by_role["distributor"] == {"Article 24"}


def test_no_rule_means_minimal_without_legal_review(
    make_system: SystemFactory, packs: list[RulePack]
) -> None:
    result = classify(make_system(role="distributor"), packs)
    assert result.tier is Tier.MINIMAL
    assert result.matched == ()
    assert not result.needs_legal_review


def test_classification_is_deterministic(make_system: SystemFactory, packs: list[RulePack]) -> None:
    system = make_system(role="provider", interacts_with_people=True, use_area="education")
    first = classify(system, packs)
    assert all(classify(system, packs).to_dict() == first.to_dict() for _ in range(5))
    assert first.to_dict()["indicative"] is True


def test_explain_lists_every_rule_and_the_values(make_system: SystemFactory, packs: list[RulePack]) -> None:
    result = classify(make_system(use_area="employment", profiling=True), packs)
    text = "\n".join(explain_lines(result))
    for rule in packs[0].rules:
        assert rule.id in text
    assert "[MATCH   ] high-annex-iii" in text
    assert "use_area not_equals none (value: employment)" in text
    assert "Indicative classification" in text
    assert LEGAL_REVIEW in text


def test_condition_operators() -> None:
    data = {"a": "x", "tags": ["p", "q"], "nested": {"level": "none"}, "flag": False}

    def check(**kwargs: Any) -> bool:
        return evaluate(Check.model_validate(kwargs), data).matched

    assert check(field="a", equals="x") and not check(field="a", equals="y")
    assert check(field="a", not_equals="y") and not check(field="a", not_equals="x")
    assert check(field="a", **{"in": ["x", "z"]}) and not check(field="a", **{"in": ["z"]})
    assert check(field="a", not_in=["z"]) and not check(field="a", not_in=["x"])
    assert check(field="tags", contains="p") and not check(field="tags", contains="z")
    assert not check(field="a", contains="x")
    assert check(field="nested.level", equals="none")
    assert check(field="flag", equals=False)
    assert not check(field="missing.path", equals="x")
    assert lookup(data, "a.b") is None

    yes = Check.model_validate({"field": "a", "equals": "x"})
    no = Check.model_validate({"field": "a", "equals": "y"})
    assert evaluate(AllOf.model_validate({"all": [yes, yes]}), data).matched
    assert not evaluate(AllOf.model_validate({"all": [yes, no]}), data).matched
    assert evaluate(AnyOf.model_validate({"any": [no, yes]}), data).matched
    assert not evaluate(AnyOf.model_validate({"any": [no, no]}), data).matched
    trace = evaluate(Not.model_validate({"not": no}), data)
    assert trace.matched and trace.label == "not" and len(trace.children) == 1


def test_extra_pack_can_be_loaded_from_the_register_folder(
    tmp_path: Path, make_system: SystemFactory
) -> None:
    (tmp_path / "house.yaml").write_text(
        """
pack: house_rules
title: House rules
verified_on: 2026-01-01
regulations: [Internal AI policy v1]
rules:
  - id: needs-owner
    tier: minimal
    title: Every system has an owner
    when: {not: {field: owner, equals: Nobody}}
    article: Policy section 2
    source_url: https://intranet.example/policy#2
    applies_from: 2026-01-01
    obligations:
      - text: Name an owner.
""",
        encoding="utf-8",
    )
    loaded = load_packs(["eu_ai_act", "house.yaml"], tmp_path)
    assert [p.pack for p in loaded] == ["eu_ai_act", "house_rules"]
    result = classify(make_system(), loaded)
    assert "needs-owner" in {r.rule.id for r in result.matched}
    assert "Policy section 2" in {o.article for o in result.obligations}


def test_pack_errors_are_reported(tmp_path: Path) -> None:
    with pytest.raises(RulePackError, match="not found"):
        load_packs(["no_such_pack"])
    with pytest.raises(RulePackError, match="not found"):
        load_packs(["missing.yaml"], tmp_path)
    bad = tmp_path / "bad.yaml"
    bad.write_text("pack: x\nrules: nope\n", encoding="utf-8")
    with pytest.raises(RulePackError, match="invalid rule pack"):
        load_pack(bad)
    bad.write_text("pack: [unclosed\n", encoding="utf-8")
    with pytest.raises(RulePackError, match="cannot read"):
        load_pack(bad)
