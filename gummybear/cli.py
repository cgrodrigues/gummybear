# Copyright 2026 Carlos Rodrigues
# SPDX-License-Identifier: Apache-2.0
"""Command line interface."""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
from typing import Annotated, Any

import typer
from pydantic import ValidationError
from rich.console import Console
from rich.markup import escape
from rich.table import Table

from gummybear import __version__
from gummybear.drift import BomError, find_drift, read_bom
from gummybear.forms import FormField, form_fields
from gummybear.models import System, Tier
from gummybear.questionnaire import (
    QuestionnaireError,
    answer_questionnaire,
    load_questionnaire,
    render_csv,
    render_markdown,
)
from gummybear.register import (
    CONFIG_FILE,
    SYSTEMS_DIR,
    Register,
    RegisterError,
    issues_from,
    load_register,
    save_system,
    system_path,
)
from gummybear.report.render import write_report
from gummybear.rules.engine import (
    INDICATIVE,
    LEGAL_REVIEW,
    TIER_ORDER,
    RulePackError,
    classify,
    explain_lines,
    load_packs,
)

app = typer.Typer(
    help="Your AI register, in git, with every classification traceable to an article.",
    no_args_is_help=True,
    add_completion=False,
)
console = Console()
errors = Console(stderr=True)

PathOption = Annotated[
    Path, typer.Option("--path", "-p", help="The register folder.", show_default=True)
]
DEFAULT_PATH = Path("ai-register")

TIER_STYLE = {
    Tier.PROHIBITED: "bold red",
    Tier.HIGH: "bold yellow",
    Tier.TRANSPARENCY: "bold blue",
    Tier.MINIMAL: "green",
}

EXAMPLE_CONFIG = """\
# Configuration of this AI register. See https://github.com/cgrodrigues/gummybear
organisation: My organisation
# Rule packs used by `gummybear classify`. `eu_ai_act` ships with the tool.
rule_packs: [eu_ai_act]
# A system not reviewed within this period is listed in the report.
review_period_months: 12
"""

EXAMPLE_SYSTEM = """\
# One file per AI system. The file name is the id.
# Run `gummybear validate` after editing and `gummybear classify` to see the result.
id: example-chatbot
name: Example customer chatbot
description: Chat widget on the website that answers customer questions.
# planned, pilot, production or retired
status: pilot
# A person or a team. Leave it out if nobody owns the system yet.
owner: Customer Care team
business_purpose: Answer routine questions outside office hours.
# Your role under Article 3 of the EU AI Act: provider, deployer, importer or distributor.
# You are the provider if you built the system and run it under your own name.
role: provider
# in_house, vendor_product, saas_tool or open_source_model
source: in_house
vendor: Example AI vendor
model: example-model-1
hosting_region: EU
# Any of: personal, special_category, confidential, public
data_categories: [personal]
# Any of: employees, customers, public. Or just: none
affected_people: [customers]
# Choose an Annex III area only when the intended purpose is a use case listed
# there: biometrics, critical_infrastructure, education, employment,
# essential_services, law_enforcement, migration_border, justice_democracy.
use_area: none
# These three feed the transparency rules of Article 50.
interacts_with_people: true
generates_synthetic_content: true
emotion_or_biometric: false
human_oversight:
  # none, review or approval
  level: review
  description: Agents can read every conversation and take over.
# Package or model names as they appear in your code. Used by `gummybear drift`.
components:
  - example-sdk
last_reviewed: 2026-01-15
"""


def _fail(message: str, code: int = 1) -> typer.Exit:
    errors.print(f"[bold red]Error:[/bold red] {escape(message)}")
    return typer.Exit(code)


def _load(path: Path, strict: bool = True) -> Register:
    """Load the register. With ``strict`` any invalid file stops the command."""
    try:
        register = load_register(path)
    except RegisterError as exc:
        raise _fail(str(exc)) from exc
    if strict and register.issues:
        for issue in register.issues:
            errors.print(f"[red]{escape(str(issue))}[/red]")
        raise _fail("the register is not valid. Run `gummybear validate` for details.")
    return register


