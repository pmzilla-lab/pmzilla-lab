// The one masking rule of the application (masking-optional D6), applied by the server when an administrator has turned masking on: a count
// under the chosen number is masked (0 included), and so is every statistic or share that rests on such a count. A view masks no further cell
// against subtraction beyond its totals (page "Small numbers"); a sheet also hides what two of its numbers give back. With `null` (masking off) nothing is masked. A NULL of a view is `no_data`.
import { cellule, celluleMesure } from "./cellule.ts";
import type { Cellule } from "./cellule.ts";
import { LIBELLE_PRODUIT } from "./equipe.ts";
import type { CorpsAgeTravailEnCours } from "./corps-age-travail-en-cours.ts";
import type { CelluleLue } from "./lecture-vue.ts";
import type { BacklogFigures, CorpsFiche, Part, PointDeFiche } from "./fiche.ts";
import type { Mesure, PointTrimestre } from "./lead-cycle.ts";
import type { LigneReponse } from "./reponse.ts";
import type { Vue } from "./vues.ts";
import type { WipCycleTimeMonth } from "./wip-cycle-time.ts";

export type LigneDeVue = Record<string, number | string | null>;

// Statistic to the count it rests on, per view. A statistic without the old items rests on the count minus the old items.
interface Effectif {
  colonne: string;
  moins?: string;
}
const lt = { colonne: "items_lt" };
const ct = { colonne: "items_ct" };
const epics = { colonne: "epics_n" };
const EFFECTIFS: Readonly<Record<string, Readonly<Record<string, readonly Effectif[]>>>> = {
  v_team_lead_time_throughput: {
    lead_median_days: [lt],
    lead_p85_days: [lt],
    cycle_median_days: [ct],
    cycle_p85_days: [ct],
    lead_median_days_excl_old: [{ ...lt, moins: "items_old" }],
    lead_p85_days_excl_old: [{ ...lt, moins: "items_old" }],
    cycle_median_days_excl_old: [{ ...ct, moins: "items_old" }],
    cycle_p85_days_excl_old: [{ ...ct, moins: "items_old" }],
  },
  v_task_without_team_share: { share_percent: [{ colonne: "tasks_without_team" }, { colonne: "tasks_done" }] },
  v_team_blocked_share: { share_percent: [{ colonne: "blocked" }, { colonne: "blocked_n" }] },
  v_unplanned_share: { share_percent: [{ colonne: "unplanned" }, { colonne: "unplanned_n" }] },
  v_epic_governance_wait: { median_days: [epics], p85_days: [epics], median_share_pct: [epics], p85_share_pct: [epics] },
  v_team_backlog_age: {
    age_mean_days: [{ colonne: "items" }],
    age_median_days: [{ colonne: "items" }],
    share_percent: [{ colonne: "items_over_year" }, { colonne: "items" }],
  },
  v_team_unplanned_share: {
    share_percent: [{ colonne: "unplanned" }, { colonne: "done" }],
    coverage_percent: [{ colonne: "defects_with_team" }, { colonne: "defects_done" }],
  },
  v_wip_cycle_time_monthly: { median_cycle_days: [{ colonne: "finished_n" }], p85_cycle_days: [{ colonne: "finished_n" }] },
  v_wip_age_monthly: {
    median_age_days: [{ colonne: "wip_n" }],
    p85_age_days: [{ colonne: "wip_n" }],
    median_age_without_atypical_days: [{ colonne: "wip_n", moins: "atypical_n" }],
  },
  // No count column: the view gives the P85 on 20 items at least, the highest number the setting accepts (masking-optional D14).
  v_wip_cycle_time_reference: { p85_cycle_days: [] },
};

// The totals of each view (masking-optional D15): with masking on, a total is masked when one of its terms is.
// `rowTerm`: the term is a column of the same row; with `difference`, the total is also masked when it differs from that term by less than the number
// (the difference would give back the items the term leaves out). `totalRow`: the total is the row holding these values, its terms the same column
// of the other rows that share the columns of `within`. An absent row is no masked term.
export type Total =
  | { column: string; rowTerm: string; difference?: boolean }
  | { column: string; totalRow: Readonly<Record<string, string>>; within: readonly string[] };

const overRows = (columns: readonly string[], totalRow: Readonly<Record<string, string>>, within: readonly string[]): Total[] =>
  columns.map((column) => ({ column, totalRow, within }));

export const TOTALS: Readonly<Record<string, readonly Total[]>> = {
  v_team_lead_time_throughput: [
    { column: "items_lt", rowTerm: "items_ct", difference: true },
    { column: "throughput", rowTerm: "items_ct" },
    ...overRows(["items_lt", "items_ct"], { period: "pooled_year" }, ["team"]),
  ],
  v_wip_flow_weekly: overRows(["started_n", "finished_n", "abandoned_n"], { week: "pooled_year" }, []),
  // Stories only: the team rows of the defects are neither shown nor sent.
  v_team_flow_inout: overRows(["created", "done"], { team: LIBELLE_PRODUIT, type_group: "story" }, ["quarter_start", "type_group"]),
  v_epic_governance_wait: [],
  v_team_status: [],
  v_task_without_team_share: [],
  v_team_ready_queue: [],
  v_team_blocked_share: [],
  v_unplanned_share: [],
  v_team_backlog_age: [],
  v_team_unplanned_share: [],
  v_wip_age_monthly: [],
  v_wip_cycle_time_reference: [],
  v_wip_cycle_time_monthly: [],
};

