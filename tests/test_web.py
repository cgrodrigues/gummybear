# Copyright 2026 Carlos Rodrigues
# SPDX-License-Identifier: Apache-2.0
from __future__ import annotations

import datetime as dt
from pathlib import Path

import pytest

pytest.importorskip("fastapi")

from fastapi.testclient import TestClient
from typer.testing import CliRunner

from gummybear.cli import app as cli
from gummybear.register import load_register, load_system_file
from gummybear.web.app import create_app

NEW = {
    "id": "invoice-reader",
    "name": "Invoice reader",
    "description": "Reads supplier invoices.",
    "status": "pilot",
    "owner": "Finance Operations",
    "business_purpose": "Type less.",
    "role": "deployer",
    "source": "saas_tool",
    "data_categories": ["confidential", "personal"],
    "affected_people": ["none"],
    "use_area": "none",
    "annex_iii_exemption": "none",
    "prohibited_practice": "none",
    "human_oversight.level": "approval",
    "human_oversight.description": "A clerk confirms every invoice.",
    "components": "invoice-ocr\r\n",
    "last_reviewed": "2026-12-01",
}


@pytest.fixture
def client(register_dir: Path) -> TestClient:
    return TestClient(create_app(register_dir, today=lambda: dt.date(2026, 12, 23)))


def _validates(register_dir: Path) -> None:
    result = CliRunner().invoke(cli, ["validate", "--path", str(register_dir)])
    assert result.exit_code == 0, result.output


def test_list_shows_systems_and_filters(client: TestClient) -> None:
    page = client.get("/")
    assert page.status_code == 200
    assert "Acme Biscuits Ltd" in page.text and "TalentSieve CV screening" in page.text
    assert 'src="/static/htmx.min.js"' in page.text and "https://unpkg" not in page.text
    high = client.get("/", params={"tier": "high"})
    assert "TalentSieve CV screening" in high.text and "Code assistant" not in high.text
    partial = client.get("/", params={"q": "chat", "status": "production"}, headers={"HX-Request": "true"})
    assert "<html" not in partial.text
    assert partial.text.count("<tr>") == 3  # header, chatbot, staff chat assistant
    nothing = client.get(
        "/", params={"owner": "(none)", "source": "saas_tool"}, headers={"HX-Request": "true"}
    )
    assert "No system matches" in nothing.text
    assert client.get("/static/htmx.min.js").status_code == 200


def test_detail_shows_classification_and_trace(client: TestClient) -> None:
    page = client.get("/systems/cv-screening")
    assert page.status_code == 200
    assert "Article 6(2) and Annex III, point 4(a)" in page.text
    assert "Get legal review" in page.text
    assert "[MATCH   ] high-annex-iii" in page.text
    assert "Saved" not in page.text
    assert client.get("/systems/unknown").status_code == 404
    assert client.get("/systems/unknown/edit").status_code == 404


def test_create_writes_a_valid_file(client: TestClient, register_dir: Path) -> None:
    form = client.get("/systems/new")
    assert form.status_code == 200 and 'name="human_oversight.level"' in form.text
    response = client.post("/systems/new", data=NEW)
    assert response.status_code == 200 and response.url.path == "/systems/invoice-reader"
    path = register_dir / "systems" / "invoice-reader.yaml"
    assert "Saved" in response.text and str(path) in response.text
    assert "commit it" in response.text
    system, issues = load_system_file(path)
    assert system is not None and not issues
    assert system.components == ["invoice-ocr"] and system.last_reviewed == dt.date(2026, 12, 1)
    assert [c.value for c in system.data_categories] == ["confidential", "personal"]
    _validates(register_dir)

    again = client.post("/systems/new", data=NEW)
    assert again.status_code == 422 and "already exists" in again.text


