// The release calendar of the big room planning in the front (mothra-bigroom-release-calendar, task 3.7; design BR2, BR3): the client of the three routes
// `GET`, `POST` and `PUT /api/big-room/releases`. It only carries: it checks nothing of the calendar (the server calls `verifierCalendrier`, the front
// shows the code it answers through the catalogue), and it keeps nothing in the browser memory. A refusal is a code, never a text of the server.
import type { DonneesDocuments, JourAgenda, JalonDocument, SynchroDocument } from "@mothra/contract/big-room";

import { corpsJson, envoyer, EN_TETE_UTILISATEUR, objet, refusDe } from "./http.ts";
import type { Utilisateur } from "./http.ts";
import { ErreurApi } from "./vue.ts";

export const ROUTE_RELEASES = "/api/big-room/releases";
// The cache key of the list of releases, read again after each successful save.
export const CLE_RELEASES = ["big-room", "releases"] as const;
export const ROUTE_PRODUITS = "/api/big-room/products";
export const CLE_PRODUITS = ["big-room", "products"] as const;

export interface IterationDeRelease {
  debut: string;
  fin: string;
}
export interface ReleaseLue {
  id: string;
  debut: string;
  fin: string;
  iterations: readonly IterationDeRelease[];
  // Need 1b: the display name and the product, null for a release of need 1a (shown to be completed), the covered value streams and the teams kept at creation.
  // Each is absent when the release holds none of it (a release of need 1a, shown to be completed).
  name?: string;
  productId?: string;
  valueStreamIds?: readonly string[];
  teams?: readonly string[];
}
export interface CalendrierSaisi {
  debut: string;
  fin: string;
  iterations: readonly IterationDeRelease[];
  // Required by the server at every write (400 INVALID_REQUEST otherwise): optional here so that the client carries what the page gives, and nothing else.
  name?: string;
  productId?: string;
  // Absent: every active value stream of the product.
  valueStreamIds?: readonly string[];
}

// The active products and their active value streams offered for a release (no team).
export interface ProduitOffert {
  id: string;
  name: string;
  valueStreams: ReadonlyArray<{ id: string; name: string }>;
}

export type ResultatRelease = { ok: true; release: ReleaseLue } | { ok: false; code: string; reason?: string; count?: number; limit?: number };

// The event plan of mothra-bigroom-event-plan (BR27, BR29, BR33): what the three routes answer, kept as codes, dates and ranks; the page shows them through the
// catalogues and computes nothing.
export const ROUTE_ANNEE = "/api/big-room/annual-calendar";
export const sousRouteDatePlan = (id: string): string => ROUTE_RELEASES + "/" + encodeURIComponent(id) + "/event-date";
export const sousRoutePlan = (id: string): string => ROUTE_RELEASES + "/" + encodeURIComponent(id) + "/event-plan";

export interface JalonLu {
  label: string;
  role: string;
  necessity: string;
  date: string | null;
  code: string | null;
}
export interface SynchroLue {
  // The grouping level of a group sync (2 or 3); none on a Program Sync.
  level?: number | null;
  type: string;
  rank: number;
  date: string;
  status: string;
  code: string | null;
}
export interface PlanLu {
  dateEvenement: string | null;
  avertissements: string[];
  jalons: JalonLu[];
  synchros: SynchroLue[];
}
export interface CycleLu extends PlanLu {
  id: string;
  debut: string;
  fin: string;
}
export interface DateEcrite {
  dateEvenement: string;
  avertissements: string[];
}
export type Issue<T> = { ok: true; valeur: T } | { ok: false; code: string };

export interface ReleaseProposeeLue {
  debut: string;
  fin: string;
  iterations: IterationDeRelease[];
}

// The documents of the event (mothra-bigroom-event-documents, BR32): the five documents of the closed route, whose answer holds codes, dates, times and numbers
// only. The front composes the texts from them, in the interface language; the client only carries.
export const DOCUMENTS_EVENEMENT = ["agenda", "invitations", "annual-calendar", "guide", "checklist"] as const;
export type NomDocument = (typeof DOCUMENTS_EVENEMENT)[number];
export const sousRouteDocuments = (id: string, document: NomDocument): string => ROUTE_RELEASES + "/" + encodeURIComponent(id) + "/documents/" + document;

