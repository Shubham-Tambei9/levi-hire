"""Olostep scrape client: turns a candidate's portfolio/blog page into markdown evidence.

Docs: https://docs.olostep.com/features/scrapes
"""

import httpx

from app.cache import ApiCache
from app.config import Settings

PROVIDER = "olostep.scrape"


class OlostepError(RuntimeError):
    pass


class OlostepClient:
    def __init__(self, settings: Settings, cache: ApiCache, http: httpx.Client | None = None):
        if not settings.olostep_api_key:
            raise RuntimeError("OLOSTEP_API_KEY is not set (see backend/.env.example).")
        self.cache = cache
        self.http = http or httpx.Client(
            base_url=settings.olostep_base_url,
            timeout=90,
            headers={"Authorization": f"Bearer {settings.olostep_api_key}"},
        )

    def scrape_markdown(self, url: str, *, refresh: bool = False) -> str:
        body = {"url_to_scrape": url, "formats": ["markdown"]}
        if not refresh:
            hit = self.cache.get(PROVIDER, body)
            if hit is not None:
                return hit[0].get("markdown", "")

        resp = self.http.post("/v1/scrapes", json=body)
        if resp.status_code >= 400:
            raise OlostepError(f"Olostep error {resp.status_code}: {resp.text[:500]}")
        data = resp.json()
        result = data.get("result") or {}
        markdown = result.get("markdown_content") or data.get("markdown_content") or ""
        self.cache.put(PROVIDER, body, {"markdown": markdown, "id": data.get("id")})
        return markdown