def test_validation_errors_are_shown_next_to_the_field(client: TestClient, register_dir: Path) -> None:
    bad = {**NEW, "id": "Invoice Reader", "status": "", "last_reviewed": "soon", "annex_iii_point": "4(a)"}
    response = client.post("/systems/new", data=bad)
    assert response.status_code == 422
    assert "Not saved." in response.text
    for input_id in ("in-id-error", "in-status-error", "in-last_reviewed-error"):
        assert f'id="{input_id}"' in response.text
    assert 'value="Invoice Reader"' in response.text  # what was typed is kept
    assert not list((register_dir / "systems").glob("*nvoice*"))

    cross_field = client.post("/systems/new", data={**NEW, "annex_iii_point": "4(a)"})
    assert cross_field.status_code == 422
    assert "annex_iii_point is set but use_area is &#39;none&#39;" in cross_field.text


def test_edit_gives_a_small_diff_and_a_valid_file(client: TestClient, register_dir: Path) -> None:
    path = register_dir / "systems" / "cv-screening.yaml"
    before = path.read_text(encoding="utf-8")
    system, _ = load_system_file(path)
    assert system is not None
    form = client.get("/systems/cv-screening/edit")
    assert 'value="cv-screening" readonly' in form.text and "TalentSieve GmbH" in form.text

    data = {
        "id": "something-else",  # ignored: the id cannot change
        "name": system.name,
        "description": system.description,
        "status": "production",
        "owner": "Recruitment lead",
        "business_purpose": system.business_purpose,
        "role": "deployer",
        "source": "vendor_product",
        "vendor": "TalentSieve GmbH",
        "hosting_region": "EU (Dublin)",
        "data_categories": ["personal"],
        "affected_people": ["public"],
        "use_area": "employment",
        "annex_iii_point": "4(a)",
        "annex_iii_exemption": "none",
        "profiling": "true",
        "prohibited_practice": "none",
        "human_oversight.level": "approval",
        "human_oversight.description": system.human_oversight.description or "",
        "last_reviewed": "2026-09-02",
    }
    response = client.post("/systems/cv-screening/edit", data=data)
    assert response.status_code == 200 and "Saved" in response.text
    after = path.read_text(encoding="utf-8")
    changed = [(a, b) for a, b in zip(before.splitlines(), after.splitlines(), strict=True) if a != b]
    assert changed == [("owner: People team", "owner: Recruitment lead")]
    assert not (register_dir / "systems" / "something-else.yaml").exists()
    _validates(register_dir)

    invalid = client.post("/systems/cv-screening/edit", data={**data, "role": "owner"})
    assert invalid.status_code == 422 and 'id="in-role-error"' in invalid.text
    assert path.read_text(encoding="utf-8") == after


def test_preview_classifies_without_saving(client: TestClient, register_dir: Path) -> None:
    files = sorted((register_dir / "systems").iterdir())
    partial = {
        "role": "provider",
        "status": "pilot",
        "source": "in_house",
        "use_area": "none",
        "human_oversight.level": "none",
        "interacts_with_people": "true",
    }
    preview = client.post("/preview", data=partial)
    assert preview.status_code == 200
    assert "Article 50(1)" in preview.text and "transparency" in preview.text
    incomplete = client.post("/preview", data={"role": "provider"})
    assert "appears here once" in incomplete.text and "status" in incomplete.text
    assert sorted((register_dir / "systems").iterdir()) == files


def test_cross_site_posts_are_refused(client: TestClient, register_dir: Path) -> None:
    response = client.post("/systems/new", data=NEW, headers={"Origin": "https://evil.example"})
    assert response.status_code == 403
    assert not (register_dir / "systems" / "invoice-reader.yaml").exists()
    same = client.post("/systems/new", data=NEW, headers={"Origin": "http://testserver"})
    assert same.status_code == 200


def test_invalid_files_are_reported_on_the_list(client: TestClient, register_dir: Path) -> None:
    (register_dir / "systems" / "broken.yaml").write_text("id: broken\n", encoding="utf-8")
    page = client.get("/")
    assert page.status_code == 200 and "problem(s) in the register files" in page.text
    assert len(load_register(register_dir).systems) == 8


def test_there_is_no_delete_route(client: TestClient) -> None:
    assert client.delete("/systems/cv-screening").status_code == 405
    assert client.post("/systems/cv-screening/delete").status_code in (404, 405)
