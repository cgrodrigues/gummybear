# Copyright 2026 Carlos Rodrigues
# SPDX-License-Identifier: Apache-2.0
from __future__ import annotations

import datetime as dt
import re
from pathlib import Path

from gummybear.register import load_register
from gummybear.report.render import display, render_html, render_markdown, write_report

from .conftest import EXAMPLE

TODAY = dt.date(2026, 12, 23)


def test_html_is_self_contained() -> None:
    html = render_html(load_register(EXAMPLE), TODAY)
    # Nothing is fetched: no external script, stylesheet, image, font or import.
    assert not re.search(r"<(script|img|iframe|source|video|audio)[^>]+src=", html)
    assert "<link" not in html
    assert "@import" not in html
    assert not re.search(r"url\((?!#)", html)  # only local references such as url(#lens)
    # The only URLs are links a person can click, and they all go to EUR-Lex.
    links = set(re.findall(r'href="(https?://[^"]+)"', html))
    assert links and all(link.startswith("https://eur-lex.europa.eu/") for link in links)
    other = set(re.findall(r'https?://[^\s"<]+', html)) - links
    assert other == {"http://www.w3.org/2000/svg"}


def test_html_has_summary_filters_and_details() -> None:
    register = load_register(EXAMPLE)
    html = render_html(register, TODAY)
    assert "AI register: Acme Biscuits Ltd" in html
    assert "Indicative classification" in html
    assert "Get legal review" in html
    for key in ("q", "tier", "owner", "status", "source"):
        assert f'id="f-{key}"' in html
    for system in register.systems:
        assert f'id="sys-{system.id}"' in html
        assert f'data-system="{system.id}"' in html
    assert 'data-owner="(none)"' in html
    assert "Article 6(2) and Annex III, point 4(a)" in html
    assert "#anx_III" in html
    assert "verified on 23 December 2026" in html


def test_summary_counts_in_markdown() -> None:
    text = render_markdown(load_register(EXAMPLE), TODAY)
    for line in (
        "| Tier: prohibited | 1 |",
        "| Tier: high | 1 |",
        "| Tier: transparency | 2 |",
        "| Tier: minimal | 4 |",
        "| No owner | 1 |",
        "| Not reviewed in the last 12 months | 2 |",
    ):
        assert line in text
    assert "never (overdue)" in text
    assert "[Article 50(1)](https://eur-lex.europa.eu/" in text
    assert "not legal advice" in text


def test_values_are_escaped(register_dir: Path) -> None:
    path = register_dir / "systems" / "code-assistant.yaml"
    path.write_text(
        path.read_text(encoding="utf-8").replace(
            "name: Code assistant for developers", "name: '<script>alert(1)</script> | pipe'"
        ),
        encoding="utf-8",
    )
    register = load_register(register_dir)
    assert "<script>alert(1)" not in render_html(register, TODAY)
    assert "&lt;script&gt;alert(1)" in render_html(register, TODAY)
    assert "\\| pipe" in render_markdown(register, TODAY)


def test_write_report_creates_both_files(tmp_path: Path) -> None:
    markdown_path, html_path = write_report(load_register(EXAMPLE), tmp_path / "out", TODAY)
    assert markdown_path.read_text(encoding="utf-8").startswith("# AI register")
    assert html_path.read_text(encoding="utf-8").startswith("<!DOCTYPE html>")


def test_display() -> None:
    assert display(None) == "not set" and display([]) == "not set"
    assert display(True) == "yes" and display(False) == "no"
    assert display(["special_category", "public"]) == "special category, public"
    assert display(dt.date(2026, 1, 2)) == "2026-01-02"
    assert display("acme/fraud_scorer v2") == "acme/fraud_scorer v2"
