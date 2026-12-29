// The seed of published sheets of the local demo (mothra-public-demo-local, slice 1, design DM6): run by the demo mode after the server is up and before the ready
// line. It creates, reviews and publishes through the existing routes of the server (never a write to the database), sheets on the demo teams of the organisation file (at least four, two value streams or more) for each kind of sheet the server computes (the two lead-cycle kinds and the backlog kind on teams, the WIP-age and WIP-cycle-time kinds at the product scope; epic_governance_wait is left out until its body is wired, decision of 15/12), each
// on a synthetic team, with two synthetic users, an author and a reviewer. It refuses without DBTEST_PORT (exit 2, no request sent) and stops on the first refused
// route (exit 1, the route and the code named, never a value of the answer). A second run adds no sheet: a sheet already published for the same kind and scope is left.
// Tooling program, outside the server's sources (the static checks of the server hold its modules to no environment read and no outgoing call).
// Run as a process: `node graine.ts`, the address of the server in MOTHRA_E2E_URL, the throwaway port in DBTEST_PORT.
// Replaces: nothing. Removal: with the demo mode.
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

import { identifiantEquipe } from "@mothra/contract";
import { SHEET_CHARTS } from "@mothra/contract/listes-fiche";
import type { SheetChart } from "@mothra/contract/listes-fiche";

import { EXPLANATION_DEFAULT_THRESHOLDS, EXPLANATION_DEFAULTS_DATE } from "../server/src/fiches/seuils-defaut.ts";

export const AUTEUR = "author-synth";
export const RELECTEUR = "reviewer-synth";
// The synthetic Agile Lead of the dataset (role agile_lead): the only role that fixes a threshold.
export const AGILE_LEAD = "lead-a";
// The second synthetic Agile Lead, who contests the demo sheet.
export const CONTESTER = "lead-b";

export interface RequeteGraine {
  methode: string;
  url: string;
  utilisateur: string;
  corps?: unknown;
}
export interface ReponseGraine {
  statut: number;
  corps: unknown;
}
export type ClientGraine = (requete: RequeteGraine) => Promise<ReponseGraine>;

// A refused route: the exit code, the route and the code answered; the message holds no value of the answer.
export class ErreurGraine extends Error {
  readonly codeSortie: number;
  readonly route: string;
  readonly codeRefus: string;
  constructor(route: string, codeRefus: string) {
    super(`graine de démo : route ${route} refusée (${codeRefus})`);
    this.name = "ErreurGraine";
    this.codeSortie = 1;
    this.route = route;
    this.codeRefus = codeRefus;
  }
}

const MOTIF_CODE = /^[A-Z0-9_]{1,64}$/;

function codeDe(reponse: ReponseGraine): string {
  const corps = reponse.corps;
  const code = typeof corps === "object" && corps !== null ? (corps as { error?: unknown }).error : undefined;
  return typeof code === "string" && MOTIF_CODE.test(code) ? code : `HTTP_${reponse.statut}`;
}

// The route named in a refusal: its template when given (a path that holds an id answered by the server), else the fixed url.
async function appeler(client: ClientGraine, requete: RequeteGraine, gabarit?: string): Promise<unknown> {
  const reponse = await client(requete);
  if (reponse.statut < 200 || reponse.statut >= 300) throw new ErreurGraine(gabarit ?? requete.url, codeDe(reponse));
  return reponse.corps;
}

// The closed pattern of an id answered by the server, checked before it is put in a path.
const MOTIF_ID = /^[A-Za-z0-9_-]{1,64}$/;

// A host of this machine only: the seed writes to a throwaway database, never to a remote server.
function hoteBoucleLocale(adresse: string): boolean {
  try {
    const hote = new URL(adresse).hostname;
    return hote === "127.0.0.1" || hote === "[::1]" || hote === "::1" || hote === "localhost";
  } catch {
    return false;
  }
}

interface FichePubliee {
  chart: string;
  scope: string;
}

