"use client";

import { useState } from "react";
import {
  AlertTriangle,
  BadgeCheck,
  Briefcase,
  Database,
  ExternalLink,
  FolderGit2,
  Globe,
  MapPin,
  ShieldX,
  Timer,
} from "lucide-react";
import type { Criterion, Evidence, OutreachRecord, ScreenedCandidate } from "@/lib/api";
import { OutreachCard } from "@/components/OutreachCard";
import { Chip, Eyebrow, Panel, ScoreBar, VERDICT_STYLE, cx, scoreTone } from "@/components/ui";

export function shortLabel(c: Criterion): string {
  const d = c.description;
  if (c.kind === "experience")
    return d.replace(/^Has /, "").replace(/ of relevant professional experience$/, "").replace(" years", " yrs");
  if (c.kind === "location") return d.split("near:")[1]?.trim() ?? "Location";
  return d.split(" with ").pop() ?? d;
}

const SOURCE_ICON = { crustdata_profile: Database, github: FolderGit2, website: Globe } as const;
const SOURCE_LABEL = { crustdata_profile: "Profile · Crustdata", github: "GitHub", website: "Website · Olostep" } as const;

function EvidencePill({ id, onClick, active }: { id: string; onClick: () => void; active?: boolean }) {
  return (
    <button
      type="button"
      onClick={onClick}
      title="Show this source"
      className={cx(
        "rounded-md px-1.5 py-0.5 font-mono text-[10px] font-semibold ring-1 ring-inset transition",
        active ? "bg-cyan-400/15 text-cyan-200 ring-cyan-300/40" : "bg-white/[0.05] text-zinc-400 ring-white/10 hover:text-cyan-200 hover:ring-cyan-300/40",
      )}
    >
      {id}
    </button>
  );
}

