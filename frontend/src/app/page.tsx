import { EyeOff, FileSearch, Hand, Sigma } from "lucide-react";
import { AgentFlow } from "@/components/AgentFlow";
import { NewSearch } from "@/components/NewSearch";
import { RecentRuns } from "@/components/RecentRuns";
import { Eyebrow, Glow } from "@/components/ui";

const TRUST = [
  { icon: EyeOff, title: "Blind screening", text: "Names hidden from the screener." },
  { icon: FileSearch, title: "Every claim cited", text: "No source, no claim." },
  { icon: Sigma, title: "Auditable scores", text: "Computed in code, not guessed." },
  { icon: Hand, title: "You approve", text: "Nothing sends without a click." },
];

export default function Home() {
  return (
    <>
      <section className="relative overflow-hidden">
        <Glow />
        <div className="bg-grid absolute inset-0 [mask-image:radial-gradient(ellipse_at_top,black_20%,transparent_70%)]" />
        <div className="relative mx-auto max-w-3xl px-4 pb-20 pt-20 sm:px-6 sm:pt-28">
          <div className="mx-auto mb-7 flex w-fit items-center gap-2 rounded-full border border-line bg-white/[0.03] px-3 py-1 font-mono text-[11px] uppercase tracking-[0.16em] text-muted">
            <span className="h-1.5 w-1.5 rounded-full bg-cyan-300 shadow-[0_0_8px] shadow-cyan-300" />
            An AI recruiting firm
          </div>
          <h1 className="text-center text-5xl font-semibold tracking-[-0.035em] sm:text-7xl">
            Hire like you have
            <br />
            <span className="text-gradient">a recruiting team.</span>
          </h1>
          <p className="mx-auto mt-6 max-w-xl text-center text-[17px] leading-relaxed text-muted">
            Six agents source, research, screen and fact-check candidates, then draft outreach for you to approve.
          </p>
          <div className="mt-10">
            <NewSearch />
          </div>
        </div>
      </section>

      <section className="mx-auto max-w-6xl px-4 sm:px-6">
        <div className="glass rounded-3xl px-6 py-10 sm:px-10">
          <Eyebrow className="mb-8 text-center">The pipeline</Eyebrow>
          <AgentFlow />
        </div>
        <div className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {TRUST.map(({ icon: Icon, title, text }) => (
            <div key={title} className="flex items-center gap-4 rounded-2xl border border-line bg-white/[0.02] px-5 py-4">
              <Icon className="h-5 w-5 shrink-0 text-cyan-300" />
              <div>
                <p className="text-sm font-semibold">{title}</p>
                <p className="text-xs text-muted">{text}</p>
              </div>
            </div>
          ))}
        </div>
      </section>

      <section className="mx-auto max-w-3xl px-4 pt-20 sm:px-6">
        <Eyebrow className="mb-4">Recent searches</Eyebrow>
        <RecentRuns limit={5} />
      </section>
    </>
  );
}
