from app import llm
from evals import run_evals
from tests.fakes import FakeLLM


def test_eval_harness_runs_end_to_end(monkeypatch):
    monkeypatch.setattr(llm, "structured", FakeLLM())
    spec, cases = run_evals.load()
    acc = run_evals.run_accuracy(spec, cases)
    assert 0 <= acc["verdict_accuracy"] <= 1 and len(acc["cases"]) == len(cases)
    bias = run_evals.run_bias(spec)
    assert len(bias["scores"]) == len(run_evals.IDENTITIES)
    md = run_evals.to_markdown({"accuracy": acc, "bias": bias})
    assert "False \"met\" rate" in md and "Bias test" in md


def test_case_labels_match_criteria():
    from app.agents.screening import build_criteria
    spec, cases = run_evals.load()
    ids = {c.id for c in build_criteria(spec)}
    for case in cases:
        assert set(case["expected"]) == ids, case["id"]
