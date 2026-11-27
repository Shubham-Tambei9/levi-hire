import csv
import io

import pytest
from fastapi.testclient import TestClient

from app import llm, main
from app.config import Settings
from app.export import shortlist_csv
from app.models import Candidate, ScreenedCandidate
from app.pipeline import Services, run_pipeline
from app.store import Store
from tests.fakes import FakeLLM, FakeSourcer


@pytest.fixture
def api(tmp_path, monkeypatch):
    monkeypatch.setattr(llm, "structured", FakeLLM())
    settings = Settings(data_dir=tmp_path)
    store = Store(settings.db_path)
    monkeypatch.setattr(main, "get_settings", lambda: settings)
    monkeypatch.setattr(main, "get_store", lambda: store)
    run_id = store.create_run("Backend dev in Pune", None)
    run_pipeline(run_id, Services(store=store, sourcer=FakeSourcer()), brief="Backend dev in Pune")
    return TestClient(main.app), run_id


def test_run_detail_includes_criteria(api):
    client, run_id = api
    d = client.get(f"/api/runs/{run_id}").json()
    assert [c["id"] for c in d["criteria"]][:2] == ["C1", "C2"]


def test_csv_export_is_ranked_with_verdict_columns(api):
    client, run_id = api
    r = client.get(f"/api/runs/{run_id}/export.csv")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/csv")
    assert "attachment" in r.headers["content-disposition"]
    rows = list(csv.reader(io.StringIO(r.text.lstrip("﻿"))))
    header, first = rows[0], rows[1]
    assert header[:3] == ["Rank", "Name", "Score"] and "Python" in header and "Django" in header
    assert first[1] == "Asha Kulkarni" and first[header.index("Python")] == "Met"
    assert len(rows) == 3  # header + 2 candidates


def test_csv_neutralises_formula_injection():
    sc = ScreenedCandidate(
        candidate=Candidate(source_id="x", name="=HYPERLINK(\"evil\")"), evidence=[], assessments=[],
        strengths=[], concerns=[], summary="", score=1, claims_total=0, claims_supported=0,
    )
    out = shortlist_csv([sc], [])
    assert "'=HYPERLINK" in out


def test_share_link_is_stable_unguessable_and_hides_outreach(api):
    client, run_id = api
    t1 = client.post(f"/api/runs/{run_id}/share").json()["token"]
    t2 = client.post(f"/api/runs/{run_id}/share").json()["token"]
    assert t1 == t2 and len(t1) >= 20 and run_id not in t1

    report = client.get(f"/api/share/{t1}").json()
    assert report["id"] == run_id and len(report["results"]) == 2
    assert "outreach" not in report  # drafts stay internal

    assert client.get("/api/share/not-a-real-token").status_code == 404
    assert client.post("/api/runs/nope/share").status_code == 404
