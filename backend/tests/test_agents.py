from app.agents import factcheck, research, screening
from app.models import Claim, CriterionAssessment, ScreeningOutput
from tests.fakes import make_candidates, make_spec


def test_profile_evidence_hides_name():
    c = make_candidates()[0]
    ev = research.profile_evidence(c)
    assert c.name not in ev.text and "Asha" not in ev.text
    assert "Backend Engineer at Acme" in ev.text


def test_build_criteria_weights():
    crit = screening.build_criteria(make_spec())
    kinds = [c.kind for c in crit]
    assert kinds.count("must_have") == 2 and "experience" in kinds and "location" in kinds
    assert all(c.weight == 3.0 for c in crit if c.kind == "must_have")


def test_enforce_citations_downgrades_uncited_and_fills_missing():
    spec = make_spec()
    crit = screening.build_criteria(spec)
    ev = [research.profile_evidence(make_candidates()[0])]
    out = ScreeningOutput(
        assessments=[
            CriterionAssessment(criterion_id="C1", verdict="met", evidence_ids=["E1"], reasoning="ok"),
            CriterionAssessment(criterion_id="C2", verdict="met", evidence_ids=["E9"], reasoning="bad id"),
            CriterionAssessment(criterion_id="C99", verdict="met", evidence_ids=["E1"], reasoning="unknown"),
        ],
        strengths=[Claim(text="x", evidence_ids=["E7"]), Claim(text="y", evidence_ids=["E1"])],
        concerns=[], summary="",
    )
    fixed = screening.enforce_citations(out, crit, ev)
    verdicts = {a.criterion_id: a.verdict for a in fixed.assessments}
    assert verdicts["C1"] == "met"
    assert verdicts["C2"] == "not_evidenced"          # cited a non-existent source
    assert len(fixed.assessments) == len(crit)         # skipped criteria filled in
    assert [s.text for s in fixed.strengths] == ["y"]  # uncited strength dropped


def test_score_is_computed_in_code():
    crit = screening.build_criteria(make_spec())
    all_met = [CriterionAssessment(criterion_id=c.id, verdict="met", evidence_ids=["E1"], reasoning="")
               for c in crit]
    assert screening.compute_score(crit, all_met) == 100.0
    none = [a.model_copy(update={"verdict": "not_evidenced"}) for a in all_met]
    assert screening.compute_score(crit, none) == 0.0


def test_fact_check_removes_unsupported_claims():
    crit = screening.build_criteria(make_spec())
    out = ScreeningOutput(
        assessments=[CriterionAssessment(criterion_id="C1", verdict="met", evidence_ids=["E1"], reasoning="r")],
        strengths=[Claim(text="true thing", evidence_ids=["E1"]), Claim(text="made up", evidence_ids=["E1"])],
        concerns=[], summary="",
    )
    claims = factcheck._claims(out, crit)
    from app.models import CheckItem, FactCheckOutput
    result = FactCheckOutput(results=[
        CheckItem(claim_id="AC1", verdict="unsupported", reason=""),
        CheckItem(claim_id="S1", verdict="supported", reason=""),
        # S2 deliberately missing: unverified claims are removed too
    ])
    verified, total, supported, removed = factcheck.apply_fact_check(out, claims, result)
    assert (total, supported) == (3, 1)
    assert verified.assessments[0].verdict == "not_evidenced"
    assert [s.text for s in verified.strengths] == ["true thing"]
    assert "made up" in removed