// The UTC day of this machine, the default clock of the seed (a real demo: the server and the seed read the same clock).
function jourUtcReel(): string {
  return new Date().toISOString().slice(0, 10);
}

// The date of the data: the first day of the UTC quarter of the clock `aujourdhui` (`YYYY-MM-DD`). The sheet routes accept a date not after the server's day,
// in the server's current quarter; no route of the server answers its clock, so the caller gives the clock of the server it aims at (a test that fixes the
// server's day passes the same day here); the first day of the quarter holds for any day of that quarter.
function dateDuJour(aujourdhui: string): string {
  const m = /^(\d{4})-(\d{2})-\d{2}$/.exec(aujourdhui);
  if (m === null) throw new TypeError("graine de démo : horloge AAAA-MM-JJ attendue");
  const mois = Math.floor((Number(m[2]) - 1) / 3) * 3 + 1;
  return `${m[1]}-${String(mois).padStart(2, "0")}-01`;
}

// The demo organisation (need 370, DD1): one file, read here and by the loader of the dataset (tests/mothra_donnees/demo.py), so the mapping between a team and its
// value stream has a single source. Names only, each with the fiction mark; the seed holds no name of its own.
const FICHIER_ORGANISATION = fileURLToPath(new URL("../../tests/mothra_donnees/demo_organisation.json", import.meta.url));

interface OrganisationDeDemo {
  produit: string;
  value_streams: Array<{ nom: string; equipes: string[] }>;
}

function lireOrganisation(): OrganisationDeDemo {
  return JSON.parse(readFileSync(FICHIER_ORGANISATION, "utf8")) as OrganisationDeDemo;
}

// The demo teams that each kind of sheet is seeded on, by position in the organisation file: [value stream, team]. Each sheet has a settled verdict on the data of
// tests/mothra_donnees/demo.py (profiles in the order of the file); the states without a verdict are shown on the dashboard. The scope is the opaque identifier of the team name read from the file.
// Only the kinds the server computes are seeded: a kind with no entry (epic_governance_wait) has no sheet.
const POSITIONS_DE_LA_GRAINE: Partial<Record<SheetChart, ReadonlyArray<readonly [number, number]>>> = {
  // The refuted sheet, then the confirmed one: no unsettled sheet in the demo (mothra-public-demo-rebondine, R-835, design D6).
  lead_cycle_h1: [[0, 1], [1, 1]],
  lead_cycle_h5: [[2, 1], [3, 0]],
  // The first one, a small stock under the lower size bound, is the sheet that is contested then corrected.
  backlog_h2: [[2, 1], [2, 0]],
};

// The kinds of the product level (design D2, D4): one sheet at the scope `product`, never a team.
const GENRES_SEMES_AU_PRODUIT: readonly SheetChart[] = ["wip_age", "wip_cycle_time"];

function equipesDeLaGraine(organisation: OrganisationDeDemo, chart: SheetChart): string[] {
  return (POSITIONS_DE_LA_GRAINE[chart] ?? []).map(([fluxDeValeur, equipe]) => {
    const nom = organisation.value_streams[fluxDeValeur]?.equipes[equipe];
    if (nom === undefined) throw new TypeError("graine de démo : position hors du fichier d'organisation");
    return nom;
  });
}