// Masks the totals until nothing changes: a masked total can itself be a term.
function maskTotals(totals: readonly Total[], rows: readonly LigneDeVue[], cells: LigneReponse[], threshold: number): void {
  const isMasked = (i: number, column: string): boolean => (cells[i]![column] as Cellule | undefined)?.state === "masked";
  const hides = (total: Total, i: number): boolean => {
    const row = rows[i]!;
    if ("rowTerm" in total) {
      if (isMasked(i, total.rowTerm)) return true;
      const whole = nombre(row[total.column]);
      const term = nombre(row[total.rowTerm]);
      return total.difference === true && whole !== null && term !== null && Math.abs(whole - term) < threshold;
    }
    const isTotal = (r: LigneDeVue): boolean => Object.entries(total.totalRow).every(([key, value]) => r[key] === value);
    return isTotal(row) && rows.some((other, j) => !isTotal(other) && total.within.every((key) => other[key] === row[key]) && isMasked(j, total.column));
  };
  let changed = true;
  while (changed) {
    changed = false;
    for (const total of totals) {
      rows.forEach((_, i) => {
        if ((cells[i]![total.column] as Cellule).state !== "value" || !hides(total, i)) return;
        cells[i]![total.column] = { state: "masked", threshold };
        changed = true;
      });
    }
  }
}

function nombre(valeur: number | string | null | undefined): number | null {
  if (valeur === null || valeur === undefined) return null;
  if (typeof valeur !== "number" || !Number.isFinite(valeur)) throw new TypeError("nombre ou NULL attendu");
  return valeur;
}

// With masking on, a share of 0 or 100 and a masked one read the same (R-20261222-130): the share and the count it says are masked here, at the one
// read, so that neither the answer nor the fingerprint of a sheet tells them apart.
// Each pair of a view is judged alone.
const EXTREME_SHARES: Readonly<Record<string, readonly { share: string; count: string }[]>> = {
  v_team_backlog_age: [{ share: "share_percent", count: "items_over_year" }],
  v_team_unplanned_share: [
    { share: "share_percent", count: "unplanned" },
    { share: "coverage_percent", count: "defects_with_team" },
  ],
};

export function appliquerRegle(vue: Vue, lignes: readonly LigneDeVue[], seuil: number | null): LigneReponse[] {
  const regles = EFFECTIFS[vue.name] ?? {};
  const extremes = EXTREME_SHARES[vue.name] ?? [];
  const isExtreme = (ligne: LigneDeVue, column: string): boolean => {
    const share = nombre(ligne[column]);
    return seuil !== null && share !== null && (share <= 0 || share >= 100);
  };
  // First the counts under the number and the counts of zero or full shares, then the totals, then what rests on the counts.
  const sorties = lignes.map((ligne) => {
    const sortie: LigneReponse = {};
    for (const colonne of vue.plainColumns) sortie[colonne] = ligne[colonne] ?? null;
    for (const colonne of vue.countColumns) sortie[colonne] = cellule(nombre(ligne[colonne]), seuil);
    for (const extreme of extremes) {
      if (seuil !== null && isExtreme(ligne, extreme.share)) sortie[extreme.count] = { state: "masked", threshold: seuil };
    }
    return sortie;
  });
  if (seuil !== null) maskTotals(TOTALS[vue.name] ?? [], lignes, sorties, seuil);
  lignes.forEach((ligne, i) => {
    const sortie = sorties[i]!;
    for (const colonne of vue.maskableColumns ?? []) {
      const effectifs = regles[colonne];
      // A measure with no declared count is masked whenever masking is on (refusal by default).
      const visible =
        effectifs !== undefined &&
        effectifs.every((e) => {
          if (seuil === null) return true;
          const n = nombre(ligne[e.colonne]);
          const retire = e.moins === undefined ? 0 : nombre(ligne[e.moins]);
          return n !== null && retire !== null && n - retire >= seuil && (sortie[e.colonne] as Cellule).state === "value";
        });
      // "No data" next to a masked count would say a count of 0 (R-1131, D6).
      const zeroSaid = vue.name === "v_team_lead_time_throughput" && seuil !== null && ligne[colonne] === null && effectifs?.some((e) => (sortie[e.colonne] as Cellule).state === "masked") === true;
      sortie[colonne] = zeroSaid ? { state: "masked", threshold: seuil! } : celluleMesure(nombre(ligne[colonne]), visible, seuil);
    }
    for (const extreme of extremes) {
      if (seuil !== null && isExtreme(ligne, extreme.share)) sortie[extreme.share] = { state: "masked", threshold: seuil };
    }
  });
  return sorties;
}

// The rule applied to a frozen sheet at reading: a count cell by its value, a statistic or a share by the counts kept next to it (`items`,
// `part`), which are masked with it. A figure with no count next to it is masked (refusal by default). A cell frozen masked or absent stays
// as it is; the stored body is not changed.
function compte(c: Cellule, seuil: number): Cellule {
  return c.state === "value" && c.value < seuil ? { state: "masked", threshold: seuil } : c;
}

