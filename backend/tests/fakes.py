"""Test doubles: a scripted stand-in for Claude and a fixed data source."""

from app.models import (
    Candidate,
    CheckItem,
    Claim,
    CriterionAssessment,
    FactCheckOutput,
    OutreachDraft,
    Role,
    RoleSpec,
    ScreeningOutput,
    SearchResult,
)


def make_spec() -> RoleSpec:
    return RoleSpec(
        title="Backend Engineer", company_name="Acme Pay", must_have_skills=["Python", "Django"],
        nice_to_have_skills=["AWS"], country="India", cities=["Pune"], min_years_experience=3,
        summary="Build Django APIs for a Pune fintech.",
    )


def make_candidates() -> list[Candidate]:
    return [
        Candidate(source_id="1", name="Asha Kulkarni", headline="Backend Engineer | Python, Django",
                  location="Pune, India", years_of_experience=5,
                  current_roles=[Role(title="Backend Engineer", company="Acme")]),
        Candidate(source_id="2", name="Ravi Shah", headline="Frontend Developer", location="Pune, India",
                  years_of_experience=2, current_roles=[Role(title="Frontend Developer", company="Beta")]),
    ]


class FakeSourcer:
    def __init__(self, candidates=None):
        self.candidates = candidates if candidates is not None else make_candidates()

    def search(self, spec, *, limit=25, refresh=False):
        return SearchResult(candidates=self.candidates[:limit], total_count=len(self.candidates))


class FakeLLM:
    """Replaces app.llm.structured. Strong answers for anyone whose evidence says Django."""

    def __init__(self, unsupported_strength: bool = False):
        self.calls: list[type] = []
        self.unsupported_strength = unsupported_strength

    def __call__(self, output_type, *, model, system, user, effort="medium", max_tokens=16000):
        self.calls.append(output_type)
        if output_type is RoleSpec:
            return make_spec()
        if output_type is ScreeningOutput:
            strong = "Headline: Backend Engineer | Python, Django" in user  # evidence, not criteria
            verdict = "met" if strong else "not_evidenced"
            ev = ["E1"] if strong else []
            assessments = [
                CriterionAssessment(criterion_id=f"C{i}", verdict=verdict, evidence_ids=ev, reasoning="r")
                for i in range(1, 6)
            ]
            strengths = [Claim(text="Lists Django in headline", evidence_ids=["E1"])] if strong else []
            if strong and self.unsupported_strength:
                strengths.append(Claim(text="Led a team of 20", evidence_ids=["E1"]))
            return ScreeningOutput(assessments=assessments, strengths=strengths, concerns=[], summary="s")
        if output_type is FactCheckOutput:
            # Support everything except the invented "team of 20" claim.
            import re
            ids = re.findall(r'<claim id="([^"]+)">\n([^\n]*)', user)
            return FactCheckOutput(results=[
                CheckItem(claim_id=cid, verdict="unsupported" if "team of 20" in text else "supported", reason="")
                for cid, text in ids
            ])
        if output_type is OutreachDraft:
            return OutreachDraft(subject="Backend role at Acme Pay", body="Hi, ...")
        raise AssertionError(f"unexpected output type {output_type}")
