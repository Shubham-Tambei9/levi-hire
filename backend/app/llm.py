"""Thin wrapper around Claude for typed (Pydantic) outputs.

Every agent calls `structured()`, so retries, refusal handling and the model choice
live in one place. Server-side fallbacks are on: if the main model's safety
classifier declines a benign request, the API re-runs it on Anthropic's recommended
fallback model instead of failing the pipeline.
"""

import json
import re
from functools import lru_cache
from typing import Literal, TypeVar

import anthropic
import httpx
from pydantic import BaseModel, ValidationError

from app.config import get_settings

T = TypeVar("T", bound=BaseModel)
Effort = Literal["low", "medium", "high", "xhigh", "max"]

FALLBACK_BETA = "server-side-fallback-2026-07-01"


class LLMRefusal(RuntimeError):
    """The model (and its fallback) declined the request."""


class LLMIncomplete(RuntimeError):
    """The response ended before a valid structured output was produced."""


@lru_cache
def get_client() -> anthropic.Anthropic:
    settings = get_settings()
    # With no key in .env, the SDK falls back to ANTHROPIC_API_KEY or an `ant auth login` profile.
    return anthropic.Anthropic(api_key=settings.anthropic_api_key) if settings.anthropic_api_key \
        else anthropic.Anthropic()


def structured(
    output_type: type[T],
    *,
    model: str,
    system: str,
    user: str,
    effort: Effort = "medium",
    max_tokens: int = 16000,
) -> T:
    """Run one request and return a validated instance of `output_type`."""
    if get_settings().demo_llm:  # no Claude key: rule-based stand-in (see app/demo.py)
        from app.demo import demo_structured

        return demo_structured(output_type, model=model, system=system, user=user, effort=effort)
    if get_settings().llm_provider == "openai_compat":
        return _structured_openai_compat(output_type, model=model, system=system, user=user,
                                         max_tokens=max_tokens)

    response = get_client().beta.messages.parse(
        model=model,
        max_tokens=max_tokens,
        betas=[FALLBACK_BETA],
        fallbacks="default",
        system=system,
        messages=[{"role": "user", "content": user}],
        output_config={"effort": effort},
        output_format=output_type,
    )

    if response.stop_reason == "refusal":
        details = getattr(response, "stop_details", None)
        category = getattr(details, "category", None) if details else None
        raise LLMRefusal(f"Model declined the request (category={category}).")
    if response.stop_reason == "max_tokens":
        raise LLMIncomplete("Hit max_tokens before finishing; raise max_tokens for this call.")

    parsed = response.parsed_output
    if parsed is None:
        raise LLMIncomplete(f"No structured output (stop_reason={response.stop_reason}).")
    return parsed


# --- OpenAI-compatible provider (Gemini free tier, Groq, OpenRouter, ...) ---------------

def _compat_model(agent_model: str) -> str:
    """Agents name Claude models; map them onto the configured provider's models."""
    s = get_settings()
    if not agent_model.startswith("claude-"):
        return agent_model  # an explicit provider model set via MODEL_* in .env
    if "haiku" in agent_model and s.llm_model_fast:
        return s.llm_model_fast
    return s.llm_model


def _extract_json(text: str) -> str:
    """Models sometimes wrap JSON in ```json fences or add a sentence; keep the object."""
    fenced = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if fenced:
        text = fenced.group(1)
    start, end = text.find("{"), text.rfind("}")
    return text[start:end + 1] if start != -1 and end > start else text


@lru_cache
def _compat_http() -> httpx.Client:
    s = get_settings()
    return httpx.Client(base_url=s.llm_base_url.rstrip("/"), timeout=120,
                        headers={"Authorization": f"Bearer {s.llm_api_key}"})


def _structured_openai_compat(output_type: type[T], *, model: str, system: str, user: str,
                              max_tokens: int, attempts: int = 2) -> T:
    schema = json.dumps(output_type.model_json_schema())
    messages = [
        {"role": "system", "content": f"{system}\n\nReply with ONE JSON object only, no prose, "
                                      f"that validates against this JSON Schema:\n{schema}"},
        {"role": "user", "content": user},
    ]
    last_error = ""
    for _ in range(attempts):
        resp = _compat_http().post("/chat/completions", json={
            "model": _compat_model(model),
            "messages": messages,
            "response_format": {"type": "json_object"},
            "max_tokens": min(max_tokens, 8192),
            "temperature": 0.2,
        })
        if resp.status_code >= 400:
            raise LLMIncomplete(f"LLM API error {resp.status_code}: {resp.text[:300]}")
        choice = resp.json()["choices"][0]
        text = (choice.get("message") or {}).get("content") or ""
        if choice.get("finish_reason") == "content_filter":
            raise LLMRefusal("Provider's content filter declined the request.")
        try:
            return output_type.model_validate_json(_extract_json(text))
        except ValidationError as e:  # show the model its mistake once, then give up
            last_error = str(e)[:1500]
            messages += [{"role": "assistant", "content": text},
                         {"role": "user", "content": f"That JSON did not validate:\n{last_error}\n"
                                                     "Return the corrected JSON object only."}]
    raise LLMIncomplete(f"No valid structured output after {attempts} attempts: {last_error[:300]}")
