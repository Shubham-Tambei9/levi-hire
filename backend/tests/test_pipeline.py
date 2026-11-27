import pytest
from fastapi.testclient import TestClient

from app import llm, main
from app.config import Settings
from app.pipeline import RunOptions, Services, run_pipeline
from app.store import Store
from tests.fakes import FakeLLM, FakeSourcer


@pytest.fixture
def fake_llm(monkeypatch):
    fake = FakeLLM(unsupported_strength=True)
    monkeypatch.setattr(llm, "structured", fake)
    return fake


def test_full_run_ranks_verifies_and_drafts(tmp_path, fake_llm):
    store = Store(tmp_path / "t.sqlite3")
    run_id = store.create_run("Backend dev in Pune", None)
    run_pipeline(run_id, Services(store=store, sourcer=FakeSourcer()), brief="Backend dev in Pune",
                 opts=RunOptions(limit=10, outreach_top_n=3))

    run = store.get_run(run_id)
    assert run["status"] == "done", run["error"]

    results = store.results(run_id)
    assert [r.candidate.name for r in results] == ["Asha Kulkarni", "Ravi Shah"]  # ranked by score
    top = results[0]
    assert top.score == 100.0
    assert top.claims_total > top.claims_supported           # the invented claim was caught
    assert "Led a team of 20" in top.removed_claims
    assert all("team of 20" not in s.text for s in top.strengths)

    drafts = store.outreach_for_run(run_id)
    assert len(drafts) == 1 and drafts[0].status == "pending_approval"  # Ravi is below the bar
    types = [e["type"] for e in store.events_after(run_id)]
    assert types[-1] == "done" and "candidate" in types


def test_one_candidate_failure_does_not_sink_run(tmp_path, monkeypatch):
    fake = FakeLLM()

    def flaky(output_type, **kw):
        if "Frontend" in kw["user"]:
            raise RuntimeError("model timeout")
        return fake(output_type, **kw)

    monkeypatch.setattr(llm, "structured", flaky)
    store = Store(tmp_path / "t.sqlite3")
    run_id = store.create_run(None, None)
    from tests.fakes import make_spec
    run_pipeline(run_id, Services(store=store, sourcer=FakeSourcer()), spec=make_spec())

    assert store.get_run(run_id)["status"] == "done"
    errors = {r.candidate.name: r.error for r in store.results(run_id)}
    assert errors["Asha Kulkarni"] is None and "model timeout" in errors["Ravi Shah"]


def test_sourcing_failure_marks_run_failed(tmp_path, fake_llm):
    class Broken:
        def search(self, spec, **kw):
            raise RuntimeError("Crustdata down")

    store = Store(tmp_path / "t.sqlite3")
    run_id = store.create_run("x", None)
    run_pipeline(run_id, Services(store=store, sourcer=Broken()), brief="x")
    run = store.get_run(run_id)
    assert run["status"] == "failed" and "Crustdata down" in run["error"]


def test_approval_requires_allowlisted_recipient(tmp_path, fake_llm, monkeypatch):
    settings = Settings(data_dir=tmp_path, outreach_allowed_recipients="me@test.dev",
                        n8n_outreach_webhook_url=None)
    store = Store(settings.db_path)
    monkeypatch.setattr(main, "get_settings", lambda: settings)
    monkeypatch.setattr(main, "get_store", lambda: store)

    run_id = store.create_run("x", None)
    run_pipeline(run_id, Services(store=store, sourcer=FakeSourcer()), brief="x")
    draft = store.outreach_for_run(run_id)[0]
    api = TestClient(main.app)

    r = api.post(f"/api/outreach/{draft.id}/approve", json={"to_email": "real.person@gmail.com", "approved_by": "me"})
    assert r.status_code == 403  # never to a real candidate during the hackathon

    r = api.post(f"/api/outreach/{draft.id}/approve", json={"to_email": "me@test.dev", "approved_by": "me"})
    assert r.status_code == 200 and r.json()["status"] == "approved"  # n8n not configured: approved, not sent

    r = api.post(f"/api/outreach/{draft.id}/approve", json={"to_email": "me@test.dev", "approved_by": "me"})
    assert r.status_code == 409  # can't approve twice

    detail = api.get(f"/api/runs/{run_id}").json()
    assert detail["status"] == "done" and len(detail["results"]) == 2