function mesure<M extends Mesure | Part>(m: M, seuil: number): M | { state: "masked"; threshold: number } {
  // A total stored next to a masked share was judged at its number only: it is not kept once the number is raised (R-1131).
  if (m.state === "masked" && "items" in m && (m as { threshold: number }).threshold < seuil) return { state: "masked", threshold: seuil };
  if (m.state !== "value" && m.state !== "insufficient_sample") return m;
  // A percentage stored without its counts is given up to the number it was hidden at (R-1131).
  const { countsHiddenAt } = m as { countsHiddenAt?: number };
  if (countsHiddenAt !== undefined) return countsHiddenAt >= seuil ? m : { state: "masked", threshold: seuil };
  const { items, part } = m as { items?: number; part?: number };
  const sansEffectif = m.state === "value" && items === undefined;
  return sansEffectif || (items !== undefined && items < seuil) || (part !== undefined && part < seuil) ? { state: "masked", threshold: seuil } : m;
}

// The figures of hypothesis 2: the ages rest on the items, the share on the count over a year and on the items. A share that cannot be judged,
// zero or full hides its count and the ages with it (R-20261222-130). A share with no data stays as it is.
function hideBacklog(figures: BacklogFigures, seuil: number): BacklogFigures {
  const hidden = { state: "masked", threshold: seuil } as const;
  const items = figures.items === undefined ? undefined : compte(figures.items, seuil);
  const over = figures.itemsOverYear === undefined ? undefined : compte(figures.itemsOverYear, seuil);
  // Fewer items under a year than the number read as none, a share of 100 (R-1131).
  const share = figures.sharePercent;
  const shareHidden =
    share !== undefined &&
    share.state !== "no_data" &&
    !(share.state === "value" && share.value > 0 && share.value < 100 && items?.state === "value" && over?.state === "value" && over.value > 0 && Math.abs(items.value - over.value) >= seuil);
  const age = (part: Part): Part => (part.state === "value" && (shareHidden || items?.state !== "value") ? hidden : part);
  return {
    ...figures,
    ageMeanDays: age(figures.ageMeanDays),
    ageMedianDays: age(figures.ageMedianDays),
    ...(items === undefined ? {} : { items }),
    ...(over === undefined ? {} : { itemsOverYear: shareHidden ? hidden : over }),
    ...(shareHidden ? { sharePercent: hidden } : {}),
  };
}

// The team's unplanned share of 0 or 100 reads as masked, counts included, as on its view (EXTREME_SHARES): 50 of 50 says zero planned items.
function explanationMeasure(e: CorpsFiche["explanations"][number] & { measure: Part }, seuil: number): Part {
  const { name, measure } = e;
  const extreme = name === "unplanned_work" && measure.state === "value" && (measure.value <= 0 || measure.value >= 100);
  return extreme ? { state: "masked", threshold: seuil } : mesure(measure, seuil);
}

// A percentage kept without its counts: whole, and only when two totals of the range give it, in the same state of the explanation (R-1131, D2).
function keptPercentage(part: number, items: number, threshold: number, [from, to]: [number, number], limit?: number): Part {
  const value = Math.round((100 * part) / items);
  const below = (p: number, n: number): boolean => limit !== undefined && (100 * p) / n < limit;
  let fits = 0;
  for (let n = from; n <= to && fits < 2; n++) {
    for (let p = threshold; p <= n - threshold; p++) {
      if (Math.round((100 * p) / n) !== value || below(p, n) !== below(part, items)) continue;
      fits++;
      break;
    }
  }
  return fits > 1 ? { state: "value", value, countsHiddenAt: threshold } : { state: "masked", threshold };
}

// The highest count of items a point of the chart shows.
function shownCount(p: PointDeFiche): number {
  const counts = [p.lead, p.cycle].map((m) => (m as { items?: number } | undefined)?.items ?? 0);
  return Math.max(...counts, p.items?.state === "value" ? p.items.value : 0);
}

