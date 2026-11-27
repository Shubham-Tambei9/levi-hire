"""Thin wrapper around Claude for typed (Pydantic) outputs.

Every agent calls `structured()`, so retries, refusal handling and the model choice
live in one place. Server-side fallbacks are on: if the main model's safety
classifier declines a benign request, the API re-runs it on Anthropic's recommended
fallback model instead of failing the pipeline.
"""

from functools import lru_cache
from typing import Literal, TypeVar

import anthropic
from pydantic import BaseModel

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
