import json
from pathlib import Path

import httpx
import pytest

from app.cache import ApiCache
from app.clients.crustdata import CrustdataClient, CrustdataError, build_person_search, normalize_profile
from app.config import Settings
from app.models import RoleSpec

SAMPLE = Path(__file__).resolve().parent.parent / "samples" / "backend_pune.json"

PROFILE = {
    "crustdata_person_id": 1068035,
    "basic_profile": {
        "name": "Asha Kulkarni",
        "headline": "Backend Engineer | Python, Django",
        "location": {"raw": "Pune, Maharashtra, India", "city": "Pune", "country": "India"},
    },
    "social_handles": {"professional_network_identifier": {"profile_url": "https://www.linkedin.com/in/asha"}},
    "experience": {"employment_details": {
        "current": [{"name": "Acme Fintech", "title": "Senior Backend Engineer"}],
        "past": [{"name": "Infosys", "title": "Software Engineer"}],
    }},
    "education": {"schools": [{"school": "COEP", "degree": "B.Tech"}]},
}


def spec() -> RoleSpec:
    return RoleSpec.model_validate_json(SAMPLE.read_text(encoding="utf-8"))


def test_build_search_uses_documented_operators():
    body = build_person_search(spec(), limit=5)
    assert body["limit"] == 5
    assert body["filters"]["op"] == "and"
    fields = {c.get("field") for c in body["filters"]["conditions"] if "field" in c}
    assert {"basic_profile.location.country", "basic_profile.location.city", "years_of_experience_raw"} <= fields
    # Only operators Crustdata documents (it rejects >= and <=).
    ops = json.dumps(body)
    assert '">="' not in ops and '"<="' not in ops
    assert "skills" not in body["fields"]  # gated field stays off by default


def test_build_search_requires_some_filter():
    with pytest.raises(ValueError):
        build_person_search(RoleSpec(title="", summary="x"))


def test_remote_role_skips_city_filter():
    s = spec().model_copy(update={"remote_ok": True})
    body = build_person_search(s)
    assert "basic_profile.location.city" not in json.dumps(body)


def test_normalize_profile():
    c = normalize_profile(PROFILE)
    assert c.name == "Asha Kulkarni"
    assert c.location == "Pune, Maharashtra, India"
    assert c.current_roles[0].company == "Acme Fintech"
    assert c.past_roles[0].title == "Software Engineer"
    assert c.linkedin_url.endswith("/asha")


def _client(tmp_path, handler) -> tuple[CrustdataClient, list]:
    calls = []

    def recording(request: httpx.Request):
        calls.append(request)
        return handler(request)

    settings = Settings(crustdata_api_key="test-key", data_dir=tmp_path)
    http = httpx.Client(base_url="https://api.crustdata.com", transport=httpx.MockTransport(recording))
    return CrustdataClient(settings, ApiCache(tmp_path / "c.sqlite3"), http=http), calls


def test_search_caches_responses(tmp_path):
    client, calls = _client(
        tmp_path,
        lambda r: httpx.Response(200, json={"profiles": [PROFILE], "total_count": 1, "next_cursor": None},
                                 headers={"X-Credits-Used": "0.33"}),
    )
    first = client.search(spec(), limit=1)
    second = client.search(spec(), limit=1)
    assert len(calls) == 1  # second call served from cache, no credits spent
    assert first.credits_used == 0.33 and not first.from_cache
    assert second.from_cache and second.candidates[0].name == "Asha Kulkarni"


def test_search_raises_on_api_error(tmp_path):
    client, _ = _client(
        tmp_path,
        lambda r: httpx.Response(403, json={"error": {"type": "permission_error", "message": "denied"}}),
    )
    with pytest.raises(CrustdataError) as exc:
        client.search(spec(), limit=1)
    assert exc.value.status == 403