export interface SourceEvenement {
  // The data of one document of a release; absent, the page offers no download.
  lireDocuments?: (id: string, document: NomDocument) => Promise<Issue<DonneesDocuments>>;
  // The two proposals (BR27): the date proposed for a release (null when none), and the cycles proposed for a year. Absent, the page proposes nothing.
  lirePropositionDate?: (id: string) => Promise<Issue<string | null>>;
  lirePropositionAnnee?: (annee: string) => Promise<Issue<ReleaseProposeeLue[]>>;
  lirePlan: (id: string) => Promise<Issue<PlanLu>>;
  ecrireDate: (id: string, date: string) => Promise<Issue<DateEcrite>>;
  lireAnnee: (annee: string) => Promise<Issue<CycleLu[]>>;
}

export interface SourceBigRoom {
  // The products the release form offers (`GET /api/big-room/products`); a source without them offers none.
  produits?: () => Promise<ProduitOffert[]>;
  lister: () => Promise<ReleaseLue[]>;
  // Without an identifier: a creation (POST); with one: the new dates of that release (PUT).
  enregistrer: (calendrier: CalendrierSaisi, id?: string) => Promise<ResultatRelease>;
  // The event plan (event date, milestones, syncs, annual calendar); absent, the page offers none.
  evenement?: SourceEvenement;
}

function estIteration(valeur: unknown): valeur is IterationDeRelease {
  const o = objet(valeur);
  return o !== undefined && typeof o.debut === "string" && typeof o.fin === "string";
}

// A release, or nothing when the body is not exactly that: nothing else of it is kept.
function releaseDe(corps: unknown): ReleaseLue | undefined {
  const o = objet(corps);
  if (o === undefined || typeof o.id !== "string" || typeof o.debut !== "string" || typeof o.fin !== "string") return undefined;
  if (!Array.isArray(o.iterations) || !o.iterations.every(estIteration)) return undefined;
  const textes = (v: unknown): string[] => (Array.isArray(v) ? v.filter((x): x is string => typeof x === "string") : []);
  return {
    id: o.id,
    debut: o.debut,
    fin: o.fin,
    iterations: o.iterations.map((i) => ({ debut: i.debut, fin: i.fin })),
    ...(typeof o.name === "string" ? { name: o.name } : {}),
    ...(typeof o.productId === "string" ? { productId: o.productId } : {}),
    ...(textes(o.valueStreamIds).length > 0 ? { valueStreamIds: textes(o.valueStreamIds) } : {}),
    ...(textes(o.teams).length > 0 ? { teams: textes(o.teams) } : {}),
  };
}

function produitOffert(valeur: unknown): ProduitOffert | undefined {
  const o = objet(valeur);
  if (o === undefined || typeof o.id !== "string" || typeof o.name !== "string" || !Array.isArray(o.valueStreams)) return undefined;
  const flux = o.valueStreams.map((f) => {
    const x = objet(f);
    return x !== undefined && typeof x.id === "string" && typeof x.name === "string" ? { id: x.id, name: x.name } : undefined;
  });
  return flux.some((f) => f === undefined) ? undefined : { id: o.id, name: o.name, valueStreams: flux as Array<{ id: string; name: string }> };
}

export function optionsProduits(lire: () => Promise<ProduitOffert[]>) {
  return { queryKey: CLE_PRODUITS, queryFn: lire, retry: false, retryOnMount: false, refetchOnWindowFocus: false };
}

function entetes(utilisateur: Utilisateur, avecCorps: boolean): Record<string, string> {
  const e: Record<string, string> = { accept: "application/json" };
  if (avecCorps) e["content-type"] = "application/json";
  const identifiant = utilisateur();
  if (identifiant !== undefined && identifiant !== "") e[EN_TETE_UTILISATEUR] = identifiant;
  return e;
}

const texteOu = (v: unknown): string | undefined => (typeof v === "string" ? v : undefined);
const texteOuNul = (v: unknown): string | null | undefined => (v === null ? null : texteOu(v));