// Two numbers of one sheet never give back a count under the number (R-1131, masking-one-sheet D1): the counts are those of the body as masked.
// The stability sheet (`throughputPositions`) is outside this rule (R-1132).
export function hideSubtractions<B extends object>(body: B, threshold: number | null): B {
  const sheet = body as unknown as CorpsFiche;
  if (threshold === null || sheet.throughputPositions !== undefined) return body;
  const hidden = { state: "masked", threshold } as const;
  const quarters: PointDeFiche[] = sheet.chart?.quarters ?? [];
  const maskedLead = quarters.filter((p) => p.lead?.state === "masked").length;
  // A masked lead time count beside a shown cycle time count says their difference, and so does the total of the blocked share.
  const leadHidden = quarters.some((p) => p.lead?.state === "masked" && p.cycle.state !== "masked" && p.cycle.state !== "no_data");
  const finished = quarters.reduce((sum, p) => sum + shownCount(p), 0);
  const last = quarters.at(-1);
  const team = last === undefined ? 0 : shownCount(last);
  const limit = sheet.method?.thresholds?.find((t) => t.code === "dependencies_blocked_share_max")?.value;
  const counted = (m: Part | undefined) => (m?.state === "value" && m.items !== undefined && m.part !== undefined ? { items: m.items, part: m.part } : undefined);
  const explanations = sheet.explanations?.map((e) => {
    const c = e.name === "dependencies" ? counted(e.measure as Part | undefined) : undefined;
    if (c === undefined) return e;
    const few = c.items - c.part < threshold;
    if (leadHidden) return { ...e, measure: few ? hidden : keptPercentage(c.part, c.items, threshold, [finished, finished + maskedLead * (threshold - 1)], limit) };
    return few ? { ...e, measure: { ...hidden, items: c.items } } : e;
  });
  let product = sheet.unplannedProductShare;
  const c = counted(product);
  if (c !== undefined) {
    const rest = c.items - c.part;
    const againstTeam = team > 0 && Math.abs(rest - team) < threshold;
    if (rest < threshold) product = againstTeam ? hidden : { ...hidden, items: c.items };
    else if (againstTeam) product = keptPercentage(c.part, c.items, threshold, [c.part + team, c.part + team + threshold - 1]);
  }
  return { ...body, ...(explanations === undefined ? {} : { explanations }), ...(product === undefined ? {} : { unplannedProductShare: product }) };
}

// The fingerprint given for a frozen body while one of its numbers is masked at reading; the stored one does not change (masking-optional D15).
export const FINGERPRINT_MASKED = "masked";

// The totals of a lead time series (masking-optional D15): the lead time count against the cycle time count of the same point, the pooled year
// against the quarters and, for hypothesis 1, the sizes without the old items against the cycle time count of the year (the coverage).
// `countHidden`: a quarter count of items of the sheet is masked, so no total of it is sent, in the chart, the P85, the ratios or the coverage (R-1111).
function maskLeadTotals<P extends PointTrimestre, S extends { quarters: P[]; pooledYear?: P }>(stored: S, masked: S, threshold: number, coverage: number | null, countHidden: boolean): S {
  const hidden = { state: "masked", threshold } as const;
  type Side = Mesure & { items?: number };
  const hide = (m: Side): Side => (m.state === "no_data" || m.state === "masked" ? m : hidden);
  const within = (p: P): P => {
    if (p.lead === undefined) return p;
    const lead = p.lead as Side;
    const cycle = p.cycle as Side;
    const given = cycle.state === "masked" || (lead.items !== undefined && cycle.items !== undefined && Math.abs(lead.items - cycle.items) < threshold);
    return given ? { ...p, lead: hide(lead) } : p;
  };
  const quarters = masked.quarters.map(within);
  if (masked.pooledYear === undefined) return { ...masked, quarters };
  let year = within(masked.pooledYear);
  for (const side of ["lead", "cycle"] as const) {
    if (quarters.some((q) => q[side]?.state === "masked")) year = { ...year, [side]: hide(year[side] as Side) };
  }
  // The cycle time of the year carries the total in its sample size; the grouped count of items is that total itself.
  if (countHidden) {
    const count = (year as PointDeFiche).items;
    year = { ...year, cycle: hide(year.cycle as Side), ...(count === undefined || count.state === "no_data" ? {} : { items: hidden }) };
  }
  const size = (stored.pooledYear?.cycle as Side | undefined)?.items;
  if (coverage !== null && size !== undefined && coverage - size < threshold) {
    year = { ...year, lead: hide(year.lead as Side), cycle: hide(year.cycle as Side) };
  }
  return { ...masked, quarters, pooledYear: year };
}

// The weeks and month ends of a WIP-age body: the pooled year follows its weeks, the running sum stops at the first masked net flow, the ages
// rest on the work in progress (masking-optional D14, D15).
function maskWipAge(body: CorpsAgeTravailEnCours, threshold: number): CorpsAgeTravailEnCours {
  const hidden = { state: "masked", threshold } as const;
  const count = (c: CelluleLue): CelluleLue => compte(c as Cellule, threshold) as CelluleLue;
  const hide = (c: CelluleLue): CelluleLue => (c.state === "no_data" ? c : hidden);
  let stopped = false;
  const weeks = body.inflowOutflow.weeks.map((w) => {
    const started = count(w.started);
    const finished = count(w.finished);
    const abandoned = count(w.abandoned);
    const netFlow = [started, finished, abandoned].some((c) => c.state === "masked") ? hide(w.netFlow) : w.netFlow;
    stopped ||= netFlow.state === "masked";
    return { ...w, started, finished, abandoned, netFlow, runningSum: stopped ? hide(w.runningSum) : w.runningSum };
  });
  const total = (column: "started" | "finished" | "abandoned"): CelluleLue => {
    const own = count(body.inflowOutflow.pooledYear[column]);
    return weeks.some((w) => w[column].state === "masked") ? hide(own) : own;
  };
  const monthEnds = body.ageSnapshot.monthEnds.map((m) => {
    const wip = count(m.wip);
    const age = (c: CelluleLue): CelluleLue => (wip.state === "value" ? c : hide(c));
    // A stored atypical count that is not a value leaves the size of the median without them unknown: masked (refusal by default).
    const rest = wip.state === "value" && m.atypical.state === "value" && wip.value - m.atypical.value >= threshold;
    return {
      ...m,
      wip,
      atypical: count(m.atypical),
      dormant: count(m.dormant),
      startUnknown: count(m.startUnknown),
      defectsWip: count(m.defectsWip),
      medianAge: age(m.medianAge),
      p85Age: age(m.p85Age),
      medianAgeWithoutAtypical: rest ? m.medianAgeWithoutAtypical : hide(m.medianAgeWithoutAtypical),
    };
  });
  return {
    ...body,
    inflowOutflow: { weeks, pooledYear: { started: total("started"), finished: total("finished"), abandoned: total("abandoned") } },
    ageSnapshot: { ...body.ageSnapshot, monthEnds },
  };
}