def _version(value: bool) -> None:
    if value:
        console.print(f"gummybear {__version__}")
        raise typer.Exit()


@app.callback()
def main(
    version: Annotated[
        bool, typer.Option("--version", callback=_version, is_eager=True, help="Show the version.")
    ] = False,
) -> None:
    """Your AI register, in git, with every classification traceable to an article."""


@app.command()
def init(path: PathOption = DEFAULT_PATH) -> None:
    """Create a register folder with a config file and one commented example."""
    if path.exists() and any(path.iterdir()):
        raise _fail(f"{path} already exists and is not empty. Nothing was changed.")
    (path / SYSTEMS_DIR).mkdir(parents=True, exist_ok=True)
    (path / CONFIG_FILE).write_text(EXAMPLE_CONFIG, encoding="utf-8")
    example = system_path(path, "example-chatbot")
    example.write_text(EXAMPLE_SYSTEM, encoding="utf-8")
    console.print(f"Created [bold]{path}[/bold] with {CONFIG_FILE} and {example.relative_to(path)}.")
    console.print(f"Next: edit the example, then run `gummybear classify --path {path}`.")


def _ask(field: FormField) -> Any:
    """Prompt for one field. Returns None when an optional field is left empty."""
    label = field.label + (f" ({field.help})" if field.help else "")
    if field.kind == "checkbox":
        return typer.confirm(label, default=bool(field.default))
    if field.kind in ("select", "multiselect"):
        console.print(f"[bold]{escape(field.label)}[/bold]")
        for choice in field.choices:
            console.print(f"  {escape(choice.label)}")
    if field.kind == "select":
        values = [c.value for c in field.choices]
        while True:
            answer = str(typer.prompt(label, default=field.default or values[0])).strip()
            if answer in values:
                return answer
            errors.print(f"Choose one of: {', '.join(values)}")
    if field.kind in ("multiselect", "lines"):
        answer = str(typer.prompt(f"{label}, comma separated", default="", show_default=False))
        return [part.strip() for part in answer.split(",") if part.strip()]
    hint = " (YYYY-MM-DD)" if field.kind == "date" else ""
    if field.required:
        return str(typer.prompt(label + hint)).strip()
    answer = str(typer.prompt(f"{label}{hint}, optional", default="", show_default=False)).strip()
    return answer or None


@app.command()
def add(path: PathOption = DEFAULT_PATH) -> None:
    """Add a system by answering prompts. Writes systems/<id>.yaml."""
    register = _load(path, strict=False)
    data: dict[str, Any] = {}
    for field in form_fields(System):
        value = _ask(field)
        if value is None:
            continue
        target = data
        *parents, last = field.name.split(".")
        for part in parents:
            target = target.setdefault(part, {})
        target[last] = value
    try:
        system = System.model_validate(data)
    except ValidationError as exc:
        for issue in issues_from(exc, Path("<input>")):
            errors.print(f"[red]{escape(issue.location)}: {escape(issue.message)}[/red]")
        raise _fail("the system is not valid. Nothing was written.") from exc
    target_path = system_path(register.root, system.id)
    if target_path.exists():
        raise _fail(f"{target_path} already exists. Nothing was written.")
    written = save_system(register.root, system)
    console.print(f"Wrote [bold]{written}[/bold]. Review it and commit it to git.")


@app.command()
def validate(path: PathOption = DEFAULT_PATH) -> None:
    """Validate every file of the register. Exit code 1 on any error."""
    register = _load(path, strict=False)
    try:
        load_packs(register.config.rule_packs, register.root)
    except RulePackError as exc:
        raise _fail(str(exc)) from exc
    if register.issues:
        for issue in register.issues:
            errors.print(f"[red]{escape(str(issue))}[/red]")
        raise _fail(f"{len(register.issues)} problem(s) found in {path}.")
    console.print(f"[green]OK[/green]: {len(register.systems)} system(s) in {path} are valid.")


