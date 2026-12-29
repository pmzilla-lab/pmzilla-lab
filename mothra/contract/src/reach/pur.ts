// Replaces: nothing (new, mothra-reach-by-release, design D1 to D6). Removal: permanent. Pure and browser-safe (no I/O; no import):
// the closed list of reach levels, the check of a declaration and the masked reading of a product, called by the server's service layer.

export const REACH_LEVELS = Object.freeze(["solution", "need", "outcome"] as const);
export type ReachLevel = (typeof REACH_LEVELS)[number];
export type ReachCounts = Record<ReachLevel, number>;

export const REACH_COUNT_MAX = 1000;
const TREND_MIN_RELEASES = 3;

export const REACH_LIMITS = Object.freeze(["declared_not_measured", "indirect_indicator", "coverage_unknown", "competing_explanations"] as const);
export const REACH_COMPETING_EXPLANATIONS = Object.freeze(["product_mix", "epic_size", "season", "declarer_change"] as const);

export type ReachVerdict = { ok: true; counts: ReachCounts } | { ok: false; code: "INVALID_REQUEST" };

const isCount = (value: unknown): value is number => typeof value === "number" && Number.isInteger(value) && value >= 0 && value <= REACH_COUNT_MAX;

// The body holds the three counts and nothing else. A refusal carries its code only, never a value or a field name of the body.
export function validateReachDeclaration(body: unknown): ReachVerdict {
  const refused: ReachVerdict = { ok: false, code: "INVALID_REQUEST" };
  if (typeof body !== "object" || body === null || Array.isArray(body)) return refused;
  if (Object.keys(body).length !== REACH_LEVELS.length) return refused;
  const { solution, need, outcome } = body as Record<string, unknown>;
  if (!isCount(solution) || !isCount(need) || !isCount(outcome) || solution + need + outcome < 1) return refused;
  return { ok: true, counts: { solution, need, outcome } };
}

export type ReachCell = { state: "value"; value: number } | { state: "masked"; reason: "under_threshold" };
export type ReachCells = Record<ReachLevel, ReachCell>;

export interface ReachRelease {
  release: string;
  releaseDate: string;
  declaration: (ReachCounts & { declaredAt: string }) | null;
}
export type ReachEntry =
  | { release: string; releaseDate: string; state: "not_declared" }
  | { release: string; releaseDate: string; state: "declared"; total: ReachCell; counts: ReachCells; shares: ReachCells };
export interface ReachTrend {
  drawn: boolean;
  reason?: "too_few_releases";
  // Set when masking alone keeps the line from being drawn (enough declared releases, too few visible totals), so the page can point to the setting.
  heldBackByMasking?: true;
  // The declared releases whose shares are masked: a gap of the line, never bridged.
  gaps: string[];
}
export interface ReachReading {
  releases: ReachEntry[];
  trend: ReachTrend;
  limits: string[];
  competingExplanations: string[];
}

const masked = (): ReachCell => ({ state: "masked", reason: "under_threshold" });
const shown = (value: number): ReachCell => ({ state: "value", value });
const cells = (make: (level: ReachLevel) => ReachCell): ReachCells => ({ solution: make("solution"), need: make("need"), outcome: make("outcome") });

// The one rule (masking-optional D6, D15): a count under the threshold is masked; the total when it is under it or a term is, and every share when a
// term is.
function readRelease(entry: ReachRelease, threshold: number | null): ReachEntry {
  const { release, releaseDate, declaration } = entry;
  if (declaration === null) return { release, releaseDate, state: "not_declared" };
  const total = declaration.solution + declaration.need + declaration.outcome;
  const under = (value: number): boolean => threshold !== null && value < threshold;
  if (under(total)) return { release, releaseDate, state: "declared", total: masked(), counts: cells(masked), shares: cells(masked) };
  const hidden = new Set<ReachLevel>(REACH_LEVELS.filter((level) => under(declaration[level])));
  return {
    release,
    releaseDate,
    state: "declared",
    total: hidden.size > 0 ? masked() : shown(total),
    counts: cells((level) => (hidden.has(level) ? masked() : shown(declaration[level]))),
    shares: cells((level) => (hidden.size > 0 ? masked() : shown(Math.round((declaration[level] * 100) / total)))),
  };
}

const compareText = (a: string, b: string): number => (a < b ? -1 : a > b ? 1 : 0);

export function reachByRelease({ threshold, releases }: { threshold: number | null; releases: readonly ReachRelease[] }): ReachReading {
  const entries = [...releases]
    .sort((a, b) => compareText(a.releaseDate, b.releaseDate) || compareText(a.release, b.release))
    .map((entry) => readRelease(entry, threshold));
  const declared = entries.filter((entry) => entry.state === "declared");
  const gaps = declared.filter((entry) => REACH_LEVELS.some((level) => entry.shares[level].state === "masked")).map((entry) => entry.release);
  const drawn = declared.filter((entry) => entry.total.state === "value").length >= TREND_MIN_RELEASES;
  const trend: ReachTrend = drawn ? { drawn, gaps } : { drawn, reason: "too_few_releases", gaps };
  // Every declared release has a total when nothing is masked: enough of them means masking alone removes the line (masking-optional D15).
  if (!drawn && declared.length >= TREND_MIN_RELEASES) trend.heldBackByMasking = true;
  return {
    releases: entries,
    trend,
    limits: [...REACH_LIMITS],
    competingExplanations: [...REACH_COMPETING_EXPLANATIONS],
  };
}
