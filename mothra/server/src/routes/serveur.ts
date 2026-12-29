// The Fastify server of Mothra (mothra-slices D7): TypeBox schemas on every route, codes only in the answers.
// Points: closed list of views checked before any connection; the number under which counts are masked is read once per request (`lireSeuil`,
// `null`: nothing is masked, masking-optional D3); structured cell; one response schema per route, serialization omitting undeclared fields;
// the connection (opened by the access object given here) is under the view-limited role only. On real data every route but the bundle's
// asks for the access key of the start (D5).
// Logs: no request logging (a URL may hold a client text), no body, no value; an error is logged as its code only.
import { CODES_PANNEAUX, SchemaReponseVue, schemaReponseDeVue } from "@mothra/contract";
import type { Contrat, LireSeuil, Vue } from "@mothra/contract";
import type { Action, ActionOrganisation, ActionPetitsNombres, Role } from "@mothra/contract/roles";
import type { TypeBoxTypeProvider } from "@fastify/type-provider-typebox";
import Fastify, { LogController } from "fastify";
import type { FastifyInstance, FastifyReply } from "fastify";
import Type from "typebox";
import type { TSchema } from "typebox";

import { BaseIndisponible } from "../db/acces.ts";
import type { AccesVues } from "../db/acces.ts";
import { guardWithAccessKey } from "../cle-acces.ts";
import { lireVueMasquee, readNoThreshold, servirVue } from "../service.ts";
import type { DepotUtilisateurs } from "../fiches/depot.ts";
import { roleAutorise } from "@mothra/contract/roles";
import { enregistrerBigRoom } from "./big-room.ts";
import type { OptionsBigRoom } from "./big-room.ts";
import { enregistrerOrganisation } from "./organisation.ts";
import { ROUTE_SMALL_NUMBERS, registerSmallNumbers } from "./small-numbers.ts";
import type { SmallNumbersStorage } from "../small-numbers/storage.ts";
import { registerReach } from "./reach.ts";
import type { OptionsReach } from "./reach.ts";
import type { OptionsOrganisation } from "./organisation.ts";
import { enregistrerComptes } from "./comptes.ts";
import type { OptionsComptes } from "./comptes.ts";
import { EN_TETE_UTILISATEUR, MOTIF_UTILISATEUR, enregistrerFiches } from "./fiches.ts";
import type { OptionsFiches } from "./fiches.ts";
import { PREFIXE_ROUTES_PANNEAUX, enregistrerPanneaux } from "./panneaux.ts";
import type { OptionsPanneaux } from "./panneaux.ts";
import { ROUTE_BACKLOG_AGE, ROUTE_TABLEAU_LEAD_CYCLE, enregistrerTableaux } from "./tableaux.ts";
import type { OptionsTableaux } from "./tableaux.ts";
import { mayServeTeamNames } from "./team-names.ts";
import { DOSSIER_BUNDLE_STANDARD, ROUTES_DU_BUNDLE, codeIntrouvable, enregistrerBundle } from "./bundle.ts";
import { Reponse500 } from "./refus-masquage.ts";

// The only routes dispensed from a response schema: those of the bundle (task 8.8, answer Q2). A test fails on any other entry.
export const ROUTES_WITHOUT_RESPONSE_SCHEMA: readonly string[] = ROUTES_DU_BUNDLE;

// The headers of every answer (answer Q1), set in one hook: no HSTS (the server listens on the loopback, in clear), no CORS.
export const EN_TETES_SECURITE: Readonly<Record<string, string>> = {
  "content-security-policy": "default-src 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'self'; form-action 'self'",
  "x-content-type-options": "nosniff",
  "referrer-policy": "no-referrer",
  "x-frame-options": "DENY",
  // Audit R-912, I1 and S5: nothing is kept by a cache, and no other origin reads or keeps a handle on an answer.
  "cache-control": "no-store",
  "cross-origin-opener-policy": "same-origin",
  "cross-origin-resource-policy": "same-origin",
};

