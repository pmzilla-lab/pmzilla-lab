// The "to review" list of the home (mothra-slice-2, design D8): pure, no clock. A published or contested sheet is listed when its verdict
// recomputed on today's data differs, or when its data date is strictly older than the admitted freshness (threshold `freshness_days`); with no
// freshness set the age criterion is skipped (H-16). Nothing changes on the sheet.
const MS_PER_DAY = 86_400_000;

export interface SheetToReview {
  id: string;
  version: number;
  state: string;
  verdict: string;
  recomputedVerdict: string;
  dataDate: string;
}

export function daysBetween(from: string, to: string): number {
  return Math.round((Date.parse(`${to}T00:00:00Z`) - Date.parse(`${from}T00:00:00Z`)) / MS_PER_DAY);
}

export function sheetsToReview(entree: { sheets: SheetToReview[]; today: string; freshnessDays?: number }): Array<{ id: string; code: "to_review" }> {
  const { freshnessDays, today } = entree;
  return entree.sheets
    .filter((s) => s.state === "published" || s.state === "contested")
    .filter((s) => s.verdict !== s.recomputedVerdict || (freshnessDays !== undefined && daysBetween(s.dataDate, today) > freshnessDays))
    .map((s) => ({ id: s.id, code: "to_review" as const }));
}
