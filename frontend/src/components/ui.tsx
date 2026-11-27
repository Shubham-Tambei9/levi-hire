import type { ReactNode } from "react";
import type { OutreachStatus, RunStatus, Verdict } from "@/lib/api";

export function cx(...parts: (string | false | null | undefined)[]): string {
  return parts.filter(Boolean).join(" ");
}

export function Panel({ children, className }: { children: ReactNode; className?: string }) {
  return <div className={cx("glass rounded-2xl", className)}>{children}</div>;
}

export function Eyebrow({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <p className={cx("font-mono text-[11px] font-medium uppercase tracking-[0.18em] text-muted", className)}>{children}</p>
  );
}

type Tone = "neutral" | "violet" | "cyan" | "green" | "amber" | "red";
const TONES: Record<Tone, string> = {
  neutral: "bg-white/[0.06] text-zinc-300 ring-white/10",
  violet: "bg-violet-500/10 text-violet-200 ring-violet-400/25",
  cyan: "bg-cyan-400/10 text-cyan-200 ring-cyan-300/25",
  green: "bg-emerald-400/10 text-emerald-300 ring-emerald-400/25",
  amber: "bg-amber-400/10 text-amber-200 ring-amber-300/25",
  red: "bg-rose-500/10 text-rose-300 ring-rose-400/25",
};

export function Chip({ children, tone = "neutral", title, className }: {
  children: ReactNode; tone?: Tone; title?: string; className?: string;
}) {
  return (
    <span
      title={title}
      className={cx("inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset", TONES[tone], className)}
    >
      {children}
    </span>
  );
}

export const VERDICT_STYLE: Record<Verdict, { label: string; tone: Tone; dot: string; tile: string }> = {
  met: { label: "Met", tone: "green", dot: "bg-emerald-400 shadow-[0_0_10px] shadow-emerald-400/60", tile: "border-emerald-400/25 bg-emerald-400/[0.06]" },
  partial: { label: "Partial", tone: "amber", dot: "bg-amber-300 shadow-[0_0_10px] shadow-amber-300/50", tile: "border-amber-300/25 bg-amber-300/[0.05]" },
  not_evidenced: { label: "No evidence", tone: "neutral", dot: "bg-zinc-600", tile: "border-white/[0.07] bg-white/[0.02]" },
};

export function RunStatusPill({ status }: { status: RunStatus }) {
  const map: Record<RunStatus, { label: string; tone: Tone; dot: string }> = {
    queued: { label: "Queued", tone: "neutral", dot: "bg-zinc-400" },
    running: { label: "Agents working", tone: "violet", dot: "bg-violet-400 animate-pulse-dot" },
    done: { label: "Complete", tone: "green", dot: "bg-emerald-400" },
    failed: { label: "Failed", tone: "red", dot: "bg-rose-400" },
  };
  const s = map[status] ?? map.queued;
  return (
    <Chip tone={s.tone} className="py-1">
      <span className={cx("h-1.5 w-1.5 rounded-full", s.dot)} />
      {s.label}
    </Chip>
  );
}

export function OutreachStatusChip({ status }: { status: OutreachStatus }) {
  const map: Record<OutreachStatus, { label: string; tone: Tone }> = {
    pending_approval: { label: "Awaiting your approval", tone: "amber" },
    approved: { label: "Approved", tone: "violet" },
    sent: { label: "Sent via n8n", tone: "green" },
    rejected: { label: "Rejected", tone: "neutral" },
    send_failed: { label: "Send failed", tone: "red" },
  };
  const s = map[status];
  return <Chip tone={s.tone}>{s.label}</Chip>;
}

export function scoreTone(score: number): { text: string; bar: string } {
  if (score >= 75) return { text: "text-emerald-300", bar: "from-emerald-400 to-cyan-300" };
  if (score >= 50) return { text: "text-violet-200", bar: "from-violet-500 to-cyan-400" };
  if (score >= 30) return { text: "text-amber-200", bar: "from-amber-400 to-orange-400" };
  return { text: "text-zinc-500", bar: "from-zinc-600 to-zinc-500" };
}

export function ScoreBar({ score, className }: { score: number; className?: string }) {
  return (
    <div className={cx("h-1 overflow-hidden rounded-full bg-white/[0.06]", className)}>
      <div
        className={cx("h-full rounded-full bg-gradient-to-r transition-[width] duration-700", scoreTone(score).bar)}
        style={{ width: `${Math.max(2, score)}%` }}
      />
    </div>
  );
}

export function Spinner({ className }: { className?: string }) {
  return (
    <svg className={cx("h-4 w-4 animate-spin", className)} viewBox="0 0 24 24" fill="none" aria-hidden>
      <circle cx="12" cy="12" r="10" stroke="currentColor" strokeOpacity="0.2" strokeWidth="3" />
      <path d="M22 12a10 10 0 0 0-10-10" stroke="currentColor" strokeWidth="3" strokeLinecap="round" />
    </svg>
  );
}

export function Button({
  children, onClick, variant = "primary", disabled, type = "button", className,
}: {
  children: ReactNode;
  onClick?: () => void;
  variant?: "primary" | "secondary" | "ghost" | "danger";
  disabled?: boolean;
  type?: "button" | "submit";
  className?: string;
}) {
  const v = {
    primary:
      "bg-gradient-to-r from-violet-600 to-indigo-500 text-white shadow-[0_0_24px_-4px] shadow-violet-500/60 hover:brightness-110",
    secondary: "bg-white/[0.06] text-zinc-100 ring-1 ring-inset ring-white/10 hover:bg-white/[0.1]",
    ghost: "text-zinc-400 hover:bg-white/[0.06] hover:text-zinc-100",
    danger: "bg-rose-500/10 text-rose-300 ring-1 ring-inset ring-rose-400/25 hover:bg-rose-500/20",
  };
  return (
    <button
      type={type}
      onClick={onClick}
      disabled={disabled}
      className={cx(
        "inline-flex items-center justify-center gap-2 rounded-xl px-4 py-2 text-sm font-semibold transition disabled:cursor-not-allowed disabled:opacity-40",
        v[variant],
        className,
      )}
    >
      {children}
    </button>
  );
}

/** Soft glowing orbs behind hero sections. */
export function Glow({ className }: { className?: string }) {
  return (
    <div aria-hidden className={cx("pointer-events-none absolute inset-0 overflow-hidden", className)}>
      <div className="animate-float absolute -top-40 left-1/2 h-[520px] w-[820px] -translate-x-1/2 rounded-full bg-violet-600/25 blur-[120px]" />
      <div className="animate-float absolute -top-10 left-[62%] h-[300px] w-[420px] rounded-full bg-cyan-400/15 blur-[110px] [animation-delay:-3s]" />
    </div>
  );
}

export function Logo() {
  return (
    <span className="relative flex h-8 w-8 items-center justify-center">
      <span className="absolute inset-0 rotate-45 rounded-[9px] bg-gradient-to-br from-violet-500 to-cyan-400 shadow-[0_0_24px] shadow-violet-500/50" />
      <span className="absolute inset-[5px] rotate-45 rounded-[5px] bg-bg" />
      <span className="relative h-2 w-2 rounded-full bg-gradient-to-br from-violet-300 to-cyan-200" />
    </span>
  );
}