// The one place that sets these headers on a reply: the onSend hook and the framework-error answer (which bypasses the hooks) both call it.
export function poserEnTetesSecurite(reponse: { header(nom: string, valeur: string): unknown }): void {
  for (const [nom, valeur] of Object.entries(EN_TETES_SECURITE)) {
    reponse.header(nom, valeur);
  }
}

export interface RouteEnregistree {
  method: string;
  url: string;
}

// The views served by slice 0: the contract may list more, only these names (of the flow kind) are served, the others answer UNKNOWN_VIEW.
export const VUES_SERVIES_TRANCHE_0: readonly string[] = ["v_team_status"];

export interface OptionsServeur {
  contrat: Contrat;
  acces: AccesVues;
  // The names served (default: the list of the slice). A view of the contract that is not of the flow kind is never served.
  vuesServies?: readonly string[];
  // The number under which counts are masked, read once per request (default: masking off).
  lireSeuil?: LireSeuil;
  // The access key of this start (real dataset only); absent or null: no key is asked.
  accessKey?: string | null;
  // Pino options; `false` (default) logs nothing. A test passes a stream to capture the log.
  journal?: { level: string; stream?: { write(message: string): void } } | false;
  // The folder of the built bundle (default: mothra/front/dist). It may be absent: the server then answers BUNDLE_MISSING on its pages.
  dossierBundle?: string;
  // The sheet and threshold routes (task 18.1); absent, they are not registered.
  fiches?: OptionsFiches;
  // The account routes and `GET /api/me` (task 9.1, design L8); absent, they are not registered.
  comptes?: OptionsComptes;
  // The identifier named by MOTHRA_ADMIN_USER (design L5): the one caller who may be the administrator, when it holds the stored `admin`. Absent
  // or null: no caller is administrator and the account routes answer ROLE_REQUIRED. Replaces: nothing. Removal: with single sign-on.
  administrateur?: string | null;
  // The routes of the big room planning, need 1a (mothra-bigroom-release-calendar, task 3.6); absent, they are not registered. They need the
  // roles of the callers (`fiches` or `comptes`): the guard is the one of the action routes.
  bigRoom?: OptionsBigRoom;
  // The routes of the organisation page, need 1b (mothra-bigroom-release-calendar, task 3.17); absent, they are not registered. Same guard as the big room.
  organisation?: OptionsOrganisation;
  // The routes of the "Small numbers" setting (masking-optional D6); absent, they are not registered. Same guard as the organisation page.
  smallNumbers?: SmallNumbersStorage;
  // The reach routes (mothra-reach-by-release); absent, they are not registered. They read the releases of `bigRoom`, under the same guard.
  reach?: OptionsReach;
  // The dashboard route (task 19.6); absent, it is not registered.
  tableaux?: OptionsTableaux;
  // The four panel routes of the product-scope dashboard (task 37.1); absent, they are not registered.
  panneaux?: OptionsPanneaux;
  // MOTHRA_SHOW_TEAM_NAMES (R-20261104-69 Q1): absent or false, the route leaves the column `team` out of its answer (`servirVue`).
  // Remplace : rien ; retrait : avec le réglage (N3 (a)).
  afficherNoms?: boolean;
  // The listening port, when the caller knows it: the Host header must then carry exactly it. Absent, any port of the two loopback names
  // is accepted (a test injects with the default host `localhost:80`). Remplace : rien ; retrait : avec les tests de Host de l'audit 629
  // (A-60) si le serveur n'écoute plus sur la boucle locale seule.
  portEcoute?: number;
}

const HOTES_AUTORISES: readonly string[] = ["127.0.0.1", "localhost"];

// A-60 (audit 629, L3-01), anti DNS rebinding: the Host header names the loopback address or `localhost`, with the listening port when it
// is known. Anything else (another name, no header, a list, a user-info part) is refused.
// Remplace : rien. Retrait : permanent tant que le serveur écoute en clair sur la boucle locale (invariant 6) ; tombe avec une décision
// d'hébergement qui remplace cette garde par celle du proxy.
export function hoteAccepte(entete: string | string[] | undefined, port: number | null = null): boolean {
  if (typeof entete !== "string") {
    return false;
  }
  const [nom, portTexte, ...reste] = entete.toLowerCase().split(":");
  if (nom === undefined || reste.length > 0 || !HOTES_AUTORISES.includes(nom)) {
    return false;
  }
  if (port === null) {
    return portTexte === undefined || /^[1-9][0-9]{0,4}$/.test(portTexte);
  }
  return portTexte === String(port);
}

