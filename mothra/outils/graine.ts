// The seed of published sheets of the local demo (mothra-public-demo-local, slice 1, design DM6): run by the demo mode after the server is up and before the ready
// line. It creates, reviews and publishes through the existing routes of the server (never a write to the database), sheets on the demo teams of the organisation file (at least four, two value streams or more) for each kind of sheet the server computes (the two lead-cycle kinds; epic_governance_wait is left out until its body is wired, decision of 15/12), each
// on a synthetic team, with two synthetic users, an author and a reviewer. It refuses without DBTEST_PORT (exit 2, no request sent) and stops on the first refused
// route (exit 1, the route and the code named, never a value of the answer). A second run adds no sheet: a sheet already published for the same kind and scope is left.
// Tooling program, outside the server's sources (the static checks of the server hold its modules to no environment read and no outgoing call).
// Run as a process: `node graine.ts`, the address of the server in MOTHRA_E2E_URL, the throwaway port in DBTEST_PORT.
// Replaces: nothing. Removal: with the demo mode.
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

import { identifiantEquipe } from "@mothra/contract";
import { GRAPHIQUES_DE_FICHE } from "@mothra/contract/listes-fiche";
import type { GraphiqueDeFiche } from "@mothra/contract/listes-fiche";

export const AUTEUR = "author-synth";
export const RELECTEUR = "reviewer-synth";
// The synthetic Agile Lead of the dataset (role agile_lead): the only role that fixes a threshold.
export const AGILE_LEAD = "lead-a";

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

// The demo teams that each kind of sheet is seeded on, by position in the organisation file: [value stream, team]. They are the witnesses of the states of display of
// the demo dataset (tests/mothra_donnees/demo.py, profiles in the order of the file): a verdict, a refuted verdict, a masked quarter, an insufficient sample, an unstable
// cycle; the sheets sit on three value streams or more. The scope is the opaque identifier of the team name read from the file.
// Only the kinds the server computes are seeded: a kind with no entry (epic_governance_wait) has no sheet.
const POSITIONS_DE_LA_GRAINE: Partial<Record<GraphiqueDeFiche, ReadonlyArray<readonly [number, number]>>> = {
  lead_cycle_h1: [[0, 0], [0, 1], [1, 1], [1, 2]],
  lead_cycle_h5: [[2, 0], [2, 1], [3, 0]],
};

function equipesDeLaGraine(organisation: OrganisationDeDemo, chart: GraphiqueDeFiche): string[] {
  return (POSITIONS_DE_LA_GRAINE[chart] ?? []).map(([fluxDeValeur, equipe]) => {
    const nom = organisation.value_streams[fluxDeValeur]?.equipes[equipe];
    if (nom === undefined) throw new TypeError("graine de démo : position hors du fichier d'organisation");
    return nom;
  });
}

// The demonstration thresholds, synthetic: fixed through the threshold route when the history lacks them, before any sheet (a sheet refuses
// THRESHOLDS_NOT_SET without them). The two sample sizes are the starting ones of the synthetic dataset (a median from 10 items, a P85 from 20; teams J and S, under 10, are the insufficient-sample witnesses); any other code already in the history is left, the two sizes are set again when another value is in force (below).
// Illustrative values inside the bounds of the contract, never a lowering of the masking floor.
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
}

const TEXTE_EFFET = { text: "Synthetic demonstration sheet: the figures are not real.", lang: "en" } as const;
const TEXTE_CAUSE = { text: "Seeded for the local demonstration, on the synthetic dataset.", lang: "en" } as const;

// `aujourdhui`: the day of the server aimed at, `YYYY-MM-DD`; absent, the UTC day of this machine.
export async function semer(client: ClientGraine, aujourdhui: string = jourUtcReel()): Promise<void> {
  const deja = (await appeler(client, { methode: "GET", url: "/api/sheets?state=published", utilisateur: AUTEUR })) as { sheets?: FichePubliee[] };
  const publiees = new Set((deja.sheets ?? []).map((f) => `${f.chart}|${f.scope}`));
  await poserLesSeuils(client, aujourdhui);
  const dataDate = dateDuJour(aujourdhui);
  const organisation = lireOrganisation();
  for (const chart of GRAPHIQUES_DE_FICHE) {
    // A kind with no entry above is not computed by the server: it is not seeded.
    const portees = equipesDeLaGraine(organisation, chart).map((nom) => `team.${identifiantEquipe(nom)}`);
    for (const scope of portees) {
      if (publiees.has(`${chart}|${scope}`)) continue;
      const creee = (await appeler(client, {
        methode: "POST",
        url: "/api/sheets",
        utilisateur: AUTEUR,
        corps: { chart, scope, dataDate, managementQuestion: "predictability", effect: TEXTE_EFFET, cause: TEXTE_CAUSE },
      })) as { id?: string };
      if (typeof creee.id !== "string" || !MOTIF_ID.test(creee.id)) throw new ErreurGraine("/api/sheets", "INVALID_ANSWER");
      await appeler(client, { methode: "POST", url: `/api/sheets/${creee.id}/review`, utilisateur: RELECTEUR }, "/api/sheets/:id/review");
      await appeler(client, { methode: "POST", url: `/api/sheets/${creee.id}/publish`, utilisateur: AUTEUR }, "/api/sheets/:id/publish");
    }
  }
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
// (administrator), then two consecutive releases on the whole product from the proposed annual calendar, and the proposed event date set on the current one (agile lead;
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
  // The two next cycles that start from the clock: the year of the clock, then the following one when it holds fewer than two.
  const annee = Number(aujourdhui.slice(0, 4));
  const cycles: CycleProposeGraine[] = [];
  for (const a of [annee, annee + 1]) {
    if (cycles.length >= 2) break;
    const proposition = (await appeler(client, { methode: "GET", url: `/api/big-room/annual-calendar/proposal?year=${a}`, utilisateur: AGILE_LEAD }, "/api/big-room/annual-calendar/proposal")) as { releases?: CycleProposeGraine[] };
    for (const c of proposition.releases ?? []) if (c.debut >= aujourdhui && cycles.length < 2) cycles.push(c);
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
