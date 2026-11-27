"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { ArrowLeft, Check, ChevronDown, GitCompareArrows, Inbox, Search, TerminalSquare, X } from "lucide-react";
import { CompareView } from "@/components/CompareView";
import { ShareMenu } from "@/components/ShareMenu";
import { DEFAULT_FILTERS, applyFilters, isFiltered, type ShortlistFilters } from "@/lib/shortlist";
import {
  api,
  timeAgo,
  type Criterion,
  type Health,
  type OutreachRecord,
  type RunDetail,
} from "@/lib/api";
import { CandidateDetail, shortLabel } from "@/components/CandidateCard";
import { Chip, Eyebrow, Panel, RunStatusPill, ScoreBar, Spinner, cx, scoreTone } from "@/components/ui";

type StageKey = "intake" | "sourcing" | "screening" | "outreach";
type StageState = { status: "pending" | "running" | "done"; detail?: string };
type LogLine = { at: number; agent: string; text: string; tone?: "ok" | "err" | "info" };

const STAGES: { key: StageKey; label: string; running: string }[] = [
  { key: "intake", label: "Intake", running: "Reading the brief" },
  { key: "sourcing", label: "Sourcing", running: "Searching profiles" },
  { key: "screening", label: "Research · Screen · Fact-check", running: "Verifying evidence" },
  { key: "outreach", label: "Outreach", running: "Drafting messages" },
];

const initialStages = (): Record<StageKey, StageState> => ({
  intake: { status: "pending" },
  sourcing: { status: "pending" },
  screening: { status: "pending" },
  outreach: { status: "pending" },
});

function parse(e: Event): Record<string, unknown> {
  try {
    return JSON.parse((e as MessageEvent).data ?? "{}");
  } catch {
    return {};
  }
}

