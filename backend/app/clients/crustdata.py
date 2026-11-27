"""Crustdata person search client.

Docs: https://docs.crustdata.com/api-reference/person-apis/search-people-using-filters-and-sorting
Each returned profile costs credits (base 0.03 + 0.1 per premium group filtered on or
returned), so every response is cached and only the fields we use are requested.
"""

from typing import Any

import httpx

from app.cache import ApiCache
from app.config import Settings
from app.models import Candidate, Role, RoleSpec, School, SearchResult

PROVIDER = "crustdata.person_search"

# Response fields we actually use. `skills` is gated and added only when enabled.
BASE_FIELDS = [
    "basic_profile.name",
    "basic_profile.headline",
    "basic_profile.location",
    "social_handles.professional_network_identifier.profile_url",
    "experience.employment_details.current",
    "experience.employment_details.past",
    "education.schools",
]


class CrustdataError(RuntimeError):
    def __init__(self, status: int, body: Any):
        self.status = status
        self.body = body
        super().__init__(f"Crustdata API error {status}: {body}")


def build_person_search(
    spec: RoleSpec,
    *,
    limit: int = 25,
    include_skills: bool = False,
    include_dev_profiles: bool = False,
) -> dict:
    """Translate a RoleSpec into a Crustdata /person/search request body.

    Kept deliberately broad (recall over precision): skills are OR-ed and titles are
    matched on words, because ranking happens later in the screening agent.
    """
    conditions: list[dict] = []

    titles = [t for t in [spec.title, *spec.title_variants] if t]
    if titles:
        title_conds = [
            {"field": "experience.employment_details.current.title", "type": "(.)", "value": t}
            for t in dict.fromkeys(titles)
        ]
        conditions.append(
            title_conds[0] if len(title_conds) == 1 else {"op": "or", "conditions": title_conds}
        )

    if spec.country:
        conditions.append(
            {"field": "basic_profile.location.country", "type": "=", "value": spec.country}
        )
    if spec.cities and not spec.remote_ok:
        conditions.append(
            {"field": "basic_profile.location.city", "type": "in", "value": spec.cities}
        )

    if spec.min_years_experience is not None:
        conditions.append(
            {"field": "years_of_experience_raw", "type": "=>", "value": spec.min_years_experience}
        )
    if spec.max_years_experience is not None:
        conditions.append(
            {"field": "years_of_experience_raw", "type": "=<", "value": spec.max_years_experience}
        )

    if spec.must_have_skills:
        skill_conds = [
            {"field": "skills.professional_network_skills", "type": "=", "value": s}
            for s in spec.must_have_skills
        ]
        conditions.append(
            skill_conds[0] if len(skill_conds) == 1 else {"op": "or", "conditions": skill_conds}
        )

    if spec.exclude_companies:
        conditions.append(
            {
                "field": "experience.employment_details.current.company_name",
                "type": "not_in",
                "value": spec.exclude_companies,
            }
        )

    if not conditions:
        raise ValueError("RoleSpec produced no search filters; at least a title is required.")

    fields = (
        BASE_FIELDS
        + (["skills"] if include_skills else [])
        + (["dev_platform_profiles"] if include_dev_profiles else [])
    )
    return {
        "filters": conditions[0] if len(conditions) == 1 else {"op": "and", "conditions": conditions},
        "fields": fields,
        "limit": limit,
    }


def _role(entry: dict) -> Role:
    return Role(
        title=entry.get("title"),
        company=entry.get("name") or entry.get("company_name"),
        company_domain=entry.get("company_website_domain"),
        start_date=entry.get("start_date"),
        end_date=entry.get("end_date"),
    )


def _as_list(value: Any) -> list[dict]:
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def _dev_links(dev: Any) -> tuple[str | None, str | None]:
    """Pull a GitHub login and personal website out of `dev_platform_profiles`.

    The docs name the keys (login, profile_url, website_url) but not the exact nesting,
    so accept a dict, a list of dicts, or a dict of lists.
    """
    entries: list[dict] = []
    if isinstance(dev, dict):
        for v in dev.values():
            entries.extend(e for e in _as_list(v) if isinstance(e, dict))
        if any(k in dev for k in ("login", "profile_url", "website_url")):
            entries.insert(0, dev)
    elif isinstance(dev, list):
        entries = [e for e in dev if isinstance(e, dict)]

    login = website = None
    for e in entries:
        url = e.get("profile_url") or ""
        if not login and (e.get("login") and ("github" in url or not url)):
            login = e["login"]
        elif not login and "github.com/" in url:
            login = url.rstrip("/").split("github.com/")[-1].split("/")[0] or None
        if not website and e.get("website_url"):
            website = e["website_url"]
    return login, website


