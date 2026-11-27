import { BadgeCheck, FolderSearch, MailCheck, MessageSquareText, ScanSearch, UserRoundSearch } from "lucide-react";

const AGENTS = [
  { icon: MessageSquareText, name: "Intake", line: "Brief → role spec" },
  { icon: UserRoundSearch, name: "Sourcing", line: "Crustdata search" },
  { icon: FolderSearch, name: "Research", line: "GitHub + portfolios" },
  { icon: ScanSearch, name: "Screening", line: "Cited verdicts" },
  { icon: BadgeCheck, name: "Fact-check", line: "Drops unsupported claims" },
  { icon: MailCheck, name: "Outreach", line: "You approve, n8n sends" },
];

/** Six agent nodes joined by connectors with a travelling light pulse. */
export function AgentFlow() {
  return (
    <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6 lg:gap-0">
      {AGENTS.map(({ icon: Icon, name, line }, i) => (
        <div key={name} className="relative flex flex-col items-center text-center lg:px-2">
          {i < AGENTS.length - 1 && (
            <div className="absolute left-[calc(50%+28px)] right-[calc(-50%+28px)] top-6 hidden h-px overflow-hidden bg-gradient-to-r from-violet-500/40 to-cyan-400/30 lg:block">
              <div
                className="animate-travel h-px w-1/4 bg-gradient-to-r from-transparent via-cyan-200 to-transparent"
                style={{ animationDelay: `${i * 0.4}s` }}
              />
            </div>
          )}
          <div className="relative flex h-12 w-12 items-center justify-center rounded-2xl border border-white/10 bg-gradient-to-b from-white/[0.08] to-white/[0.02] shadow-[0_0_30px_-8px] shadow-violet-500/50">
            <Icon className="h-5 w-5 text-violet-200" />
          </div>
          <p className="mt-3 text-sm font-semibold">{name}</p>
          <p className="mt-0.5 text-xs text-muted">{line}</p>
        </div>
      ))}
    </div>
  );
}
