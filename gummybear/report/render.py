# Copyright 2026 Carlos Rodrigues
# SPDX-License-Identifier: Apache-2.0
"""The register as Markdown and as one self-contained HTML file."""

from __future__ import annotations

import datetime as dt
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, select_autoescape

from gummybear import __version__
from gummybear.forms import form_fields
from gummybear.models import RulePack, System, Tier
from gummybear.register import Register, review_overdue, to_yaml_data
from gummybear.rules.engine import INDICATIVE, LEGAL_REVIEW, TIER_ORDER, Classification, classify, load_packs

TEMPLATES = Path(__file__).parent / "templates"


@dataclass(frozen=True)
class FieldView:
    label: str
    value: str
    wide: bool


@dataclass(frozen=True)
class SystemView:
    """A system with everything a page needs to show it."""

    system: System
    classification: Classification
    review_overdue: bool
    fields: tuple[FieldView, ...]

    @property
    def tier(self) -> str:
        return self.classification.tier.value

    @property
    def top_articles(self) -> list[str]:
        """Articles of the matched rules in the system's own tier."""
        hits = [r.article for r in self.classification.matched if r.rule.tier is self.classification.tier]
        return list(dict.fromkeys(hits))


def human(value: Any) -> str:
    """Readable form of a controlled value: underscores become spaces."""
    return str(value).replace("_", " ")


def display(value: Any) -> str:
    """Readable form of any field value."""
    if value is None or value == "" or value == []:
        return "not set"
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, list):
        return ", ".join(display(v) for v in value)
    if isinstance(value, dt.date):
        return value.isoformat()
    return human(value) if isinstance(value, str) and "_" in value and " " not in value else str(value)


def long_date(value: dt.date) -> str:
    return f"{value.day} {value.strftime('%B %Y')}"


def _lookup(data: dict[str, Any], dotted: str) -> Any:
    current: Any = data
    for part in dotted.split("."):
        current = current.get(part) if isinstance(current, dict) else None
    return current


def field_views(system: System) -> tuple[FieldView, ...]:
    """Every field of the system as label and text, in model order."""
    data = to_yaml_data(system)
    views = []
    for form_field in form_fields(System):
        if form_field.name in ("id", "name"):
            continue
        value = _lookup(data, form_field.name)
        views.append(FieldView(form_field.label, display(value), form_field.kind == "textarea"))
    return tuple(views)


def build_views(
    systems: Sequence[System], packs: Sequence[RulePack], today: dt.date, period_months: int
) -> list[SystemView]:
    """Classify the systems and sort them: most severe tier first, then by name."""
    views = [
        SystemView(s, classify(s, packs), review_overdue(s, today, period_months), field_views(s))
        for s in systems
    ]
    return sorted(views, key=lambda v: (TIER_ORDER.index(v.classification.tier), v.system.name.lower()))


def summarise(views: Sequence[SystemView]) -> dict[str, Any]:
    tiers = {tier.value: 0 for tier in TIER_ORDER}
    for view in views:
        tiers[view.tier] += 1
    return {
        "total": len(views),
        "tiers": tiers,
        "no_owner": sum(1 for v in views if not v.system.owner),
        "review_overdue": sum(1 for v in views if v.review_overdue),
    }


def filter_options(views: Sequence[SystemView]) -> list[tuple[str, str, list[str]]]:
    """The filters of the systems table: key, label and the values present."""
    present_tiers = {v.tier for v in views}
    return [
        ("tier", "Tier", [t.value for t in TIER_ORDER if t.value in present_tiers]),
        ("owner", "Owner", sorted({v.system.owner or "(none)" for v in views})),
        ("status", "Status", sorted({v.system.status.value for v in views})),
        ("source", "Source", sorted({v.system.source.value for v in views})),
    ]


def _md_cell(value: Any) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ")


def environment(*extra_dirs: Path) -> Environment:
    """Jinja environment with the shared templates, filters and constants."""
    env = Environment(
        loader=FileSystemLoader([str(d) for d in (*extra_dirs, TEMPLATES)]),
        autoescape=select_autoescape(["html", "svg"]),
        trim_blocks=True,
        lstrip_blocks=True,
        keep_trailing_newline=True,
    )
    env.filters.update({"human": human, "longdate": long_date, "mdcell": _md_cell})
    env.globals.update(
        {"indicative": INDICATIVE, "legal_review": LEGAL_REVIEW, "version": __version__, "Tier": Tier}
    )
    return env


def _context(register: Register, today: dt.date) -> dict[str, Any]:
    packs = load_packs(register.config.rule_packs, register.root)
    views = build_views(register.systems, packs, today, register.config.review_period_months)
    return {
        "organisation": register.config.organisation,
        "register_name": register.root.name,
        "review_period_months": register.config.review_period_months,
        "today": today,
        "packs": packs,
        "views": views,
        "summary": summarise(views),
        "filters": filter_options(views),
    }


def render_html(register: Register, today: dt.date) -> str:
    return environment().get_template("register.html").render(**_context(register, today))


def render_markdown(register: Register, today: dt.date) -> str:
    return environment().get_template("register.md.j2").render(**_context(register, today))


def write_report(register: Register, out_dir: Path, today: dt.date) -> tuple[Path, Path]:
    """Write ``register.md`` and ``register.html`` and return their paths."""
    out_dir.mkdir(parents=True, exist_ok=True)
    markdown_path = out_dir / "register.md"
    html_path = out_dir / "register.html"
    markdown_path.write_text(render_markdown(register, today), encoding="utf-8")
    html_path.write_text(render_html(register, today), encoding="utf-8")
    return markdown_path, html_path