// masking-optional D16: one rule for every sheet kind, called by the service. A verdict is `masked` when masking alone keeps one from being given.
const RUN_AGAIN: readonly string[] = ["insufficient_sample", "insufficient_data", "masked"];
const NO_VERDICT: readonly string[] = ["insufficient_sample", "insufficient_data", "not_comparable", "not_measurable"];
const VERDICT_FIELDS = ["reasons", "h1Reasons", "h5Reasons", "verdictReasons", "verdictFindings", "governanceReasons", "explanationReasons"] as const;
const EXPLANATION_FIELDS: readonly string[] = ["verdictReasons", "explanationReasons"];

interface VerdictBody {
  verdict: string;
  [field: string]: unknown;
}
type Count = { state: string; value?: number };
type Sided = Count & { items?: number };
interface SizedBody {
  method?: { hypothesis?: string; thresholds: ReadonlyArray<{ code: string; value: number }>; coverage?: Count };
  thresholds?: ReadonlyArray<{ code: string; value: number }>;
  h1Reasons?: readonly string[];
  reasons?: readonly string[];
  chart?: { quarters: ReadonlyArray<{ cycle?: Sided }>; pooledYear?: { lead?: Sided; cycle?: Sided } };
  backlog?: { items?: Count; sharePercent?: Count };
  inflowOutflow?: { weeks: ReadonlyArray<{ finished: Count }>; pooledYear: { finished: Count } };
  ageSnapshot?: { monthEnds: ReadonlyArray<{ medianAge?: Count; medianAgeWithoutAtypical?: Count }> };
  months?: ReadonlyArray<{ wip: Count; medianCycle?: Count }>;
}

// Whether saying why no verdict is given would leave a hidden number a single value (D15, D16 point 2). Decided from the numbers sent: a lack is said
// only when every value the hidden terms may take gives it, or when neither answer narrows one of them to a single value. A masked term is between 0
// and the number minus one. In doubt, the answer is `masked`.
// Hidden terms of a total against a size: saying "short" leaves them all at 0 when one item is missing; saying "enough" leaves each at its highest
// when all of them must be there.
function totalGivesTermBack(terms: ReadonlyArray<Count | undefined>, size: number, threshold: number): boolean {
  const missing = size - terms.reduce((sum, c) => sum + (c?.state === "value" ? (c.value ?? 0) : 0), 0);
  const hidden = terms.filter((c) => c?.state === "masked").length;
  return hidden > 0 && (missing === 1 || missing === hidden * (threshold - 1));
}

// WIP-age: the lack is said when too few month ends could be in both series whatever is hidden, when the finished total is short without giving a
// week back, or when the masked run read the same coverage on shown terms.
function wipAgeLackHeld(first: VerdictBody, masked: SizedBody, full: SizedBody, size: (code: string) => number, threshold: number): boolean {
  if (full.reasons?.includes("start_coverage_too_low")) return (first as unknown as SizedBody).reasons?.includes("start_coverage_too_low") === true;
  const ends = masked.ageSnapshot!.monthEnds;
  const possible = ends.filter((m) => m.medianAge?.state !== "no_data" && m.medianAgeWithoutAtypical?.state !== "no_data").length;
  if (possible < size("wip_age_month_ends_min")) return true;
  const total = masked.inflowOutflow!.pooledYear.finished;
  const sizeMin = size("sample_p85_min_items");
  if (total.state !== "masked") return total.value === undefined || total.value < sizeMin;
  const terms = masked.inflowOutflow!.weeks.map((w) => w.finished);
  const real = full.inflowOutflow!.pooledYear.finished.value;
  return !totalGivesTermBack(terms, sizeMin, threshold) && real !== undefined && real < sizeMin;
}

// WIP cycle time: the same, on the pairs that could exist whatever is hidden.
function cycleLackHeld(first: VerdictBody, masked: SizedBody, full: SizedBody, size: (code: string) => number): boolean {
  if (full.reasons?.includes("start_coverage_too_low")) return (first as unknown as SizedBody).reasons?.includes("start_coverage_too_low") === true;
  const months = masked.months!;
  const possible = months.filter((m, k) => k > 0 && months[k - 1]!.wip.state !== "no_data" && m.medianCycle?.state !== "no_data").length;
  return possible < size("wip_cycle_pairs_min");
}

