"""Orchestrator: intake -> sourcing -> (research -> screening -> fact-check) per candidate -> outreach.

Each step logs an event to the store, which the UI streams live. Per-candidate work runs
in parallel, and a failure on one candidate (or one evidence source) never sinks the run.
"""

import logging
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from typing import Protocol

from app.agents import factcheck, intake, outreach, research, screening
from app.models import (
    Candidate,
    Criterion,
    OutreachRecord,
    RoleSpec,
    ScreenedCandidate,
    SearchResult,
)
from app.store import Store

log = logging.getLogger(__name__)


class Sourcer(Protocol):
    def search(self, spec: RoleSpec, *, limit: int = 25, refresh: bool = False) -> SearchResult: ...


@dataclass
class Services:
    store: Store
    sourcer: Sourcer
    github: object | None = None   # GitHubClient
    olostep: object | None = None  # OlostepClient
    max_workers: int = 4


@dataclass
class RunOptions:
    limit: int = 10
    outreach_top_n: int = 3
    outreach_min_score: float = 50.0


def process_candidate(spec: RoleSpec, criteria: list[Criterion], c: Candidate, svc: Services) -> ScreenedCandidate:
    evidence, warnings = research.gather_evidence(c, github=svc.github, olostep=svc.olostep)
    raw = screening.screen(spec, criteria, evidence)
    cited = screening.enforce_citations(raw, criteria, evidence)
    verified, total, supported, removed = factcheck.fact_check(cited, criteria, evidence)
    return ScreenedCandidate(
        candidate=c,
        evidence=evidence,
        assessments=verified.assessments,
        strengths=verified.strengths,
        concerns=verified.concerns + [f"(data) {w}" for w in warnings],
        summary=verified.summary,
        score=screening.compute_score(criteria, verified.assessments),
        claims_total=total,
        claims_supported=supported,
        removed_claims=removed,
    )


def run_pipeline(run_id: str, svc: Services, *, brief: str | None = None,
                 spec: RoleSpec | None = None, opts: RunOptions | None = None) -> None:
    opts = opts or RunOptions()
    store = svc.store
    emit = lambda t, **d: store.add_event(run_id, t, d)  # noqa: E731

    try:
        store.update_run(run_id, status="running")

        # 1. Intake
        if spec is None:
            if not brief:
                raise ValueError("Provide a brief or a spec.")
            emit("stage", stage="intake", status="started")
            spec = intake.extract_role_spec(brief)
            emit("stage", stage="intake", status="done", spec=spec.model_dump())
        store.update_run(run_id, spec=spec)

        # 2. Sourcing
        emit("stage", stage="sourcing", status="started")
        found = svc.sourcer.search(spec, limit=opts.limit)
        emit("stage", stage="sourcing", status="done", count=len(found.candidates),
             total_matches=found.total_count, credits_used=found.credits_used, from_cache=found.from_cache)

        criteria = screening.build_criteria(spec)
        emit("criteria", criteria=[c.model_dump() for c in criteria])

        # 3-5. Research, screening, fact-check, in parallel per candidate
        emit("stage", stage="screening", status="started", count=len(found.candidates))
        screened: list[ScreenedCandidate] = []
        with ThreadPoolExecutor(max_workers=svc.max_workers) as pool:
            futures = {pool.submit(process_candidate, spec, criteria, c, svc): c for c in found.candidates}
            for fut in as_completed(futures):
                c = futures[fut]
                try:
                    sc = fut.result()
                except Exception as e:  # keep going; record the failure
                    log.exception("Candidate %s failed", c.source_id)
                    sc = ScreenedCandidate(
                        candidate=c, evidence=[], assessments=[], strengths=[], concerns=[],
                        summary="Screening failed for this candidate.", score=0.0,
                        claims_total=0, claims_supported=0, error=f"{type(e).__name__}: {e}",
                    )
                store.save_result(run_id, sc)
                screened.append(sc)
                emit("candidate", candidate_id=c.source_id, name=c.name, score=sc.score,
                     claims_total=sc.claims_total, claims_supported=sc.claims_supported, error=sc.error)
        emit("stage", stage="screening", status="done")

        # 6. Outreach drafts for the best candidates, all waiting for human approval
        ranked = sorted((s for s in screened if not s.error), key=lambda s: s.score, reverse=True)
        top = [s for s in ranked if s.score >= opts.outreach_min_score][: opts.outreach_top_n]
        emit("stage", stage="outreach", status="started", count=len(top))
        for sc in top:
            try:
                draft = outreach.draft_outreach(spec, sc)
            except Exception as e:
                emit("outreach_failed", candidate_id=sc.candidate.source_id, error=str(e))
                continue
            rec = OutreachRecord(
                id=uuid.uuid4().hex[:12], run_id=run_id, candidate_id=sc.candidate.source_id,
                candidate_name=sc.candidate.name, subject=draft.subject, body=draft.body,
                status="pending_approval",
            )
            store.save_outreach(rec)
            emit("outreach_drafted", outreach_id=rec.id, candidate_id=rec.candidate_id, name=rec.candidate_name)
        emit("stage", stage="outreach", status="done")

        store.update_run(run_id, status="done")
        emit("done")
    except Exception as e:
        log.exception("Run %s failed", run_id)
        store.update_run(run_id, status="failed", error=f"{type(e).__name__}: {e}")
        emit("error", message=f"{type(e).__name__}: {e}")
