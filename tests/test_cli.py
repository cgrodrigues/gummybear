# Copyright 2026 Carlos Rodrigues
# SPDX-License-Identifier: Apache-2.0
from __future__ import annotations

import builtins
import json
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

from gummybear import __version__
from gummybear.cli import app
from gummybear.register import load_register

from .conftest import EXAMPLE, QUESTIONNAIRES

runner = CliRunner()
REG = ["--path", str(EXAMPLE)]


def run(*args: str, **kwargs: Any) -> Any:
    return runner.invoke(app, list(args), **kwargs)


def test_version() -> None:
    result = run("--version")
    assert result.exit_code == 0 and __version__ in result.output


def test_init_creates_a_valid_register_and_refuses_to_overwrite(tmp_path: Path) -> None:
    target = tmp_path / "ai-register"
    assert run("init", "--path", str(target)).exit_code == 0
    register = load_register(target)
    assert not register.issues and [s.id for s in register.systems] == ["example-chatbot"]
    assert "#" in (target / "systems" / "example-chatbot.yaml").read_text(encoding="utf-8")
    assert run("validate", "--path", str(target)).exit_code == 0
    assert run("classify", "--path", str(target)).exit_code == 0
    again = run("init", "--path", str(target))
    assert again.exit_code == 1 and "already exists" in again.output


def test_validate(register_dir: Path, tmp_path: Path) -> None:
    ok = run("validate", *REG)
    assert ok.exit_code == 0 and "8 system(s)" in ok.output
    (register_dir / "systems" / "broken.yaml").write_text("id: broken\nstatus: live\n", encoding="utf-8")
    bad = run("validate", "--path", str(register_dir))
    assert bad.exit_code == 1
    assert "broken.yaml [status]" in bad.output.replace("\n", "")
    missing = run("validate", "--path", str(tmp_path / "nowhere"))
    assert missing.exit_code == 1 and "gummybear init" in missing.output
    for command in (["classify"], ["report"], ["drift", str(EXAMPLE / "bom.cdx.json")]):
        assert run(*command, "--path", str(register_dir)).exit_code == 1


def test_validate_reports_a_missing_rule_pack(register_dir: Path) -> None:
    (register_dir / "gummybear.yaml").write_text("rule_packs: [nope]\n", encoding="utf-8")
    result = run("validate", "--path", str(register_dir))
    assert result.exit_code == 1 and "rule pack not found" in result.output
    assert run("classify", "--path", str(register_dir)).exit_code == 1


def test_classify_table() -> None:
    result = run("classify", *REG, env={"COLUMNS": "200"})
    assert result.exit_code == 0
    for text in (
        "cv-screening",
        "prohibited",
        "Article 6(2) and Annex III, point 4(a)",
        "Article 26(1)",
        "Indicative classification",
        "Get legal review",
        "verified on 2026-12-23",
    ):
        assert text in result.output


def test_classify_json() -> None:
    result = run("classify", *REG, "--format", "json")
    assert result.exit_code == 0
    payload = json.loads(result.output)
    tiers = {s["system_id"]: s["tier"] for s in payload["systems"]}
    assert tiers["cv-screening"] == "high" and tiers["fraud-scoring"] == "minimal"
    assert payload["systems"][0]["tier"] == "prohibited"
    rule = payload["systems"][1]["matched_rules"][0]
    assert rule["source_url"].endswith("#anx_III") and rule["applies_from"] == "2027-12-02"
    assert run("classify", *REG, "--format", "xml").exit_code == 2


def test_classify_explain() -> None:
    result = run("classify", *REG, "--explain", "fraud-scoring")
    assert result.exit_code == 0
    assert "[no match] high-annex-iii" in result.output
    assert "use_area not_equals none (value: none)" in result.output
    assert "Result: minimal" in result.output
    unknown = run("classify", *REG, "--explain", "nope")
    assert unknown.exit_code == 1 and "no system with id" in unknown.output


def test_report(tmp_path: Path) -> None:
    result = run("report", *REG, "--out", str(tmp_path))
    assert result.exit_code == 0
    assert (tmp_path / "register.md").is_file() and (tmp_path / "register.html").is_file()


