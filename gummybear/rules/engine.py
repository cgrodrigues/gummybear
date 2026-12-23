# Copyright 2026 Carlos Rodrigues
# SPDX-License-Identifier: Apache-2.0
"""Deterministic rules engine.

Rules are data (YAML). This module loads them and applies them to a system.
Same input, same output: no clock, no network, no randomness, no LLM.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from importlib import resources
from pathlib import Path
from typing import Any

from pydantic import ValidationError
from ruamel.yaml import YAML
from ruamel.yaml.error import YAMLError

from gummybear.models import AllOf, AnyOf, Check, Condition, Not, Rule, RulePack, System, Tier

#: From the most to the least severe.
TIER_ORDER: tuple[Tier, ...] = (Tier.PROHIBITED, Tier.HIGH, Tier.TRANSPARENCY, Tier.MINIMAL)

INDICATIVE = "Indicative classification. This is not legal advice."
LEGAL_REVIEW = "Get legal review before relying on this result."


class RulePackError(Exception):
    """A rule pack could not be found, read or validated."""


@dataclass(frozen=True)
class Trace:
    """One evaluated condition, with the conditions below it."""

    label: str
    matched: bool
    children: tuple[Trace, ...] = ()


@dataclass(frozen=True)
class RuleResult:
    pack: str
    rule: Rule
    matched: bool
    trace: Trace
    article: str


@dataclass(frozen=True)
class MatchedObligation:
    rule_id: str
    text: str
    article: str
    source_url: str


@dataclass(frozen=True)
class Classification:
    system_id: str
    tier: Tier
    results: tuple[RuleResult, ...] = field(repr=False)
    obligations: tuple[MatchedObligation, ...] = field(repr=False)

    @property
    def matched(self) -> tuple[RuleResult, ...]:
        """Matched rules, the most severe tier first."""
        hits = [r for r in self.results if r.matched]
        return tuple(sorted(hits, key=lambda r: TIER_ORDER.index(r.rule.tier)))

    @property
    def articles(self) -> tuple[str, ...]:
        return tuple(dict.fromkeys(r.article for r in self.matched))

    @property
    def needs_legal_review(self) -> bool:
        return self.tier in (Tier.PROHIBITED, Tier.HIGH)

    def to_dict(self) -> dict[str, Any]:
        return {
            "system_id": self.system_id,
            "tier": self.tier.value,
            "indicative": True,
            "needs_legal_review": self.needs_legal_review,
            "matched_rules": [
                {
                    "pack": r.pack,
                    "id": r.rule.id,
                    "tier": r.rule.tier.value,
                    "title": r.rule.title,
                    "article": r.article,
                    "source_url": r.rule.source_url,
                    "applies_from": r.rule.applies_from.isoformat(),
                }
                for r in self.matched
            ],
            "obligations": [
                {"rule": o.rule_id, "text": o.text, "article": o.article, "source_url": o.source_url}
                for o in self.obligations
            ],
        }


def lookup(data: Mapping[str, Any], path: str) -> Any:
    """Value at a dotted path, or None when any part is missing."""
    current: Any = data
    for part in path.split("."):
        if not isinstance(current, Mapping) or part not in current:
            return None
        current = current[part]
    return current


def _show(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if value is None:
        return "not set"
    if isinstance(value, list | tuple):
        return "[" + ", ".join(_show(v) for v in value) + "]"
    return str(value)


def _check(check: Check, data: Mapping[str, Any]) -> Trace:
    value = lookup(data, check.field)
    expected: Any
    if "equals" in check.model_fields_set:
        operator, expected, matched = "equals", check.equals, value == check.equals
    elif "not_equals" in check.model_fields_set:
        operator, expected, matched = "not_equals", check.not_equals, value != check.not_equals
    elif check.in_ is not None:
        operator, expected, matched = "in", check.in_, value in check.in_
    elif check.not_in is not None:
        operator, expected, matched = "not_in", check.not_in, value not in check.not_in
    else:
        operator, expected = "contains", check.contains
        matched = isinstance(value, list | tuple) and check.contains in value
    label = f"{check.field} {operator} {_show(expected)} (value: {_show(value)})"
    return Trace(label, bool(matched))


def evaluate(condition: Condition, data: Mapping[str, Any]) -> Trace:
    """Evaluate a condition tree. Every branch is evaluated, so the trace is complete."""
    if isinstance(condition, Check):
        return _check(condition, data)
    if isinstance(condition, AllOf):
        children = tuple(evaluate(c, data) for c in condition.all_)
        return Trace("all of", all(c.matched for c in children), children)
    if isinstance(condition, AnyOf):
        children = tuple(evaluate(c, data) for c in condition.any_)
        return Trace("any of", any(c.matched for c in children), children)
    if isinstance(condition, Not):
        child = evaluate(condition.not_, data)
        return Trace("not", not child.matched, (child,))
    raise TypeError(f"unknown condition: {condition!r}")  # pragma: no cover


def _article(rule: Rule, data: Mapping[str, Any]) -> str:
    if rule.point_field:
        point = lookup(data, rule.point_field)
        if point:
            return f"{rule.article}, point {point}"
    return rule.article


def classify(system: System, packs: Sequence[RulePack]) -> Classification:
    """Apply every rule of every pack to one system."""
    data = system.model_dump(mode="json")
    results: list[RuleResult] = []
    obligations: list[MatchedObligation] = []
    for pack in packs:
        for rule in pack.rules:
            trace = evaluate(rule.when, data)
            article = _article(rule, data)
            results.append(RuleResult(pack.pack, rule, trace.matched, trace, article))
    matched = sorted((r for r in results if r.matched), key=lambda r: TIER_ORDER.index(r.rule.tier))
    for result in matched:
        for obligation in result.rule.obligations:
            if obligation.roles and system.role not in obligation.roles:
                continue
            obligations.append(
                MatchedObligation(
                    rule_id=result.rule.id,
                    text=obligation.text,
                    article=obligation.article or result.article,
                    source_url=obligation.source_url or result.rule.source_url,
                )
            )
    tier = matched[0].rule.tier if matched else Tier.MINIMAL
    return Classification(system.id, tier, tuple(results), tuple(obligations))


def explain_lines(classification: Classification) -> list[str]:
    """Plain-text trace of every rule, for ``classify --explain``."""
    lines = [f"System: {classification.system_id}", f"{INDICATIVE}", ""]
    for result in classification.results:
        mark = "MATCH   " if result.matched else "no match"
        lines.append(f"[{mark}] {result.rule.id}  ({result.rule.tier.value}, {result.article})")
        lines.extend(_trace_lines(result.trace, 1))
        lines.append("")
    lines.append(f"Result: {classification.tier.value}")
    if classification.obligations:
        lines.append("Obligations:")
        lines.extend(f"  - {o.text} ({o.article}, rule {o.rule_id})" for o in classification.obligations)
    if classification.needs_legal_review:
        lines.append(LEGAL_REVIEW)
    return lines


def _trace_lines(trace: Trace, depth: int) -> list[str]:
    mark = "yes" if trace.matched else "no "
    lines = [f"{'    ' * depth}{mark}  {trace.label}"]
    for child in trace.children:
        lines.extend(_trace_lines(child, depth + 1))
    return lines


# --- Loading ---------------------------------------------------------------


def load_pack(path: Path) -> RulePack:
    """Read and validate one rule pack file."""
    try:
        raw = YAML(typ="safe").load(path.read_text(encoding="utf-8"))
    except (OSError, YAMLError) as exc:
        raise RulePackError(f"cannot read rule pack {path}: {exc}") from exc
    try:
        return RulePack.model_validate(raw)
    except ValidationError as exc:
        raise RulePackError(f"invalid rule pack {path}:\n{exc}") from exc


def bundled_pack_path(name: str) -> Path:
    return Path(str(resources.files("gummybear.rules").joinpath(f"{name}.yaml")))


def load_packs(names: Sequence[str], base_dir: Path | None = None) -> list[RulePack]:
    """Load rule packs by name (bundled) or by path (relative to the register)."""
    packs: list[RulePack] = []
    for name in names:
        if name.endswith((".yaml", ".yml")) or "/" in name:
            path = Path(name)
            if not path.is_absolute() and base_dir is not None:
                path = base_dir / path
        else:
            path = bundled_pack_path(name)
        if not path.is_file():
            raise RulePackError(f"rule pack not found: {name}")
        packs.append(load_pack(path))
    return packs
