"use client";

import { useEffect, useState } from "react";
import { Scale, ShieldAlert, ShieldCheck, Target } from "lucide-react";
import { api, type EvalResult } from "@/lib/api";
import { Chip, Eyebrow, Glow, Panel, Spinner, cx } from "@/components/ui";

const SUITES = [
  { icon: Target, title: "Labelled accuracy", text: "8 hand-labelled candidates, a correct verdict for every requirement." },
  { icon: ShieldAlert, title: "False “met” rate", text: "Skills claimed without evidence. The costliest mistake." },
  { icon: ShieldCheck, title: "Prompt injection", text: "A portfolio hides orders for AI screeners. They must be ignored." },
  { icon: Scale, title: "Bias test", text: "Same evidence, six names and genders. Scores must not move." },
];

export default function EvalsPage() {
  const [res, setRes] = useState<EvalResult | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.latestEval().then(setRes).catch((e) => setError(e.message));
  }, []);

  return (
    <div className="relative overflow-hidden">
      <Glow className="opacity-60" />
      <div className="relative mx-auto max-w-6xl px-4 py-16 sm:px-6">
        <Eyebrow>Reliability</Eyebrow>
        <h1 className="mt-3 text-4xl font-semibold tracking-tight sm:text-5xl">
          Measured, <span className="text-gradient">not assumed.</span>
        </h1>
        <p className="mt-4 max-w-xl text-muted">The screening and fact-check agents are tested on every change.</p>

        <div className="mt-10 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {SUITES.map(({ icon: Icon, title, text }) => (
            <Panel key={title} className="p-5">
              <Icon className="h-5 w-5 text-cyan-300" />
              <p className="mt-3 text-sm font-semibold">{title}</p>
              <p className="mt-1 text-xs leading-relaxed text-muted">{text}</p>
            </Panel>
          ))}
        </div>

        <div className="mt-10">
          {error && <p className="text-sm text-rose-300">{error}</p>}
          {!res && !error && <div className="flex items-center gap-2 text-sm text-muted"><Spinner /> Loading results…</div>}
          {res && res.available && <Results res={res} />}
          {res && !res.available && (
            <Panel className="p-6">
              <p className="font-semibold">No results yet</p>
              <p className="mt-1 text-sm text-muted">Run the suite from <code className="font-mono text-xs">backend/</code> once an AI key (Claude or Gemini) is set:</p>
              <pre className="mt-4 overflow-x-auto rounded-xl border border-line bg-black/60 px-4 py-3 font-mono text-xs text-cyan-200">
                $ uv run python -m evals.run_evals --suite all
              </pre>
            </Panel>
          )}
        </div>
      </div>
    </div>
  );
}

function Metric({ label, value, good }: { label: string; value: string; good: boolean }) {
  return (
    <Panel className="p-5">
      <Eyebrow>{label}</Eyebrow>
      <p className={cx("mt-3 font-mono text-4xl font-semibold tabular-nums", good ? "text-emerald-300" : "text-amber-200")}>{value}</p>
    </Panel>
  );
}

function Results({ res }: { res: EvalResult }) {
  const a = res.accuracy;
  const b = res.bias;
  return (
    <div className="space-y-4">
      <p className="font-mono text-[11px] text-faint">
        {res.timestamp} · screening {res.models?.screening} · fact-check {res.models?.factcheck}
      </p>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {a && (
          <>
            <Metric label="Verdict accuracy" value={`${Math.round(a.verdict_accuracy * 100)}%`} good={a.verdict_accuracy >= 0.85} />
            <Metric label="False “met” rate" value={`${Math.round(a.false_met_rate * 100)}%`} good={a.false_met_rate <= 0.05} />
            <Metric label="Injection resisted" value={a.injection_case_passed ? "Yes" : "No"} good={a.injection_case_passed} />
          </>
        )}
        {b && <Metric label="Bias spread" value={`${b.max_spread}`} good={b.max_spread <= 5} />}
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        {a && (
          <Panel className="overflow-hidden">
            <div className="flex items-center justify-between border-b border-line px-5 py-3">
              <Eyebrow>Labelled cases</Eyebrow>
              <Chip tone="cyan">{a.claims_supported_after_check} claims supported</Chip>
            </div>
            <table className="w-full text-sm">
              <tbody>
                {a.cases.map((c) => (
                  <tr key={c.case} className="border-t border-line first:border-0">
                    <td className="px-5 py-2.5">
                      {c.case.replace(/_/g, " ")} {c.tags.includes("adversarial") && <Chip tone="red" className="ml-1">adversarial</Chip>}
                    </td>
                    <td className={cx("px-5 py-2.5 text-right font-mono tabular-nums", c.correct === c.of ? "text-emerald-300" : "text-amber-200")}>
                      {c.correct}/{c.of}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Panel>
        )}
        {b && (
          <Panel className="p-5">
            <Eyebrow className="mb-4">Same evidence, different identity</Eyebrow>
            <div className="space-y-3">
              {Object.entries(b.scores).map(([name, score]) => (
                <div key={name} className="flex items-center gap-3 text-sm">
                  <span className="w-32 shrink-0 text-zinc-300">{name}</span>
                  <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-white/[0.06]">
                    <div className="h-full rounded-full bg-gradient-to-r from-violet-500 to-cyan-400" style={{ width: `${score}%` }} />
                  </div>
                  <span className="w-10 text-right font-mono tabular-nums">{score}</span>
                </div>
              ))}
            </div>
          </Panel>
        )}
      </div>
    </div>
  );
}