// The demonstration thresholds, synthetic: fixed through the threshold route when the history lacks them, before any sheet (a sheet refuses
// THRESHOLDS_NOT_SET without them). The two sample sizes are the starting ones of the synthetic dataset (a median from 10 items, a P85 from 20; teams J and S, under 10, are the insufficient-sample witnesses); any other code already in the history is left, the two sizes are set again when another value is in force (below).
// Illustrative values inside the bounds of the contract. The seed never writes the masking setting.
const SEUILS_DE_DEMO: Readonly<Record<string, number>> = {
  h5_band: 0.2,
  h5_double_band: 0.5,
  h5_run_rises: 3,
  h5_run_min_cumulative_rise: 0.3,
  h5_floor: 1,
  h5_low_floor: 0.5,
  h1_lower: 1.5,
  h1_upper: 3,
  attachment_threshold_points: 10,
  sample_median_min_items: 10,
  sample_p85_min_items: 20,
  c2_governance_days_max: 30,
  c2_governance_share_max: 25,
  // The WIP-age conviction (change mothra-conviction-wip-age, design D6): the six thresholds of the kind, the default values of the author's decision R-20261219-08
  // (sample_p85_min_items above is the seventh). Synthetic demonstration values, fixed here as the history demands them (a sheet answers 409 without them).
  wip_inflow_ratio_min: 1.2,
  wip_inflow_ratio_balance_max: 1.1,
  wip_age_rise_min: 20,
  wip_age_month_ends_min: 6,
  wip_age_trend_rank_min: 0.5,
  wip_start_coverage_min: 80,
  // The WIP-cycle-time conviction (change mothra-conviction-wip-cycle-time, design D5): the four thresholds of the kind beside wip_start_coverage_min above, at their
  // default values (server/src/fiches/seuils-defaut.ts).
  wip_cycle_rank_min: 0.5,
  wip_cycle_rank_null_max: 0.1,
  wip_level_spread_min: 20,
  wip_cycle_pairs_min: 6,
  // Hypothesis 2, the coverage of the defects' team field and the admitted freshness (mothra-slice-2): synthetic demonstration values only.
  h2_size: 50,
  h2_size_lower: 30,
  h2_age: 25,
  h2_age_lower: 15,
  defects_team_coverage_min: 80,
  freshness_days: 90,
};
const DATE_DES_SEUILS = "2026-10-27";

// The two sample sizes are the only thresholds the seed sets again when another value is in force: the throwaway-database steps of the end-to-end run fix a median of 5
// (the masking floor), under which no sample is ever insufficient and shown, so the demonstration path would show no insufficient-sample state. The threshold history
// keeps the latest dated value in force: the seed adds a row dated with the day of the server, never a rewrite. A second run finds its own value and adds nothing.
// A median under the demonstration one is set again to 9, not 10: the end-to-end set holds teams of 5, 5, 9 and 5 delivered items, and the dashboard table of the same
// run (which reads the same history, after this seed) must keep a team with a value (9) beside the insufficient ones (5); a median of 10 would make the whole table insufficient.
// A value in force at or above the one set again is left, so a second run, or a history that starts at 10, adds nothing.
const SEUILS_DE_TAILLE: Readonly<Record<string, number>> = { sample_median_min_items: 9, sample_p85_min_items: 20 };

async function poserLesSeuils(client: ClientGraine, aujourdhui: string): Promise<void> {
  const lus = (await appeler(client, { methode: "GET", url: "/api/thresholds", utilisateur: AUTEUR })) as { thresholds?: Array<{ code?: string; value?: number }> };
  // The history comes in date order, the last row of a code is the one in force.
  const enVigueur = new Map<string | undefined, number | undefined>();
  for (const s of lus.thresholds ?? []) enVigueur.set(s.code, s.value);
  for (const [code, value] of Object.entries(SEUILS_DE_DEMO)) {
    if (enVigueur.has(code)) {
      const reposee = SEUILS_DE_TAILLE[code];
      const courante = enVigueur.get(code);
      if (reposee === undefined || courante === undefined || courante >= reposee) continue;
      await appeler(client, { methode: "POST", url: "/api/thresholds", utilisateur: AGILE_LEAD, corps: { code, value: reposee, setOn: aujourdhui } });
      continue;
    }
    await appeler(client, { methode: "POST", url: "/api/thresholds", utilisateur: AGILE_LEAD, corps: { code, value, setOn: DATE_DES_SEUILS } });
  }
  // R-1109: dated with the day of the decision; a server whose day is before it (the clock of a test) refuses a later date, so its own day then.
  const explanationDate = aujourdhui < EXPLANATION_DEFAULTS_DATE ? aujourdhui : EXPLANATION_DEFAULTS_DATE;
  for (const { code, value } of EXPLANATION_DEFAULT_THRESHOLDS) {
    if (enVigueur.has(code)) continue;
    await appeler(client, { methode: "POST", url: "/api/thresholds", utilisateur: AGILE_LEAD, corps: { code, value, setOn: explanationDate } });
  }
}