function jalonDe(valeur: unknown): JalonLu | undefined {
  const o = objet(valeur);
  const date = texteOuNul(o?.date);
  const code = texteOuNul(o?.code);
  if (o === undefined || typeof o.label !== "string" || typeof o.role !== "string" || typeof o.necessity !== "string" || date === undefined || code === undefined) return undefined;
  return { label: o.label, role: o.role, necessity: o.necessity, date, code };
}
function synchroDe(valeur: unknown): SynchroLue | undefined {
  const o = objet(valeur);
  const code = texteOuNul(o?.code);
  if (o === undefined || typeof o.type !== "string" || typeof o.rank !== "number" || typeof o.date !== "string" || typeof o.status !== "string" || code === undefined) return undefined;
  const niveau = o.level === undefined || o.level === null ? undefined : typeof o.level === "number" ? o.level : null;
  if (niveau === null) return undefined;
  return { type: o.type, rank: o.rank, date: o.date, status: o.status, code, ...(niveau === undefined ? {} : { level: niveau }) };
}
function listeDe<T>(valeur: unknown, lire: (x: unknown) => T | undefined): T[] | undefined {
  if (!Array.isArray(valeur)) return undefined;
  const lues = valeur.map(lire);
  return lues.some((x) => x === undefined) ? undefined : (lues as T[]);
}
function releaseProposeeDe(valeur: unknown): ReleaseProposeeLue | undefined {
  const o = objet(valeur);
  const iterations = listeDe(o?.iterations, (i) => (estIteration(i) ? { debut: i.debut, fin: i.fin } : undefined));
  if (o === undefined || typeof o.debut !== "string" || typeof o.fin !== "string" || iterations === undefined) return undefined;
  return { debut: o.debut, fin: o.fin, iterations };
}
const entierOuNul = (v: unknown): number | null | undefined => (v === null ? null : typeof v === "number" && Number.isInteger(v) ? v : undefined);

function sessionDocumentDe(valeur: unknown): JourAgenda["sessions"][number] | undefined {
  const o = objet(valeur);
  const audience = listeDe(o?.audience, texteOu);
  if (o === undefined || typeof o.session !== "string" || typeof o.start !== "string" || typeof o.end !== "string" || typeof o.role !== "string" || typeof o.minutes !== "number" || audience === undefined) return undefined;
  return { session: o.session, start: o.start, end: o.end, minutes: o.minutes, role: o.role, audience };
}
function jourDocumentDe(valeur: unknown): JourAgenda | undefined {
  const o = objet(valeur);
  const sessions = listeDe(o?.sessions, sessionDocumentDe);
  const warnings = listeDe(o?.warnings, texteOu);
  if (o === undefined || typeof o.date !== "string" || sessions === undefined || warnings === undefined) return undefined;
  return { date: o.date, sessions, warnings };
}
function jalonDocumentDe(valeur: unknown): JalonDocument | undefined {
  const o = objet(valeur);
  const date = texteOuNul(o?.date);
  const code = texteOuNul(o?.code);
  if (o === undefined || typeof o.milestone !== "string" || typeof o.role !== "string" || typeof o.necessity !== "string" || date === undefined || code === undefined) return undefined;
  return { milestone: o.milestone, role: o.role, date, necessity: o.necessity, code };
}
function synchroDocumentDe(valeur: unknown): SynchroDocument | undefined {
  const o = objet(valeur);
  const start = texteOuNul(o?.start);
  const code = texteOuNul(o?.code);
  const niveau = entierOuNul(o?.level);
  const minutes = entierOuNul(o?.minutes);
  if (o === undefined || typeof o.kind !== "string" || typeof o.date !== "string" || start === undefined || code === undefined || niveau === undefined || minutes === undefined) return undefined;
  return { kind: o.kind, level: niveau, date: o.date, start, minutes, code };
}
// The answer of the documents route, or nothing when it is not exactly the closed answer. The time zone is a plain identifier.
function documentsDe(valeur: unknown): DonneesDocuments | undefined {
  const o = objet(valeur);
  const release = objet(o?.release);
  const readiness = objet(o?.readiness);
  const eventDate = texteOuNul(o?.eventDate);
  const mode = texteOuNul(o?.mode);
  const fuseau = texteOu(o?.timeZone);
  const regles = listeDe(o?.rules, texteOu);
  const jours = listeDe(o?.days, jourDocumentDe);
  const jalons = listeDe(o?.milestones, jalonDocumentDe);
  const synchros = listeDe(o?.syncs, synchroDocumentDe);
  const criteres = listeDe(readiness?.criteria, texteOu);
  const dateRevue = texteOuNul(readiness?.date);
  const roles = listeDe(o?.roles, texteOu);
  if (o === undefined || release === undefined || typeof release.id !== "string" || readiness === undefined || eventDate === undefined || mode === undefined || fuseau === undefined || fuseau === "") return undefined;
  if (typeof o.sequence !== "number" || regles === undefined || jours === undefined || jalons === undefined || synchros === undefined || criteres === undefined || dateRevue === undefined || roles === undefined) return undefined;
  return {
    release: { id: release.id },
    eventDate,
    sequence: o.sequence,
    timeZone: fuseau,
    agenda: { mode, rules: regles, days: jours },
    milestones: jalons,
    syncs: synchros,
    readiness: { date: dateRevue, criteria: criteres },
    roles,
  };
}
function planDe(valeur: unknown): PlanLu | undefined {
  const o = objet(valeur);
  const dateEvenement = texteOuNul(o?.dateEvenement);
  const avertissements = listeDe(o?.avertissements, texteOu);
  const jalons = listeDe(o?.jalons, jalonDe);
  const synchros = listeDe(o?.synchros, synchroDe);
  if (dateEvenement === undefined || avertissements === undefined || jalons === undefined || synchros === undefined) return undefined;
  return { dateEvenement, avertissements, jalons, synchros };
}
function cycleDe(valeur: unknown): CycleLu | undefined {
  const o = objet(valeur);
  const plan = planDe(valeur);
  if (o === undefined || plan === undefined || typeof o.id !== "string" || typeof o.debut !== "string" || typeof o.fin !== "string") return undefined;
  return { ...plan, id: o.id, debut: o.debut, fin: o.fin };
}

