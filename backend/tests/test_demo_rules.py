"""Rule-based intake and screening (used when no LLM key is set): role detection, the
must-have / nice-to-have split, skill aliases, and the score that comes out of them."""

import pytest

from app.agents.screening import build_criteria, compute_score, render_prompt
from app.demo import _intake, _screen, _skill_in
from app.models import Evidence


def intake(brief: str):
    return _intake("brief:" + brief)


@pytest.mark.parametrize("brief, title", [
    ("We need a backend engineer with Python, unit testing a plus", "Backend Engineer"),
    ("Consumer app startup hiring a product designer, Figma. Mobile app experience is a plus.",
     "Product Designer"),
    ("Hiring an Android developer, Kotlin", "Android Developer"),
    ("Need a data scientist, NLP and PyTorch", "Data Scientist"),
    ("Looking for an SDET with Playwright", "QA Engineer"),
    ("Hiring a product manager for our SaaS", "Product Manager"),
    ("Fintech hiring a security engineer", "Security Engineer"),
    ("Startup needs an ML engineer to build RAG", "Machine Learning Engineer"),
    ("Hiring an iOS developer; we test many scenarios", "iOS Developer"),
    ("We need someone to write code", "Software Engineer"),
])
def test_role_detection(brief, title):
    assert intake(brief).title == title


def test_nice_to_have_sentence_is_not_must_have():
    spec = intake("We need a backend engineer in Pune with 3-8 years of Node.js and PostgreSQL. "
                  "Kubernetes and Go are a plus.")
    assert spec.must_have_skills == ["Node.js", "PostgreSQL"]
    assert spec.nice_to_have_skills == ["Kubernetes", "Go"]
    assert spec.cities == ["Pune"]
    assert (spec.min_years_experience, spec.max_years_experience) == (3, 8)


def test_role_defaults_when_brief_names_no_skills():
    assert intake("Hiring a product designer in Mumbai").must_have_skills == ["Figma", "User Research"]


def test_ordinary_words_are_not_skills():
    spec = intake("Hiring a DevOps engineer with Terraform; the rest of the team will go fast")
    assert "Go" not in spec.must_have_skills + spec.nice_to_have_skills
    assert "REST" not in spec.must_have_skills + spec.nice_to_have_skills


@pytest.mark.parametrize("skill, text, expected", [
    ("Node.js", "Listed skills: NodeJS", True),
    ("Kubernetes", "Runs services on K8s", True),
    ("PostgreSQL", "Postgres and Redis", True),
    ("Go", "Golang microservices", True),
    ("Go", "ready to go the extra mile", False),
    ("R", "R&D lead", True),
    ("R", "for r and d", False),
])
def test_skill_matching(skill, text, expected):
    assert _skill_in(skill, text) is expected


def _score(profile_text: str) -> float:
    spec = intake("We need a backend engineer in Pune with 3-8 years of Node.js and PostgreSQL. "
                  "Kubernetes and Go are a plus.")
    criteria = build_criteria(spec)
    evidence = [Evidence(id="E1", source="crustdata_profile", title="Profile", text=profile_text)]
    return compute_score(criteria, _screen(render_prompt(spec, criteria, evidence)).assessments)


def test_scores_rank_candidates_sensibly():
    strong = _score("Location: Pune, India\nTotal years of experience: 5\n"
                    "Listed skills: Node.js, PostgreSQL, Kubernetes, Go")
    aliases = _score("Location: Pune\nTotal years of experience: 4\nListed skills: NodeJS, Postgres, K8s, Golang")
    core_only = _score("Location: Pune\nTotal years of experience: 6\nListed skills: Node.js, PostgreSQL")
    extras_only = _score("Location: Pune\nTotal years of experience: 6\nListed skills: Kubernetes, Go")
    weak = _score("Location: Delhi\nTotal years of experience: 1\nListed skills: Java")
    assert strong == aliases == 100.0
    assert strong > core_only > extras_only > weak
    assert weak == 0.0


def test_experience_estimated_from_role_dates_when_total_missing():
    spec = intake("We need a backend engineer in Pune with 3-8 years of Python.")
    criteria = build_criteria(spec)
    text = ("Location: Pune\nListed skills: Python\n"
            "Current role: Senior Engineer at A (2024-08-01T00:00:00)\n"
            "Past role: Engineer at B (2021-03-01T00:00:00 - 2024-07-01T00:00:00)")
    out = _screen(render_prompt(spec, criteria, [Evidence(id="E1", source="crustdata_profile",
                                                           title="Profile", text=text)]))
    exp = next(a for c, a in zip(criteria, out.assessments) if c.kind == "experience")
    assert exp.verdict == "met"
    assert "estimated" in exp.reasoning
