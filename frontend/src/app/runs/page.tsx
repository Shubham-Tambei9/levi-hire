import Link from "next/link";
import { Plus } from "lucide-react";
import { RecentRuns } from "@/components/RecentRuns";
import { Eyebrow } from "@/components/ui";

export default function RunsPage() {
  return (
    <div className="mx-auto max-w-3xl px-4 py-14 sm:px-6">
      <div className="mb-8 flex items-end justify-between gap-4">
        <div>
          <Eyebrow>History</Eyebrow>
          <h1 className="mt-2 text-3xl font-semibold tracking-tight">Searches</h1>
        </div>
        <Link
          href="/"
          className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-violet-600 to-indigo-500 px-4 py-2 text-sm font-semibold text-white shadow-[0_0_24px_-4px] shadow-violet-500/60 hover:brightness-110"
        >
          <Plus className="h-4 w-4" /> New search
        </Link>
      </div>
      <RecentRuns />
    </div>
  );
}