// One call of the event plan: a refusal is a code (as the server wrote it), a body that is not exactly the closed answer is the internal error.
async function appel<T>(appeler: typeof fetch, url: string, init: RequestInit, lire: (corps: unknown) => T | undefined): Promise<Issue<T>> {
  const reponse = await envoyer(appeler, url, init);
  if (reponse === undefined) return { ok: false, code: "SERVER_UNREACHABLE" };
  if (!reponse.ok) {
    const corps = objet(await corpsJson(reponse));
    return { ok: false, code: typeof corps?.error === "string" && corps.error !== "SERVER_UNREACHABLE" ? corps.error : "INTERNAL" };
  }
  const valeur = lire(await corpsJson(reponse));
  return valeur === undefined ? { ok: false, code: "INTERNAL" } : { ok: true, valeur };
}

export function sourceEvenementHttp(utilisateur: Utilisateur, appeler: typeof fetch = fetch): SourceEvenement {
  return {
    lireDocuments: (id, document) => appel(appeler, sousRouteDocuments(id, document), { method: "GET", headers: entetes(utilisateur, false) }, documentsDe),
    lirePlan: (id) => appel(appeler, sousRoutePlan(id), { method: "GET", headers: entetes(utilisateur, false) }, planDe),
    ecrireDate: (id, date) =>
      appel(appeler, sousRouteDatePlan(id), { method: "PUT", headers: entetes(utilisateur, true), body: JSON.stringify({ date }) }, (corps) => {
        const o = objet(corps);
        const avertissements = listeDe(o?.avertissements, texteOu);
        return o !== undefined && typeof o.dateEvenement === "string" && avertissements !== undefined ? { dateEvenement: o.dateEvenement, avertissements } : undefined;
      }),
    lirePropositionDate: (id) =>
      appel(appeler, ROUTE_RELEASES + "/" + encodeURIComponent(id) + "/event-date-proposal", { method: "GET", headers: entetes(utilisateur, false) }, (corps) => {
        const o = objet(corps);
        return o !== undefined && Object.keys(o).length === 1 ? texteOuNul(o.date) : undefined;
      }),
    lirePropositionAnnee: (annee) =>
      appel(appeler, ROUTE_ANNEE + "/proposal?year=" + encodeURIComponent(annee), { method: "GET", headers: entetes(utilisateur, false) }, (corps) => {
        const o = objet(corps);
        return o !== undefined && Object.keys(o).length === 1 ? listeDe(o.releases, releaseProposeeDe) : undefined;
      }),
    lireAnnee: (annee) =>
      appel(appeler, ROUTE_ANNEE + "?year=" + encodeURIComponent(annee), { method: "GET", headers: entetes(utilisateur, false) }, (corps) => listeDe(objet(corps)?.cycles, cycleDe)),
  };
}

