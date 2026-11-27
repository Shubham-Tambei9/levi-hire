"use client";

import { useEffect, useRef, useState } from "react";
import { Check, ChevronDown, Copy, FileDown, FileSpreadsheet, Link2, Share2 } from "lucide-react";
import { api } from "@/lib/api";
import { Spinner, cx } from "@/components/ui";

/** Export CSV, create a read-only share link, or open the printable PDF report. */
export function ShareMenu({ runId, disabled }: { runId: string; disabled?: boolean }) {
  const [open, setOpen] = useState(false);
  const [link, setLink] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [copied, setCopied] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const ref = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (!open) return;
    const onDown = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false);
    };
    window.addEventListener("mousedown", onDown);
    return () => window.removeEventListener("mousedown", onDown);
  }, [open]);

  async function getLink(): Promise<string | null> {
    if (link) return link;
    setBusy(true);
    setError(null);
    try {
      const { token } = await api.shareRun(runId);
      const url = `${window.location.origin}/share/${token}`;
      setLink(url);
      return url;
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
      return null;
    } finally {
      setBusy(false);
    }
  }

  async function copy() {
    const url = await getLink();
    if (!url) return;
    try {
      await navigator.clipboard.writeText(url);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      /* clipboard blocked: the link is still shown for manual copy */
    }
  }

  async function pdf() {
    const url = await getLink();
    if (url) window.open(`${url}?print=1`, "_blank", "noopener");
  }

  const item = "flex w-full items-start gap-3 rounded-xl px-3 py-2.5 text-left transition hover:bg-white/[0.06]";

  return (
    <div ref={ref} className="relative">
      <button
        type="button"
        disabled={disabled}
        onClick={() => setOpen((o) => !o)}
        className="inline-flex items-center gap-2 rounded-xl bg-white/[0.06] px-3.5 py-2 text-sm font-semibold ring-1 ring-inset ring-white/10 transition hover:bg-white/[0.1] disabled:opacity-40"
      >
        <Share2 className="h-4 w-4" /> Share
        <ChevronDown className={cx("h-3.5 w-3.5 text-muted transition", open && "rotate-180")} />
      </button>

      {open && (
        <div className="glass animate-slide-in absolute right-0 z-30 mt-2 w-80 rounded-2xl bg-bg-soft p-2">
          <button type="button" onClick={copy} className={item}>
            {busy ? <Spinner className="mt-0.5" /> : copied ? <Check className="mt-0.5 h-4 w-4 text-emerald-300" /> : <Link2 className="mt-0.5 h-4 w-4 text-cyan-300" />}
            <span>
              <span className="block text-sm font-medium">{copied ? "Link copied" : "Copy share link"}</span>
              <span className="block text-xs text-muted">Read-only shortlist for the hiring manager. No drafts.</span>
            </span>
          </button>
          <button type="button" onClick={pdf} className={item}>
            <FileDown className="mt-0.5 h-4 w-4 text-violet-300" />
            <span>
              <span className="block text-sm font-medium">Download PDF report</span>
              <span className="block text-xs text-muted">Opens the report and your print dialog.</span>
            </span>
          </button>
          <a href={api.exportCsvUrl(runId)} className={item} onClick={() => setOpen(false)}>
            <FileSpreadsheet className="mt-0.5 h-4 w-4 text-emerald-300" />
            <span>
              <span className="block text-sm font-medium">Export CSV</span>
              <span className="block text-xs text-muted">Every candidate and verdict, for Excel or Sheets.</span>
            </span>
          </a>
          {link && (
            <div className="mt-1 flex items-center gap-2 rounded-xl border border-line bg-black/30 px-3 py-2">
              <input readOnly value={link} onFocus={(e) => e.target.select()} aria-label="Share link" className="min-w-0 flex-1 bg-transparent font-mono text-[11px] text-zinc-300 focus:outline-none" />
              <button type="button" onClick={copy} aria-label="Copy link" className="text-muted hover:text-fg">
                <Copy className="h-3.5 w-3.5" />
              </button>
            </div>
          )}
          {error && <p className="px-3 py-2 text-xs text-rose-300">{error}</p>}
        </div>
      )}
    </div>
  );
}