@app.command("classify")
def classify_command(
    path: PathOption = DEFAULT_PATH,
    explain: Annotated[
        str | None, typer.Option("--explain", metavar="ID", help="Show every rule evaluated for one system.")
    ] = None,
    output_format: Annotated[str, typer.Option("--format", help="table or json.")] = "table",
) -> None:
    """Apply the rules and show tier, matched rule, article and obligations per system."""
    register = _load(path)
    try:
        packs = load_packs(register.config.rule_packs, register.root)
    except RulePackError as exc:
        raise _fail(str(exc)) from exc

    if explain is not None:
        system = register.get(explain)
        if system is None:
            raise _fail(f"no system with id '{explain}' in {path}.")
        for line in explain_lines(classify(system, packs)):
            console.print(line, markup=False, highlight=False, soft_wrap=True)
        return

    results = [(s, classify(s, packs)) for s in register.systems]
    results.sort(key=lambda pair: (TIER_ORDER.index(pair[1].tier), pair[0].id))
    if output_format == "json":
        payload = {
            "note": INDICATIVE,
            "rule_packs": [
                {"pack": p.pack, "verified_on": p.verified_on.isoformat(), "regulations": p.regulations}
                for p in packs
            ],
            "systems": [c.to_dict() for _, c in results],
        }
        typer.echo(json.dumps(payload, indent=2))
        return
    if output_format != "table":
        raise _fail("--format must be 'table' or 'json'.", code=2)

    table = Table(title=f"Indicative classification: {register.config.organisation}", show_lines=True)
    table.add_column("System", style="bold", overflow="fold")
    table.add_column("Tier", no_wrap=True)
    table.add_column("Article and obligations", overflow="fold", ratio=1)
    for system, result in results:
        top = [r for r in result.matched if r.rule.tier is result.tier]
        top_ids = {r.rule.id for r in top}
        lines = [f"[bold]{escape(r.article)}[/bold] [dim](rule {r.rule.id})[/dim]" for r in top]
        shown = [o for o in result.obligations if o.rule_id in top_ids]
        lines += [f"- {escape(o.text)} [dim]({escape(o.article)})[/dim]" for o in shown]
        if not top:
            lines.append("No rule matched.")
        others = len(result.obligations) - len(shown)
        if others:
            lines.append(f"[dim]+ {others} more from other matched rules: --explain {system.id}[/dim]")
        table.add_row(system.id, f"[{TIER_STYLE[result.tier]}]{result.tier.value}[/]", "\n".join(lines))
    console.print(table)
    verified = ", ".join(f"{p.title} verified on {p.verified_on.isoformat()}" for p in packs)
    console.print(f"{INDICATIVE} Rules: {verified}.")
    if any(c.needs_legal_review for _, c in results):
        console.print(f"[bold]Prohibited or high tier found.[/bold] {LEGAL_REVIEW}")


@app.command()
def report(
    path: PathOption = DEFAULT_PATH,
    out: Annotated[Path, typer.Option("--out", "-o", help="Output folder.")] = Path("out"),
) -> None:
    """Write the register as Markdown and as one self-contained HTML file."""
    register = _load(path)
    try:
        markdown_path, html_path = write_report(register, out, dt.date.today())
    except RulePackError as exc:
        raise _fail(str(exc)) from exc
    console.print(f"Wrote [bold]{markdown_path}[/bold] and [bold]{html_path}[/bold].")