def test_answer(tmp_path: Path) -> None:
    form = QUESTIONNAIRES / "customer-ai-due-diligence.yaml"
    result = run("answer", str(form), *REG, "--out", str(tmp_path))
    assert result.exit_code == 0 and "gap(s)" in result.output
    assert "## Gaps" in (tmp_path / "customer-ai-due-diligence.answers.md").read_text(encoding="utf-8")
    assert (tmp_path / "customer-ai-due-diligence.answers.csv").is_file()
    assert run("answer", str(tmp_path / "missing.yaml"), *REG).exit_code == 1


def test_drift(register_dir: Path, tmp_path: Path) -> None:
    bom = str(EXAMPLE / "bom.cdx.json")
    result = run("drift", bom, *REG, env={"COLUMNS": "200"})
    assert result.exit_code == 0
    assert "sentence-transformers" in result.output and "BAAI/bge-small-en-v1.5" in result.output
    assert run("drift", bom, *REG, "--fail-on-drift").exit_code == 1

    path = register_dir / "systems" / "code-assistant.yaml"
    path.write_text(
        path.read_text(encoding="utf-8")
        + "components:\n  - sentence-transformers\n  - baai/bge-small-en-v1.5\n",
        encoding="utf-8",
    )
    clean = run("drift", bom, "--path", str(register_dir), "--fail-on-drift")
    assert clean.exit_code == 0 and "No drift." in clean.output

    not_a_bom = tmp_path / "x.json"
    not_a_bom.write_text("{}", encoding="utf-8")
    assert run("drift", str(not_a_bom), *REG).exit_code == 1


ADD_INPUT = [
    "leave-planner",  # id
    "Leave planner",  # name
    "Suggests holiday rotas.",  # description
    "oops",  # status, rejected once
    "pilot",
    "",  # owner
    "Plan leave fairly.",  # business purpose
    "deployer",  # role
    "saas_tool",  # source
    "RotaCo",  # vendor
    "",  # model
    "",  # hosting region
    "personal",  # data categories
    "employees",  # affected people
    "none",  # use area
    "",  # annex III point
    "",  # exemption (default)
    "n",  # profiling
    "n",  # annex I
    "",  # prohibited practice (default)
    "n",
    "n",
    "n",
    "n",  # four Article 50 questions
    "review",  # oversight level
    "A manager checks the rota.",  # oversight description
    "",  # components
    "2026-12-20",  # last reviewed
]


def test_add_writes_a_valid_file(tmp_path: Path) -> None:
    target = tmp_path / "ai-register"
    run("init", "--path", str(target))
    result = run("add", "--path", str(target), input="\n".join(ADD_INPUT) + "\n")
    assert result.exit_code == 0, result.output
    assert "Choose one of" in result.output
    register = load_register(target)
    assert not register.issues
    system = register.get("leave-planner")
    assert system is not None and system.vendor == "RotaCo" and system.owner is None
    assert str(system.last_reviewed) == "2026-12-20"

    duplicate = run("add", "--path", str(target), input="\n".join(ADD_INPUT) + "\n")
    assert duplicate.exit_code == 1 and "already exists" in duplicate.output

    invalid = [*ADD_INPUT]
    invalid[0] = "Leave Planner"
    rejected = run("add", "--path", str(target), input="\n".join(invalid) + "\n")
    assert rejected.exit_code == 1 and "Nothing was written" in rejected.output


def test_serve_without_the_extra_prints_the_install_command(monkeypatch: pytest.MonkeyPatch) -> None:
    real_import = builtins.__import__

    def no_uvicorn(name: str, *args: Any, **kwargs: Any) -> Any:
        if name == "uvicorn":
            raise ImportError(name)
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", no_uvicorn)
    result = run("serve", *REG)
    assert result.exit_code == 1
    assert 'pipx install "gummybear[serve]"' in result.output


def test_serve_warns_when_not_bound_to_localhost(monkeypatch: pytest.MonkeyPatch) -> None:
    pytest.importorskip("uvicorn")
    calls: list[dict[str, Any]] = []
    monkeypatch.setattr("uvicorn.run", lambda app, **kwargs: calls.append(kwargs))
    local = run("serve", *REG)
    assert local.exit_code == 0 and "Warning" not in local.output
    assert calls[0]["host"] == "127.0.0.1"
    exposed = run("serve", *REG, "--host", "0.0.0.0", "--port", "9000")
    assert exposed.exit_code == 0 and "no access control" in exposed.output.replace("\n", " ")
    assert calls[1] == {"host": "0.0.0.0", "port": 9000, "log_level": "warning"}