const TEXTE_EFFET = { text: "Synthetic demonstration sheet: the figures are not real.", lang: "en" } as const;
const TEXTE_CAUSE = { text: "Seeded for the local demonstration, on the synthetic dataset.", lang: "en" } as const;
// The effect of the first stability sheet (Motivation, design D6): its "refuted" verdict is good news.
const IMPROVING_EFFECT = { text: "Here, refuted means not stable because the team is improving: its cycle time fell from 16 to 3 days.", lang: "en" } as const;
// The written conclusion of the two product sheets (design D6), shown at their head; it names no team.
const PRODUCT_CONCLUSIONS: Partial<Record<SheetChart, { text: string; lang: "en" }>> = {
  wip_age: { text: "This is not true at the scale of the product: it finishes about as many items as it starts.", lang: "en" },
  wip_cycle_time: { text: "This is not true at the scale of the product: more work in progress does not go with a longer cycle time.", lang: "en" },
};

// `aujourdhui`: the day of the server aimed at, `YYYY-MM-DD`; absent, the UTC day of this machine.
export async function semer(client: ClientGraine, aujourdhui: string = jourUtcReel()): Promise<void> {
  const deja = (await appeler(client, { methode: "GET", url: "/api/sheets?state=published", utilisateur: AUTEUR })) as { sheets?: FichePubliee[] };
  const publiees = new Set((deja.sheets ?? []).map((f) => `${f.chart}|${f.scope}`));
  await poserLesSeuils(client, aujourdhui);
  const dataDate = dateDuJour(aujourdhui);
  const organisation = lireOrganisation();
  for (const chart of SHEET_CHARTS) {
    // A kind with no entry above is not computed by the server: it is not seeded.
    const portees = GENRES_SEMES_AU_PRODUIT.includes(chart) ? ["product"] : equipesDeLaGraine(organisation, chart).map((nom) => `team.${identifiantEquipe(nom)}`);
    for (const scope of portees) {
      if (publiees.has(`${chart}|${scope}`)) continue;
      const creee = (await appeler(client, {
        methode: "POST",
        url: "/api/sheets",
        utilisateur: AUTEUR,
        corps: { chart, scope, dataDate, managementQuestion: "predictability", effect: PRODUCT_CONCLUSIONS[chart] ?? (chart === "lead_cycle_h5" && scope === portees[0] ? IMPROVING_EFFECT : TEXTE_EFFET), cause: TEXTE_CAUSE },
      })) as { id?: string };
      if (typeof creee.id !== "string" || !MOTIF_ID.test(creee.id)) throw new ErreurGraine("/api/sheets", "INVALID_ANSWER");
      const read = { managementQuestion: "predictability", effect: PRODUCT_CONCLUSIONS[chart] ?? (chart === "lead_cycle_h5" && scope === portees[0] ? IMPROVING_EFFECT : TEXTE_EFFET), cause: TEXTE_CAUSE };
      await appeler(client, { methode: "POST", url: `/api/sheets/${creee.id}/review`, utilisateur: RELECTEUR, corps: read }, "/api/sheets/:id/review");
      await appeler(client, { methode: "POST", url: `/api/sheets/${creee.id}/publish`, utilisateur: AUTEUR }, "/api/sheets/:id/publish");
      if (chart === "backlog_h2" && scope === portees[0]) await contestAndCorrect(client, creee.id);
    }
  }
}