// A-60 (audit 629, L3-01), anti-CSRF; the rebinding is stopped by hoteAccepte. On a request that writes (any method other than GET, HEAD and OPTIONS), an Origin header, when present, names
// this very server (`http://<Host>`), and a Sec-Fetch-Site header, when present, is `same-origin` (or `none`). A caller without the headers
// (a script, the e2e client, a test) is not refused: the browsers always send them on a cross-site write.
// Remplace : rien. Retrait : avec l'authentification de l'hébergement (levée de l'invariant 6), qui porte alors l'anti-CSRF.
export function ecritureMemeOrigine(methode: string, entetes: Readonly<Record<string, string | string[] | undefined>>): boolean {
  if (["GET", "HEAD", "OPTIONS"].includes(methode)) {
    return true;
  }
  const origine = entetes["origin"];
  if (origine !== undefined && (typeof origine !== "string" || origine !== `http://${String(entetes["host"])}`)) {
    return false;
  }
  const site = entetes["sec-fetch-site"];
  return site === undefined || site === "same-origin" || site === "none";
}

// TypeBox schemas carry internal markers (keys starting with "~") that a JSON Schema validator or serializer may refuse:
// the plain copy without them is what Fastify receives (same approach as the published schema files of the contract package).
export function nettoyer<T>(schema: T): T {
  return JSON.parse(JSON.stringify(schema, (cle, valeur: unknown) => (cle.startsWith("~") ? undefined : valeur))) as T;
}

const SchemaErreur = <C extends string>(code: C) => Type.Object({ error: Type.Literal(code) }, { additionalProperties: false });

// The views served: of the flow kind and in the served list. The only place that decides what the route answers.
export function vuesServies(contrat: Contrat, noms: readonly string[]): Vue[] {
  return contrat.views.filter((vue) => vue.roleKind === "flow" && noms.includes(vue.name));
}

// One strict response schema per served view, built from the contract (columns of the view and nothing else, a literal view name):
// a field a row would hold beyond them is not serialized. Without a served view, the generic schema of the contract package.
// `sansNom`: names off, the schema has no `team` column but keeps `kind` (R-20261109-21). `eitherShape`: names on, both shapes, as the answer
// depends on the caller; `servirVue` is what removes the column.
export function schemaDeReponse(vues: readonly Vue[], sansNom = false, eitherShape = false): TSchema {
  if (vues.length === 0) return SchemaReponseVue;
  const shapes = eitherShape ? [false, true] : [sansNom];
  return Type.Union(shapes.flatMap((shape) => vues.map((v) => schemaReponseDeVue(v, { sansNom: shape }))));
}

// A route registered without a response schema for its 200 answer makes the registration fail, naming the route.
export function exigerSchemaDeReponse(app: FastifyInstance, dispenses: readonly string[] = ROUTES_WITHOUT_RESPONSE_SCHEMA): void {
  app.addHook("onRoute", (route) => {
    if (dispenses.includes(`${[route.method].flat().join(",")} ${route.url}`)) {
      return;
    }
    const reponses = (route.schema as { response?: Record<string, unknown> } | undefined)?.response;
    if (reponses === undefined || reponses[200] === undefined) {
      throw new Error(`route sans schéma de réponse : ${[route.method].flat().join(",")} ${route.url}`);
    }
  });
}

// The rights matrix (design L4): for each route (`METHOD pattern`), `open`, an action code of the contract (L1), or, for a route registered in a
// test only, `{ role }`, reserved to one role. A read route of the application is reserved to a role by the action it names (`read_big_room_release`,
// `read_self`): the guard decides it through `roleAutorise`, never the route.
// Replaces: nothing (new). Removal: permanent, a route added later by another change adds its entry here (the registration refuses it otherwise).
export type DroitRoute = "open" | Action | ActionOrganisation | ActionPetitsNombres | { readonly role: Role };
export type MatriceDroits = Readonly<Record<string, DroitRoute>>;