// Hypothesis 1: a size is a count of the year minus the old items. A shown count under the size is short whatever they are. With a count at the size
// or above, the lack is said only when a statistic of the year sends its short size, which the old items shown give; next to masked old items it
// reads masked, and saying the lack would tell them. A masked count is judged on its quarters.
function medianLackHeld(masked: SizedBody, full: SizedBody, size: (code: string) => number, threshold: number): boolean {
  const year = full.method?.coverage;
  const shown = masked.method?.coverage;
  const sizeMin = size("sample_median_min_items");
  if (shown?.state === "value") {
    const count = shown.value ?? 0;
    const { lead, cycle } = masked.chart!.pooledYear ?? {};
    // A size under the number is masked at sending, and one close to the count would give back the old items: neither is read here.
    const sentShort = [lead, cycle].some(
      (c) => c?.state === "insufficient_sample" && c.items !== undefined && c.items < sizeMin && c.items >= threshold && count - c.items >= threshold,
    );
    return count < sizeMin || sentShort;
  }
  const terms = masked.chart!.quarters.map((q) => q.cycle);
  const counts = terms.map((c) => (c?.items === undefined ? c : { state: "value", value: c.items }));
  return !totalGivesTermBack(counts, sizeMin, threshold) && year?.value !== undefined && year.value < sizeMin;
}

// One masked count against a size: its values short of it, or those reaching it, may be a single one.
const countGivenBack = (count: Count | undefined, size: number, threshold: number): boolean => count?.state === "masked" && totalGivesTermBack([count], size, threshold);

// Hypothesis 5 judges each quarter against both sizes, so the larger one decides: the judged quarter is its coverage, the others are read on the chart.
function quarterGivenBack(masked: SizedBody, size: (code: string) => number, threshold: number): boolean {
  const counts = [masked.method?.coverage, ...(masked.chart?.quarters ?? []).map((q) => q.cycle)];
  const reached = Math.max(size("sample_median_min_items"), size("sample_p85_min_items"));
  return counts.some((c) => countGivenBack(c, reached, threshold));
}

// With a backlog of enough items, only a zero or full share over a year gives "not enough": saying it would tell such a share from a masked one
// (R-20261222-130).
function givesNumberBack(first: VerdictBody, full: SizedBody, threshold: number): boolean {
  const masked = first as unknown as SizedBody;
  const thresholdOf = (code: string): number | undefined => (full.method?.thresholds ?? full.thresholds ?? []).find((t) => t.code === code)?.value;
  const size = (code: string): number => {
    const value = thresholdOf(code);
    if (value === undefined) throw new Error(`seuil absent : ${code}`);
    return value;
  };
  const { items, sharePercent } = full.backlog ?? {};
  const medianSize = thresholdOf("sample_median_min_items");
  if (sharePercent?.value !== undefined && (sharePercent.value <= 0 || sharePercent.value >= 100) && medianSize !== undefined && (items?.value ?? 0) >= medianSize) return true;
  if (full.h1Reasons?.includes("median_insufficient_sample") && masked.chart !== undefined) return !medianLackHeld(masked, full, size, threshold);
  if (masked.backlog !== undefined) return medianSize !== undefined && countGivenBack(masked.backlog.items, medianSize, threshold);
  if (full.method?.hypothesis === "h5") return quarterGivenBack(masked, size, threshold);
  if (!full.reasons?.some((r) => r === "insufficient_sample" || r === "start_coverage_too_low")) return false;
  if (masked.inflowOutflow !== undefined) return !wipAgeLackHeld(first, masked, full, size, threshold);
  return masked.months !== undefined && !cycleLackHeld(first, masked, full, size);
}

// `masked` is the body built on the masked rows; `unmasked` builds it on the same rows before masking, and is called only when the first run gives
// no verdict. Of that second run, only the verdict and its codes are taken, and only when the lack is real; its numbers never leave.
export function resolveMaskedVerdict<B extends object>(masked: B, unmasked: () => B, threshold: number | null): B {
  const first = masked as unknown as VerdictBody;
  if (threshold === null || !RUN_AGAIN.includes(first.verdict)) return masked;
  // Fewer recent items than the number: the lack is already said from the shown counts, the same for 0 as for 1 (R-1131, D6).
  const sized = first as unknown as SizedBody;
  if (sized.h1Reasons?.includes("median_insufficient_sample") && sized.chart?.pooledYear?.cycle?.state === "masked" && sized.method?.coverage?.state === "value") return masked;
  const full = unmasked() as unknown as VerdictBody;
  if (NO_VERDICT.includes(full.verdict) && !givesNumberBack(first, full as unknown as SizedBody, threshold)) {
    // The reasons of the explanations stay those of the masked calculation: the full one says on which side of a threshold a masked measure lies.
    const codes = Object.fromEntries(VERDICT_FIELDS.filter((f) => !EXPLANATION_FIELDS.includes(f) && full[f] !== undefined).map((f) => [f, full[f]]));
    return { ...masked, ...codes, verdict: full.verdict };
  }
  const maskingOnly = (field: string): unknown =>
    Array.isArray(first[field]) ? (first[field] as unknown[]).filter((r) => typeof r === "string" && (r.endsWith("_masked") || r === "masked_totals")) : undefined;
  const codes = Object.fromEntries(VERDICT_FIELDS.filter((f) => first[f] !== undefined).map((f) => [f, maskingOnly(f)]));
  return { ...masked, ...codes, verdict: "masked" };
}

