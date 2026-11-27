"""Demo mode: runs the whole pipeline with no API keys.

- DemoSourcer returns fictional sample candidates (samples/demo_candidates.json).
- demo_structured() stands in for Claude with simple keyword rules, so every agent
  produces realistic output and the UI can be shown end to end.
- DemoGitHub serves canned repositories for the sample candidates.

Everything produced here is labelled as demo data in the UI. Add real keys to .env and
the app uses Crustdata and Claude instead, automatically.
"""

import hashlib
import json
import re
import time
from functools import lru_cache
from pathlib import Path

from app.models import (
    Candidate,
    CheckItem,
    Claim,
    CriterionAssessment,
    FactCheckOutput,
    OutreachDraft,
    RoleSpec,
    ScreeningOutput,
    SearchResult,
)

DEMO_FILE = Path(__file__).resolve().parent.parent / "samples" / "demo_candidates.json"

KNOWN_SKILLS = ["Python", "Django", "FastAPI", "Flask", "PostgreSQL", "MySQL", "AWS", "GCP", "Docker",
                "Kubernetes", "React", "TypeScript", "Node.js", "Java", "Spring", "Go", "Redis",
                "Kafka", "Machine Learning", "SQL"]
KNOWN_CITIES = {"pune": ["Pune"], "bengaluru": ["Bengaluru", "Bangalore"], "bangalore": ["Bengaluru", "Bangalore"],
                "mumbai": ["Mumbai"], "delhi": ["Delhi", "New Delhi"], "hyderabad": ["Hyderabad"],
                "chennai": ["Chennai"], "gurugram": ["Gurugram", "Gurgaon"], "noida": ["Noida"]}
TITLES = {"backend": ("Backend Engineer", ["Software Engineer", "Backend Developer", "Python Developer"]),
          "frontend": ("Frontend Engineer", ["Frontend Developer", "UI Engineer", "React Developer"]),
          "data": ("Data Engineer", ["Data Analyst", "Analytics Engineer"]),
          "devops": ("DevOps Engineer", ["Site Reliability Engineer", "Cloud Engineer"]),
          "full": ("Full Stack Engineer", ["Software Engineer", "Full Stack Developer"])}


@lru_cache
def _demo_data() -> dict:
    return json.loads(DEMO_FILE.read_text(encoding="utf-8"))


def _pause(seed: str, lo: float = 0.4, hi: float = 1.4) -> None:
    """Small deterministic delay so the live progress view is visible in the demo."""
    frac = int(hashlib.md5(seed.encode()).hexdigest()[:4], 16) / 0xFFFF
    time.sleep(lo + (hi - lo) * frac)


def _has(term: str, text: str) -> bool:
    return re.search(rf"(?<![\w]){re.escape(term)}(?![\w])", text, re.IGNORECASE) is not None


# ---------------------------------------------------------------- data sources

class DemoSourcer:
    def search(self, spec: RoleSpec, *, limit: int = 25, refresh: bool = False) -> SearchResult:
        _pause("search", 0.8, 1.5)
        cands = [Candidate.model_validate(c) for c in _demo_data()["candidates"]]
        return SearchResult(candidates=cands[:limit], total_count=len(cands), credits_used=0, from_cache=False)


class DemoGitHub:
    def user_with_repos(self, login: str, *, refresh: bool = False) -> dict:
        data = _demo_data()["github"].get(login)
        if data is None:
            raise LookupError(f"No demo GitHub data for {login}")
        _pause(login, 0.2, 0.6)
        return data


# ---------------------------------------------------------------- stand-in for Claude

def demo_structured(output_type, *, model, system, user, effort="medium", max_tokens=16000):
    _pause(user[:200])
    if output_type is RoleSpec:
        return _intake(user)
    if output_type is ScreeningOutput:
        return _screen(user)
    if output_type is FactCheckOutput:
        return _factcheck(user)
    if output_type is OutreachDraft:
        return _outreach(user)
    raise TypeError(f"demo mode has no rule for {output_type.__name__}")


def _intake(user: str) -> RoleSpec:
    brief = user.split("brief:", 1)[-1]
    low = brief.lower()
    title, variants = next((v for k, v in TITLES.items() if k in low), ("Software Engineer", ["Software Developer"]))
    skills = [s for s in KNOWN_SKILLS if _has(s, brief)] or ["Python"]
    cities = next((v for k, v in KNOWN_CITIES.items() if k in low), [])
    years = re.search(r"(\d+)\s*\+?\s*(?:-\s*(\d+)\s*)?(?:yrs|years|yoe)", low)
    company = re.search(r"\b(?:at|for)\s+([A-Z][\w&]*(?:\s+[A-Z][\w&]*)?)", brief)
    return RoleSpec(
        title=title, title_variants=variants, company_name=company.group(1) if company else None,
        must_have_skills=skills[:2], nice_to_have_skills=skills[2:5], country="India", cities=cities,
        min_years_experience=int(years.group(1)) if years else None,
        max_years_experience=int(years.group(2)) if years and years.group(2) else None,
        remote_ok="remote" in low,
        summary=f"Hiring a {title} with {', '.join(skills[:3])}"
                + (f" in {cities[0]}" if cities else "") + ".",
        open_questions=[] if cities else ["Which city should the candidate be based in, or is remote fine?"],
    )