// The contested version of the demo and its correction (mothra-slice-2, design "Demo"): the second Agile Lead contests, the correction is
// drafted, reviewed and published. The correction follows only a contest the server says it recorded (201).
async function contestAndCorrect(client: ClientGraine, id: string): Promise<void> {
  const contest = { methode: "POST", url: `/api/sheets/${id}/versions/1/contests`, utilisateur: CONTESTER, corps: { reason: "data_error", text: "Synthetic demonstration contest." } };
  const contested = await client(contest);
  if (contested.statut < 200 || contested.statut >= 300) throw new ErreurGraine("/api/sheets/:id/versions/:version/contests", codeDe(contested));
  if (contested.statut !== 201) return;
  const correction = (await appeler(client, { methode: "POST", url: `/api/sheets/${id}/corrections`, utilisateur: AUTEUR }, "/api/sheets/:id/corrections")) as { id?: string };
  if (typeof correction.id !== "string" || !MOTIF_ID.test(correction.id)) throw new ErreurGraine("/api/sheets/:id/corrections", "INVALID_ANSWER");
  const draft = (await appeler(client, { methode: "GET", url: `/api/sheets/${correction.id}`, utilisateur: RELECTEUR }, "/api/sheets/:id")) as Record<string, unknown>;
  const read = { managementQuestion: draft.managementQuestion, effect: draft.effect, cause: draft.cause };
  await appeler(client, { methode: "POST", url: `/api/sheets/${correction.id}/review`, utilisateur: RELECTEUR, corps: read }, "/api/sheets/:id/review");
  await appeler(client, { methode: "POST", url: `/api/sheets/${correction.id}/publish`, utilisateur: AUTEUR }, "/api/sheets/:id/publish");
}

// The administrator of the synthetic dataset (writes the organisation); the agile lead writes the releases and their event date.
export const ADMINISTRATEUR = "admin-a";

interface CycleProposeGraine {
  debut: string;
  fin: string;
  iterations: unknown;
}

function idRenvoye(corps: unknown, route: string): string {
  const id = typeof corps === "object" && corps !== null ? (corps as { id?: unknown }).id : undefined;
  if (typeof id !== "string" || !MOTIF_ID.test(id)) throw new ErreurGraine(route, "INVALID_ANSWER");
  return id;
}

// The big room part of the demo (need 370, DD8), run after `semer`: the product of the organisation file, its value streams, the attachment of each demo team
// (administrator), then the current release and the following one on the whole product from the proposed annual calendar, and the proposed event date set on the current one (agile lead;
// the last release has no following one, so no proposal). It does nothing when the product already exists (a second run adds nothing).
export async function semerBigRoom(client: ClientGraine, aujourdhui: string = jourUtcReel()): Promise<void> {
  const organisation = lireOrganisation();
  const existants = (await appeler(client, { methode: "GET", url: "/api/big-room/products", utilisateur: AGILE_LEAD })) as { products?: Array<{ name?: string }> };
  if ((existants.products ?? []).some((p) => p.name === organisation.produit)) return;
  const idProduit = idRenvoye(await appeler(client, { methode: "POST", url: "/api/organisation/products", utilisateur: ADMINISTRATEUR, corps: { name: organisation.produit } }), "/api/organisation/products");
  const gabaritFlux = "/api/organisation/products/:id/value-streams";
  const idsFlux: string[] = [];
  for (const flux of organisation.value_streams) {
    const idFlux = idRenvoye(await appeler(client, { methode: "POST", url: `/api/organisation/products/${idProduit}/value-streams`, utilisateur: ADMINISTRATEUR, corps: { name: flux.nom } }, gabaritFlux), gabaritFlux);
    idsFlux.push(idFlux);
    for (const equipe of flux.equipes) {
      await appeler(client, { methode: "PUT", url: `/api/organisation/teams/${identifiantEquipe(equipe)}`, utilisateur: ADMINISTRATEUR, corps: { valueStreamId: idFlux } }, "/api/organisation/teams/:teamId");
    }
  }
  // The cycle in progress on the run day (or the next to start), then the following one (DD8): chosen on their end, bounds included; the year of the clock, then the following one.
  const annee = Number(aujourdhui.slice(0, 4));
  const cycles: CycleProposeGraine[] = [];
  for (const a of [annee, annee + 1]) {
    if (cycles.length >= 2) break;
    const proposition = (await appeler(client, { methode: "GET", url: `/api/big-room/annual-calendar/proposal?year=${a}`, utilisateur: AGILE_LEAD }, "/api/big-room/annual-calendar/proposal")) as { releases?: CycleProposeGraine[] };
    for (const c of proposition.releases ?? []) if (c.fin >= aujourdhui && cycles.length < 2) cycles.push(c);
  }
  if (cycles.length < 2) throw new ErreurGraine("/api/big-room/annual-calendar/proposal", "INVALID_ANSWER");
  const idsReleases: string[] = [];
  for (const c of cycles) {
    const corps = { name: `Démo ${c.debut}`, productId: idProduit, valueStreamIds: idsFlux, debut: c.debut, fin: c.fin, iterations: c.iterations };
    idsReleases.push(idRenvoye(await appeler(client, { methode: "POST", url: "/api/big-room/releases", utilisateur: AGILE_LEAD, corps }), "/api/big-room/releases"));
  }
  const idCourante = idsReleases[0]!;
  const gabaritDate = "/api/big-room/releases/:releaseId/event-date";
  const proposee = (await appeler(client, { methode: "GET", url: `/api/big-room/releases/${idCourante}/event-date-proposal`, utilisateur: AGILE_LEAD }, `${gabaritDate}-proposal`)) as { date?: string | null };
  if (typeof proposee.date === "string") {
    await appeler(client, { methode: "PUT", url: `/api/big-room/releases/${idCourante}/event-date`, utilisateur: AGILE_LEAD, corps: { date: proposee.date } }, gabaritDate);
  }
}

