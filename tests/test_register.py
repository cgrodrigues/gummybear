# Copyright 2026 Carlos Rodrigues
# SPDX-License-Identifier: Apache-2.0
from __future__ import annotations

import datetime as dt
from pathlib import Path

import pytest

from gummybear.models import Status
from gummybear.register import (
    RegisterError,
    dump_system,
    load_register,
    load_system_file,
    months_ago,
    review_overdue,
    save_system,
)

from .conftest import EXAMPLE, SystemFactory

EXPECTED_TIERS = {
    "call-centre-mood-monitor": "prohibited",
    "cv-screening": "high",
    "support-chatbot": "transparency",
    "marketing-image-generator": "transparency",
    "fraud-scoring": "minimal",
    "staff-chat-assistant": "minimal",
    "meeting-transcription": "minimal",
    "code-assistant": "minimal",
}


def test_example_register_is_valid_and_covers_every_tier() -> None:
    register = load_register(EXAMPLE)
    assert register.issues == []
    assert register.config.organisation == "Acme Biscuits Ltd"
    tiers = {sid: c.tier.value for sid, c in register.classify_all().items()}
    assert tiers == EXPECTED_TIERS


def test_missing_folder_is_an_error(tmp_path: Path) -> None:
    with pytest.raises(RegisterError, match="gummybear init"):
        load_register(tmp_path / "nowhere")


def test_problems_are_collected_per_file(register_dir: Path) -> None:
    systems = register_dir / "systems"
    (systems / "wrong-name.yaml").write_text(
        (systems / "code-assistant.yaml").read_text(encoding="utf-8"), encoding="utf-8"
    )
    (systems / "broken.yaml").write_text("id: [unclosed\n", encoding="utf-8")
    (systems / "a-list.yaml").write_text("- just\n- a list\n", encoding="utf-8")
    (systems / "bad-status.yaml").write_text(
        (systems / "code-assistant.yaml")
        .read_text(encoding="utf-8")
        .replace("id: code-assistant", "id: bad-status")
        .replace("status: production", "status: live"),
        encoding="utf-8",
    )
    (register_dir / "gummybear.yaml").write_text("review_period_months: 0\n", encoding="utf-8")
    register = load_register(register_dir)
    messages = "\n".join(str(issue) for issue in register.issues)
    assert "must equal the file name 'wrong-name'" in messages
    assert "cannot read YAML" in messages
    assert "must contain a YAML mapping" in messages
    assert "bad-status.yaml [status]" in messages
    assert "gummybear.yaml [review_period_months]" in messages
    assert len(register.systems) == 8


def test_editing_keeps_comments_order_and_untouched_lines(register_dir: Path) -> None:
    path = register_dir / "systems" / "cv-screening.yaml"
    before = path.read_text(encoding="utf-8")
    system, issues = load_system_file(path)
    assert system is not None and not issues

    assert dump_system(system, before) == before

    changed = system.model_copy(update={"status": Status.RETIRED, "last_reviewed": dt.date(2026, 12, 24)})
    save_system(register_dir, changed)
    after = path.read_text(encoding="utf-8")
    different = [(a, b) for a, b in zip(before.splitlines(), after.splitlines(), strict=True) if a != b]
    assert different == [
        ("status: production", "status: retired"),
        ("last_reviewed: 2026-09-02", "last_reviewed: 2026-12-24"),
    ]
    assert "# Annex III, point 4(a)" in after
    reloaded, issues = load_system_file(path)
    assert reloaded == changed and not issues


def test_editing_adds_and_removes_keys(register_dir: Path) -> None:
    path = register_dir / "systems" / "code-assistant.yaml"
    system, _ = load_system_file(path)
    assert system is not None
    changed = system.model_copy(
        update={"owner": None, "interacts_with_people": True, "components": ["claude-code"]}
    )
    save_system(register_dir, changed)
    text = path.read_text(encoding="utf-8")
    assert "owner:" not in text
    assert "interacts_with_people: true" in text
    assert "profiling" not in text  # defaults that were not in the file are not added
    assert load_system_file(path)[0] == changed


def test_new_file_is_written_in_model_order(tmp_path: Path, make_system: SystemFactory) -> None:
    path = save_system(tmp_path, make_system(id="fresh", last_reviewed=dt.date(2026, 1, 2)))
    text = path.read_text(encoding="utf-8")
    assert path == tmp_path / "systems" / "fresh.yaml"
    assert text.startswith("id: fresh\nname: Test system\n")
    assert "last_reviewed: 2026-01-02" in text
    assert "vendor" not in text
    system, issues = load_system_file(path)
    assert system is not None and not issues


def test_review_period(make_system: SystemFactory) -> None:
    today = dt.date(2026, 12, 23)
    assert months_ago(today, 12) == dt.date(2025, 12, 23)
    assert months_ago(dt.date(2026, 3, 31), 1) == dt.date(2026, 2, 28)
    assert months_ago(dt.date(2026, 1, 15), 2) == dt.date(2025, 11, 15)
    assert review_overdue(make_system(), today, 12)
    assert review_overdue(make_system(last_reviewed=dt.date(2025, 12, 22)), today, 12)
    assert not review_overdue(make_system(last_reviewed=dt.date(2025, 12, 23)), today, 12)
