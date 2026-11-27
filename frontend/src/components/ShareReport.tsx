"use client";

import { useEffect, useRef, useState } from "react";
import { Eye, Printer } from "lucide-react";
import { api, type Criterion, type SharedReport } from "@/lib/api";
import { shortLabel } from "@/components/CandidateCard";
import { Spinner, cx } from "@/components/ui";

const VERDICT_LIGHT = {
  met: { label: "Met", dot: "bg-emerald-500", text: "text-emerald-700" },
  partial: { label: "Partial", dot: "bg-amber-500", text: "text-amber-700" },
  not_evidenced: { label: "No evidence", dot: "bg-zinc-300", text: "text-zinc-400" },
} as const;

function scoreColor(s: number) {
  if (s >= 75) return "text-emerald-600";
  if (s >= 50) return "text-violet-600";
  if (s >= 30) return "text-amber-600";
  return "text-zinc-400";
}

/** Read-only shortlist for a hiring manager: a white "document" that prints as a clean PDF. */
export function ShareReport({ token, autoPrint }: { token: string; autoPrint: boolean }) {
  const [report, setReport] = useState<SharedReport | null>(null);
  const [error, setError] = useState<string | null>(null);
  const printed = useRef(false);

  useEffect(() => {
    api.getShare(token).then(setReport).catch((e) => setError(e.message));
  }, [token]);

  useEffect(() => {
    if (report && autoPrint && !printed.current) {
      printed.current = true;
      setTimeout(() => window.print(), 500); // let fonts and layout settle first
    }
  }, [report, autoPrint]);

  if (error) {
    return (
      <div className="mx-auto max-w-xl px-4 py-28 text-center">
        <p className="text-lg font-semibold">This link doesn&apos;t work</p>
        <p className="mt-2 text-sm text-muted">{error}</p>
      </div>
    );
  }
  if (!report) {
    return (
      <div className="flex items-center justify-center gap-2 py-32 text-muted">
        <Spinner /> Loading report…
      </div>
    );
  }

  const spec = report.spec;
  const results = [...report.results].sort((a, b) => b.score - a.score);
  const ok = results.filter((r) => !r.error);
  const claims = ok.reduce((a, r) => a + r.claims_total, 0);
  const supported = ok.reduce((a, r) => a + r.claims_supported, 0);
  const removed = ok.reduce((a, r) => a + r.removed_claims.length, 0);
  const top = ok.filter((r) => r.score >= 50);
  const date = new Date(report.created_at * 1000).toLocaleDateString(undefined, { day: "numeric", month: "long", year: "numeric" });
  const location = spec ? (spec.remote_ok ? "Remote OK" : spec.cities.join(", ") || spec.country || "—") : "—";

  return (
    <div className="px-4 py-8 sm:px-6 print:p-0">
      {/* Toolbar (screen only) */}
      <div className="mx-auto mb-5 flex max-w-[880px] items-center justify-between gap-3 print:hidden">
        <span className="flex items-center gap-2 font-mono text-[11px] uppercase tracking-[0.14em] text-muted">
          <Eye className="h-4 w-4" /> Read-only shortlist
        </span>
        <button
          type="button"
          onClick={() => window.print()}
          className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-violet-600 to-indigo-500 px-4 py-2 text-sm font-semibold text-white shadow-[0_0_24px_-4px] shadow-violet-500/60 hover:brightness-110"
        >
          <Printer className="h-4 w-4" /> Save as PDF
        </button>
      </div>

      {/* Document */}
      <article className="mx-auto max-w-[880px] rounded-2xl bg-white px-8 py-10 text-zinc-900 shadow-[0_40px_120px_-30px] shadow-violet-900/60 sm:px-12 print:max-w-none print:rounded-none print:px-0 print:py-0 print:shadow-none">
        <header className="flex items-start justify-between gap-6 border-b border-zinc-200 pb-6">
          <div>
            <p className="font-mono text-[10px] font-semibold uppercase tracking-[0.2em] text-violet-600">Levi Hire · Shortlist report</p>
            <h1 className="mt-2 text-3xl font-semibold tracking-tight">{spec?.title ?? "Shortlist"}</h1>
            <p className="mt-1 text-sm text-zinc-500">
              {[spec?.company_name, location, date].filter(Boolean).join(" · ")}
            </p>
          </div>
          <div className="text-right">
            <p className="font-mono text-[10px] uppercase tracking-[0.16em] text-zinc-400">Report</p>
            <p className="font-mono text-sm text-zinc-600">#{report.id}</p>
          </div>
        </header>

        {/* Summary */}
        <section className="grid grid-cols-2 gap-px overflow-hidden rounded-xl border border-zinc-200 bg-zinc-200 sm:grid-cols-4 mt-6 break-inside-avoid">
          {[
            ["Candidates screened", ok.length],
            ["Recommended (50+)", top.length],
            ["Claims verified", `${supported}/${claims}`],
            ["Removed by fact-check", removed],
          ].map(([label, value]) => (
            <div key={label} className="bg-white px-4 py-3">
              <p className="font-mono text-xl font-semibold tabular-nums">{value}</p>
              <p className="text-[11px] text-zinc-500">{label}</p>
            </div>
          ))}
        </section>

        {spec && (
          <section className="mt-6 break-inside-avoid">
            <h2 className="font-mono text-[10px] font-semibold uppercase tracking-[0.18em] text-zinc-400">The role</h2>
            <p className="mt-2 text-sm leading-relaxed text-zinc-700">{spec.summary}</p>
            <div className="mt-3 flex flex-wrap gap-1.5 text-xs">
              {spec.must_have_skills.map((s) => (
                <span key={s} className="rounded-full bg-violet-50 px-2.5 py-0.5 font-medium text-violet-700 ring-1 ring-inset ring-violet-200">{s}</span>
              ))}
              {spec.nice_to_have_skills.map((s) => (
                <span key={s} className="rounded-full bg-zinc-100 px-2.5 py-0.5 text-zinc-600">{s} · nice to have</span>
              ))}
              {(spec.min_years_experience != null || spec.max_years_experience != null) && (
                <span className="rounded-full bg-zinc-100 px-2.5 py-0.5 text-zinc-600">
                  {spec.min_years_experience ?? 0}{spec.max_years_experience != null ? `–${spec.max_years_experience}` : "+"} years
                </span>
              )}
            </div>
          </section>
        )}

        {/* Ranking table */}
        <section className="mt-8">
          <h2 className="font-mono text-[10px] font-semibold uppercase tracking-[0.18em] text-zinc-400">Ranking</h2>
          <table className="mt-3 w-full text-sm">
            <thead>
              <tr className="border-b border-zinc-200 text-left text-[11px] uppercase tracking-wide text-zinc-400">
                <th className="py-2 pr-3 font-medium">#</th>
                <th className="py-2 pr-3 font-medium">Candidate</th>
                <th className="py-2 pr-3 font-medium">Current role</th>
                <th className="py-2 pr-3 font-medium">Location</th>
                <th className="py-2 text-right font-medium">Score</th>
              </tr>
            </thead>
            <tbody>
              {results.map((r, i) => (
                <tr key={r.candidate.source_id} className="border-b border-zinc-100 break-inside-avoid">
                  <td className="py-2 pr-3 font-mono text-zinc-400">{i + 1}</td>
                  <td className="py-2 pr-3 font-medium">{r.candidate.name}</td>
                  <td className="py-2 pr-3 text-zinc-600">{r.error ? "Screening failed" : r.candidate.current_roles[0]?.title ?? "—"}</td>
                  <td className="py-2 pr-3 text-zinc-600">{r.candidate.location ?? "—"}</td>
                  <td className={cx("py-2 text-right font-mono font-semibold tabular-nums", scoreColor(r.score))}>{Math.round(r.score)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>

        {/* Candidate briefs */}
        <section className="mt-8 space-y-5">
          <h2 className="font-mono text-[10px] font-semibold uppercase tracking-[0.18em] text-zinc-400">Recommended candidates</h2>
          {top.length === 0 && <p className="text-sm text-zinc-500">No candidate scored 50 or more.</p>}
          {top.map((r) => (
            <CandidateBrief key={r.candidate.source_id} r={r} rank={results.indexOf(r) + 1} criteria={report.criteria} />
          ))}
        </section>

        <footer className="mt-10 border-t border-zinc-200 pt-4 text-[11px] leading-relaxed text-zinc-500 break-inside-avoid">
          <p>
            <span className="font-semibold text-zinc-700">How this was made.</span> Candidates were sourced from licensed professional
            data and researched across their profiles, GitHub and portfolios. The screening agent never saw names. Every verdict
            cites its source, a second agent fact-checked each claim and removed anything unsupported, and scores are computed in code
            from the verified verdicts (must-haves ×3, experience ×2, location and nice-to-haves ×1).
          </p>
          <p className="mt-2 font-mono text-[10px] uppercase tracking-[0.14em] text-zinc-400">Levi Hire · confidential · do not forward</p>
        </footer>
      </article>
    </div>
  );
}

function CandidateBrief({ r, rank, criteria }: { r: SharedReport["results"][number]; rank: number; criteria: Criterion[] }) {
  const byId = new Map(criteria.map((c) => [c.id, c]));
  const c = r.candidate;
  const now = c.current_roles[0];
  return (
    <div className="rounded-xl border border-zinc-200 p-5 break-inside-avoid">
      <div className="flex items-start justify-between gap-4">
        <div className="min-w-0">
          <p className="font-mono text-[10px] text-zinc-400">#{rank}</p>
          <p className="text-lg font-semibold">{c.name}</p>
          <p className="text-sm text-zinc-500">
            {[now ? `${now.title} · ${now.company}` : null, c.location, c.years_of_experience != null ? `${c.years_of_experience} yrs` : null]
              .filter(Boolean).join(" · ")}
          </p>
        </div>
        <div className="text-right">
          <p className={cx("font-mono text-3xl font-semibold tabular-nums", scoreColor(r.score))}>{Math.round(r.score)}</p>
          <p className="font-mono text-[10px] text-zinc-400">{r.claims_supported}/{r.claims_total} claims verified</p>
        </div>
      </div>
      <p className="mt-3 text-sm text-zinc-700">{r.summary}</p>
      <div className="mt-3 flex flex-wrap gap-x-4 gap-y-1.5">
        {r.assessments.map((a) => {
          const cr = byId.get(a.criterion_id);
          if (!cr) return null;
          const v = VERDICT_LIGHT[a.verdict];
          return (
            <span key={a.criterion_id} className="flex items-center gap-1.5 text-xs">
              <span className={cx("h-2 w-2 rounded-full", v.dot)} />
              <span className="text-zinc-700">{shortLabel(cr)}</span>
              <span className={v.text}>{v.label}</span>
            </span>
          );
        })}
      </div>
      {(r.strengths.length > 0 || r.concerns.length > 0) && (
        <div className="mt-4 grid gap-4 sm:grid-cols-2">
          <div>
            <p className="text-[11px] font-semibold uppercase tracking-wide text-zinc-400">Verified strengths</p>
            <ul className="mt-1 list-disc space-y-0.5 pl-4 text-sm text-zinc-700">
              {r.strengths.map((s) => <li key={s.text}>{s.text}</li>)}
              {r.strengths.length === 0 && <li className="list-none pl-0 text-zinc-400">None verified</li>}
            </ul>
          </div>
          <div>
            <p className="text-[11px] font-semibold uppercase tracking-wide text-zinc-400">Ask in the first call</p>
            <ul className="mt-1 list-disc space-y-0.5 pl-4 text-sm text-zinc-700">
              {r.concerns.map((x) => <li key={x}>{x}</li>)}
              {r.concerns.length === 0 && <li className="list-none pl-0 text-zinc-400">Nothing flagged</li>}
            </ul>
          </div>
        </div>
      )}
    </div>
  );
}
