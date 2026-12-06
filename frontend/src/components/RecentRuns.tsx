"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { ArrowUpRight, Trash2 } from "lucide-react";
import { api, timeAgo, type RunSummary } from "@/lib/api";
import { RunStatusPill, Spinner } from "@/components/ui";

export function RecentRuns({ limit }: { limit?: number }) {
  const [runs, setRuns] = useState<RunSummary[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [deleting, setDeleting] = useState<string | null>(null);

  useEffect(() => {
    const load = () => api.listRuns().then(setRuns).catch((e) => setError(String(e.message ?? e)));
    load();
    const t = setInterval(load, 5000);
    return () => clearInterval(t);
  }, []);

  async function remove(r: RunSummary) {
    const label = r.brief ? `"${r.brief.slice(0, 60)}${r.brief.length > 60 ? "…" : ""}"` : `#${r.id}`;
    if (!window.confirm(`Delete this search and its shortlist, outreach drafts and share link?\n\n${label}`)) return;
    setDeleting(r.id);
    setError(null);
    try {
      await api.deleteRun(r.id);
      setRuns((prev) => (prev ? prev.filter((x) => x.id !== r.id) : prev));
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setDeleting(null);
    }
  }

  if (!runs && error) return <p className="text-sm text-rose-300">{error}</p>;
  if (!runs)
    return (
      <div className="flex items-center gap-2 text-sm text-muted">
        <Spinner /> Loading…
      </div>
    );
  if (runs.length === 0)
    return (
      <div className="rounded-2xl border border-dashed border-line px-6 py-10 text-center text-sm text-muted">
        No searches yet. Describe a role above to start one.
      </div>
    );

  const running = (s: string) => s === "started" || s === "running";

  return (
    <div>
      {error && <p className="mb-3 text-sm text-rose-300">{error}</p>}
      <div className="overflow-hidden rounded-2xl border border-line">
        {runs.slice(0, limit).map((r, i) => (
          <div
            key={r.id}
            className={`group flex items-center bg-white/[0.015] transition hover:bg-white/[0.05] ${i ? "border-t border-line" : ""}`}
          >
            <Link href={`/runs/${r.id}`} className="flex min-w-0 flex-1 items-center gap-4 py-4 pl-5 pr-2">
              <div className="min-w-0 flex-1">
                <p className="truncate text-sm text-fg">{r.brief || "Search from a saved role spec"}</p>
                <p className="mt-1 font-mono text-[11px] text-faint">#{r.id} · {timeAgo(r.created_at)}</p>
              </div>
              <RunStatusPill status={r.status} />
              <ArrowUpRight className="h-4 w-4 text-faint transition group-hover:text-fg" />
            </Link>
            <button
              type="button"
              onClick={() => remove(r)}
              disabled={deleting === r.id || running(r.status)}
              title={running(r.status) ? "Wait for the search to finish before deleting it" : "Delete this search"}
              aria-label="Delete this search"
              className="mr-3 rounded-lg p-2 text-faint transition hover:bg-rose-500/10 hover:text-rose-300 disabled:cursor-not-allowed disabled:opacity-40 disabled:hover:bg-transparent disabled:hover:text-faint"
            >
              {deleting === r.id ? <Spinner /> : <Trash2 className="h-4 w-4" />}
            </button>
          </div>
        ))}
      </div>
    </div>
  );
}
