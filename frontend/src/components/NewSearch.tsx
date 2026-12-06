"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { ArrowUp } from "lucide-react";
import { api } from "@/lib/api";
import { Spinner, cx } from "@/components/ui";

const EXAMPLES = [
  {
    label: "Backend · Pune",
    brief:
      "We're Acme Pay, a 20-person fintech in Pune. We need a backend engineer with 3-8 years of experience in Python and Django. PostgreSQL, AWS and Docker are a plus. Budget 18-28 LPA, on-site in Pune.",
  },
  {
    label: "Full stack · Bengaluru",
    brief:
      "Early-stage D2C startup in Bengaluru hiring a full stack engineer, 2-5 years, React and Node.js. TypeScript and Docker nice to have. Hybrid.",
  },
  {
    label: "Data engineer · remote",
    brief:
      "Logistics company looking for a data engineer with 4+ years of Python and SQL, Kafka experience preferred. Remote within India is fine.",
  },
  {
    label: "Product designer · Mumbai",
    brief:
      "Consumer app startup in Mumbai hiring a product designer, 2-6 years, strong in Figma and user research. Mobile app experience is a plus. Hybrid, 15-25 LPA.",
  },
  {
    label: "Sales manager · Delhi",
    brief:
      "B2B SaaS company in Delhi NCR needs a sales manager with 5+ years selling software to SMBs. CRM experience (HubSpot or Salesforce) required, team handling a plus.",
  },
  {
    label: "Accountant · Hyderabad",
    brief:
      "Small manufacturing business in Hyderabad hiring an accountant, 3-7 years, Tally and GST filing required. CA Inter preferred. On-site.",
  },
];

export function NewSearch() {
  const router = useRouter();
  const [brief, setBrief] = useState("");
  const [limit, setLimit] = useState(10);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function start() {
    if (brief.trim().length < 15) {
      setError("Add a bit more: title, skills, location and experience.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const { run_id } = await api.startRun({ brief: brief.trim(), limit, outreach_top_n: 3 });
      router.push(`/runs/${run_id}`);
      // Reset once navigation has had time to start, so the button is usable again if this
      // page is shown again (back button, cached route) instead of staying on "Starting".
      setTimeout(() => setBusy(false), 1500);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
      setBusy(false);
    }
  }

  return (
    <div>
      <div className="ring-gradient glass rounded-3xl p-1.5 shadow-[0_0_80px_-20px] shadow-violet-600/50">
        <div className="rounded-[20px] bg-bg-soft/80">
          <textarea
            value={brief}
            onChange={(e) => setBrief(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) start();
            }}
            rows={3}
            aria-label="Describe the role"
            placeholder="Describe the role like you'd tell a recruiter…"
            className="w-full resize-none bg-transparent px-5 pb-2 pt-5 text-[15px] leading-relaxed text-fg placeholder:text-faint focus:outline-none"
          />
          <div className="flex items-center justify-between gap-3 px-3 pb-3">
            <label className="flex items-center gap-2 pl-2 font-mono text-[11px] uppercase tracking-[0.14em] text-muted">
              Screen
              <select
                value={limit}
                onChange={(e) => setLimit(Number(e.target.value))}
                className="rounded-md border border-line bg-white/[0.04] px-1.5 py-0.5 text-fg focus:outline-none"
              >
                {[5, 10, 15, 25].map((n) => (
                  <option key={n} value={n} className="bg-bg">{n}</option>
                ))}
              </select>
              candidates
            </label>
            <button
              type="button"
              onClick={start}
              disabled={busy}
              aria-label="Start search"
              className="flex h-10 items-center gap-2 rounded-xl bg-gradient-to-r from-violet-600 to-indigo-500 px-4 text-sm font-semibold text-white shadow-[0_0_24px_-4px] shadow-violet-500/70 transition hover:brightness-110 disabled:opacity-50"
            >
              {busy ? <Spinner /> : <ArrowUp className="h-4 w-4" />}
              {busy ? "Starting" : "Run agents"}
            </button>
          </div>
        </div>
      </div>
      <div className="mt-4 flex flex-wrap items-center justify-center gap-2">
        {EXAMPLES.map((ex) => (
          <button
            key={ex.label}
            type="button"
            onClick={() => setBrief(ex.brief)}
            className={cx(
              "rounded-full border border-line bg-white/[0.03] px-3 py-1 text-xs text-muted transition hover:border-violet-400/40 hover:text-fg",
              brief === ex.brief && "border-violet-400/50 text-fg",
            )}
          >
            {ex.label}
          </button>
        ))}
      </div>
      {error && <p className="mt-3 text-center text-sm text-rose-300">{error}</p>}
    </div>
  );
}
