"""FastAPI entrypoint. Run with: uv run uvicorn app.main:app --reload --port 8000"""

import asyncio
import json
import re
import threading
from functools import lru_cache

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel, EmailStr, model_validator

from app.agents.intake import extract_role_spec
from app.agents.screening import build_criteria
from app.export import shortlist_csv
from app.cache import ApiCache
from app.clients.crustdata import CrustdataClient, CrustdataError
from app.clients.github import GitHubClient
from app.clients.n8n import N8nNotConfigured, send_approved_outreach
from app.clients.olostep import OlostepClient
from app.config import BACKEND_DIR, get_settings
from app.llm import LLMIncomplete, LLMRefusal
from app.models import Criterion, OutreachRecord, RoleSpec, SearchResult
from app.pipeline import RunOptions, Services, run_pipeline
from app.store import Store

app = FastAPI(title="Levi Hire", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],  # the Next.js app
    allow_methods=["*"],
    allow_headers=["*"],
)


@lru_cache
def get_cache() -> ApiCache:
    return ApiCache(get_settings().db_path)


@lru_cache
def get_store() -> Store:
    return Store(get_settings().db_path)


def build_services() -> Services:
    s = get_settings()
    cache = get_cache()
    if s.demo_sourcer:
        from app.demo import DemoGitHub, DemoSourcer

        return Services(store=get_store(), sourcer=DemoSourcer(), github=DemoGitHub(), olostep=None)
    return Services(
        store=get_store(),
        sourcer=CrustdataClient(s, cache),
        github=GitHubClient(s, cache),
        olostep=OlostepClient(s, cache) if s.olostep_api_key else None,
    )


# ---------------------------------------------------------------- health

@app.get("/health")
def health() -> dict:
    s = get_settings()
    return {
        "status": "ok",
        "configured": {
            "anthropic": bool(s.anthropic_api_key),
            "crustdata": bool(s.crustdata_api_key),
            "olostep": bool(s.olostep_api_key),
            "n8n": bool(s.n8n_outreach_webhook_url),
        },
        "demo": {"sourcing": s.demo_sourcer, "agents": s.demo_llm},
        "models": {"screening": s.model_screening, "factcheck": s.model_factcheck},
        # Which AI runs the agents, for the UI badge: claude / gemini / groq / ... / rule-based
        "llm": {
            "provider": s.llm_provider or "rule-based",
            "name": "Claude" if s.llm_provider == "anthropic"
            else (s.llm_model if s.llm_provider else "Rule-based stand-ins"),
        },
        "allowed_recipients": sorted(s.allowed_recipients),
    }


@app.get("/api/evals/latest")
def latest_eval() -> dict:
    """Most recent eval run written by `python -m evals.run_evals`."""
    results = BACKEND_DIR / "evals" / "results"
    files = sorted(results.glob("eval-*.json")) if results.exists() else []
    if not files:
        return {"available": False}
    return {"available": True, "file": files[-1].name, **json.loads(files[-1].read_text(encoding="utf-8"))}


# ---------------------------------------------------------------- single steps

class BriefIn(BaseModel):
    brief: str


class SourceIn(BaseModel):
    spec: RoleSpec
    limit: int = 25


@app.post("/api/intake", response_model=RoleSpec)
def intake(body: BriefIn) -> RoleSpec:
    try:
        return extract_role_spec(body.brief)
    except (LLMRefusal, LLMIncomplete) as e:
        raise HTTPException(status_code=422, detail=str(e)) from e


@app.post("/api/source", response_model=SearchResult)
def source(body: SourceIn) -> SearchResult:
    try:
        client = CrustdataClient(get_settings(), get_cache())
        return client.search(body.spec, limit=body.limit)
    except CrustdataError as e:
        raise HTTPException(status_code=502, detail={"crustdata": e.body}) from e
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e)) from e


# ---------------------------------------------------------------- full runs

class RunIn(BaseModel):
    brief: str | None = None
    spec: RoleSpec | None = None
    limit: int = 10
    outreach_top_n: int = 3

    @model_validator(mode="after")
    def one_input(self):
        if not self.brief and not self.spec:
            raise ValueError("Provide 'brief' or 'spec'.")
        return self


@app.post("/api/runs")
def start_run(body: RunIn) -> dict:
    try:
        svc = build_services()
    except RuntimeError as e:  # a required API key is missing
        raise HTTPException(status_code=503, detail=str(e)) from e
    run_id = svc.store.create_run(body.brief, body.spec)
    threading.Thread(
        target=run_pipeline,
        args=(run_id, svc),
        kwargs={"brief": body.brief, "spec": body.spec,
                "opts": RunOptions(limit=body.limit, outreach_top_n=body.outreach_top_n)},
        daemon=True,
    ).start()
    return {"run_id": run_id}


@app.get("/api/runs")
def list_runs() -> list[dict]:
    return get_store().list_runs()


