"""Shortlist export: a CSV a hiring manager can open in Excel or Google Sheets."""

import csv
import io

from app.models import Criterion, ScreenedCandidate

VERDICT_TEXT = {"met": "Met", "partial": "Partial", "not_evidenced": "No evidence"}


def _criterion_label(c: Criterion) -> str:
    d = c.description
    if c.kind == "experience":
        return "Experience fit"
    if c.kind == "location":
        return "Location fit"
    skill = d.split(" with ")[-1]
    return f"{skill} (nice to have)" if c.kind == "nice_to_have" else skill


def _safe(value) -> str:
    """Neutralise spreadsheet formula injection (cells starting with = + - @)."""
    text = "" if value is None else str(value)
    return "'" + text if text[:1] in ("=", "+", "-", "@") else text


def shortlist_csv(results: list[ScreenedCandidate], criteria: list[Criterion]) -> str:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow([
        "Rank", "Name", "Score", "Current title", "Current company", "Location", "Years of experience",
        "Profile URL", "Claims verified", "Claims total",
        *[_criterion_label(c) for c in criteria],
        "Verified strengths", "Questions for first call", "Removed by fact-check", "Summary",
    ])
    ranked = sorted(results, key=lambda r: r.score, reverse=True)
    for i, r in enumerate(ranked, 1):
        c = r.candidate
        now = c.current_roles[0] if c.current_roles else None
        verdicts = {a.criterion_id: a.verdict for a in r.assessments}
        w.writerow([_safe(v) for v in [
            i, c.name, r.score, now.title if now else "", now.company if now else "", c.location,
            c.years_of_experience, c.linkedin_url, r.claims_supported, r.claims_total,
            *[VERDICT_TEXT.get(verdicts.get(cr.id, ""), "") for cr in criteria],
            "; ".join(s.text for s in r.strengths), "; ".join(r.concerns),
            "; ".join(r.removed_claims), r.error or r.summary,
        ]])
    return buf.getvalue()
