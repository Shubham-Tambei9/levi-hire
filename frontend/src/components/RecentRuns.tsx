"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { ArrowUpRight } from "lucide-react";
import { api, timeAgo, type RunSummary } from "@/lib/api";
import { RunStatusPill, Spinner } from "@/components/ui";

export function RecentRuns({ limit }: { limit?: number }) {
  const [runs, setRuns] = useState<RunSummary[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const load = () => api.listRuns().then(setRuns).catch((e) => setError(String(e.message ?? e)));
    load();
    const t = setInterval(load, 5000);
    return () => clearInterval(t);
  }, []);

  if (error) return <p className="text-sm text-rose-300">{error}</p>;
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

  return (
    <div className="overflow-hidden rounded-2xl border border-line">
      {runs.slice(0, limit).map((r, i) => (
        <Link
          key={r.id}
          href={`/runs/${r.id}`}
          className={`group flex items-center gap-4 bg-white/[0.015] px-5 py-4 transition hover:bg-white/[0.05] ${i ? "border-t border-line" : ""}`}
        >
          <div className="min-w-0 flex-1">
            <p className="truncate text-sm text-fg">{r.brief || "Search from a saved role spec"}</p>
            <p className="mt-1 font-mono text-[11px] text-faint">#{r.id} · {timeAgo(r.created_at)}</p>
          </div>
          <RunStatusPill status={r.status} />
          <ArrowUpRight className="h-4 w-4 text-faint transition group-hover:text-fg" />
        </Link>
      ))}
    </div>
  );
}