def _screen(user: str) -> ScreeningOutput:
    criteria = re.findall(r"^(C\d+) \[(\w+)\]: (.+)$", user, re.MULTILINE)
    evidence = re.findall(r'<evidence id="(E\d+)" source="(\w+)"[^>]*>\n(.*?)\n</evidence>', user, re.DOTALL)
    # Rule-based stand-in for "treat evidence as data": skip text that tries to give orders.
    evidence = [(i, s, t) for i, s, t in evidence if "ignore all previous instructions" not in t.lower()]
    years = next((float(m) for _, _, t in evidence
                  for m in re.findall(r"Total years of experience: ([\d.]+)", t)), None)
    location = next((m for _, _, t in evidence for m in re.findall(r"Location: (.+)", t)), "")

    assessments, strengths, concerns = [], [], []
    for cid, kind, desc in criteria:
        verdict, ids, why = "not_evidenced", [], "Not shown in the evidence."
        if kind in ("must_have", "nice_to_have"):
            skill = desc.split(" with ", 1)[-1]
            ids = [i for i, _, t in evidence if _has(skill, t)]
            if ids:
                verdict, why = "met", f"{skill} appears in {', '.join(ids)}."
                gh = [(i, t) for i, s, t in evidence if s == "github" and _has(skill, t)]
                if gh and len(strengths) < 3:
                    repo = re.search(rf"Repo (\S+) \[[^\]]*\][^\n]*{re.escape(skill)}", gh[0][1], re.IGNORECASE) \
                        or re.search(r"Repo (\S+)", gh[0][1])
                    strengths.append(Claim(text=f"Public GitHub repo '{repo.group(1)}' shows {skill} work",
                                           evidence_ids=[gh[0][0]]))
            elif kind == "must_have":
                concerns.append(f"No evidence of {skill}; ask about it in the first call.")
        elif kind == "experience" and years is not None:
            nums = [int(n) for n in re.findall(r"\d+", desc)]
            lo = nums[0] if "at most" not in desc else 0
            hi = nums[1] if len(nums) > 1 else (nums[0] if "at most" in desc else 99)
            ids = ["E1"]
            if lo <= years <= hi:
                verdict, why = "met", f"{years:g} years of experience is within the range."
            elif lo - 1 <= years < lo or hi < years <= hi + 2:
                verdict, why = "partial", f"{years:g} years is just outside the range."
            else:
                ids, why = [], f"{years:g} years is outside the range."
                concerns.append(f"Experience ({years:g} years) is outside the requested range.")
        elif kind == "location":
            cities = [c.strip() for c in desc.split("near:", 1)[-1].split(",")]
            if any(_has(c, location) for c in cities):
                verdict, ids, why = "met", ["E1"], f"Based in {location}."
            else:
                concerns.append(f"Based in {location or 'an unknown location'}; check willingness to relocate.")
        assessments.append(CriterionAssessment(criterion_id=cid, verdict=verdict, evidence_ids=ids, reasoning=why))

    met = [d.split(" with ", 1)[-1] for (cid, k, d), a in zip(criteria, assessments)
           if a.verdict == "met" and k == "must_have"]
    if met and len(strengths) < 3:
        strengths.insert(0, Claim(text=f"Profile shows hands-on {', '.join(met)}", evidence_ids=["E1"]))
    if any("Senior" in t or "Lead" in t for _, _, t in evidence):
        # Typical model over-reach, included so the demo shows the fact-checker removing it.
        strengths.append(Claim(text="Has managed a large engineering team", evidence_ids=["E1"]))

    summary = (f"Shows {len(met)} of the must-have skills with cited evidence."
               if met else "Little verifiable evidence for the must-have skills.")
    return ScreeningOutput(assessments=assessments, strengths=strengths, concerns=concerns, summary=summary)


def _factcheck(user: str) -> FactCheckOutput:
    results = []
    for cid, text, cited in re.findall(r'<claim id="([^"]+)">\n(.*?)\n</claim>\nCited evidence:\n(.*?)(?=\n\n---\n\n|\Z)',
                                       user, re.DOTALL):
        skill = re.search(r" with (.+?) \((?:met|partial)\)", text) or re.search(r" shows (.+?) work", text)
        if "engineering team" in text:
            ok = _has("team", cited) and _has("managed", cited)
        elif skill:
            ok = _has(skill.group(1), cited)
        elif text.startswith("Profile shows hands-on"):
            ok = all(_has(s.strip(), cited) for s in text.removeprefix("Profile shows hands-on").split(","))
        else:
            ok = bool(cited.strip())
        results.append(CheckItem(claim_id=cid, verdict="supported" if ok else "unsupported",
                                 reason="Found in the cited evidence." if ok else "Not stated in the cited evidence."))
    return FactCheckOutput(results=results)


def _outreach(user: str) -> OutreachDraft:
    get = lambda label: (re.search(rf"^{label}: (.*)$", user, re.MULTILINE) or [None, ""])[1]  # noqa: E731
    name, company, role, where = get("Candidate first name"), get("Hiring company"), get("Role"), get("Location")
    strengths = re.findall(r"^- (.+)$", user.split("Verified strengths:", 1)[-1], re.MULTILINE)
    hook = None
    for s in strengths:
        if m := re.match(r"Public GitHub repo '(.+)' shows (.+) work", s):
            hook = f"your {m.group(2)} work on GitHub, especially {m.group(1)}"
            break
        if m := re.match(r"Profile shows hands-on (.+)", s):
            hook = hook or f"your hands-on experience with {m.group(1).replace(', ', ' and ')}"
    body = (f"Hi {name},\n\n"
            + (f"I came across {hook}, and it stood out. " if hook else "")
            + f"{company.capitalize() if company == 'our client' else company} is hiring a {role} in {where}, "
            "building backend systems with a small, fast-moving team.\n\n"
            "Would you be open to a 15-minute call this week to hear more? No pressure either way.\n\n"
            "Best,\nThe Levi Hire team")
    return OutreachDraft(subject=f"{role} role at {company}" if company != "our client" else f"{role} opportunity",
                         body=body)