export function RunView({ id }: { id: string }) {
  const [run, setRun] = useState<RunDetail | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [stages, setStages] = useState(initialStages);
  const [criteria, setCriteria] = useState<Criterion[]>([]);
  const [log, setLog] = useState<LogLine[]>([]);
  const [selected, setSelected] = useState<string | null>(null);
  const [logOpen, setLogOpen] = useState(true);
  const [filters, setFilters] = useState<ShortlistFilters>(DEFAULT_FILTERS);
  const [compareIds, setCompareIds] = useState<string[]>([]);
  const [compareOpen, setCompareOpen] = useState(false);
  const [health, setHealth] = useState<Health | null>(null);
  const refetchTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const logBox = useRef<HTMLDivElement | null>(null);

  const refetch = useCallback(() => {
    api.getRun(id).then(setRun).catch((e) => setLoadError(e.message));
  }, [id]);

  const scheduleRefetch = useCallback(() => {
    if (refetchTimer.current) return;
    refetchTimer.current = setTimeout(() => {
      refetchTimer.current = null;
      refetch();
    }, 600);
  }, [refetch]);

  useEffect(() => {
    refetch();
    api.health().then(setHealth).catch(() => {});
  }, [refetch]);

  // Live progress over server-sent events (the server replays history, so reloads are safe).
  // The page remounts this component per run id, so state starts fresh for each run.
  useEffect(() => {
    const es = new EventSource(api.eventsUrl(id));
    const say = (agent: string, text: string, tone?: LogLine["tone"]) =>
      setLog((l) => [...l, { at: Date.now(), agent, text, tone }]);

    es.addEventListener("stage", (e) => {
      const d = parse(e);
      const key = d.stage as StageKey;
      const done = d.status === "done";
      let detail: string | undefined;
      if (key === "intake") say("intake", done ? "Role spec ready." : "Reading the hiring brief…", done ? "ok" : undefined);
      if (key === "sourcing") {
        if (done) {
          detail = `${d.count} profiles`;
          say("sourcing", `Found ${d.count} candidates${d.total_matches != null ? ` (${Number(d.total_matches).toLocaleString()} matches)` : ""}${d.credits_used ? ` · ${d.credits_used} credits` : ""}${d.from_cache ? " · cached" : ""}.`, "ok");
        } else say("sourcing", "Querying Crustdata person search…");
      }
      if (key === "screening") say("screening", done ? "All candidates screened and fact-checked." : `Researching and screening ${d.count} candidates in parallel…`, done ? "ok" : undefined);
      if (key === "outreach") say("outreach", done ? "Drafts are waiting for your approval." : `Drafting outreach for the top ${d.count}…`, done ? "ok" : undefined);
      setStages((s) => ({ ...s, [key]: { status: done ? "done" : "running", detail: detail ?? s[key]?.detail } }));
    });
    es.addEventListener("criteria", (e) => setCriteria((parse(e).criteria as Criterion[]) ?? []));
    es.addEventListener("candidate", (e) => {
      const d = parse(e);
      if (d.error) say("screening", `${d.name}: failed (${d.error}). Continuing.`, "err");
      else say("fact-check", `${d.name} → score ${d.score}, ${d.claims_supported}/${d.claims_total} claims verified.`);
      scheduleRefetch();
    });
    es.addEventListener("outreach_drafted", (e) => {
      say("outreach", `Draft ready for ${parse(e).name}.`, "ok");
      scheduleRefetch();
    });
    es.addEventListener("outreach_failed", (e) => say("outreach", `Draft failed: ${parse(e).error}`, "err"));
    es.addEventListener("done", () => {
      say("system", "Search complete.", "ok");
      es.close();
      refetch();
    });
    es.addEventListener("error", (e) => {
      if (e instanceof MessageEvent && e.data) {
        say("system", `Run failed: ${parse(e).message}`, "err");
        es.close();
        refetch();
      }
    });
    es.onerror = () => {
      if (es.readyState === EventSource.CLOSED) refetch();
    };
    return () => es.close();
  }, [id, refetch, scheduleRefetch]);

  useEffect(() => {
    const box = logBox.current;
    if (box) box.scrollTop = box.scrollHeight; // scroll the log only, never the page
  }, [log.length]);

  const results = useMemo(() => run?.results ?? [], [run]);
  const outreach = useMemo(() => run?.outreach ?? [], [run]);
  const outreachByCandidate = useMemo(() => new Map(outreach.map((o) => [o.candidate_id, o])), [outreach]);
  const pending = outreach.filter((o) => o.status === "pending_approval");
  const stats = useMemo(() => {
    const ok = results.filter((r) => !r.error);
    return {
      screened: ok.length,
      claims: ok.reduce((a, r) => a + r.claims_total, 0),
      supported: ok.reduce((a, r) => a + r.claims_supported, 0),
      removed: ok.reduce((a, r) => a + r.removed_claims.length, 0),
    };
  }, [results]);

  // Criteria stream in live; for finished runs they also come with the run detail.
  const allCriteria = useMemo(() => (criteria.length ? criteria : run?.criteria ?? []), [criteria, run]);
  const visible = useMemo(() => applyFilters(results, allCriteria, filters), [results, allCriteria, filters]);
  const rankOf = useMemo(() => new Map(results.map((r, i) => [r.candidate.source_id, i + 1])), [results]);
  const compareItems = compareIds
    .map((cid) => results.find((r) => r.candidate.source_id === cid))
    .filter((r): r is NonNullable<typeof r> => !!r && !r.error);
  const toggleCompare = (cid: string) =>
    setCompareIds((ids) => (ids.includes(cid) ? ids.filter((x) => x !== cid) : ids.length >= 3 ? ids : [...ids, cid]));

  const activeId = selected ?? visible[0]?.candidate.source_id ?? results[0]?.candidate.source_id ?? null;
  const activeIndex = results.findIndex((r) => r.candidate.source_id === activeId);
  const active = activeIndex >= 0 ? results[activeIndex] : null;

  const updateOutreach = (r: OutreachRecord) =>
    setRun((cur) => (cur ? { ...cur, outreach: cur.outreach.map((o) => (o.id === r.id ? r : o)) } : cur));

  if (loadError && !run) {
    return (
      <div className="mx-auto max-w-3xl px-4 py-24 text-center">
        <p className="text-lg font-semibold">Couldn&apos;t load this search</p>
        <p className="mt-2 text-sm text-muted">{loadError}</p>
        <Link href="/" className="mt-6 inline-block text-sm text-cyan-300 hover:underline">Start a new search</Link>
      </div>
    );
  }
  if (!run) {
    return (
      <div className="flex items-center justify-center gap-2 py-32 text-muted">
        <Spinner /> Loading search…
      </div>
    );
  }

  const spec = run.spec;
  const running = run.status === "running" || run.status === "queued";
  const recipient = health?.allowed_recipients[0] ?? "";

  return (
    <div className="relative">
      <div aria-hidden className="pointer-events-none absolute inset-x-0 top-0 h-80 bg-gradient-to-b from-violet-600/[0.12] to-transparent" />
      <div className="relative mx-auto max-w-7xl px-4 py-6 sm:px-6">
        {/* Header */}
        <div className="flex flex-col gap-5 lg:flex-row lg:items-end lg:justify-between">
          <div className="min-w-0">
            <Link href="/runs" className="inline-flex items-center gap-1.5 font-mono text-[11px] uppercase tracking-[0.14em] text-muted hover:text-fg">
              <ArrowLeft className="h-3.5 w-3.5" /> Searches
            </Link>
            <div className="mt-3 flex flex-wrap items-center gap-3">
              <h1 className="text-3xl font-semibold tracking-tight">
                {spec?.title ?? "New search"}
                {spec?.cities.length ? <span className="text-muted"> · {spec.cities[0]}</span> : null}
              </h1>
              <RunStatusPill status={run.status} />
            </div>
            <p className="mt-1.5 font-mono text-[11px] text-faint">#{run.id} · started {timeAgo(run.created_at)}</p>
          </div>
          <div className="flex flex-wrap items-center gap-3">
          <ShareMenu runId={run.id} disabled={results.length === 0} />
          <div className="grid grid-cols-4 gap-px overflow-hidden rounded-2xl border border-line bg-line">
            {[
              ["Screened", stats.screened],
              ["Verified", `${stats.supported}/${stats.claims}`],
              ["Removed", stats.removed],
              ["To approve", pending.length],
            ].map(([label, value]) => (
              <div key={label} className="bg-bg-soft px-4 py-2.5">
                <p className={cx("font-mono text-lg font-semibold tabular-nums", label === "Removed" && Number(value) > 0 && "text-rose-300", label === "To approve" && Number(value) > 0 && "text-amber-200")}>
                  {value}
                </p>
                <p className="font-mono text-[10px] uppercase tracking-[0.14em] text-faint">{label}</p>
              </div>
            ))}
          </div>
          </div>
        </div>

        {run.status === "failed" && (
          <div className="mt-5 rounded-2xl border border-rose-400/25 bg-rose-500/[0.07] px-5 py-4 text-sm text-rose-200">
            <p className="font-semibold">This search stopped early</p>
            <p className="mt-1 font-mono text-xs opacity-80">{run.error}</p>
          </div>
        )}

        {/* Pipeline track */}
        <Panel className="mt-6 px-5 py-4">
          <div className="grid gap-4 md:grid-cols-4">
            {STAGES.map(({ key, label, running: runningText }) => {
              const effective: StageState["status"] = run.status === "done" ? "done" : stages[key].status;
              return (
                <div key={key}>
                  <div className="flex items-center gap-2.5">
                    <span
                      className={cx(
                        "flex h-5 w-5 items-center justify-center rounded-full border",
                        effective === "pending" && "border-white/15",
                        effective === "running" && "border-violet-400/60 text-violet-300",
                        effective === "done" && "border-emerald-400/50 bg-emerald-400/15 text-emerald-300",
                      )}
                    >
                      {effective === "done" ? <Check className="h-3 w-3" /> : effective === "running" ? <Spinner className="h-3 w-3" /> : null}
                    </span>
                    <span className={cx("text-sm font-medium", effective === "pending" ? "text-faint" : "text-fg")}>{label}</span>
                  </div>
                  <div className="mt-3 h-[3px] overflow-hidden rounded-full bg-white/[0.06]">
                    <div
                      className={cx(
                        "h-full rounded-full transition-all duration-500",
                        effective === "done" && "w-full bg-gradient-to-r from-violet-500 to-cyan-400",
                        effective === "running" && "animate-shimmer w-full",
                        effective === "pending" && "w-0",
                      )}
                    />
                  </div>
                  <p className="mt-2 font-mono text-[10px] uppercase tracking-[0.12em] text-faint">
                    {effective === "running" ? runningText : stages[key].detail ?? (effective === "done" ? "done" : "waiting")}
                  </p>
                </div>
              );
            })}
          </div>
        </Panel>

        {/* Two-pane body */}
        <div className="mt-6 grid gap-6 lg:grid-cols-[360px_minmax(0,1fr)]">
          <div className="space-y-4 lg:sticky lg:top-20 lg:self-start">
            <Panel className="overflow-hidden">
              <div className="flex items-center justify-between border-b border-line px-4 py-3">
                <Eyebrow>Shortlist</Eyebrow>
                {pending.length > 0 && (
                  <button
                    type="button"
                    onClick={() => setSelected(pending[0].candidate_id)}
                    className="flex items-center gap-1.5 rounded-full bg-amber-300/10 px-2.5 py-0.5 text-xs font-medium text-amber-200 ring-1 ring-inset ring-amber-300/25 hover:bg-amber-300/20"
                  >
                    <Inbox className="h-3.5 w-3.5" /> {pending.length} to approve
                  </button>
                )}
              </div>

              {/* Filters */}
              <div className="space-y-2 border-b border-line px-3 py-3">
                <label className="flex items-center gap-2 rounded-lg border border-line bg-white/[0.03] px-2.5 py-1.5 focus-within:border-violet-400/50">
                  <Search className="h-3.5 w-3.5 text-faint" />
                  <input
                    value={filters.query}
                    onChange={(e) => setFilters((f) => ({ ...f, query: e.target.value }))}
                    placeholder="Search name, role, company…"
                    aria-label="Search the shortlist"
                    className="min-w-0 flex-1 bg-transparent text-xs text-fg placeholder:text-faint focus:outline-none"
                  />
                </label>
                <div className="flex flex-wrap items-center gap-1.5">
                  {([0, 50, 75] as const).map((s) => (
                    <button
                      key={s}
                      type="button"
                      onClick={() => setFilters((f) => ({ ...f, minScore: s }))}
                      className={cx(
                        "rounded-full px-2.5 py-0.5 font-mono text-[11px] transition",
                        filters.minScore === s ? "bg-violet-500/20 text-violet-100 ring-1 ring-inset ring-violet-400/40" : "text-muted hover:text-fg",
                      )}
                    >
                      {s === 0 ? "All" : `${s}+`}
                    </button>
                  ))}
                  <button
                    type="button"
                    onClick={() => setFilters((f) => ({ ...f, allMustHaves: !f.allMustHaves }))}
                    className={cx(
                      "rounded-full px-2.5 py-0.5 font-mono text-[11px] transition",
                      filters.allMustHaves ? "bg-emerald-400/15 text-emerald-200 ring-1 ring-inset ring-emerald-400/40" : "text-muted hover:text-fg",
                    )}
                  >
                    All must-haves met
                  </button>
                  {isFiltered(filters) && (
                    <button type="button" onClick={() => setFilters(DEFAULT_FILTERS)} className="ml-auto flex items-center gap-1 font-mono text-[11px] text-faint hover:text-fg">
                      <X className="h-3 w-3" /> clear
                    </button>
                  )}
                </div>
                {isFiltered(filters) && (
                  <p className="font-mono text-[10px] uppercase tracking-[0.14em] text-faint">
                    Showing {visible.length} of {results.length}
                  </p>
                )}
              </div>

              <ol className="thin-scroll max-h-[56vh] overflow-y-auto p-2">
                {visible.map((sc) => {
                  const cid = sc.candidate.source_id;
                  const isActive = cid === activeId;
                  const draft = outreachByCandidate.get(cid);
                  const inCompare = compareIds.includes(cid);
                  const compareFull = compareIds.length >= 3 && !inCompare;
                  return (
                    <li key={cid} className="animate-slide-in flex items-start gap-1">
                      <button
                        type="button"
                        onClick={() => toggleCompare(cid)}
                        disabled={!!sc.error || compareFull}
                        aria-pressed={inCompare}
                        aria-label={`${inCompare ? "Remove" : "Add"} ${sc.candidate.name} ${inCompare ? "from" : "to"} comparison`}
                        title={compareFull ? "Compare up to 3" : "Compare"}
                        className={cx(
                          "mt-3 flex h-4 w-4 shrink-0 items-center justify-center rounded border transition disabled:opacity-30",
                          inCompare ? "border-cyan-300/70 bg-cyan-400/20 text-cyan-100" : "border-white/20 hover:border-cyan-300/60",
                        )}
                      >
                        {inCompare && <Check className="h-3 w-3" />}
                      </button>
                      <button
                        type="button"
                        onClick={() => setSelected(cid)}
                        className={cx(
                          "min-w-0 flex-1 rounded-xl px-3 py-2.5 text-left transition",
                          isActive ? "ring-gradient bg-white/[0.06]" : "hover:bg-white/[0.04]",
                        )}
                      >
                        <div className="flex items-center gap-3">
                          <span className="w-5 font-mono text-xs text-faint">{rankOf.get(cid)}</span>
                          <div className="min-w-0 flex-1">
                            <div className="flex items-center gap-2">
                              <p className="truncate text-sm font-medium">{sc.candidate.name}</p>
                              {draft?.status === "pending_approval" && <span className="h-1.5 w-1.5 shrink-0 rounded-full bg-amber-300" title="Draft awaiting approval" />}
                              {draft?.status === "approved" || draft?.status === "sent" ? <Check className="h-3.5 w-3.5 shrink-0 text-emerald-300" /> : null}
                            </div>
                            <p className="truncate text-xs text-muted">
                              {sc.error ? "Screening failed" : sc.candidate.current_roles[0]?.title ?? sc.candidate.headline}
                            </p>
                          </div>
                          <span className={cx("font-mono text-sm font-semibold tabular-nums", scoreTone(sc.score).text)}>{Math.round(sc.score)}</span>
                        </div>
                        <ScoreBar score={sc.score} className="ml-8 mt-2" />
                      </button>
                    </li>
                  );
                })}
                {running && (
                  <li className="flex items-center gap-3 px-3 py-3 text-xs text-muted">
                    <Spinner className="text-violet-300" /> Screening more candidates…
                  </li>
                )}
                {!running && results.length === 0 && (
                  <li className="px-3 py-6 text-center text-sm text-muted">No candidates matched.</li>
                )}
                {results.length > 0 && visible.length === 0 && (
                  <li className="px-3 py-6 text-center text-sm text-muted">No candidates match these filters.</li>
                )}
              </ol>

              {/* Compare bar */}
              <div className="flex items-center justify-between gap-2 border-t border-line px-3 py-2.5">
                <span className="font-mono text-[10px] uppercase tracking-[0.14em] text-faint">
                  {compareIds.length === 0 ? "Tick up to 3 to compare" : `${compareIds.length} selected`}
                </span>
                <div className="flex items-center gap-1">
                  {compareIds.length > 0 && (
                    <button type="button" onClick={() => setCompareIds([])} className="rounded-lg px-2 py-1 text-xs text-muted hover:text-fg">
                      Clear
                    </button>
                  )}
                  <button
                    type="button"
                    disabled={compareItems.length < 2}
                    onClick={() => setCompareOpen(true)}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-cyan-400/10 px-2.5 py-1 text-xs font-semibold text-cyan-200 ring-1 ring-inset ring-cyan-300/30 transition hover:bg-cyan-400/20 disabled:opacity-30"
                  >
                    <GitCompareArrows className="h-3.5 w-3.5" /> Compare
                  </button>
                </div>
              </div>
            </Panel>

            {spec && (
              <Panel className="p-4">
                <Eyebrow className="mb-3">Role spec</Eyebrow>
                <div className="flex flex-wrap gap-1.5">
                  {spec.must_have_skills.map((s) => <Chip key={s} tone="violet">{s}</Chip>)}
                  {spec.nice_to_have_skills.map((s) => <Chip key={s}>{s}</Chip>)}
                </div>
                <dl className="mt-3 space-y-1.5 text-xs">
                  {spec.company_name && <Row label="Company">{spec.company_name}</Row>}
                  <Row label="Location">{spec.remote_ok ? "Remote OK" : spec.cities.join(", ") || spec.country || "—"}</Row>
                  {(spec.min_years_experience != null || spec.max_years_experience != null) && (
                    <Row label="Experience">
                      {spec.min_years_experience ?? 0}{spec.max_years_experience != null ? `–${spec.max_years_experience}` : "+"} yrs
                    </Row>
                  )}
                  {spec.salary_band && <Row label="Budget">{spec.salary_band}</Row>}
                </dl>
                {allCriteria.length > 0 && (
                  <div className="mt-3 border-t border-line pt-3">
                    <p className="mb-1.5 font-mono text-[10px] uppercase tracking-[0.14em] text-faint">Score weights</p>
                    <div className="flex flex-wrap gap-x-3 gap-y-1 font-mono text-[11px] text-muted">
                      {allCriteria.map((c) => <span key={c.id}>{shortLabel(c)} ×{c.weight}</span>)}
                    </div>
                  </div>
                )}
                {spec.open_questions.length > 0 && (
                  <p className="mt-3 rounded-lg bg-amber-300/[0.07] px-2.5 py-2 text-xs text-amber-100/80">
                    Intake would ask: {spec.open_questions.join(" ")}
                  </p>
                )}
              </Panel>
            )}
          </div>

          <div className="min-w-0">
            {active ? (
              <CandidateDetail
                key={active.candidate.source_id}
                sc={active}
                rank={activeIndex + 1}
                criteria={allCriteria}
                outreach={outreachByCandidate.get(active.candidate.source_id)}
                defaultRecipient={recipient}
                onOutreachChange={updateOutreach}
              />
            ) : (
              <Panel className="flex min-h-[320px] flex-col items-center justify-center gap-3 p-10 text-center">
                {running ? (
                  <>
                    <Spinner className="h-6 w-6 text-violet-300" />
                    <p className="text-sm text-muted">Agents are working. The first verified candidate appears here.</p>
                  </>
                ) : (
                  <p className="text-sm text-muted">Nothing to show yet.</p>
                )}
              </Panel>
            )}
          </div>
        </div>

        {compareOpen && compareItems.length >= 2 && (
          <CompareView
            items={compareItems}
            criteria={allCriteria}
            onClose={() => setCompareOpen(false)}
            onOpen={(cid) => {
              setSelected(cid);
              setCompareOpen(false);
            }}
          />
        )}

        {/* Agent log */}
        <div className="mt-6 overflow-hidden rounded-2xl border border-line bg-black/50">
          <button
            type="button"
            onClick={() => setLogOpen((o) => !o)}
            className="flex w-full items-center justify-between border-b border-line px-4 py-2.5"
          >
            <span className="flex items-center gap-2 font-mono text-[11px] uppercase tracking-[0.14em] text-muted">
              <TerminalSquare className="h-4 w-4" /> Agent log
              {running && <span className="h-1.5 w-1.5 rounded-full bg-violet-400 animate-pulse-dot" />}
            </span>
            <ChevronDown className={cx("h-4 w-4 text-muted transition", logOpen && "rotate-180")} />
          </button>
          {logOpen && (
            <div ref={logBox} className="thin-scroll max-h-64 overflow-y-auto px-4 py-3 font-mono text-[12px] leading-6">
              {log.map((l, i) => (
                <div key={i} className="flex gap-3">
                  <span className="shrink-0 text-faint">{new Date(l.at).toLocaleTimeString([], { hour12: false })}</span>
                  <span className={cx("w-24 shrink-0", l.agent === "system" ? "text-cyan-300" : "text-violet-300")}>[{l.agent}]</span>
                  <span className={cx(l.tone === "ok" && "text-emerald-300", l.tone === "err" && "text-rose-300", !l.tone && "text-zinc-300")}>{l.text}</span>
                </div>
              ))}
              {log.length === 0 && <p className="text-faint">waiting for agents…</p>}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

function Row({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="flex items-start justify-between gap-3">
      <dt className="text-faint">{label}</dt>
      <dd className="text-right text-zinc-200">{children}</dd>
    </div>
  );
}
