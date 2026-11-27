"""Run one end-to-end sourcing search from the command line.

Examples (run from backend/):
  # Preview the Crustdata request without spending any credits:
  uv run python -m scripts.first_search --spec samples/backend_pune.json --dry-run

  # Real search from a ready-made spec (no LLM key needed), 5 results:
  uv run python -m scripts.first_search --spec samples/backend_pune.json --limit 5

  # Full flow: free-text brief -> intake agent (Claude) -> Crustdata:
  uv run python -m scripts.first_search --brief "Backend dev in Pune, 3+ yrs Python/Django" --limit 5
"""

import argparse
import json
import sys
from pathlib import Path

from app.cache import ApiCache
from app.clients.crustdata import CrustdataClient, CrustdataError, build_person_search
from app.config import get_settings
from app.models import RoleSpec


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    src = parser.add_mutually_exclusive_group(required=True)
    src.add_argument("--brief", help="Free-text hiring brief (uses the intake agent / Claude).")
    src.add_argument("--spec", type=Path, help="Path to a RoleSpec JSON file (no LLM call).")
    parser.add_argument("--limit", type=int, default=5, help="Profiles to fetch (each costs credits).")
    parser.add_argument("--dry-run", action="store_true", help="Print the request body and stop.")
    parser.add_argument("--refresh", action="store_true", help="Ignore the cache and call the API.")
    args = parser.parse_args()

    settings = get_settings()

    if args.spec:
        spec = RoleSpec.model_validate_json(args.spec.read_text(encoding="utf-8"))
    else:
        from app.agents.intake import extract_role_spec

        spec = extract_role_spec(args.brief)
    print("== Role spec ==")
    print(spec.model_dump_json(indent=2))
    if spec.open_questions:
        print("\nIntake agent would ask:", *spec.open_questions, sep="\n  - ")

    body = build_person_search(
        spec,
        limit=args.limit,
        include_skills=settings.crustdata_return_skills,
        include_dev_profiles=settings.crustdata_return_dev_profiles,
    )
    print("\n== Crustdata request ==")
    print(json.dumps(body, indent=2))
    if args.dry_run:
        return 0

    client = CrustdataClient(settings, ApiCache(settings.db_path))
    try:
        result = client.search(spec, limit=args.limit, refresh=args.refresh)
    except CrustdataError as e:
        print(f"\nCrustdata returned {e.status}:\n{json.dumps(e.body, indent=2)}", file=sys.stderr)
        if e.status == 403:
            print("Hint: a gated field or filter was requested; set CRUSTDATA_RETURN_SKILLS=false "
                  "or drop must_have_skills and retry.", file=sys.stderr)
        return 1

    print(f"\n== {len(result.candidates)} candidates "
          f"(total matches: {result.total_count}, credits used: {result.credits_used}, "
          f"from cache: {result.from_cache}) ==")
    for c in result.candidates:
        now = c.current_roles[0] if c.current_roles else None
        role = f"{now.title} @ {now.company}" if now else "-"
        print(f"- {c.name} | {role} | {c.location or '-'} | {c.linkedin_url or '-'}")

    out = settings.data_dir / "last_search.json"
    out.write_text(result.model_dump_json(indent=2), encoding="utf-8")
    print(f"\nSaved to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
