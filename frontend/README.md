# Levi Hire: web app

Next.js 16 (App Router) · React 19 · Tailwind CSS 4 · lucide icons.

| Page | What it shows |
|---|---|
| `/` | Hiring brief form, how the six agents work, the safeguards, recent searches |
| `/runs/[id]` | Live pipeline (server-sent events), ranked shortlist with evidence and fact-check results, approval queue, activity log, role spec and scoring rules |
| `/runs` | All searches |
| `/evals` | Latest evaluation results: accuracy, false "met" rate, prompt-injection test, bias test |

## Run

Start the backend first (`cd ../backend && uv run uvicorn app.main:app --port 8000`), then:

```bash
npm install
npm run dev        # http://localhost:3000
```

The API address comes from `NEXT_PUBLIC_API_URL` in `.env.local` (default `http://localhost:8000`).
