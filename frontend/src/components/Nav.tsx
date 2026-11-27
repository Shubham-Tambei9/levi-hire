"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import { api, type Health } from "@/lib/api";
import { Logo, cx } from "@/components/ui";

const LINKS = [
  { href: "/", label: "New search" },
  { href: "/runs", label: "Searches" },
  { href: "/evals", label: "Evaluation" },
];

export function Nav() {
  const pathname = usePathname();
  const [health, setHealth] = useState<Health | null>(null);
  const [offline, setOffline] = useState(false);

  useEffect(() => {
    api.health().then(setHealth).catch(() => setOffline(true));
  }, []);

  const demo = health && (health.demo.sourcing || health.demo.agents);

  return (
    <header className="sticky top-0 z-40 border-b border-line bg-bg/70 backdrop-blur-xl print:hidden">
      <nav className="mx-auto flex h-14 max-w-7xl items-center justify-between gap-4 px-4 sm:px-6">
        <Link href="/" className="flex items-center gap-3">
          <Logo />
          <span className="text-[15px] font-semibold tracking-tight">
            Levi<span className="text-muted">Hire</span>
          </span>
        </Link>

        <div className="flex items-center gap-1 rounded-full border border-line bg-white/[0.02] p-1">
          {LINKS.map(({ href, label }) => {
            const active = href === "/" ? pathname === "/" : pathname.startsWith(href);
            return (
              <Link
                key={href}
                href={href}
                className={cx(
                  "rounded-full px-3.5 py-1.5 text-[13px] font-medium transition",
                  active ? "bg-white/[0.09] text-fg" : "text-muted hover:text-fg",
                )}
              >
                {label}
              </Link>
            );
          })}
        </div>

        <div className="hidden items-center gap-2 font-mono text-[11px] uppercase tracking-[0.14em] sm:flex">
          {offline ? (
            <span className="flex items-center gap-2 text-rose-300" title="Start the backend: uv run uvicorn app.main:app --port 8000">
              <span className="h-1.5 w-1.5 rounded-full bg-rose-400" /> API offline
            </span>
          ) : demo ? (
            <span
              className="flex items-center gap-2 text-amber-200"
              title="Fictional candidates and rule-based stand-ins for the agents. Add API keys to backend/.env to go live."
            >
              <span className="h-1.5 w-1.5 rounded-full bg-amber-300 animate-pulse-dot" /> Demo mode
            </span>
          ) : health ? (
            <span className="flex items-center gap-2 text-emerald-300">
              <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" /> Live
            </span>
          ) : null}
        </div>
      </nav>
    </header>
  );
}