def normalize_profile(profile: dict) -> Candidate:
    """Map a raw Crustdata profile onto our Candidate model, tolerating missing sections."""
    basic = profile.get("basic_profile") or {}
    location = basic.get("location") or {}
    if isinstance(location, dict):
        location_text = location.get("raw") or ", ".join(
            p for p in (location.get("city"), location.get("state"), location.get("country")) if p
        )
    else:
        location_text = str(location)

    employment = (profile.get("experience") or {}).get("employment_details") or {}
    schools = (profile.get("education") or {}).get("schools") or []
    skills_block = profile.get("skills") or {}
    skills = (
        skills_block.get("professional_network_skills", [])
        if isinstance(skills_block, dict)
        else list(skills_block)
    )
    linkedin = (
        ((profile.get("social_handles") or {}).get("professional_network_identifier") or {})
        .get("profile_url")
    )

    github_login, website = _dev_links(profile.get("dev_platform_profiles"))

    return Candidate(
        github_login=github_login,
        website_url=website,
        source_id=str(profile.get("crustdata_person_id")),
        name=basic.get("name") or "Unknown",
        headline=basic.get("headline"),
        location=location_text or None,
        linkedin_url=linkedin,
        current_roles=[_role(e) for e in _as_list(employment.get("current"))],
        past_roles=[_role(e) for e in _as_list(employment.get("past"))],
        education=[
            School(
                school=s.get("school"),
                degree=s.get("degree"),
                field_of_study=s.get("field_of_study"),
            )
            for s in schools
        ],
        skills=[s for s in skills if isinstance(s, str)],
        years_of_experience=profile.get("years_of_experience_raw"),
    )


class CrustdataClient:
    def __init__(self, settings: Settings, cache: ApiCache, http: httpx.Client | None = None):
        if not settings.crustdata_api_key:
            raise RuntimeError("CRUSTDATA_API_KEY is not set (see backend/.env.example).")
        self.settings = settings
        self.cache = cache
        self.http = http or httpx.Client(
            base_url=settings.crustdata_base_url,
            timeout=60,
            headers={
                "Authorization": f"Bearer {settings.crustdata_api_key}",
                "x-api-version": settings.crustdata_api_version,
                "content-type": "application/json",
            },
        )

    def search_people_raw(self, body: dict, *, refresh: bool = False) -> tuple[dict, dict]:
        """POST /person/search, returning (response_json, meta). Cached unless refresh=True."""
        if not refresh:
            hit = self.cache.get(PROVIDER, body)
            if hit is not None:
                data, meta = hit
                return data, {**meta, "from_cache": True}

        resp = self.http.post("/person/search", json=body)
        if resp.status_code >= 400:
            try:
                err = resp.json()
            except ValueError:
                err = resp.text
            raise CrustdataError(resp.status_code, err)

        data = resp.json()
        credits = resp.headers.get("X-Credits-Used")
        meta = {"credits_used": float(credits) if credits else None}
        self.cache.put(PROVIDER, body, data, meta)
        return data, {**meta, "from_cache": False}

    def search(self, spec: RoleSpec, *, limit: int = 25, refresh: bool = False) -> SearchResult:
        body = build_person_search(
            spec,
            limit=limit,
            include_skills=self.settings.crustdata_return_skills,
            include_dev_profiles=self.settings.crustdata_return_dev_profiles,
        )
        data, meta = self.search_people_raw(body, refresh=refresh)
        return SearchResult(
            candidates=[normalize_profile(p) for p in data.get("profiles", [])],
            total_count=data.get("total_count"),
            next_cursor=data.get("next_cursor"),
            credits_used=meta.get("credits_used"),
            from_cache=meta.get("from_cache", False),
        )