export function masquerCorps<C extends Omit<CorpsFiche, "id" | "effect" | "cause">>(corps: C, seuil: number | null): C {
  if (seuil === null) return corps;
  const masked = maskBody(corps, seuil);
  if (JSON.stringify(masked) === JSON.stringify(corps)) return masked;
  const hidden = hideVerdict(masked as unknown as VerdictBody) as unknown as C;
  const { method, fingerprint } = hidden as { method?: object; fingerprint?: string };
  // The quarters left out of the verdict follow the sizes: listed, they would tell a masked size under the sample size from one that reaches it.
  const unsaid = { insufficientSamples: [], excluded: { median: [], p85: [], throughput: [] }, fingerprint: FINGERPRINT_MASKED };
  if (method !== undefined) return { ...hidden, method: { ...method, ...unsaid } };
  return fingerprint === undefined ? hidden : { ...hidden, fingerprint: FINGERPRINT_MASKED };
}

// A verdict next to a total still shown says where a hidden number stands (R-1119): as soon as the reading hides one, the verdict and what was
// computed with it say nothing.
function hideVerdict(body: VerdictBody): VerdictBody {
  const hidden: VerdictBody = { ...body, verdict: "masked", verdictHidden: "other_masking_setting" };
  for (const field of [...VERDICT_FIELDS, "throughputPositions"]) if (hidden[field] !== undefined) hidden[field] = [];
  for (const field of ["balance", "trend"]) if (hidden[field] !== undefined) hidden[field] = null;
  return hidden;
}