// The demo declarations of the reach, by the date order of the releases: a falling share of Solution, the second one with two counts under the
// threshold; the fourth release stays undeclared. Synthetic counts.
const DEMO_DECLARATIONS = [
  { solution: 12, need: 8, outcome: 6 },
  { solution: 9, need: 3, outcome: 2 },
  { solution: 6, need: 9, outcome: 10 },
] as const;
const DEMO_RELEASE_COUNT = 4;

interface ReachSeedEntry {
  release: string;
  state: string;
}

// The reach part of the demo (mothra-reach-by-release, design "Demo"), run after `semerBigRoom`: the releases of the demo product are completed to four
// from the proposed annual calendar, then the first three are declared, through the routes, by the agile lead. A second run adds nothing.
export async function semerReach(client: ClientGraine, aujourdhui: string = jourUtcReel()): Promise<void> {
  const organisation = lireOrganisation();
  const offered = (await appeler(client, { methode: "GET", url: "/api/big-room/products", utilisateur: AGILE_LEAD })) as { products?: Array<{ id?: string; name?: string; valueStreams?: Array<{ id: string }> }> };
  const product = (offered.products ?? []).find((p) => p.name === organisation.produit);
  const productId = idRenvoye(product, "/api/big-room/products");
  const readingUrl = `/api/reach/products/${productId}`;
  const read = async (): Promise<ReachSeedEntry[]> =>
    ((await appeler(client, { methode: "GET", url: readingUrl, utilisateur: AGILE_LEAD }, "/api/reach/products/:product")) as { releases?: ReachSeedEntry[] }).releases ?? [];
  let entries = await read();
  if (entries.length < DEMO_RELEASE_COUNT) {
    const listed = (await appeler(client, { methode: "GET", url: "/api/big-room/releases", utilisateur: AGILE_LEAD })) as { releases?: Array<{ id: string; fin: string }> };
    // Only the releases of the demo product (those of the reading) bound the start of the next ones: a later release of another product does not.
    const own = new Set(entries.map((entry) => entry.release));
    let lastEnd = aujourdhui;
    for (const release of listed.releases ?? []) if (own.has(String(release.id)) && release.fin > lastEnd) lastEnd = release.fin;
    let missing = DEMO_RELEASE_COUNT - entries.length;
    const year = Number(aujourdhui.slice(0, 4));
    for (const y of [year, year + 1, year + 2]) {
      if (missing === 0) break;
      const proposal = (await appeler(client, { methode: "GET", url: `/api/big-room/annual-calendar/proposal?year=${y}`, utilisateur: AGILE_LEAD }, "/api/big-room/annual-calendar/proposal")) as { releases?: CycleProposeGraine[] };
      for (const c of proposal.releases ?? []) {
        if (missing === 0 || c.debut <= lastEnd) continue;
        const corps = { name: `Démo ${c.debut}`, productId, valueStreamIds: (product?.valueStreams ?? []).map((v) => v.id), debut: c.debut, fin: c.fin, iterations: c.iterations };
        await appeler(client, { methode: "POST", url: "/api/big-room/releases", utilisateur: AGILE_LEAD, corps });
        lastEnd = c.fin;
        missing -= 1;
      }
    }
    if (missing !== 0) throw new ErreurGraine("/api/big-room/annual-calendar/proposal", "INVALID_ANSWER");
    entries = await read();
  }
  for (const [i, entry] of entries.slice(0, DEMO_DECLARATIONS.length).entries()) {
    if (entry.state !== "not_declared") continue;
    if (!MOTIF_ID.test(entry.release)) throw new ErreurGraine("/api/reach/products/:product", "INVALID_ANSWER");
    await appeler(client, { methode: "POST", url: `/api/reach/releases/${entry.release}/declarations`, utilisateur: AGILE_LEAD, corps: DEMO_DECLARATIONS[i] }, "/api/reach/releases/:release/declarations");
  }
}