export const MATRICE_DROITS: MatriceDroits = Object.freeze({
  "GET /api/views/:view": "open",
  "GET /api/sheets": "open",
  "GET /api/sheets/:id": "open",
  "GET /api/thresholds": "open",
  // The dashboard and the panel routes by their constants: a path literal under the two prefixes is read by the static test of the served
  // answers (tableaux-servis) as a route that must call the service.
  [`GET ${ROUTE_TABLEAU_LEAD_CYCLE}`]: "open",
  [`GET ${ROUTE_BACKLOG_AGE}`]: "open",
  "GET /api/sheets/to-review": "open",
  // The contest of a published version and its correction (mothra-slice-2, design D7).
  "POST /api/sheets/:id/versions/:version/contests": "contest_sheet",
  "POST /api/sheets/:id/contests/:contest/withdraw": "contest_sheet",
  "POST /api/sheets/:id/corrections": "create_sheet",
  ...Object.fromEntries(CODES_PANNEAUX.map((code) => [`GET ${PREFIXE_ROUTES_PANNEAUX}${code}`, "open" as const])),
  "GET /": "open",
  "GET /*": "open",
  "POST /api/sheets": "create_sheet",
  "PATCH /api/sheets/:id": "complete_draft",
  "POST /api/sheets/:id/review": "review_sheet",
  "POST /api/sheets/:id/publish": "publish_sheet",
  "POST /api/thresholds": "set_threshold",
  // The account routes (task 9.1, design L8): reserved to the designated administrator; the caller reads their own roles whoever they are.
  "GET /api/accounts": "manage_accounts",
  "POST /api/accounts": "manage_accounts",
  "PUT /api/accounts/:id/roles": "manage_accounts",
  "DELETE /api/accounts/:id": "manage_accounts",
  "GET /api/me": "read_self",
  // The release calendar of the big room planning (mothra-bigroom-release-calendar, BR5): the organiser's actions, the account role `agile_lead`.
  "GET /api/big-room/releases": "read_big_room_release",
  // The active products and value streams offered to the organiser for the release form (need 1b).
  "GET /api/big-room/products": "read_big_room_release",
  "POST /api/big-room/releases": "manage_big_room_calendar",
  "PUT /api/big-room/releases/:releaseId": "manage_big_room_calendar",
  // The organisation page of the big room planning (need 1b, BR45, BR48): the designated administrator only, like the account routes.
  [`GET ${ROUTE_SMALL_NUMBERS}`]: "manage_small_numbers",
  [`PUT ${ROUTE_SMALL_NUMBERS}`]: "manage_small_numbers",
  "GET /api/organisation": "manage_organisation",
  "POST /api/organisation/products": "manage_organisation",
  "PUT /api/organisation/products/:productId": "manage_organisation",
  "POST /api/organisation/products/:productId/value-streams": "manage_organisation",
  "PUT /api/organisation/value-streams/:valueStreamId": "manage_organisation",
  "PUT /api/organisation/teams/:teamId": "manage_organisation",
  // The event plan of the big room planning (mothra-bigroom-event-plan, BR27, BR36): the same organiser's actions.
  "GET /api/big-room/releases/:releaseId/event-plan": "read_big_room_release",
  "PUT /api/big-room/releases/:releaseId/event-date": "manage_big_room_calendar",
  "GET /api/big-room/annual-calendar": "read_big_room_release",
  "GET /api/big-room/releases/:releaseId/event-date-proposal": "read_big_room_release",
  "GET /api/big-room/annual-calendar/proposal": "read_big_room_release",
  // The documents of the event (mothra-bigroom-event-documents, BR32): codes, dates and numbers only, composed in the browser.
  "GET /api/big-room/releases/:releaseId/documents/:document": "export_big_room_documents",
  // The reach of the work by release (mothra-reach-by-release, D2, D3).
  "POST /api/reach/releases/:release/declarations": "declare_reach",
  "GET /api/reach/products/:product": "read_reach",
});