@app.delete("/api/runs/{run_id}")
def delete_run(run_id: str) -> dict:
    store = get_store()
    run = store.get_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Search not found")
    if run.get("status") in ("started", "running"):
        raise HTTPException(status_code=409, detail="This search is still running; delete it when it finishes")
    store.delete_run(run_id)
    return {"deleted": run_id}


def _criteria(run: dict) -> list[Criterion]:
    return build_criteria(RoleSpec.model_validate(run["spec"])) if run.get("spec") else []


def _run_or_404(run_id: str) -> dict:
    run = get_store().get_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")
    return run


@app.get("/api/runs/{run_id}")
def get_run(run_id: str) -> dict:
    store = get_store()
    run = _run_or_404(run_id)
    return {
        **run,
        "criteria": [c.model_dump() for c in _criteria(run)],
        "results": [r.model_dump() for r in store.results(run_id)],
        "outreach": [o.model_dump() for o in store.outreach_for_run(run_id)],
    }


@app.get("/api/runs/{run_id}/export.csv")
def export_csv(run_id: str) -> Response:
    run = _run_or_404(run_id)
    body = shortlist_csv(get_store().results(run_id), _criteria(run))
    title = (run.get("spec") or {}).get("title", "shortlist")
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-") or "shortlist"
    return Response(
        content="﻿" + body,  # BOM so Excel reads UTF-8 names correctly
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="levihire-{slug}-{run_id}.csv"'},
    )


@app.post("/api/runs/{run_id}/share")
def share_run(run_id: str) -> dict:
    _run_or_404(run_id)
    return {"token": get_store().share_token(run_id)}


@app.get("/api/share/{token}")
def shared_report(token: str) -> dict:
    """Read-only shortlist for the hiring manager. Outreach drafts are never included."""
    store = get_store()
    run_id = store.run_for_token(token)
    if run_id is None:
        raise HTTPException(status_code=404, detail="This share link is invalid or has been removed.")
    run = _run_or_404(run_id)
    return {
        "id": run["id"],
        "created_at": run["created_at"],
        "status": run["status"],
        "spec": run["spec"],
        "criteria": [c.model_dump() for c in _criteria(run)],
        "results": [r.model_dump() for r in store.results(run_id)],
    }


@app.get("/api/runs/{run_id}/events")
async def run_events(run_id: str, after: int = 0) -> StreamingResponse:
    """Server-sent events: every pipeline step as it happens, for the live UI."""
    store = get_store()
    if store.get_run(run_id) is None:
        raise HTTPException(status_code=404, detail="Run not found")

    async def stream():
        seq = after
        while True:
            for ev in store.events_after(run_id, seq):
                seq = ev["seq"]
                yield f"id: {seq}\nevent: {ev['type']}\ndata: {json.dumps(ev['data'], ensure_ascii=False)}\n\n"
                if ev["type"] in ("done", "error"):
                    return
            await asyncio.sleep(0.5)

    return StreamingResponse(stream(), media_type="text/event-stream")


# ---------------------------------------------------------------- approvals

class EditIn(BaseModel):
    subject: str
    body: str


class ApproveIn(BaseModel):
    to_email: EmailStr
    approved_by: str


def _pending(outreach_id: str) -> OutreachRecord:
    rec = get_store().get_outreach(outreach_id)
    if rec is None:
        raise HTTPException(status_code=404, detail="Outreach draft not found")
    if rec.status != "pending_approval":
        raise HTTPException(status_code=409, detail=f"Draft is already {rec.status}")
    return rec


@app.patch("/api/outreach/{outreach_id}", response_model=OutreachRecord)
def edit_outreach(outreach_id: str, body: EditIn) -> OutreachRecord:
    rec = _pending(outreach_id).model_copy(update={"subject": body.subject, "body": body.body})
    get_store().save_outreach(rec)
    return rec


@app.post("/api/outreach/{outreach_id}/reject", response_model=OutreachRecord)
def reject_outreach(outreach_id: str) -> OutreachRecord:
    rec = _pending(outreach_id).model_copy(update={"status": "rejected"})
    get_store().save_outreach(rec)
    return rec


@app.post("/api/outreach/{outreach_id}/approve", response_model=OutreachRecord)
def approve_outreach(outreach_id: str, body: ApproveIn) -> OutreachRecord:
    settings = get_settings()
    rec = _pending(outreach_id)
    if body.to_email.lower() not in settings.allowed_recipients:
        raise HTTPException(
            status_code=403,
            detail="Recipient is not in OUTREACH_ALLOWED_RECIPIENTS (test inboxes only during the hackathon).",
        )
    store = get_store()
    try:
        send_approved_outreach(settings.n8n_outreach_webhook_url, rec,
                               to_email=body.to_email, approved_by=body.approved_by)
        rec = rec.model_copy(update={"status": "sent", "note": f"Approved by {body.approved_by}; sent via n8n"})
    except N8nNotConfigured:
        rec = rec.model_copy(update={"status": "approved", "note": "Approved; n8n not configured, not sent"})
    except Exception as e:
        rec = rec.model_copy(update={"status": "send_failed", "note": f"n8n error: {e}"})
    store.save_outreach(rec)
    return rec
