// The answer of an argument sheet (design D20, D21, D22, D29, D33) as the verdict service gives it. One data layer (D30, task 18.0):
// the server and the front import these types from the contract package only. The verdict, the states of the explanations, the signal
// and the shares are computed by the verdict service, never in a route or a component; there is no field to send a verdict.
import type { Cellule } from "./cellule.ts";
import type { CriterionOfSheet } from "./criterion.ts";
import type { QuestionDeDirection } from "./fiche-schema.ts";
import type { Mesure, PointTrimestre } from "./lead-cycle.ts";
import type { BacklogShareState, BacklogSizeState, CodeExplicationGouvernance, CodeJeuDeDonnees, ContestClosingCause, ContestReason } from "./listes-fiche.ts";
import type { PartsDAttente } from "./parts-attente.ts";
import type {
  ConstatDeVerdict,
  EtatExplication,
  EtatSignal,
  ExclusionsH5,
  Explication,
  LienId,
  MotifH1,
  MotifH5,
  MotifSignal,
  PositionDebit,
  RaisonVerdict,
  VerdictOuEchantillon,
} from "./verdict.ts";

// The masked cell of the contract: a state and a threshold, no value, no reason.
export type CelluleMasqueeContrat = Extract<Cellule, { state: "masked" }>;

// `replaced` (mothra-slice-2, design D7): a former version once its correction is published. `contested` is never stored: it is a published sheet
// with an open contest, a state of the answer only.
export type EtatDeLaFiche = "draft" | "reviewed" | "published" | "replaced";

export interface Contest {
  id: string;
  contester: string; // a pseudonymous identifier
  role: string;
  reason: ContestReason;
  text: string;
  date: string; // ISO date
  closedCause?: ContestClosingCause;
}

// The figures of a sheet of hypothesis 2, at the last closed quarter end (mothra-slice-2, D5).
export interface BacklogFigures {
  quarter: string;
  ageMeanDays: Part;
  ageMedianDays: Part;
  items?: Cellule;
  itemsOverYear?: Cellule;
  sharePercent?: Part;
  sizeState?: BacklogSizeState;
  shareState?: BacklogShareState;
}

// Free text written by an Agile Lead, with the language it was written in (never guessed, never translated).
export interface TexteLibre {
  text: string;
  lang: "fr" | "en";
}

// A share is a percentage from 0 to 100, a masked cell of the contract, an insufficient sample or an absent measure. `items` (the whole) and
// `part` are the counts it rests on.
// `countsHiddenAt`: a whole percentage sent without its counts, hidden at that number; `items` on a masked share: its total, still shown (R-1131).
export type Part = { state: "value"; value: number; items?: number; part?: number; countsHiddenAt?: number } | (CelluleMasqueeContrat & { items?: number }) | { state: "insufficient_sample" } | { state: "no_data" };

// An explanation with the measure it rests on (task 18.4, R-20261030-58 Q4): a cell or a share, masked as the view gave it.
// `smallestPeriodCount` (R-1109): the smallest count of any quarter behind a measure read on several. It stays in the frozen body for the
// masking at reading and is never served.
export type ExplicationFiche = Explication & { measure?: Part; smallestPeriodCount?: number };

// The figures of the chart, taken from the dashboard function (tableauLeadCycle): the quarters of the sheet and the pooled year.
export type PointDeFiche = PointTrimestre & { items?: Cellule };

export interface GraphiqueFiche {
  quarters: PointDeFiche[];
  pooledYear?: PointDeFiche;
}

// Task 19.5 (D34): the P85 of lead time and cycle time of the quarters of the sheet and of the pooled year, with their states, read as the
// dashboard reads the medians (mesureDeStatistique).
export interface StatistiquesP85 {
  quarters: PointTrimestre[];
  pooledYear?: PointTrimestre;
}

// Task 19.5 (D34): the ratios of the first half of hypothesis 1 (lead time over cycle time), median and P85, per quarter and for the pooled
// year, each a measure with its masked and insufficient states. A ratio is shown only when both of its terms are.
export interface RapportsTrimestre {
  quarter: string;
  median: Mesure;
  p85: Mesure;
}

export interface RapportsH1 {
  quarters: RapportsTrimestre[];
  pooledYear?: RapportsTrimestre;
}

// Conviction 2 (the convictions Jira of Mothra, #695, slice 0; design D6, D7b, D9, D11). The competing explanations of the governance wait,
// the figures of its pooled year and the share of the epics left out for a truncated history, as `corpsGouvernance` gives them.
// It holds no measure (`measure?: undefined`): none of the three has one in this change, and the field keeps readers of the union simple.
export type ExplicationGouvernanceFiche = { name: CodeExplicationGouvernance; state: EtatExplication; reason?: string; measure?: undefined };

// A measure of the pooled year of the view v_epic_governance_wait, with the three counts of its relation. The four measures carry the states of any measure: a value, masked, insufficient sample.
export interface PointGouvernance {
  quarter: string; // `pooled_year`
  medianDays: Mesure;
  p85Days: Mesure;
  medianShare: Mesure;
  p85Share: Mesure;
  epics?: Cellule;
  skipped?: Cellule;
  truncated?: Cellule;
}

// The share of the committed epics left out for a truncated history, in percent, or a masked cell with its reason (a count it needs is masked):
// never estimated. Full form only.
export type PartEcartee = { state: "value"; value: number } | { state: "masked"; threshold: number; reason: "masked" } | { state: "no_data" };

