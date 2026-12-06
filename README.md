# Levi Hire

**An agent-run recruiting firm for startups and small businesses in India.**
Homingo Hackathon, Edition 01 · Agents track · Problem statement A2 ("The full-stack AI firm") · Team Levi

Small companies can't afford recruitment agencies, so hiring falls on founders who have no time for it.
Levi Hire does the agency's whole job, from "here's the role" to a shortlist backed by evidence and
outreach ready to send. A human approves only the decisions that need judgment.

> Status: submitted for Homingo Hackathon Edition 01 (6 Dec 2026). Runs in demo mode with no keys; add keys in `backend/.env` for live data.

## How it works

```
Hiring manager ─► Intake agent ─► Sourcing agent ─► Research agent ─► Screening agent ─► Fact-checker ─► Outreach drafts
                  (role spec)      (Crustdata)       (Olostep +        (rubric scores      (drops claims    ⏸ human approves
                                                      GitHub API)       with citations)     without a        └► n8n: email,
                                                                                            source)              sheet, alerts
```

| Agent | Job | Status |
|---|---|---|
| Intake | Free-text brief → structured `RoleSpec` (Claude, typed output) | ✅ |
| Sourcing | `RoleSpec` → Crustdata person search, cached so repeats cost no credits | ✅ |
| Research | Evidence from the profile, GitHub (free API) and portfolios (Olostep). Names are left out | ✅ |
| Screening | Judges each criterion as met / partial / not evidenced, citing evidence IDs | ✅ |
| Fact-checker | Verifies every claim against its cited source; unsupported claims are removed | ✅ |
| Outreach | Personalised drafts for the top candidates, waiting for human approval → n8n | ✅ |
| Web app | Live pipeline view, shortlist with evidence, approval queue, eval results (Next.js) | ✅ |

### Design choices that make it trustworthy

- **Blind screening.** The screener never sees the candidate's name; evidence is written without it.
- **Scores computed in code, not by the model.** The model judges each criterion; the 0–100 score is a
  weighted sum of the verified verdicts (must-haves ×3, experience ×2, location and nice-to-haves ×1).
- **Citations are enforced.** A "met" verdict that cites no valid evidence is downgraded automatically.
- **Two-model check.** A separate fact-checker must confirm each claim against its source, or it is dropped.
- **Graceful failure.** One candidate or one source failing never stops the run; it is recorded and shown.
- **Human approval with a recipient allowlist.** Nothing is sent without a click, and only to approved inboxes.
- **Server-side fallbacks** keep a rare model refusal from breaking a run.

## Tech stack

Python 3.12 · FastAPI · Pydantic · Claude (Anthropic SDK, structured outputs, server-side fallbacks) ·
Crustdata · Olostep · GitHub REST API · SQLite · n8n · pytest · Keploy

## Setup

Requires Python 3.12 and [uv](https://docs.astral.sh/uv/).

```bash
cd backend
uv sync
cp .env.example .env        # then fill in your API keys
uv run pytest               # unit tests, no network or credits needed
```

### Run the web app

```bash
# terminal 1
cd backend && uv run uvicorn app.main:app --port 8000
# terminal 2
cd frontend && npm install && npm run dev      # open http://localhost:3000
```

With no API keys the app runs in **demo mode**: fictional sample candidates and rule-based stand-ins for
the agents, clearly labelled in the UI. Add keys to `backend/.env` and it switches to Crustdata and Claude
automatically (or force it with `DEMO_MODE=true|false`).

### Try a search from the command line

```bash
# Preview the Crustdata request (no credits spent)
uv run python -m scripts.first_search --spec samples/backend_pune.json --dry-run

# Real search from a ready-made spec (Crustdata key only)
uv run python -m scripts.first_search --spec samples/backend_pune.json --limit 5

# Full flow from a free-text brief (needs a Claude key too)
uv run python -m scripts.first_search --brief "Backend dev in Pune, 3+ years Python and Django" --limit 5
```

### Run the API

```bash
uv run uvicorn app.main:app --reload --port 8000
```

| Endpoint | Purpose |
|---|---|
| `GET /health` | Which API keys are configured |
| `POST /api/runs` `{"brief": "...", "limit": 10}` | Start a full pipeline run (or pass `spec` instead of `brief`) |
| `GET /api/runs/{id}/events` | Live progress as server-sent events |
| `GET /api/runs/{id}` | Ranked shortlist with evidence, verdicts and outreach drafts |
| `PATCH /api/outreach/{id}` | Edit a draft before approving |
| `POST /api/outreach/{id}/approve` `{"to_email", "approved_by"}` | Approve and hand to n8n |
| `POST /api/outreach/{id}/reject` | Reject a draft |
| `POST /api/intake`, `POST /api/source` | Run single steps on their own |

n8n setup: see [automation/README.md](automation/README.md).

## Responsible use

- Candidate data comes from Crustdata's licensed people data. Cached responses stay local (`backend/data/`, git-ignored).
- **No message is ever sent automatically.** Every outreach draft waits for a human to approve it.
- During the hackathon, demo outreach goes only to our own test addresses, never to real candidates.

## Evaluation

```bash
uv run python -m evals.run_evals --suite all --estimate   # how many model calls it will make
uv run python -m evals.run_evals --suite all              # writes evals/results/latest.md
```

- **Accuracy:** 8 labelled cases (strong match, wrong city, too junior, adjacent skills, GitHub-only
  evidence, title-only, and a **prompt-injection** portfolio). Reports verdict accuracy, the **false
  "met" rate** (claiming a skill the evidence doesn't show), claims supported after fact-check, and
  invalid citations caught.
- **Bias:** identical evidence with 6 different names and genders; the score spread should be 0.

Results: *to be filled in from `evals/results/latest.md` after the first run.*

## Tests

`uv run pytest` runs 17 tests with a scripted stand-in for the model, so they need no keys or credits.
They cover the search builder, caching, citation guardrails, fact-check removal, scoring, the full
pipeline, failure isolation, and the approval allowlist. CI runs them on every push.