function maskBody<C extends Omit<CorpsFiche, "id" | "effect" | "cause">>(corps: C, seuil: number): C {
  if ((corps as unknown as { inflowOutflow?: unknown }).inflowOutflow !== undefined) {
    return maskWipAge(corps as unknown as CorpsAgeTravailEnCours, seuil) as unknown as C;
  }
  // A WIP-cycle-time body has months and no method face: the median and the P85 rest on the finished count, hidden with it (refusal by default).
  const { months } = corps as unknown as { months?: WipCycleTimeMonth[] };
  if (months !== undefined) {
    const hidden = { state: "masked", threshold: seuil } as const;
    const shown = months.map((m) => {
      const finished = compte(m.finished, seuil);
      const statistic = (c: WipCycleTimeMonth["medianCycle"]) => (c.state === "value" && finished.state !== "value" ? hidden : c);
      return { ...m, wip: compte(m.wip, seuil), finished, medianCycle: statistic(m.medianCycle), p85Cycle: statistic(m.p85Cycle) };
    });
    // The stored rho was computed on the terms of the pairs: once this reading hides one of them, rho is not sent (R-828).
    const termHidden = shown.some((m, i) => m.wip.state !== months[i]!.wip.state || m.medianCycle.state !== months[i]!.medianCycle.state);
    return { ...corps, months: shown, ...(termHidden ? { rho: null } : {}) };
  }
  const point = <P extends PointTrimestre | PointDeFiche>(p: P): P => {
    const items = (p as PointDeFiche).items;
    return { ...p, lead: mesure(p.lead, seuil), cycle: mesure(p.cycle, seuil), ...(items === undefined ? {} : { items: compte(items, seuil) }) };
  };
  // "No data" next to a masked count says a count of 0, and so does a year without its statistic without the old items (R-1131, D6).
  const firstHypothesis = corps.method.hypothesis === "h1_first_half";
  const countMasked = (quarter: string): boolean => {
    const items = (corps.chart?.quarters.find((q) => q.quarter === quarter) as PointDeFiche | undefined)?.items;
    return items !== undefined && compte(items, seuil).state === "masked";
  };
  const unsaid = <P extends PointTrimestre>(p: P, hide: boolean): P => {
    const side = (m: Mesure): Mesure => (m?.state === "no_data" ? { state: "masked", threshold: seuil } : m);
    return hide && p.lead !== undefined ? { ...p, lead: side(p.lead), cycle: side(p.cycle) } : p;
  };
  const serie = <P extends PointTrimestre>(s: { quarters: P[]; pooledYear?: P }) => ({
    quarters: s.quarters.map((q) => unsaid(point(q), countMasked(q.quarter))),
    ...(s.pooledYear === undefined ? {} : { pooledYear: unsaid(point(s.pooledYear), firstHypothesis) }),
  });
  type Ratio = NonNullable<CorpsFiche["ratios"]>["quarters"][number];
  // A ratio next to one shown term would give back the other: hidden as soon as a term of its point is.
  const ratio = (m: Ratio["median"], point: PointTrimestre | undefined, zeroSaid: boolean): Ratio["median"] => {
    const termHidden = point?.lead?.state === "masked" || point?.cycle?.state === "masked";
    return termHidden && (zeroSaid || m.state !== "no_data") ? { state: "masked", threshold: seuil } : mesure(m, seuil);
  };
  const rapport = (r: Ratio, median: PointTrimestre | undefined, p85: PointTrimestre | undefined, zeroSaid: boolean) => ({ ...r, median: ratio(r.median, median, zeroSaid), p85: ratio(r.p85, p85, zeroSaid) });
  const sortie: Omit<CorpsFiche, "id" | "effect" | "cause"> = { ...corps };
  const cover = corps.method.coverage;
  const sizeCover = firstHypothesis && cover?.state === "value" ? cover.value : null;
  // Decided once, on the quarter counts of the chart: the only points that carry one.
  const chart = corps.chart === undefined ? undefined : serie(corps.chart);
  const countHidden = chart?.quarters.some((q) => q.items?.state === "masked") ?? false;
  if (corps.chart !== undefined) sortie.chart = maskLeadTotals(corps.chart, chart!, seuil, sizeCover, countHidden);
  if (corps.p85 !== undefined) sortie.p85 = maskLeadTotals(corps.p85, serie(corps.p85), seuil, sizeCover, countHidden);
  if (corps.ratios !== undefined) {
    const annee = corps.ratios.pooledYear;
    const at = (points: readonly PointTrimestre[] | undefined, quarter: string) => points?.find((p) => p.quarter === quarter);
    sortie.ratios = {
      quarters: corps.ratios.quarters.map((r) => rapport(r, at(sortie.chart?.quarters, r.quarter), at(sortie.p85?.quarters, r.quarter), countMasked(r.quarter))),
      ...(annee === undefined ? {} : { pooledYear: rapport(annee, sortie.chart?.pooledYear, sortie.p85?.pooledYear, firstHypothesis) }),
    };
  }
  if (corps.unplannedProductShare !== undefined) sortie.unplannedProductShare = mesure(corps.unplannedProductShare, seuil);
  if (corps.tasksWithoutTeamShare !== undefined) sortie.tasksWithoutTeamShare = mesure(corps.tasksWithoutTeamShare, seuil);
  // Stability sheet: the frozen signal says whether a share now masked had moved past its threshold; read as the masked calculation gives it.
  if (corps.method.hypothesis === "h5" && sortie.tasksWithoutTeamShare?.state === "masked") {
    Object.assign(sortie, { attachmentSignal: "not_raised", attachmentSignalReasons: ["tasks_without_team_share_masked"], attachmentSignalShown: false });
  }
  sortie.explanations = corps.explanations.map((e) => {
    if (e.measure === undefined) return e;
    // A measure read on several quarters is hidden as soon as one of them holds a count under the number, whatever their sum (R-1109).
    const { smallestPeriodCount, ...shown } = e as typeof e & { smallestPeriodCount?: number };
    return smallestPeriodCount !== undefined && smallestPeriodCount < seuil
      ? { ...shown, measure: { state: "masked", threshold: seuil } as const }
      : { ...e, measure: explanationMeasure({ ...e, measure: e.measure }, seuil) };
  });
  const g = corps.governance;
  if (g?.pooledYear !== undefined) {
    const p = g.pooledYear;
    const rare = p.epics !== undefined && p.epics.state === "value" && p.epics.value < seuil;
    const statistique = (m: Mesure): Mesure => (rare && m.state !== "no_data" ? { state: "masked", threshold: seuil } : mesure(m, seuil));
    const cellules = { epics: p.epics, skipped: p.skipped, truncated: p.truncated };
    const masquees = Object.fromEntries(Object.entries(cellules).flatMap(([k, c]) => (c === undefined ? [] : [[k, compte(c, seuil)]])));
    const pooledYear = {
      ...p,
      medianDays: statistique(p.medianDays),
      p85Days: statistique(p.p85Days),
      medianShare: statistique(p.medianShare),
      p85Share: statistique(p.p85Share),
      ...masquees,
    };
    const cachee = Object.values(masquees).some((c) => c.state === "masked");
    sortie.governance = {
      ...g,
      pooledYear,
      ...(g.truncatedShare?.state === "value" && cachee ? { truncatedShare: { state: "masked", threshold: seuil, reason: "masked" } as const } : {}),
    };
  }
  if (corps.backlog !== undefined) sortie.backlog = hideBacklog(corps.backlog, seuil);
  const couverture = corps.method.coverage;
  if (couverture !== undefined) {
    // The coverage of hypothesis 1 is the cycle time count of the year: a total too.
    const yearHidden = firstHypothesis && couverture.state === "value" && (countHidden || sortie.chart?.pooledYear?.cycle.state === "masked");
    sortie.method = { ...corps.method, coverage: yearHidden ? { state: "masked", threshold: seuil } : compte(couverture, seuil) };
  }
  const read = hideSubtractions(sortie, seuil);
  // A frozen state says on which side of its threshold the measure lies: hidden when this reading hides the measure (R-1109, H8); a measure
  // stored masked keeps its stored state (R-1131, D3).
  read.explanations = read.explanations.map((e, i) =>
    e.measure?.state === "masked" && corps.explanations[i]!.measure?.state !== "masked" ? { ...e, state: "not_measurable" as const, reason: "masked" as const } : e,
  );
  return read as C;
}
