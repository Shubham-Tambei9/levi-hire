"""App settings, loaded from environment variables or backend/.env."""

from functools import lru_cache
from pathlib import Path
from typing import ClassVar

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env", env_file_encoding="utf-8", extra="ignore"
    )

    # --- LLM (Claude) ---
    anthropic_api_key: str | None = None
    # One model for every agent by default. Override per agent in .env to trade cost
    # against quality, e.g. a cheaper model for bulk fact-checking.
    model_intake: str = "claude-opus-5-5"
    model_screening: str = "claude-opus-5-5"
    model_factcheck: str = "claude-opus-5-5"
    model_outreach: str = "claude-opus-5-5"

    # --- LLM (any OpenAI-compatible API: Gemini free tier, Groq, OpenRouter, ...) ---
    # Used when LLM_API_KEY is set and no Anthropic key is. Defaults target Google Gemini.
    llm_api_key: str | None = None
    llm_base_url: str = "https://generativelanguage.googleapis.com/v1beta/openai"
    llm_model: str = "gemini-2.5-flash"
    llm_model_fast: str | None = None  # optional cheaper model for the fact-checker

    @property
    def llm_provider(self) -> str | None:
        if self.anthropic_api_key:
            return "anthropic"
        return "openai_compat" if self.llm_api_key else None

    # --- Partner data APIs ---
    crustdata_api_key: str | None = None
    crustdata_base_url: str = "https://api.crustdata.com"
    crustdata_api_version: str = "2025-11-01"
    # `skills` is a gated response field on Crustdata; leave off until your key has access.
    crustdata_return_skills: bool = False
    # GitHub/website links for each person (0.8 extra credits per result). Gives the
    # research agent verifiable evidence; turn off if your key lacks access.
    crustdata_return_dev_profiles: bool = False

    olostep_api_key: str | None = None
    olostep_base_url: str = "https://api.olostep.com"

    github_token: str | None = None  # optional; raises GitHub's rate limit from 60 to 5000/h

    # --- Automation ---
    n8n_outreach_webhook_url: str | None = None
    # Safety net: approved outreach may only go to these addresses (comma-separated).
    # During the hackathon, list only your own test inboxes.
    outreach_allowed_recipients: str = ""

    # Demo mode: true = always demo, false = never, unset = demo for whatever key is missing.
    demo_mode: bool | None = None

    @property
    def demo_sourcer(self) -> bool:
        return self.demo_mode is True or (self.demo_mode is None and not self.crustdata_api_key)

    @property
    def demo_llm(self) -> bool:
        return self.demo_mode is True or (self.demo_mode is None and self.llm_provider is None)

    DEMO_RECIPIENT: ClassVar[str] = "demo@example.com"

    @property
    def allowed_recipients(self) -> set[str]:
        listed = {e.strip().lower() for e in self.outreach_allowed_recipients.split(",") if e.strip()}
        return listed or ({self.DEMO_RECIPIENT} if self.demo_llm else set())

    # --- Storage ---
    data_dir: Path = BACKEND_DIR / "data"

    @property
    def db_path(self) -> Path:
        return self.data_dir / "levihire.sqlite3"


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    return settings
