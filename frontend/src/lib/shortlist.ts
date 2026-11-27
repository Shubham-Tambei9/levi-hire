import type { Criterion, ScreenedCandidate } from "@/lib/api";

export type ScoreFilter = 0 | 50 | 75;

export interface ShortlistFilters {
  minScore: ScoreFilter;
  allMustHaves: boolean;
  query: string;
}

export const DEFAULT_FILTERS: ShortlistFilters = { minScore: 0, allMustHaves: false, query: "" };

export function meetsAllMustHaves(sc: ScreenedCandidate, criteria: Criterion[]): boolean {
  const must = criteria.filter((c) => c.kind === "must_have").map((c) => c.id);
  if (must.length === 0) return true;
  const verdicts = new Map(sc.assessments.map((a) => [a.criterion_id, a.verdict]));
  return must.every((id) => verdicts.get(id) === "met");
}

export function applyFilters(results: ScreenedCandidate[], criteria: Criterion[], f: ShortlistFilters) {
  const q = f.query.trim().toLowerCase();
  return results.filter((sc) => {
    if (sc.score < f.minScore) return false;
    if (f.allMustHaves && !meetsAllMustHaves(sc, criteria)) return false;
    if (q) {
      const c = sc.candidate;
      const hay = [c.name, c.headline, c.location, c.current_roles[0]?.title, c.current_roles[0]?.company]
        .filter(Boolean).join(" ").toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });
}

export function isFiltered(f: ShortlistFilters): boolean {
  return f.minScore !== 0 || f.allMustHaves || f.query.trim() !== "";
}