@app.command()
def answer(
    questionnaire: Annotated[Path, typer.Argument(help="The questionnaire YAML file.")],
    path: PathOption = DEFAULT_PATH,
    out: Annotated[Path, typer.Option("--out", "-o", help="Output folder.")] = Path("out"),
    include_retired: Annotated[bool, typer.Option(help="Also answer for retired systems.")] = False,
) -> None:
    """Fill a questionnaire from the register. Unanswerable questions are listed as gaps."""
    register = _load(path)
    try:
        form = load_questionnaire(questionnaire)
        packs = load_packs(register.config.rule_packs, register.root)
    except (QuestionnaireError, RulePackError) as exc:
        raise _fail(str(exc)) from exc
    answers = answer_questionnaire(form, register.systems, packs, include_retired)
    out.mkdir(parents=True, exist_ok=True)
    markdown_path = out / f"{form.id}.answers.md"
    csv_path = out / f"{form.id}.answers.csv"
    markdown_path.write_text(render_markdown(form, answers, register.config.organisation), encoding="utf-8")
    csv_path.write_text(render_csv(form, answers), encoding="utf-8")
    gaps = sum(1 for a in answers if a.is_gap)
    console.print(f"Wrote [bold]{markdown_path}[/bold] and [bold]{csv_path}[/bold].")
    console.print(f"{len(answers) - gaps} answered, {gaps} gap(s). Gaps were not guessed.")


@app.command()
def drift(
    bom: Annotated[Path, typer.Argument(help="A CycloneDX JSON file, for example from an AI-BOM scanner.")],
    path: PathOption = DEFAULT_PATH,
    fail_on_drift: Annotated[
        bool, typer.Option("--fail-on-drift", help="Exit code 1 when an AI component is undeclared.")
    ] = False,
) -> None:
    """List the AI components of a CycloneDX file that no registered system declares."""
    register = _load(path)
    try:
        components = read_bom(bom)
    except BomError as exc:
        raise _fail(str(exc)) from exc
    result = find_drift(components, register.systems)
    console.print(
        f"{len(components)} component(s) in {bom}, {len(result.ai_components)} recognised as AI, "
        f"{len(result.undeclared)} undeclared."
    )
    if result.undeclared:
        table = Table(title="AI components that no system declares")
        for column in ("Component", "Version", "Type", "Package URL"):
            table.add_column(column, overflow="fold")
        for component in result.undeclared:
            table.add_row(component.name, component.version or "-", component.type, component.purl or "-")
        console.print(table)
        console.print("Add each one to the `components` of a system, or register a new system for it.")
    else:
        console.print("[green]No drift.[/green] Every AI component is declared by a system.")
    if result.systems_outside_bom:
        names = ", ".join(s.id for s in result.systems_outside_bom)
        console.print(f"For information, systems with no component in this file: {escape(names)}.")
    if result.has_drift and fail_on_drift:
        raise typer.Exit(1)


@app.command()
def serve(
    path: PathOption = DEFAULT_PATH,
    host: Annotated[str, typer.Option(help="Address to bind to.")] = "127.0.0.1",
    port: Annotated[int, typer.Option(help="Port to listen on.")] = 8000,
) -> None:
    """Start the local web interface to browse, create and edit systems."""
    try:
        import uvicorn

        from gummybear.web.app import create_app
    except ImportError as exc:
        errors.print("The web interface needs the optional `serve` extra. Install it with:")
        errors.print('  pipx install "gummybear[serve]"', markup=False)
        errors.print('  or: uv tool install "gummybear[serve]"', markup=False)
        raise typer.Exit(1) from exc
    _load(path, strict=False)
    if host not in ("127.0.0.1", "localhost", "::1"):
        errors.print(
            f"[bold red]Warning:[/bold red] binding to {escape(host)}. The interface has no login and "
            "no access control. Anyone who can reach this address can read and change the register."
        )
    console.print(f"Serving {path} at http://{host}:{port} (Ctrl+C to stop). Git is not touched.")
    uvicorn.run(create_app(path), host=host, port=port, log_level="warning")


if __name__ == "__main__":  # pragma: no cover
    app()