/** Full detail for one screened candidate, shown in the right-hand pane. */
export function CandidateDetail({
  sc, rank, criteria, outreach, defaultRecipient, onOutreachChange,
}: {
  sc: ScreenedCandidate;
  rank: number;
  criteria: Criterion[];
  outreach?: OutreachRecord;
  defaultRecipient: string;
  onOutreachChange: (r: OutreachRecord) => void;
}) {
  const [focus, setFocus] = useState<string | null>(null);
  const c = sc.candidate;
  const now = c.current_roles[0];
  const byId = new Map(criteria.map((cr) => [cr.id, cr]));
  const tone = scoreTone(sc.score);

  const show = (id: string) => {
    setFocus(id);
    setTimeout(
      () => document.getElementById(`ev-${c.source_id}-${id}`)?.scrollIntoView({ behavior: "smooth", block: "nearest" }),
      30,
    );
  };

  if (sc.error) {
    return (
      <Panel className="flex items-start gap-4 p-6">
        <ShieldX className="mt-0.5 h-5 w-5 shrink-0 text-rose-300" />
        <div className="min-w-0">
          <p className="font-semibold">{c.name}</p>
          <p className="mt-1 text-sm text-rose-200/80">Screening failed for this candidate. The rest of the search carried on.</p>
          <p className="mt-2 truncate font-mono text-xs text-faint">{sc.error}</p>
        </div>
      </Panel>
    );
  }

  return (
    <div key={c.source_id} className="animate-slide-in space-y-4">
      {/* Header */}
      <Panel className="relative overflow-hidden p-6">
        <div aria-hidden className="pointer-events-none absolute -right-20 -top-24 h-64 w-64 rounded-full bg-violet-600/20 blur-3xl" />
        <div className="relative flex flex-col gap-6 sm:flex-row sm:items-start sm:justify-between">
          <div className="min-w-0">
            <div className="flex items-center gap-2">
              <span className="font-mono text-xs text-faint">#{rank}</span>
              {c.source === "demo" && <Chip tone="amber">Demo profile</Chip>}
            </div>
            <h2 className="mt-1 text-2xl font-semibold tracking-tight">{c.name}</h2>
            {c.headline && <p className="mt-1 text-sm text-muted">{c.headline}</p>}
            <div className="mt-3 flex flex-wrap gap-x-4 gap-y-1.5 text-xs text-muted">
              {now && <span className="flex items-center gap-1.5"><Briefcase className="h-3.5 w-3.5" />{now.title} · {now.company}</span>}
              {c.location && <span className="flex items-center gap-1.5"><MapPin className="h-3.5 w-3.5" />{c.location}</span>}
              {c.years_of_experience != null && <span className="flex items-center gap-1.5"><Timer className="h-3.5 w-3.5" />{c.years_of_experience} yrs</span>}
              {c.github_login && <span className="flex items-center gap-1.5"><FolderGit2 className="h-3.5 w-3.5" />{c.github_login}</span>}
              {c.linkedin_url && (
                <a href={c.linkedin_url} target="_blank" rel="noreferrer" className="flex items-center gap-1 text-cyan-300 hover:underline">
                  Profile <ExternalLink className="h-3 w-3" />
                </a>
              )}
            </div>
          </div>
          <div className="shrink-0 sm:text-right">
            <p className={cx("font-mono text-5xl font-semibold tabular-nums tracking-tight", tone.text)}>{Math.round(sc.score)}</p>
            <ScoreBar score={sc.score} className="mt-2 w-32 sm:ml-auto" />
            <p className="mt-2 font-mono text-[11px] uppercase tracking-[0.14em] text-faint">Match score</p>
          </div>
        </div>
        <p className="relative mt-5 border-t border-line pt-4 text-sm leading-relaxed text-zinc-300">{sc.summary}</p>
        <div className="relative mt-3 flex flex-wrap gap-2">
          <Chip tone={sc.claims_supported === sc.claims_total ? "green" : "cyan"}>
            <BadgeCheck className="h-3.5 w-3.5" /> {sc.claims_supported}/{sc.claims_total} claims verified
          </Chip>
          {sc.removed_claims.length > 0 && <Chip tone="red">{sc.removed_claims.length} removed by fact-check</Chip>}
          <Chip>{sc.evidence.length} source{sc.evidence.length === 1 ? "" : "s"}</Chip>
        </div>
      </Panel>

      {/* Requirements */}
      <Panel className="p-6">
        <Eyebrow className="mb-4">Requirements</Eyebrow>
        <div className="grid gap-2 sm:grid-cols-2">
          {sc.assessments.map((a) => {
            const cr = byId.get(a.criterion_id);
            if (!cr) return null;
            const v = VERDICT_STYLE[a.verdict];
            return (
              <div key={a.criterion_id} className={cx("rounded-xl border p-3", v.tile)}>
                <div className="flex items-center justify-between gap-2">
                  <span className="flex items-center gap-2 text-sm font-medium">
                    <span className={cx("h-2 w-2 rounded-full", v.dot)} />
                    {shortLabel(cr)}
                    {cr.kind === "nice_to_have" && <span className="font-mono text-[10px] uppercase text-faint">nice</span>}
                  </span>
                  <span className="font-mono text-[10px] uppercase tracking-wider text-muted">{v.label}</span>
                </div>
                <p className="mt-1.5 text-xs leading-relaxed text-muted">{a.reasoning}</p>
                {a.evidence_ids.length > 0 && (
                  <div className="mt-2 flex gap-1">
                    {a.evidence_ids.map((id) => <EvidencePill key={id} id={id} active={focus === id} onClick={() => show(id)} />)}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </Panel>

      {/* Strengths / removed / concerns */}
      {(sc.strengths.length > 0 || sc.removed_claims.length > 0 || sc.concerns.length > 0) && (
        <Panel className="grid gap-6 p-6 md:grid-cols-2">
          <div>
            <Eyebrow className="mb-3">Verified strengths</Eyebrow>
            <ul className="space-y-2.5">
              {sc.strengths.map((s) => (
                <li key={s.text} className="flex items-start gap-2.5 text-sm">
                  <BadgeCheck className="mt-0.5 h-4 w-4 shrink-0 text-emerald-300" />
                  <span className="flex-1 text-zinc-200">{s.text}</span>
                  <span className="flex gap-1">{s.evidence_ids.map((id) => <EvidencePill key={id} id={id} active={focus === id} onClick={() => show(id)} />)}</span>
                </li>
              ))}
              {sc.strengths.length === 0 && <li className="text-sm text-faint">None verified.</li>}
            </ul>
            {sc.removed_claims.length > 0 && (
              <div className="mt-5 rounded-xl border border-rose-400/20 bg-rose-500/[0.06] p-3">
                <p className="font-mono text-[10px] uppercase tracking-[0.14em] text-rose-300">Removed by fact-checker</p>
                <ul className="mt-1.5 space-y-1">
                  {sc.removed_claims.map((r) => (
                    <li key={r} className="text-xs text-rose-200/70 line-through decoration-rose-400/70">{r}</li>
                  ))}
                </ul>
              </div>
            )}
          </div>
          <div>
            <Eyebrow className="mb-3">Ask in the first call</Eyebrow>
            <ul className="space-y-2.5">
              {sc.concerns.map((cn) => (
                <li key={cn} className="flex items-start gap-2.5 text-sm text-zinc-300">
                  <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-300" />
                  {cn}
                </li>
              ))}
              {sc.concerns.length === 0 && <li className="text-sm text-faint">Nothing flagged.</li>}
            </ul>
          </div>
        </Panel>
      )}

      {/* Outreach for this candidate */}
      {outreach && <OutreachCard rec={outreach} defaultRecipient={defaultRecipient} onChange={onOutreachChange} />}

      {/* Evidence */}
      <Panel className="p-6">
        <div className="mb-4 flex items-center justify-between">
          <Eyebrow>Sources</Eyebrow>
          <span className="font-mono text-[10px] uppercase tracking-[0.14em] text-faint">Screener saw these without the name</span>
        </div>
        <div className="space-y-2">
          {sc.evidence.map((e: Evidence) => {
            const Icon = SOURCE_ICON[e.source];
            return (
              <details
                key={e.id}
                id={`ev-${c.source_id}-${e.id}`}
                open={focus === e.id || undefined}
                className={cx("group rounded-xl border transition", focus === e.id ? "border-cyan-300/40 bg-cyan-400/[0.04]" : "border-line bg-white/[0.015]")}
              >
                <summary className="flex cursor-pointer list-none items-center justify-between gap-2 px-4 py-3">
                  <span className="flex items-center gap-2.5 text-sm">
                    <span className="font-mono text-xs text-cyan-300">{e.id}</span>
                    <Icon className="h-4 w-4 text-muted" />
                    {SOURCE_LABEL[e.source]}
                  </span>
                  {e.url && (
                    <a href={e.url} target="_blank" rel="noreferrer" onClick={(ev) => ev.stopPropagation()} className="text-xs text-muted hover:text-cyan-300">
                      open ↗
                    </a>
                  )}
                </summary>
                <pre className="thin-scroll max-h-64 overflow-auto whitespace-pre-wrap break-words border-t border-line px-4 py-3 font-mono text-[11px] leading-relaxed text-zinc-400">
                  {e.text}
                </pre>
              </details>
            );
          })}
        </div>
      </Panel>
    </div>
  );
}
