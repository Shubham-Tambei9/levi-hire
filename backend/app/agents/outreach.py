"""Outreach agent: drafts a personal first message. Drafts are never sent automatically."""

from app import llm
from app.config import get_settings
from app.models import OutreachDraft, RoleSpec, ScreenedCandidate

SYSTEM = """You write first-contact messages from a recruiter to a potential candidate. \
The message must:
- be under 120 words, warm and direct, in plain English;
- mention one or two specific, verified things about the candidate's work (use only the \
verified strengths given, nothing else);
- say what the role is, where, and why it might interest them;
- end with a low-pressure ask for a 15-minute call;
- contain no flattery, no invented details, no salary unless a band is given.
Return a short subject line and the body."""


def draft_outreach(spec: RoleSpec, sc: ScreenedCandidate) -> OutreachDraft:
    company_name = spec.company_name or "our client"
    first_name = sc.candidate.name.split()[0] if sc.candidate.name else "there"
    strengths = "\n".join(f"- {s.text}" for s in sc.strengths) or "- (none verified; keep it general)"
    user = (
        f"Candidate first name: {first_name}\n"
        f"Hiring company: {company_name}\n"
        f"Role: {spec.title}\n{spec.summary}\n"
        f"Location: {', '.join(spec.cities) or spec.country or 'not specified'}"
        f"{' (remote OK)' if spec.remote_ok else ''}\n"
        f"Salary band: {spec.salary_band or 'not given'}\n\n"
        f"Verified strengths:\n{strengths}"
    )
    return llm.structured(
        OutreachDraft, model=get_settings().model_outreach, system=SYSTEM, user=user, effort="low"
    )
