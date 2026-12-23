# Copyright 2026 Carlos Rodrigues
# SPDX-License-Identifier: Apache-2.0
"""Local web interface for the register (``gummybear serve``).

Server-rendered pages over the same YAML files the CLI reads. There is no
database, no login and no git command. It is meant for ``127.0.0.1``.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import ValidationError

from gummybear.forms import FormField, form_fields, form_values, parse_submission
from gummybear.models import System
from gummybear.register import Register, load_register, save_system, system_path, to_yaml_data
from gummybear.report.render import (
    SystemView,
    build_views,
    environment,
    field_views,
    filter_options,
    summarise,
)
from gummybear.rules.engine import classify, explain_lines, load_packs

HERE = Path(__file__).parent
FILTER_KEYS = ("tier", "owner", "status", "source")
FORM_ERROR = "__form__"


def _filtered(views: Sequence[SystemView], params: Mapping[str, str]) -> list[SystemView]:
    text = params.get("q", "").strip().lower()
    wanted = {key: params.get(key, "") for key in FILTER_KEYS}

    def keep(view: SystemView) -> bool:
        actual = {
            "tier": view.tier,
            "owner": view.system.owner or "(none)",
            "status": view.system.status.value,
            "source": view.system.source.value,
        }
        if text and text not in f"{view.system.name} {view.system.id}".lower():
            return False
        return all(not value or actual[key] == value for key, value in wanted.items())

    return [v for v in views if keep(v)]


def _errors(exc: ValidationError) -> dict[str, str]:
    """Message per input name. Errors that belong to no input go under FORM_ERROR."""
    found: dict[str, str] = {}
    for error in exc.errors():
        name = ".".join(str(part) for part in error["loc"] if not isinstance(part, int)) or FORM_ERROR
        message = error["msg"].removeprefix("Value error, ")
        found[name] = f"{found[name]} {message}" if name in found else message
    return found


def create_app(root: Path, today: Callable[[], dt.date] = dt.date.today) -> FastAPI:
    """Build the application for one register folder."""
    app = FastAPI(title="gummybear", docs_url=None, redoc_url=None, openapi_url=None)
    app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")
    env = environment(HERE / "templates")
    fields: list[FormField] = form_fields(System)

    def page(name: str, status_code: int = 200, **context: Any) -> HTMLResponse:
        return HTMLResponse(env.get_template(name).render(**context), status_code=status_code)

    def current() -> tuple[Register, list[SystemView]]:
        register = load_register(root)
        packs = load_packs(register.config.rule_packs, register.root)
        views = build_views(register.systems, packs, today(), register.config.review_period_months)
        return register, views

    def find(system_id: str) -> tuple[Register, SystemView]:
        register, views = current()
        view = next((v for v in views if v.system.id == system_id), None)
        if view is None:
            raise HTTPException(status_code=404, detail=f"No system with id '{system_id}'.")
        return register, view

    async def submitted(request: Request) -> dict[str, Any]:
        form = await request.form()
        single = {key: value for key, value in form.items() if isinstance(value, str)}
        multi = {key: [v for v in form.getlist(key) if isinstance(v, str)] for key in form}
        return parse_submission(fields, single, multi)

    def form_page(
        *, data: Mapping[str, Any], errors: Mapping[str, str], editing: str | None, status_code: int = 200
    ) -> HTMLResponse:
        register = load_register(root)
        return page(
            "form.html",
            status_code=status_code,
            organisation=register.config.organisation,
            fields=fields,
            values=form_values(fields, data),
            errors=errors,
            form_error=errors.get(FORM_ERROR),
            editing=editing,
        )

    @app.middleware("http")
    async def same_origin_only(request: Request, call_next: Any) -> Response:
        """Refuse form posts that come from another website."""
        origin = request.headers.get("origin")
        if request.method == "POST" and origin and urlsplit(origin).netloc != request.headers.get("host"):
            return Response("Cross-site request refused.", status_code=403)
        response: Response = await call_next(request)
        return response

    @app.get("/", response_class=HTMLResponse)
    def list_systems(request: Request) -> HTMLResponse:
        register, views = current()
        params = dict(request.query_params)
        shown = _filtered(views, params)
        if request.headers.get("hx-request"):
            return page("_table.html", views=shown)
        return page(
            "list.html",
            organisation=register.config.organisation,
            views=shown,
            summary=summarise(views),
            filters=filter_options(views),
            selected=params,
            issues=register.issues,
            review_period_months=register.config.review_period_months,
        )

    @app.get("/systems/new", response_class=HTMLResponse)
    def new_form() -> HTMLResponse:
        return form_page(data={}, errors={}, editing=None)

    @app.post("/systems/new", response_class=HTMLResponse)
    async def create(request: Request) -> Response:
        data = await submitted(request)
        try:
            system = System.model_validate(data)
        except ValidationError as exc:
            return form_page(data=data, errors=_errors(exc), editing=None, status_code=422)
        if system_path(root, system.id).exists():
            taken = {"id": f"A system with id '{system.id}' already exists."}
            return form_page(data=data, errors=taken, editing=None, status_code=422)
        save_system(root, system)
        return RedirectResponse(f"/systems/{system.id}?saved=1", status_code=303)

    @app.get("/systems/{system_id}", response_class=HTMLResponse)
    def detail(system_id: str, saved: int = 0) -> HTMLResponse:
        register, view = find(system_id)
        return page(
            "detail.html",
            organisation=register.config.organisation,
            view=view,
            trace="\n".join(explain_lines(view.classification)),
            file_path=system_path(root, system_id),
            saved=bool(saved),
        )

    @app.get("/systems/{system_id}/edit", response_class=HTMLResponse)
    def edit_form(system_id: str) -> HTMLResponse:
        _, view = find(system_id)
        return form_page(data=to_yaml_data(view.system), errors={}, editing=system_id)

    @app.post("/systems/{system_id}/edit", response_class=HTMLResponse)
    async def update(system_id: str, request: Request) -> Response:
        find(system_id)
        data = await submitted(request)
        data["id"] = system_id  # the id is the file name and cannot change here
        try:
            system = System.model_validate(data)
        except ValidationError as exc:
            return form_page(data=data, errors=_errors(exc), editing=system_id, status_code=422)
        save_system(root, system)
        return RedirectResponse(f"/systems/{system.id}?saved=1", status_code=303)

    @app.post("/preview", response_class=HTMLResponse)
    async def preview(request: Request) -> HTMLResponse:
        """Classification of the form as it stands, without saving anything."""
        data = await submitted(request)
        for form_field in fields:
            if form_field.kind in ("text", "textarea") and form_field.required:
                data.setdefault(form_field.name, "preview")
        try:
            system = System.model_validate(data)
        except ValidationError as exc:
            return page("_preview.html", view=None, errors=_errors(exc), trace="")
        register = load_register(root)
        classification = classify(system, load_packs(register.config.rule_packs, register.root))
        view = SystemView(system, classification, False, field_views(system))
        return page("_preview.html", view=view, errors={}, trace="\n".join(explain_lines(classification)))

    return app