export function optionsReleases(lister: () => Promise<ReleaseLue[]>) {
  return { queryKey: CLE_RELEASES, queryFn: lister, retry: false, retryOnMount: false, refetchOnWindowFocus: false };
}

// The real source of the page: the three routes of the design. A refused list is raised as an `ErreurApi`; a refused save is returned with its code.
export function sourceBigRoomHttp(utilisateur: Utilisateur, appeler: typeof fetch = fetch): SourceBigRoom {
  return {
    produits: async () => {
      const reponse = await envoyer(appeler, ROUTE_PRODUITS, { method: "GET", headers: entetes(utilisateur, false) });
      if (reponse === undefined) throw new ErreurApi("SERVER_UNREACHABLE");
      if (!reponse.ok) throw new ErreurApi("INTERNAL");
      const corps = objet(await corpsJson(reponse));
      const produits = Array.isArray(corps?.products) ? corps.products.map(produitOffert) : undefined;
      if (produits === undefined || produits.some((p) => p === undefined)) throw new ErreurApi("INTERNAL");
      return produits as ProduitOffert[];
    },
    evenement: sourceEvenementHttp(utilisateur, appeler),
    lister: async () => {
      const reponse = await envoyer(appeler, ROUTE_RELEASES, { method: "GET", headers: entetes(utilisateur, false) });
      if (reponse === undefined) throw new ErreurApi("SERVER_UNREACHABLE");
      if (!reponse.ok) {
        const refus = await refusDe(reponse);
        throw new ErreurApi(refus.code === "TEXT_REFUSED" ? "INTERNAL" : refus.code);
      }
      const corps = objet(await corpsJson(reponse));
      const releases = Array.isArray(corps?.releases) ? corps.releases.map(releaseDe) : undefined;
      if (releases === undefined || releases.some((r) => r === undefined)) throw new ErreurApi("INTERNAL");
      return releases as ReleaseLue[];
    },
    enregistrer: async (calendrier, id) => {
      const url = id === undefined ? ROUTE_RELEASES : ROUTE_RELEASES + "/" + encodeURIComponent(id);
      const reponse = await envoyer(appeler, url, {
        method: id === undefined ? "POST" : "PUT",
        headers: entetes(utilisateur, true),
        body: JSON.stringify({
          debut: calendrier.debut,
          fin: calendrier.fin,
          iterations: calendrier.iterations.map((i) => ({ debut: i.debut, fin: i.fin })),
          ...(calendrier.name === undefined ? {} : { name: calendrier.name }),
          ...(calendrier.productId === undefined ? {} : { productId: calendrier.productId }),
          ...(calendrier.valueStreamIds === undefined ? {} : { valueStreamIds: [...calendrier.valueStreamIds] }),
        }),
      });
      if (reponse === undefined) return { ok: false, code: "SERVER_UNREACHABLE" };
      if (!reponse.ok) {
        // The code of a refusal comes as the server wrote it (a calendar code, or a code of the application); the page translates it.
        const corps = objet(await corpsJson(reponse));
        return {
          ok: false,
          code: typeof corps?.error === "string" && corps.error !== "SERVER_UNREACHABLE" ? corps.error : "INTERNAL",
          ...(typeof corps?.reason === "string" ? { reason: corps.reason } : {}),
          ...(typeof corps?.count === "number" ? { count: corps.count } : {}),
          ...(typeof corps?.limit === "number" ? { limit: corps.limit } : {}),
        };
      }
      const release = releaseDe(await corpsJson(reponse));
      return release === undefined ? { ok: false, code: "INTERNAL" } : { ok: true, release };
    },
  };
}
