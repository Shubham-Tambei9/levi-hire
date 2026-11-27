"use client";

import { useEffect } from "react";
import { AlertTriangle, BadgeCheck, Crown, X } from "lucide-react";
import type { Criterion, ScreenedCandidate } from "@/lib/api";
import { shortLabel } from "@/components/CandidateCard";
import { Eyebrow, ScoreBar, VERDICT_STYLE, cx, scoreTone } from "@/components/ui";

const gridCols = (n: number) => ({ gridTemplateColumns: `180px repeat(${n}, minmax(200px, 1fr))` });

function CompareRow({ label, children, n }: { label: string; children: React.ReactNode; n: number }) {
  return (
    <div className="grid items-start border-t border-line" style={gridCols(n)}>
      <div className="px-4 py-3 font-mono text-[10px] uppercase tracking-[0.14em] text-faint">{label}</div>
      {children}
    </div>
  );
}

/** Side-by-side comparison of 2-3 shortlisted candidates. */
export function CompareView({
  items, criteria, onClose, onOpen,
}: {
  items: ScreenedCandidate[];
  criteria: Criterion[];
  onClose: () => void;
  onOpen: (candidateId: string) => void;
}) {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    document.body.style.overflow = "hidden";
    return () => {
      window.removeEventListener("keydown", onKey);
      document.body.style.overflow = "";
    };
  }, [onClose]);

  const best = Math.max(...items.map((i) => i.score));
  const cols = gridCols(items.length);

  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center overflow-y-auto bg-black/70 p-4 backdrop-blur-sm sm:p-8" onClick={onClose}>
      <div
        role="dialog"
        aria-modal="true"
        aria-label="Compare candidates"
        onClick={(e) => e.stopPropagation()}
        className="glass animate-slide-in w-full max-w-5xl overflow-hidden rounded-3xl bg-bg-soft"
      >
        <div className="flex items-center justify-between border-b border-line px-5 py-4">
          <div>
            <Eyebrow>Compare</Eyebrow>
            <p className="mt-1 text-lg font-semibold">{items.length} candidates side by side</p>
          </div>
          <button type="button" onClick={onClose} aria-label="Close" className="rounded-lg p-2 text-muted hover:bg-white/[0.06] hover:text-fg">
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="thin-scroll overflow-x-auto">
          <div className="min-w-[640px]">
            {/* Header row */}
            <div className="grid" style={cols}>
              <div />
              {items.map((sc) => {
                const top = sc.score === best;
                return (
                  <div key={sc.candidate.source_id} className="p-3">
                    <div className={cx("rounded-2xl p-4", top ? "ring-gradient bg-white/[0.05]" : "bg-white/[0.02]")}>
                      <div className="flex items-center justify-between">
                        <span className={cx("font-mono text-3xl font-semibold tabular-nums", scoreTone(sc.score).text)}>{Math.round(sc.score)}</span>
                        {top && <Crown className="h-4 w-4 text-amber-200" aria-label="Highest score" />}
                      </div>
                      <ScoreBar score={sc.score} className="mt-2" />
                      <p className="mt-3 truncate font-semibold">{sc.candidate.name}</p>
                      <p className="truncate text-xs text-muted">{sc.candidate.headline}</p>
                      <button
                        type="button"
                        onClick={() => onOpen(sc.candidate.source_id)}
                        className="mt-3 text-xs font-medium text-cyan-300 hover:underline"
                      >
                        Open profile →
                      </button>
                    </div>
                  </div>
                );
              })}
            </div>

            <CompareRow n={items.length}label="Current role">
              {items.map((sc) => (
                <div key={sc.candidate.source_id} className="px-4 py-3 text-sm text-zinc-300">
                  {sc.candidate.current_roles[0] ? `${sc.candidate.current_roles[0].title} · ${sc.candidate.current_roles[0].company}` : "—"}
                </div>
              ))}
            </CompareRow>
            <CompareRow n={items.length}label="Location">
              {items.map((sc) => <div key={sc.candidate.source_id} className="px-4 py-3 text-sm text-zinc-300">{sc.candidate.location ?? "—"}</div>)}
            </CompareRow>
            <CompareRow n={items.length}label="Experience">
              {items.map((sc) => (
                <div key={sc.candidate.source_id} className="px-4 py-3 font-mono text-sm text-zinc-300">
                  {sc.candidate.years_of_experience != null ? `${sc.candidate.years_of_experience} yrs` : "—"}
                </div>
              ))}
            </CompareRow>

            {criteria.map((cr) => (
              <CompareRow n={items.length}key={cr.id} label={`${shortLabel(cr)}${cr.kind === "nice_to_have" ? " · nice" : ""}`}>
                {items.map((sc) => {
                  const a = sc.assessments.find((x) => x.criterion_id === cr.id);
                  const v = VERDICT_STYLE[a?.verdict ?? "not_evidenced"];
                  return (
                    <div key={sc.candidate.source_id} className="px-4 py-3" title={a?.reasoning}>
                      <span className="flex items-center gap-2 text-sm">
                        <span className={cx("h-2 w-2 rounded-full", v.dot)} />
                        <span className={a?.verdict === "not_evidenced" || !a ? "text-faint" : "text-zinc-200"}>{v.label}</span>
                      </span>
                    </div>
                  );
                })}
              </CompareRow>
            ))}

            <CompareRow n={items.length}label="Claims verified">
              {items.map((sc) => (
                <div key={sc.candidate.source_id} className="px-4 py-3 font-mono text-sm">
                  <span className="text-emerald-300">{sc.claims_supported}</span>
                  <span className="text-faint">/{sc.claims_total}</span>
                  {sc.removed_claims.length > 0 && <span className="ml-2 text-rose-300">−{sc.removed_claims.length} removed</span>}
                </div>
              ))}
            </CompareRow>
            <CompareRow n={items.length}label="Strengths">
              {items.map((sc) => (
                <ul key={sc.candidate.source_id} className="space-y-1.5 px-4 py-3">
                  {sc.strengths.map((s) => (
                    <li key={s.text} className="flex gap-2 text-xs text-zinc-300">
                      <BadgeCheck className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-300" />
                      {s.text}
                    </li>
                  ))}
                  {sc.strengths.length === 0 && <li className="text-xs text-faint">None verified</li>}
                </ul>
              ))}
            </CompareRow>
            <CompareRow n={items.length}label="Ask about">
              {items.map((sc) => (
                <ul key={sc.candidate.source_id} className="space-y-1.5 px-4 py-3">
                  {sc.concerns.map((c) => (
                    <li key={c} className="flex gap-2 text-xs text-zinc-400">
                      <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-300" />
                      {c}
                    </li>
                  ))}
                  {sc.concerns.length === 0 && <li className="text-xs text-faint">Nothing flagged</li>}
                </ul>
              ))}
            </CompareRow>
          </div>
        </div>
      </div>
    </div>
  );
}