// A route registered without an entry in the matrix makes the registration fail, naming the route (model: exigerSchemaDeReponse).
export function exigerDroitDeclare(app: FastifyInstance, matrice: MatriceDroits = MATRICE_DROITS): void {
  app.addHook("onRoute", (route) => {
    const cle = `${[route.method].flat().join(",")} ${route.url}`;
    if (!Object.hasOwn(matrice, cle)) {
      throw new Error(`route sans droit déclaré : ${cle}`);
    }
  });
}

// The administrator (design L5, task 9.1): the caller equal to the setting MOTHRA_ADMIN_USER who holds the stored role `admin`. Both must hold: the
// setting designates, the stored role (unique, L2) confirms. No setting (null), no administrator. The one place that decides it, for the guard
// and for `GET /api/me`.
export async function estAdministrateurDesigne(
  utilisateurs: Pick<DepotUtilisateurs, "estAdministrateur">,
  identifiant: string,
  administrateur: string | null,
): Promise<boolean> {
  return administrateur !== null && identifiant === administrateur && (await utilisateurs.estAdministrateur(identifiant));
}

// The one guard of the writing routes (tasks 5.2 and 5.3; design L3, L4; decision R-20261116-52). It runs after the request is read and
// validated and before the handler. Order of the answers: 400 (a request or header the schema of the route refuses is answered by the route,
// the guard lets it through; a header present but not an identifier is answered here on a route without header schema), 403 UNKNOWN_USER for an
// unknown caller, 403 ROLE_REQUIRED without the role, then the checks of the route. The entry `open` passes; an action code goes through
// `roleAutorise` (the only place that calls it; `estAdministrateur` is true only for the caller equal to `administrateur`, the setting
// MOTHRA_ADMIN_USER, who holds the stored `admin`: task 9.1, D-W2-2 applied, R-20261124-36 F2 (2); null, no caller is administrator);
// `{ role }` (a route of a test) through the roles held. A route without an entry, or registered with several methods (its key is then not the
// one of the matrix), is refused: the guard is closed. A request the router did not match (`is404`) is left to the not-found handler.
// Codes only: neither the identifier nor the roles are echoed or logged. A storage failure answers 503 DATABASE_UNAVAILABLE.
export function garderRoutes(
  app: FastifyInstance,
  matrice: MatriceDroits,
  utilisateurs: Pick<DepotUtilisateurs, "utilisateurExiste" | "rolesDe" | "estAdministrateur">,
  administrateur: string | null = null,
): void {
  app.addHook("preHandler", async (requete, reponse) => {
    if (requete.is404 || requete.validationError !== undefined) {
      return undefined;
    }
    const cle = `${requete.method} ${requete.routeOptions.url ?? ""}`;
    const droit = Object.hasOwn(matrice, cle) ? matrice[cle] : undefined;
    if (droit === "open") {
      return undefined;
    }
    const refuser = (code: "ROLE_REQUIRED" | "UNKNOWN_USER" | "FORBIDDEN") => {
      requete.log.error({ code }, "request refused");
      return reponse.code(403).send({ error: code });
    };
    if (droit === undefined) {
      return refuser("ROLE_REQUIRED");
    }
    const valeur = requete.headers[EN_TETE_UTILISATEUR];
    if (typeof valeur !== "string" || !MOTIF_UTILISATEUR.test(valeur)) {
      return reponse.code(400).send({ error: "INVALID_REQUEST" });
    }
    try {
      if (!(await utilisateurs.utilisateurExiste(valeur))) {
        return refuser("UNKNOWN_USER");
      }
      const roles = await utilisateurs.rolesDe(valeur);
      // The administrator is asked for only when the action needs it: the other routes cost no second query.
      const designe = (droit === "manage_accounts" || droit === "manage_organisation" || droit === "manage_small_numbers") && (await estAdministrateurDesigne(utilisateurs, valeur, administrateur));
      const autorise = typeof droit === "string" ? roleAutorise(roles, droit, designe) : roles.includes(droit.role);
      // The reach routes answer FORBIDDEN to a known account without the role (spec of mothra-reach-by-release).
      return autorise ? undefined : refuser(droit === "declare_reach" || droit === "read_reach" ? "FORBIDDEN" : "ROLE_REQUIRED");
    } catch (erreur) {
      if (!(erreur instanceof BaseIndisponible)) {
        throw erreur;
      }
      requete.log.error({ code: "DATABASE_UNAVAILABLE" }, "request failed");
      return reponse.code(503).send({ error: "DATABASE_UNAVAILABLE" });
    }
  });
}

