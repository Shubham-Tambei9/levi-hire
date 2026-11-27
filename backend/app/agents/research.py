"""Research agent: collects evidence about a candidate from verifiable sources.

Evidence is the only thing screening may cite, so every item records where it came
from. Identity details (name, photo, gender markers) are deliberately left out of the
evidence text so screening is blind to them; see evals/bias for the test.
"""

import logging

from app.clients.github import GitHubClient
from app.clients.olostep import OlostepClient
from app.models import Candidate, Evidence

log = logging.getLogger(__name__)

# Long pages are cut to keep prompts focused; the cut is marked so the model knows.
MAX_EVIDENCE_CHARS = 6000


def _clip(text: str) -> str:
    if len(text) <= MAX_EVIDENCE_CHARS:
        return text
    return text[:MAX_EVIDENCE_CHARS] + "\n[...truncated for length...]"


def profile_evidence(c: Candidate) -> Evidence:
    """The data provider's profile, written without the candidate's name."""
    lines = []
    if c.headline:
        lines.append(f"Headline: {c.headline}")
    if c.location:
        lines.append(f"Location: {c.location}")
    if c.years_of_experience is not None:
        lines.append(f"Total years of experience: {c.years_of_experience}")
    for label, roles in (("Current role", c.current_roles), ("Past role", c.past_roles)):
        for r in roles:
            dates = " - ".join(d for d in (r.start_date, r.end_date) if d)
            lines.append(f"{label}: {r.title or '?'} at {r.company or '?'}" + (f" ({dates})" if dates else ""))
    for s in c.education:
        lines.append("Education: " + ", ".join(p for p in (s.degree, s.field_of_study, s.school) if p))
    if c.skills:
        lines.append("Listed skills: " + ", ".join(c.skills))
    return Evidence(
        id="E1",
        source="crustdata_profile",
        url=c.linkedin_url,
        title="Professional profile (via Crustdata)",
        text="\n".join(lines) or "(empty profile)",
    )


def github_evidence(data: dict, eid: str) -> Evidence:
    p = data.get("profile") or {}
    lines = []
    if p.get("bio"):
        lines.append(f"Bio: {p['bio']}")
    lines.append(f"Public repos: {p.get('public_repos', '?')}, followers: {p.get('followers', '?')}, "
                 f"account created: {(p.get('created_at') or '?')[:10]}")
    for r in data.get("repos", [])[:15]:
        desc = f" - {r['description']}" if r.get("description") else ""
        lines.append(
            f"Repo {r['name']} [{r.get('language') or 'n/a'}, {r.get('stargazers_count', 0)} stars, "
            f"last push {(r.get('pushed_at') or '?')[:10]}]{desc}"
        )
    return Evidence(
        id=eid,
        source="github",
        url=p.get("html_url"),
        title="GitHub profile and repositories",
        text=_clip("\n".join(lines)),
    )


def gather_evidence(
    c: Candidate,
    *,
    github: GitHubClient | None,
    olostep: OlostepClient | None,
) -> tuple[list[Evidence], list[str]]:
    """Return (evidence, warnings). Source failures become warnings, never crashes."""
    evidence = [profile_evidence(c)]
    warnings: list[str] = []

    if c.github_login and github:
        try:
            evidence.append(github_evidence(github.user_with_repos(c.github_login), f"E{len(evidence) + 1}"))
        except Exception as e:  # network, 404, rate limit: degrade gracefully
            warnings.append(f"GitHub lookup failed for {c.github_login}: {e}")

    if c.website_url and olostep:
        try:
            md = olostep.scrape_markdown(c.website_url)
            if md.strip():
                evidence.append(Evidence(
                    id=f"E{len(evidence) + 1}", source="website", url=c.website_url,
                    title="Personal website / portfolio (via Olostep)", text=_clip(md),
                ))
        except Exception as e:
            warnings.append(f"Website scrape failed for {c.website_url}: {e}")

    for w in warnings:
        log.warning(w)
    return evidence, warnings