export interface GouvernanceFiche {
  pooledYear?: PointGouvernance;
  truncatedShare?: PartEcartee;
  // The reasons of the non-verdict that are not an explanation: `mapping_changed_in_window`, `mapping_not_validated`.
  reasons: Array<"mapping_changed_in_window" | "mapping_not_validated">;
}

export interface Seuil {
  code: string;
  value: number;
  fixedOn: string; // ISO date
  fixedBy: "author_alone";
  modifiedAfterReading?: { formerValue: number; formerDate: string };
  firstSetAfterReading?: { firstSetOn: string }; // ISO date of the first value, when none existed before the first reading
}

export interface Trimestre {
  year: number;
  quarter: 1 | 2 | 3 | 4;
}

export interface MethodeFiche {
  method: string; // a method code, translated by the front
  scope: { level: "team" | "product"; id: string }; // an identifier, never a free text
  period: { quarters: Trimestre[] }; // the quarters of the sheet; the exclusions point into this list
  thresholds: Seuil[];
  thresholdsFixedOn: string; // ISO date
  thresholdFixedAfterReading?: boolean; // a mention was withheld beside something masked (R-1109)
  dataDate: string; // ISO date
  fingerprint: string;
  coverage: Cellule; // the coverage count
  maskedCells: Array<{ measure: string; cell: CelluleMasqueeContrat }>;
  insufficientSamples: string[]; // measure codes
  excluded: ExclusionsH5; // positions in `period.quarters`, as the service lists them
  limits: string[]; // limit codes, translated by the front
  authorRole: string; // a role code, never a name
  version: number;
  hypothesis: LienId;
}

export interface CorpsFiche {
  id: string;
  // As SchemaReponseFiche: a draft may be created without them and completed later (design D29).
  managementQuestion?: QuestionDeDirection;
  effect?: TexteLibre;
  cause?: TexteLibre;
  // `masked`, `not_comparable` and `not_measurable` are verdicts of conviction 2 only (design D7); the sheets of the lead time dashboard never hold them.
  verdict: VerdictOuEchantillon | "masked" | "not_comparable" | "not_measurable";
  verdictReasons: RaisonVerdict[];
  // Set at reading only, when masking hides the verdict of a published version (R-1119); never stored.
  verdictHidden?: "other_masking_setting";
  h1Reasons: MotifH1[];
  h5Reasons: MotifH5[];
  // Audit #629, A-01 (Q6): why the verdict is what it is, as codes (the sentence under the badge). Given by the verdict functions at each
  // computation. Optional: a version frozen before this field holds none, and the page then tells nothing rather than guess.
  verdictFindings?: ConstatDeVerdict[];
  explanations: Array<ExplicationFiche | ExplicationGouvernanceFiche>;
  // Conviction 2 only: the figures of the pooled year, the share of the truncated histories and the reasons that are not an explanation.
  governance?: GouvernanceFiche;
  // Hypothesis 2 only (mothra-slice-2).
  backlog?: BacklogFigures;
  // mothra-slice-2 (D7, D8), added at each reading by the routes, never frozen: the contests of a sheet, the version it corrects, the mention of a
  // data date older than the retention of the tickets.
  contests?: Contest[];
  replaces?: string;
  fingerprintKept?: boolean;
  // Optional so that a body without chart figures stays valid; the computed body always carries it.
  chart?: GraphiqueFiche;
  // Context only, never the team's measure: the product share of unplanned work, labelled "product level".
  unplannedProductShare?: Part;
  attachmentSignal: EtatSignal;
  attachmentSignalReasons: MotifSignal[];
  attachmentSignalShown: boolean;
  tasksWithoutTeamShare?: Part; // product level, attributed to no team
  // Task 19.5: the P85 of the quarters, the position of each quarter's throughput (F-H5 only), the ratios of
  // the first half of hypothesis 1 (F-H1 only).
  p85?: StatistiquesP85;
  throughputPositions?: Array<{ quarter: string; position: PositionDebit }>;
  ratios?: RapportsH1;
  // mothra-demo-habillage D3b (R-20261101-20): the bars of the share of waiting, given by `partsDAttente` in the server's service layer at each
  // reading, never stored. Absent on a hypothesis 5 answer and on any answer built without the service layer (a frozen version holds none).
  waitShares?: PartsDAttente;
  // The validation criterion of the hypothesis tested (mothra-conviction-hypothesis-criterion D5): built by the service layer from the threshold history,
  // frozen with a published version; a version frozen before it holds none.
  criterion?: CriterionOfSheet;
  // Task 19.5/19.6: `real` or `synthetic`, set by the service layer on every answer; the front shows `synthetic_dataset_notice` from it.
  dataset?: CodeJeuDeDonnees;
  method: MethodeFiche;
}

// A published sheet carries its publication date (ISO date); a draft or a reviewed sheet carries none.
export type EtatEtDatePublication =
  | { state: "draft" | "reviewed"; publishedOn?: undefined }
  | { state: "published"; publishedOn: string }
  | { state: "contested" | "replaced"; publishedOn: string };

export type ReponseFiche = CorpsFiche & EtatEtDatePublication;

// What a review or a publication gives back: success, or the code of the refusal (SELF_REVIEW_REFUSED, NOT_REVIEWED, VERSION_FROZEN, D29).
export type ResultatAction = { ok: true } | { ok: false; code: string };