export function construireServeur(options: OptionsServeur): { app: FastifyInstance; routes: RouteEnregistree[] } {
  const { contrat, acces } = options;
  const lireSeuil = options.lireSeuil ?? readNoThreshold;
  const servies = vuesServies(contrat, options.vuesServies ?? VUES_SERVIES_TRANCHE_0);
  const instance = Fastify({
    logger: options.journal ?? false,
    // A malformed URL (bad percent-encoding) or any error raised by the framework before the route: the same code as an unknown view,
    // never Fastify's own text.
    frameworkErrors: (_erreur, requete, reponse: FastifyReply) => {
      const code = codeIntrouvable(requete.url, requete.method);
      requete.log.error({ code }, "request refused");
      // The hooks do not run on this answer: the headers are set here.
      poserEnTetesSecurite(reponse);
      void reponse.code(404).send({ error: code });
    },
    // Fastify 5.12: the top-level `disableRequestLogging` is deprecated (FSTDEP023); the log controller carries it (lib/log-controller.js).
    logController: new LogController({ disableRequestLogging: true }),
    exposeHeadRoutes: false,
    // An undeclared field of a request is refused, never silently dropped (D29: `additionalProperties: false`; Fastify's default removes it).
    ajv: { customOptions: { removeAdditional: false } },
  });
  exigerSchemaDeReponse(instance);
  exigerDroitDeclare(instance);
  const routes: RouteEnregistree[] = [];
  instance.addHook("onRoute", (route) => {
    routes.push({ method: [route.method].flat().join(","), url: route.url });
  });

  instance.setErrorHandler((_erreur, requete, reponse) => {
    requete.log.error({ code: "INTERNAL" }, "request failed");
    return reponse.code(500).send({ error: "INTERNAL" });
  });
  instance.setNotFoundHandler((requete, reponse) => reponse.code(404).send({ error: codeIntrouvable(requete.url, requete.method) }));
  // A-60: the Host and write-origin guard, first hook of the server, so that it covers every route registered after it (the API, the bundle
  // and the not-found handler). A test lists the registered routes and checks that each refuses a foreign Host. The answer is the existing
  // 404 NOT_FOUND, as a text payload (the response schema of a route has its own 404).
  instance.addHook("onRequest", async (requete, reponse) => {
    if (!hoteAccepte(requete.headers.host, options.portEcoute ?? null) || !ecritureMemeOrigine(requete.method, requete.headers)) {
      requete.log.error({ code: "NOT_FOUND" }, "request refused");
      return reponse.code(404).type("application/json; charset=utf-8").send(JSON.stringify({ error: "NOT_FOUND" }));
    }
  });
  // After the host and origin guard, before every route registered below.
  if (typeof options.accessKey === "string") {
    guardWithAccessKey(instance, options.accessKey, ROUTES_DU_BUNDLE);
  }
  // The same headers on every answer (a file, a page, an error, the API), in one place.
  instance.addHook("onSend", async (_requete, reponse, charge) => {
    poserEnTetesSecurite(reponse);
    return charge;
  });

  const app = instance.withTypeProvider<TypeBoxTypeProvider>();
  const schema = nettoyer({
    params: Type.Object({ view: Type.String() }),
    response: {
      // Setting off: the strict schema has no `team` column either (a row never holds one, see `servirVue`), but a by-team view keeps `kind`.
      200: schemaDeReponse(servies, options.afficherNoms !== true, options.afficherNoms === true),
      404: Type.Union([SchemaErreur("UNKNOWN_VIEW"), SchemaErreur("NOT_FOUND")]),
      500: Reponse500,
      503: SchemaErreur("DATABASE_UNAVAILABLE"),
    },
  });

  app.get("/api/views/:view", { schema }, async (requete, reponse) => {
    const nom = requete.params.view;
    // Point 1: the closed list, before any connection. The name is never passed to the database: the view comes from the contract.
    const vue = servies.find((v) => v.name === nom);
    if (vue === undefined) {
      return reponse.code(404).send({ error: "UNKNOWN_VIEW" });
    }
    // Audit #629 A-78, R-20261107-29 point 6 (b): no threshold option in the request (`?threshold` is ignored on every view).
    try {
      const afficherNoms = await mayServeTeamNames(requete, options.afficherNoms === true, depotDesRoles);
      return servirVue(await lireVueMasquee(acces, vue, await lireSeuil()), { afficherNoms });
    } catch (erreur) {
      if (!(erreur instanceof BaseIndisponible)) {
        throw erreur;
      }
      requete.log.error({ code: "DATABASE_UNAVAILABLE" }, "request failed");
      return reponse.code(503).send({ error: "DATABASE_UNAVAILABLE" });
    }
  });

  // The guard of the action routes, before any of them so that its hook covers them (tasks 5.3 and 9.1). It is set as soon as a route that holds
  // an action is to be registered, whichever option brings it: the sheet routes or the account routes (R2 of the end review of slice 0, F2). Its
  // source of roles is the storage of that option; a server with neither registers no action route and needs no guard.
  const depotDesRoles = options.fiches?.depot ?? options.comptes?.depot;
  if (depotDesRoles !== undefined) {
    garderRoutes(instance, MATRICE_DROITS, depotDesRoles, options.administrateur ?? null);
  }
  // The sheet and threshold routes (task 18.1), only when the caller gives their storage and body builder; before the bundle, which
  // answers under /api/ with codes only.
  if (options.fiches !== undefined) {
    enregistrerFiches(instance, options.fiches, lireSeuil);
  }
  // The big room planning routes (task 3.6), after the guard: refused without the roles of the callers, never registered unguarded.
  if (options.bigRoom !== undefined) {
    if (depotDesRoles === undefined) {
      throw new Error("rôles obligatoires : les routes du big room planning ne sont jamais enregistrées sans la garde des rôles");
    }
    enregistrerBigRoom(instance, options.bigRoom);
  }
  // The organisation page (task 3.17), after the guard: refused without the roles of the callers.
  if (options.organisation !== undefined) {
    if (depotDesRoles === undefined) {
      throw new Error("rôles obligatoires : les routes de l'organisation ne sont jamais enregistrées sans la garde des rôles");
    }
    enregistrerOrganisation(instance, options.organisation, depotDesRoles);
  }
  // The setting of the small numbers, after the guard: refused without the roles of the callers.
  if (options.smallNumbers !== undefined) {
    if (depotDesRoles === undefined) {
      throw new Error("rôles obligatoires : le réglage des petits nombres n'est jamais enregistré sans la garde des rôles");
    }
    registerSmallNumbers(instance, options.smallNumbers);
  }
  // The reach routes, after the guard: refused without the roles of the callers and without the releases.
  if (options.reach !== undefined) {
    if (depotDesRoles === undefined || options.bigRoom === undefined) {
      throw new Error("rôles et releases obligatoires : les routes de la portée ne sont jamais enregistrées sans eux");
    }
    registerReach(instance, options.reach, options.bigRoom.depot, lireSeuil);
  }
  // The account routes and `GET /api/me` (task 9.1), after the guard, only when the caller gives their storage.
  if (options.comptes !== undefined) {
    enregistrerComptes(instance, options.comptes, options.administrateur ?? null, options.fiches?.depot);
  }
  // The dashboard route (task 19.6), with its mode; absent, it is not registered.
  if (options.tableaux !== undefined) {
    enregistrerTableaux(instance, options.tableaux, depotDesRoles);
  }
  // The panel routes (task 37.1), with their mode; absent, they are not registered.
  if (options.panneaux !== undefined) {
    enregistrerPanneaux(instance, options.panneaux);
  }

  // After the API route: the bundle (files, then index.html for the routes of the front). Under /api/ it answers codes only.
  enregistrerBundle(instance, options.dossierBundle ?? DOSSIER_BUNDLE_STANDARD);

  return { app: instance, routes };
}
