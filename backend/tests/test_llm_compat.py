"""OpenAI-compatible provider: JSON extraction, validation retry, model mapping (no network)."""

import json

import httpx
import pytest
from pydantic import BaseModel

from app import llm
from app.config import Settings


class Out(BaseModel):
    verdict: str
    score: int


def _client(replies: list[str], seen: list[dict]) -> httpx.Client:
    def handler(req: httpx.Request) -> httpx.Response:
        seen.append(json.loads(req.content))
        text = replies[min(len(seen) - 1, len(replies) - 1)]
        return httpx.Response(200, json={"choices": [{"message": {"content": text}, "finish_reason": "stop"}]})
    return httpx.Client(base_url="https://llm.test", transport=httpx.MockTransport(handler))


@pytest.fixture
def compat(monkeypatch):
    s = Settings(_env_file=None, anthropic_api_key=None, llm_api_key="k", llm_model="m-main",
                 llm_model_fast="m-fast", demo_mode=None)
    monkeypatch.setattr(llm, "get_settings", lambda: s)
    return s


def test_parses_fenced_json_and_maps_model(compat, monkeypatch):
    seen: list[dict] = []
    monkeypatch.setattr(llm, "_compat_http", lambda: _client(['Sure:\n```json\n{"verdict":"met","score":3}\n```'], seen))
    out = llm.structured(Out, model="claude-haiku-5-5", system="s", user="u")
    assert out == Out(verdict="met", score=3)
    assert seen[0]["model"] == "m-fast"


def test_retries_once_with_validation_error(compat, monkeypatch):
    seen: list[dict] = []
    monkeypatch.setattr(llm, "_compat_http", lambda: _client(['{"verdict":"met"}', '{"verdict":"met","score":1}'], seen))
    out = llm.structured(Out, model="claude-opus-5-5", system="s", user="u")
    assert out.score == 1 and len(seen) == 2 and seen[0]["model"] == "m-main"
    assert "did not validate" in seen[1]["messages"][-1]["content"]


def test_gives_up_after_two_bad_replies(compat, monkeypatch):
    monkeypatch.setattr(llm, "_compat_http", lambda: _client(["not json"], []))
    with pytest.raises(llm.LLMIncomplete):
        llm.structured(Out, model="claude-opus-5-5", system="s", user="u")
