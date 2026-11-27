"""GitHub REST client for free, verifiable evidence (profile + public repos)."""

import httpx

from app.cache import ApiCache
from app.config import Settings

PROVIDER = "github.user"


class GitHubClient:
    def __init__(self, settings: Settings, cache: ApiCache, http: httpx.Client | None = None):
        headers = {"Accept": "application/vnd.github+json", "User-Agent": "levi-hire"}
        if settings.github_token:
            headers["Authorization"] = f"Bearer {settings.github_token}"
        self.cache = cache
        self.http = http or httpx.Client(
            base_url="https://api.github.com", timeout=30, headers=headers
        )

    def user_with_repos(self, login: str, *, refresh: bool = False) -> dict:
        """Return {'profile': {...}, 'repos': [...]} with the most recently pushed repos."""
        key = {"login": login.lower()}
        if not refresh:
            hit = self.cache.get(PROVIDER, key)
            if hit is not None:
                return hit[0]

        profile = self.http.get(f"/users/{login}")
        profile.raise_for_status()
        repos = self.http.get(
            f"/users/{login}/repos", params={"sort": "pushed", "per_page": 30, "type": "owner"}
        )
        repos.raise_for_status()

        keep = ("name", "description", "language", "stargazers_count", "forks_count",
                "pushed_at", "html_url", "topics", "fork")
        data = {
            "profile": profile.json(),
            "repos": [{k: r.get(k) for k in keep} for r in repos.json() if not r.get("fork")],
        }
        self.cache.put(PROVIDER, key, data)
        return data