function clientHttp(base: string): ClientGraine {
  return async (requete) => {
    const reponse = await fetch(new URL(requete.url, base), {
      method: requete.methode,
      headers: { "x-mothra-user": requete.utilisateur, ...(requete.corps === undefined ? {} : { "content-type": "application/json" }) },
      body: requete.corps === undefined ? undefined : JSON.stringify(requete.corps),
    });
    let corps: unknown = null;
    try {
      corps = await reponse.json();
    } catch {
      corps = null;
    }
    return { statut: reponse.status, corps };
  };
}

// A port read as plain digits, 1 to 65535, no leading zero (as tests/run_e2e.sh reads it); null when unreadable.
function lirePort(texte: string): number | null {
  if (!/^[1-9][0-9]{0,4}$/.test(texte)) return null;
  const n = Number(texte);
  return n <= 65535 ? n : null;
}

// The throwaway port must be readable, not 5432 and not the port of the real database (PMZILLA_LAB_DB_PORT, 5432 by default); an unreadable port of either is a refusal.
// Only the two port numbers are read from the environment: no secret, no configuration of the real database.
function baseJetableValide(): boolean {
  const jetable = lirePort(process.env.DBTEST_PORT ?? "");
  const reel = lirePort(process.env.PMZILLA_LAB_DB_PORT ?? "5432");
  return jetable !== null && reel !== null && jetable !== 5432 && jetable !== reel;
}

async function principal(): Promise<number> {
  // Refused before any request: the seed writes to a throwaway database only.
  if (!baseJetableValide()) {
    process.stderr.write("graine de démo : base jetable absente\n");
    return 2;
  }
  const adresse = process.env.MOTHRA_E2E_URL ?? "";
  if (adresse === "") {
    process.stderr.write("graine de démo : adresse du serveur absente\n");
    return 2;
  }
  if (!hoteBoucleLocale(adresse)) {
    process.stderr.write("graine de démo : adresse du serveur hors boucle locale\n");
    return 2;
  }
  try {
    const client = clientHttp(adresse);
    await semer(client);
    await semerBigRoom(client);
    await semerReach(client);
    return 0;
  } catch (erreur) {
    if (erreur instanceof ErreurGraine) {
      process.stderr.write(`${erreur.message}\n`);
      return erreur.codeSortie;
    }
    process.stderr.write("graine de démo : serveur injoignable\n");
    return 1;
  }
}

if (process.argv[1] !== undefined && fileURLToPath(import.meta.url) === process.argv[1]) {
  process.exitCode = await principal();
}
