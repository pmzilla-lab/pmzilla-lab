// The routes of the argument sheets and of the thresholds (design D20, D21, D29, task 18.1): a sheet from a chart, its reading, the review
// (refused to the author), the publication (freeze with fingerprint), the thresholds. Codes only in the answers, except the two texts the
// Agile Lead wrote, which come back as `{ text, lang }`. The verdict is never read from a request: no request schema declares it, and any
// undeclared field is refused. The body of a sheet (verdict, explanations, signal, shares) comes from the injected `calculerCorps`, which is
// the verdict service fed by the views (branché par une tâche à venir après g15); nothing here computes a verdict.
// Logs: a code, a field and a reason only; never a text, a value or a list.
import {
  SchemaBrouillon,
  SchemaContestRequest,
  SchemaCreationFiche,
  SchemaEntreeSeuil,
  SchemaEtatDeListe,
  SchemaListeFiches,
  SchemaModificationFiche,
  SchemaReponseFiche,
  SchemaReponseSeuils,
  SchemaReviewRequest,
  SchemaTexteRefuse,
  SHEET_CHARTS,
  codeDeSeuilConnu,
  couplesIncoherents,
  daysBetween,
  FINGERPRINT_MASKED,
  masquerCorps,
  seuilDansLesBornes,
  sheetsToReview,
  verifierTexteEcrit,
} from "@mothra/contract";
import { GraphiqueInconnu, PorteeNonServie, SeuilsNonFixes } from "@mothra/contract";
import type { Contest, ContestReason, EtatDeLaFiche, LireSeuil, QuestionDeDirection, ReponseFiche, ReviewRequest } from "@mothra/contract";
import { porteeDeScope } from "@mothra/contract/equipe";
import type { FastifyError, FastifyInstance, FastifyReply, FastifyRequest } from "fastify";
import Type from "typebox";
import Value from "typebox/value";

import { BaseIndisponible } from "../db/acces.ts";
import { oncePerRequest } from "../service.ts";
import { FicheNonServie } from "../fiches/corps.ts";
import { addFirstSetMentions, withholdMentions } from "../fiches/mentions.ts";
import type { SharedViewReads } from "../fiches/corps.ts";
import { FicheDejaPubliee, LIMITE_LISTE_FICHES, SheetNoLongerPublished, empreinte, sentExplanations } from "../fiches/depot.ts";
import type { ContenuFige, CorpsCalcule, DepotContests, SheetStore, DepotSeuils, DepotUtilisateurs, FicheListee, FicheStockee } from "../fiches/depot.ts";
import { FenetreDeVuesDecalee, dataDateAcceptee, donneesPerimees } from "../fiches/fenetre.ts";
import type { TeamNumberStore } from "../organisation/depot.ts";
import type { NomsEquipes } from "./organisation.ts";
import { mayServeTeamNames } from "./team-names.ts";
import { Reponse500 } from "./refus-masquage.ts";
import { nettoyer } from "./serveur.ts";

export interface OptionsFiches {
  depot: SheetStore & DepotSeuils & DepotUtilisateurs & TeamNumberStore;
  // The computed body of a sheet from its chart, scope and data date: the verdict service over the views (branché par une tâche à venir après g15).
  // `id` is the sheet: the real implementation reads its creation day (the first reading, Q8). The tests' doubles ignore the context.
  // `sharedReads` is given by a pass over several sheets, which then reads each view once.
  // `readThreshold` is the small numbers threshold already read for this request (masking-optional D6).
  calculerCorps(contexte: { id: string; chart: string; scope: string; dataDate: string }, sharedReads?: SharedViewReads, readThreshold?: LireSeuil): Promise<CorpsCalcule>;
  // Optional check before a sheet is created: the chart is in the closed list (GraphiqueInconnu, 400), the scope is a team one
  // (PorteeNonServie, 400) and the thresholds it reads are fixed (SeuilsNonFixes, 409). Absent with the test doubles.
  verifierCreation?(entree: { chart: string; scope: string }): Promise<void>;
  // Optional check before the body of a sheet is read out or computed (masking-optional D4): on real data a sheet of a kind that is not open
  // is refused (FicheNonServie, the route's 404) before its stored body is read out. Absent with the test doubles. `published` says that only
  // published, frozen content is read: a closed kind may still serve it (R-1117).
  verifierLecture?(entree: { chart: string; published?: boolean }): void;
  // Optional gate before a publication (mothra-slice-2, D5): a kind not published on real data is refused (404 NOT_FOUND).
  verifierPublication?(entree: { chart: string }): void;
  // The bars of the share of waiting (mothra-demo-habillage D3b, R-20261101-20), added to the body at each reading, a frozen version included
  // (never stored: the freeze takes `calculerCorps` alone, Q151). Absent with the test doubles: the answer then carries no `waitShares`.
  // The route computes nothing: the service layer does (service.ts). Replaces: nothing. Removal: permanent while the bar measures hypothesis 1.
  completer?<T extends CorpsCalcule>(corps: T): T;
  // Whether the routes are switched off (the start check found a collision of team identifiers); read at each request. Absent: on.
  desactivees?(): boolean;
  // Today as `YYYY-MM-DD`, the latest date a threshold can be fixed on. Absent: the UTC day (aujourdhuiISO).
  // Replaces: the clock read inside the route, which no test could fix. Removal: permanent (same pattern as demarrage.ts).
  aujourdhui?: () => string;
  // The compiled patterns of the two lists of names the server loaded at start-up (task 18.3), never the lists themselves.
  motifsNoms: readonly RegExp[];
  // The team names of the instance, as the organisation page reads them (R-1112). Absent: the lists give a number only.
  nomsEquipes?: NomsEquipes;
}

// The caller: a pseudonymous identifier in the header `x-mothra-user`. A declarative header is a guard of use, not a protection: anyone can
// send the identifier of a user, until the single sign-on exists (author's decision of 2026-10-29). A value that is not an identifier is
// refused (400); a well-formed identifier that names no user is refused (403 UNKNOWN_USER), and the answer never echoes it.
export const EN_TETE_UTILISATEUR = "x-mothra-user";
export const MOTIF_UTILISATEUR = /^[a-z0-9][a-z0-9_-]{0,63}$/;
const MOTIF_DATE = /^\d{4}-\d{2}-\d{2}$/;
const CONTESTER_ROLE = "agile_lead";
// The retention clock of the tickets: one year (ADR 0004).
const TICKET_RETENTION_DAYS = 365;
const MOTIF_CODE_SEUIL = /^[a-z0-9_.-]{1,64}$/;

// The header, declared in the schema of every route that writes (pattern of `users.id`): a missing or malformed value is a schema violation,
// answered 400 like any other.
const SchemaEnTete = Type.Object({ [EN_TETE_UTILISATEUR]: Type.String({ pattern: MOTIF_UTILISATEUR.source }) });

const Erreur = <C extends string>(code: C) => Type.Object({ error: Type.Literal(code) }, { additionalProperties: false });

// A real calendar date: the form `YYYY-MM-DD` and a day that exists (`2026-02-30` is refused).
export function dateReelle(valeur: string): boolean {
  if (!MOTIF_DATE.test(valeur)) return false;
  const date = new Date(`${valeur}T00:00:00Z`);
  return !Number.isNaN(date.getTime()) && date.toISOString().slice(0, 10) === valeur;
}

// Today as `YYYY-MM-DD` (UTC): the latest date a threshold can be fixed on (A-63: a future date freezes the value).
// Injectable by `options.aujourdhui` (pattern of demarrage.ts) so that a test fixes the date; the default stays UTC.
function aujourdhuiISO(): string {
  return new Date().toISOString().slice(0, 10);
}

// The error handler of the routes of the sheets and thresholds: any 4xx error of the framework (malformed JSON, unsupported media type, body too
// large, empty body) is an invalid request (400, a code, no framework text); anything else is INTERNAL, as everywhere.
const gererErreur = (erreur: FastifyError, requete: FastifyRequest, reponse: FastifyReply) => {
  // A threshold missing from the history: no verdict is computed (D21, R-20261030-58 Q5), a code of the application, nothing else said.
  if (erreur instanceof SeuilsNonFixes) {
    requete.log.error({ code: "THRESHOLDS_NOT_SET" }, "request refused");
    return reponse.code(409).send({ error: "THRESHOLDS_NOT_SET" });
  }
  // The views gave the window of another quarter than the data date of the sheet (A-66, R-20261112-30): no body served nor frozen.
  if (erreur instanceof FenetreDeVuesDecalee) {
    requete.log.error({ code: "DATA_DATE_STALE" }, "request refused");
    return reponse.code(409).send({ error: "DATA_DATE_STALE" });
  }
  // A sheet kind not served on real data (R-20261031-19, Q48 (a)): the existing 404 of the application.
  if (erreur instanceof FicheNonServie) {
    requete.log.error({ code: "NOT_FOUND" }, "request refused");
    return reponse.code(404).send({ error: "NOT_FOUND" });
  }
  // A chart outside the closed list of the sheet kinds (D29, Q3): an invalid request.
  if (erreur instanceof GraphiqueInconnu || erreur instanceof PorteeNonServie) {
    requete.log.error({ code: "INVALID_REQUEST" }, "request refused");
    return reponse.code(400).send({ error: "INVALID_REQUEST" });
  }
  const statut = erreur.statusCode;
  if (typeof statut === "number" && statut >= 400 && statut < 500) {
    requete.log.error({ code: "INVALID_REQUEST" }, "request refused");
    return reponse.code(400).send({ error: "INVALID_REQUEST" });
  }
  requete.log.error({ code: "INTERNAL" }, "request failed");
  return reponse.code(500).send({ error: "INTERNAL" });
};

// An empty text, or one made of spaces, counts as absent for the review (the draft may hold it as it is).
const vide = (texte?: { text: string }): boolean => texte === undefined || texte.text.trim() === "";

export function utilisateurDe(requete: FastifyRequest): string | null {
  const valeur = requete.headers[EN_TETE_UTILISATEUR];
  return typeof valeur === "string" && MOTIF_UTILISATEUR.test(valeur) ? valeur : null;
}

// A published sheet answers from its frozen content alone (the effect, the cause and the question included: a change of the table after the
// publication shows nowhere); any other sheet answers from the table and the computed body.
// The fingerprint of a body: the one of the method face of a lead-time or governance body, the top-level one of a WIP-age body (no method face).
function empreinteDe(contenu: CorpsCalcule | ContenuFige): string {
  return "method" in contenu ? contenu.method.fingerprint : contenu.fingerprint;
}

function reponseFiche(fiche: FicheStockee, stored: CorpsCalcule | ContenuFige): ReponseFiche {
  const contenu = sentExplanations(stored);
  if (fiche.published !== undefined && (fiche.state === "published" || fiche.state === "replaced")) {
    // `contenu` MUST be `corpsDe(fiche)` of the caller: the frozen content, with the bars of the share of waiting added at this reading when the
    // option is given. Checked on the fingerprint of the method face, so that a caller passing another body fails loudly instead of serving it.
    // A frozen body with a number masked at this reading carries the masked label in place of its fingerprint (masking-optional D15).
    if (empreinteDe(contenu) !== FINGERPRINT_MASKED && empreinteDe(contenu) !== empreinteDe(fiche.published.content)) {
      throw new Error("reponseFiche : le contenu d'une fiche publiée doit venir de corpsDe(fiche)");
    }
    return { ...contenu, id: fiche.id, state: fiche.state, publishedOn: fiche.published.publishedOn } as unknown as ReponseFiche;
  }
  const base = { ...contenu, id: fiche.id, managementQuestion: fiche.managementQuestion, effect: fiche.effect, cause: fiche.cause } as Record<string, unknown>;
  return { ...base, state: fiche.state } as unknown as ReponseFiche;
}

// The answer of a sheet. A WIP-age body (no method face, design D11) is built entry by entry by `corpsAgeTravailEnCours` and carries no field beyond the
// ones that function names, so it is sent as text, which the response schema of the route does not serialize (as `sansCorps`): the schema of the
// answers describes the lead-time body alone. Any other body goes through the schema as before. Replaces: nothing. Removal: with a response schema
// of the kind (a later change).
function servirFiche(reponse: FastifyReply, fiche: FicheStockee, contenu: CorpsCalcule | ContenuFige, extra: Record<string, unknown> = {}): ReponseFiche | FastifyReply {
  const complete = { ...reponseFiche(fiche, contenu), ...extra } as ReponseFiche;
  if ("method" in contenu) return complete;
  return reponse.code(200).type("application/json; charset=utf-8").send(JSON.stringify(complete));
}

export function enregistrerFiches(instance: FastifyInstance, options: OptionsFiches, lireSeuil: LireSeuil): void {
  const { depot, calculerCorps, motifsNoms, verifierCreation, verifierPublication, verifierLecture, desactivees, completer } = options;
  const aujourdhui = options.aujourdhui ?? aujourdhuiISO;
  // Refusal by default (task 5.3, D-W2-1): a storage without the roles function would leave the guard of the routes without its source.
  if (typeof (depot as Partial<DepotUtilisateurs>).rolesDe !== "function") {
    throw new Error("rolesDe obligatoire : les routes des fiches ne sont jamais enregistrées sur un stockage sans les rôles des utilisateurs");
  }

  // Routes switched off after the start check (two team names giving one identifier, R-20261030-61): the existing 404 of the application.
  // The hook is added before the routes, so that it applies to them.
  instance.addHook("onRequest", async (requete, reponse) => {
    // The route found by the router (its pattern, after the decoding of the path), not the raw URL: `/api/%73heets` reaches `/api/sheets`.
    if (desactivees?.() === true && /^\/api\/(sheets|thresholds)(\/|$)/.test(requete.routeOptions.url ?? "")) {
      requete.log.error({ code: "NOT_FOUND" }, "request refused");
      // A text payload: the response schema of the route (which has its own 404) must not serialize this answer.
      return reponse.code(404).type("application/json; charset=utf-8").send(JSON.stringify({ error: "NOT_FOUND" }));
    }
    return undefined;
  });

  // Any failure of the storage: no detail, the same code as the views.
  const indisponible = (requete: FastifyRequest, reponse: FastifyReply) => {
    requete.log.error({ code: "DATABASE_UNAVAILABLE" }, "request failed");
    return reponse.code(503).send({ error: "DATABASE_UNAVAILABLE" });
  };
  const invalide = (reponse: FastifyReply) => reponse.code(400).send({ error: "INVALID_REQUEST" });

  // A draft whose data date is no longer in the current UTC quarter is stale (A-66, R-20261112-30): the views give another window, so no body is
  // computed for it (reading, change, review, publication). A published sheet is frozen and never stale.
  const frozen = (fiche: FicheStockee): boolean => fiche.state === "published" || fiche.state === "replaced";
  // A sheet of a kind closed on real data is refused before it is found stale: a stale sheet still gives its written texts (R-1112).
  const perimee = (fiche: FicheStockee): boolean => {
    if (frozen(fiche) || !donneesPerimees(fiche.dataDate, aujourdhui())) return false;
    verifierLecture?.({ chart: fiche.chart });
    return true;
  };
  // The sheet without its body, with the code: the fields the author wrote and nothing else. Sent as text, which the response schema of the
  // route does not serialize; the shape is `SchemaFicheSansCorps` of the contract (a test checks it).
  const sansCorps = (fiche: FicheStockee, reponse: FastifyReply) =>
    reponse
      .code(200)
      .type("application/json; charset=utf-8")
      .send(
        JSON.stringify({
          id: fiche.id,
          state: fiche.state,
          managementQuestion: fiche.managementQuestion,
          effect: fiche.effect,
          cause: fiche.cause,
          bodyState: "DATA_DATE_STALE",
        }),
      );

  // The caller of a route that reads the header: the identifier. The guard of the server (garderRoutes, task 5.3) has already answered 400,
  // UNKNOWN_USER and ROLE_REQUIRED before the handler runs; the check of the header form stays here as a last resort.
  async function appelant(_requete: FastifyRequest, reponse: FastifyReply): Promise<string | null> {
    const utilisateur = utilisateurDe(_requete);
    if (utilisateur === null) {
      await invalide(reponse);
      return null;
    }
    return utilisateur;
  }

  // The check of the two written texts of a request (creation and change): the answer 422 is sent and `true` returned on a refusal.
  async function texteRefuse(requete: FastifyRequest, reponse: FastifyReply, textes: { effect?: { text: string }; cause?: { text: string } }): Promise<boolean> {
    for (const champ of ["effect", "cause"] as const) {
      const texte = textes[champ];
      if (texte === undefined) continue;
      const resultat = verifierTexteEcrit(texte.text, motifsNoms);
      if (!resultat.ok) {
        requete.log.error({ code: "TEXT_REFUSED", field: champ, reason: resultat.reason }, "request refused");
        const corps =
          resultat.reason === "too_long"
            ? { error: "TEXT_REFUSED", field: champ, reason: resultat.reason, count: resultat.count, max: resultat.max }
            : { error: "TEXT_REFUSED", field: champ, reason: resultat.reason };
        await reponse.code(422).send(corps);
        return true;
      }
    }
    return false;
  }
  const rogne = (t?: { text: string; lang: "fr" | "en" }) => (t === undefined ? undefined : { text: t.text.trim(), lang: t.lang });

  // The body an answer reads: the frozen content of a published sheet, otherwise the computed body; the bars of the share of waiting are added
  // at each reading when the option is given (D3b). The freeze below calls `calculerCorps` itself, so that they are never stored.
  // A frozen body is masked at each reading by the setting in force; the stored version is not changed (masking-optional D6).
  async function corpsDe(fiche: FicheStockee, readThreshold: LireSeuil = oncePerRequest(lireSeuil)): Promise<CorpsCalcule | ContenuFige> {
    // Refused before the stored body is read out.
    verifierLecture?.({ chart: fiche.chart, published: fiche.published !== undefined });
    let corps: CorpsCalcule | ContenuFige;
    if (fiche.published !== undefined) {
      const { maskingThreshold: _, ...stored } = fiche.published.content;
      const frozenBody = addFirstSetMentions(stored, await depot.seuils(), await depot.creeeLe(fiche.id));
      corps = masquerCorps(frozenBody as unknown as Parameters<typeof masquerCorps>[0], await readThreshold()) as unknown as ContenuFige;
    } else {
      corps = await calculerCorps({ id: fiche.id, chart: fiche.chart, scope: fiche.scope, dataDate: fiche.dataDate }, undefined, readThreshold);
    }
    // Last, on the answer as masked and completed: whether a threshold mention may be sent (R-1109).
    return withholdMentions(completer === undefined ? corps : completer(corps), (await readThreshold()) !== null);
  }

  const reponsesFiche = {
    200: SchemaReponseFiche,
    400: Erreur("INVALID_REQUEST"),
    // NOT_FOUND: a kind not served on real data, which a serializer of UNKNOWN_SHEET alone would rewrite.
    404: Type.Union([Erreur("UNKNOWN_SHEET"), Erreur("NOT_FOUND")]),
    403: Type.Union([Erreur("SELF_REVIEW_REFUSED"), Erreur("NOT_AUTHOR"), Erreur("UNKNOWN_USER"), Erreur("ROLE_REQUIRED")]),
    // The other 5xx than 503 are INTERNAL (the handler of these routes).
    500: Reponse500,
    409: Type.Union([Erreur("NOT_REVIEWED"), Erreur("VERSION_FROZEN"), Erreur("NOT_DRAFT"), Erreur("THRESHOLDS_NOT_SET"), Erreur("DATA_DATE_STALE"), Erreur("VERSION_REPLACED"), Erreur("SHEET_CHANGED")]),
    422: Type.Union([Erreur("NO_MANAGEMENT_QUESTION"), Erreur("EFFECT_OR_CAUSE_MISSING"), SchemaTexteRefuse]),
    503: Erreur("DATABASE_UNAVAILABLE"),
  };

  instance.post(
    "/api/sheets",
    {
      attachValidation: true,
      errorHandler: gererErreur,
      schema: nettoyer({
        headers: SchemaEnTete,
        body: SchemaCreationFiche,
        response: {
          200: SchemaBrouillon,
          400: Erreur("INVALID_REQUEST"),
          403: Type.Union([Erreur("UNKNOWN_USER"), Erreur("ROLE_REQUIRED")]),
          404: Erreur("NOT_FOUND"),
          409: Erreur("THRESHOLDS_NOT_SET"),
          422: Type.Union([SchemaTexteRefuse, Erreur("DATA_DATE_OUT_OF_RANGE")]),
          500: Reponse500,
          503: Erreur("DATABASE_UNAVAILABLE"),
        },
      }),
    },
    async (requete, reponse) => {
      if (requete.validationError !== undefined) {
        return invalide(reponse);
      }
      const demande = requete.body as {
        chart: string;
        scope: string;
        dataDate: string;
        managementQuestion?: QuestionDeDirection;
        effect?: { text: string; lang: "fr" | "en" };
        cause?: { text: string; lang: "fr" | "en" };
      };
      // A date that does not exist (`2026-02-30`) is an invalid request, whatever the pattern of the schema accepted.
      if (!dateReelle(demande.dataDate)) return invalide(reponse);
      // A-66 (R-20261112-30): the data date is not after the UTC day and lies in the current UTC quarter; the code only, no date echoed.
      // Replaces: « date réelle seulement ». Removal: permanent (R-20261112-30).
      if (!dataDateAcceptee(demande.dataDate, aujourdhui())) {
        requete.log.error({ code: "DATA_DATE_OUT_OF_RANGE" }, "request refused");
        return reponse.code(422).send({ error: "DATA_DATE_OUT_OF_RANGE" });
      }
      const utilisateur = await appelant(requete, reponse);
      if (utilisateur === null) return reponse;
      if (await texteRefuse(requete, reponse, demande)) return reponse;
      try {
        // The chart is in the closed list and the thresholds it reads are in the history (errors answered by the handler of the routes).
        if (verifierCreation !== undefined) await verifierCreation({ chart: demande.chart, scope: demande.scope });
        // The texts are stored trimmed, the form the length rule counts (the column holds at most 500 characters).
        const id = await depot.creer({
          chart: demande.chart,
          scope: demande.scope,
          dataDate: demande.dataDate,
          managementQuestion: demande.managementQuestion,
          effect: rogne(demande.effect),
          cause: rogne(demande.cause),
          createdBy: utilisateur,
        });
        return { id, state: "draft" as const };
      } catch (erreur) {
        if (erreur instanceof BaseIndisponible) return indisponible(requete, reponse);
        throw erreur;
      }
    },
  );

  // The kinds a list of one state without a kind may hold, by the guard of the reading of one sheet; `undefined`: all of them.
  function openCharts(state: EtatDeLaFiche): string[] | undefined {
    if (verifierLecture === undefined) return undefined;
    const open = SHEET_CHARTS.filter((chart) => {
      try {
        verifierLecture({ chart, published: state === "published" });
        return true;
      } catch (erreur) {
        if (erreur instanceof FicheNonServie) return false;
        throw erreur;
      }
    });
    return open.length === SHEET_CHARTS.length ? undefined : open;
  }

  // The published sheets of one kind (R-1112): each with the verdict its own page gives (same function, same guard, same masking setting, read
  // once for the whole list) and its team, by name for an Agile Lead with the names setting on, else by number. Nothing else of the sheet.
  async function describePublished(listed: FicheListee[], requete: FastifyRequest) {
    const readThreshold = oncePerRequest(lireSeuil);
    const { nomsEquipes } = options;
    const named = await mayServeTeamNames(requete, nomsEquipes?.ouvert() === true, depot);
    const teamOf = (entry: FicheListee) => {
      const scope = porteeDeScope(entry.scope);
      return scope?.kind === "team" ? scope.team : undefined;
    };
    const nameOf = (team: string | undefined) => (team !== undefined && named ? nomsEquipes?.nom(team) : undefined);
    const unnamed = [...new Set(listed.map(teamOf).filter((team) => team !== undefined))].filter((team) => nameOf(team) === undefined);
    const numbers = unnamed.length === 0 ? new Map<string, number>() : await depot.numerosEquipes(unnamed);
    const entries = [];
    for (const entry of listed) {
      const fiche = await depot.lire(entry.id);
      let verdict: string | undefined;
      try {
        const body = fiche === null ? undefined : await corpsDe(fiche, readThreshold);
        if (body !== undefined && "verdict" in body) verdict = String(body.verdict);
      } catch (erreur) {
        if (erreur instanceof BaseIndisponible) throw erreur;
        // The line stays; the page says the verdict is not available.
        requete.log.error({ code: "INTERNAL" }, "verdict not read");
      }
      const team = teamOf(entry);
      const name = nameOf(team);
      entries.push({
        ...entry,
        ...(verdict === undefined ? {} : { verdict }),
        ...(name !== undefined ? { team: name } : team === undefined ? {} : { teamNumber: numbers.get(team) }),
      });
    }
    return entries;
  }

  // The sheets of one state (audit #629, A-04), so that a reviewer finds the drafts and an author the reviewed sheets: the identifier, the kind, the
  // scope code, the data date and the state of each, the newest first, bounded. No written text, no author. Reading needs no caller, as the
  // reading of one sheet does not. A state outside the three is an invalid request (400), a missing one too. With a kind and the published state,
  // the conviction's page of published sheets (R-1112). A kind closed on real data is the 404 of its sheets; a list without a kind leaves it out.
  instance.get(
    "/api/sheets",
    {
      attachValidation: true,
      errorHandler: gererErreur,
      schema: nettoyer({
        querystring: SchemaEtatDeListe,
        response: { 200: SchemaListeFiches, 400: Erreur("INVALID_REQUEST"), 404: Erreur("NOT_FOUND"), 500: Reponse500, 503: Erreur("DATABASE_UNAVAILABLE") },
      }),
    },
    async (requete, reponse) => {
      if (requete.validationError !== undefined) return invalide(reponse);
      try {
        const { state, chart } = requete.query as { state: EtatDeLaFiche; chart?: string };
        if (chart !== undefined) verifierLecture?.({ chart, published: state === "published" });
        const filter = { chart, openCharts: chart === undefined ? openCharts(state) : undefined };
        if (chart === undefined || state !== "published") return { sheets: await depot.lister(state, undefined, filter) };
        // One more than the limit, to say that older sheets are left out without counting them.
        const listed = await depot.lister(state, LIMITE_LISTE_FICHES + 1, filter);
        return { sheets: await describePublished(listed.slice(0, LIMITE_LISTE_FICHES), requete), more: listed.length > LIMITE_LISTE_FICHES };
      } catch (erreur) {
        if (erreur instanceof BaseIndisponible) return indisponible(requete, reponse);
        throw erreur;
      }
    },
  );

  instance.get("/api/sheets/:id", { errorHandler: gererErreur, schema: nettoyer({ params: Type.Object({ id: Type.String() }), response: reponsesFiche }) }, async (requete, reponse) => {
    try {
      const fiche = await depot.lire((requete.params as { id: string }).id);
      if (fiche === null) return reponse.code(404).send({ error: "UNKNOWN_SHEET" });
      if (perimee(fiche)) return sansCorps(fiche, reponse);
      const body = await corpsDe(fiche);
      return servirFiche(reponse, fiche, body, await lifeOf(fiche));
    } catch (erreur) {
      if (erreur instanceof BaseIndisponible) return indisponible(requete, reponse);
      throw erreur;
    }
  });

  // The author completes a draft: the effect, the cause and the management question, any of them. Reserved to the author of the draft by the
  // declarative header (a guard of use, see above). A published version is frozen (409 VERSION_FROZEN), a reviewed sheet is no longer a draft
  // (409 NOT_DRAFT: a change would void its review); the texts go through the same check as at creation (422 TEXT_REFUSED).
  instance.patch(
    "/api/sheets/:id",
    {
      attachValidation: true,
      errorHandler: gererErreur,
      schema: nettoyer({ headers: SchemaEnTete, params: Type.Object({ id: Type.String() }), body: SchemaModificationFiche, response: reponsesFiche }),
    },
    async (requete, reponse) => {
      if (requete.validationError !== undefined) return invalide(reponse);
      const changement = requete.body as { managementQuestion?: QuestionDeDirection; effect?: { text: string; lang: "fr" | "en" }; cause?: { text: string; lang: "fr" | "en" } };
      if (changement.managementQuestion === undefined && changement.effect === undefined && changement.cause === undefined) return invalide(reponse);
      const utilisateur = await appelant(requete, reponse);
      if (utilisateur === null) return reponse;
      try {
        const id = (requete.params as { id: string }).id;
        const fiche = await depot.lire(id);
        if (fiche === null) return reponse.code(404).send({ error: "UNKNOWN_SHEET" });
        if (frozen(fiche)) return reponse.code(409).send({ error: "VERSION_FROZEN" });
        if (fiche.createdBy !== utilisateur) return reponse.code(403).send({ error: "NOT_AUTHOR" });
        if (fiche.state !== "draft") return reponse.code(409).send({ error: "NOT_DRAFT" });
        // A stale draft is not modified (A-66, R-20261112-33): refused before anything is written.
        if (perimee(fiche)) {
          requete.log.error({ code: "DATA_DATE_STALE" }, "request refused");
          return reponse.code(409).send({ error: "DATA_DATE_STALE" });
        }
        if (await texteRefuse(requete, reponse, changement)) return reponse;
        // A sheet of a kind not open on real data is refused before the change is stored.
        verifierLecture?.({ chart: fiche.chart });
        await depot.modifier(id, { managementQuestion: changement.managementQuestion, effect: rogne(changement.effect), cause: rogne(changement.cause) });
        const apres = await depot.lire(id);
        if (apres === null) return reponse.code(404).send({ error: "UNKNOWN_SHEET" });
        if (perimee(apres)) return sansCorps(apres, reponse);
        return servirFiche(reponse, apres, await corpsDe(apres));
      } catch (erreur) {
        if (erreur instanceof BaseIndisponible) return indisponible(requete, reponse);
        throw erreur;
      }
    },
  );

  // Whether the draft still holds the written content the reviewer says they read.
  const sameAsRead = (read: ReviewRequest, fiche: FicheStockee): boolean =>
    read.managementQuestion === fiche.managementQuestion &&
    (["effect", "cause"] as const).every((field) => read[field].text === fiche[field]?.text && read[field].lang === fiche[field]?.lang);

  instance.post(
    "/api/sheets/:id/review",
    { attachValidation: true, errorHandler: gererErreur, schema: nettoyer({ headers: SchemaEnTete, params: Type.Object({ id: Type.String() }), response: reponsesFiche }) },
    async (requete, reponse) => {
      // The body is not in the schema of the route: a body error there would skip the role guard, and a missing body is refused below,
      // after the refusals on the sheet itself.
      if (requete.validationError !== undefined) return invalide(reponse);
      const utilisateur = await appelant(requete, reponse);
      if (utilisateur === null) return reponse;
      try {
        const id = (requete.params as { id: string }).id;
        const fiche = await depot.lire(id);
        if (fiche === null) return reponse.code(404).send({ error: "UNKNOWN_SHEET" });
        if (frozen(fiche)) return reponse.code(409).send({ error: "VERSION_FROZEN" });
        // One review only (author's decision of 2026-10-29): a sheet already reviewed is no longer a draft.
        if (fiche.state !== "draft") return reponse.code(409).send({ error: "NOT_DRAFT" });
        if (fiche.createdBy === utilisateur) return reponse.code(403).send({ error: "SELF_REVIEW_REFUSED" });
        // A sheet is reviewed only when it answers a management question and holds its effect and its cause, an empty text counting as absent.
        if (fiche.managementQuestion === undefined) return reponse.code(422).send({ error: "NO_MANAGEMENT_QUESTION" });
        if (vide(fiche.effect) || vide(fiche.cause)) return reponse.code(422).send({ error: "EFFECT_OR_CAUSE_MISSING" });
        // A stale draft is not reviewed (A-66): the review would rest on a body that is not computed. Refused before anything is written.
        if (perimee(fiche)) {
          requete.log.error({ code: "DATA_DATE_STALE" }, "request refused");
          return reponse.code(409).send({ error: "DATA_DATE_STALE" });
        }
        // A kind closed on real data is the 404 of its sheets, whatever the body says.
        verifierLecture?.({ chart: fiche.chart });
        // A review names the content that was read.
        const read = requete.body;
        if (!Value.Check(SchemaReviewRequest, read)) return invalide(reponse);
        // The body is read before the review is written: a window race (409 DATA_DATE_STALE from corpsDe) leaves the draft as it was.
        const corps = await corpsDe(fiche);
        // Compared on a reading taken just before the write: the computation of the body above leaves the author time to change the draft.
        const current = await depot.lire(id);
        if (current === null) return reponse.code(404).send({ error: "UNKNOWN_SHEET" });
        if (!sameAsRead(read as ReviewRequest, current)) return reponse.code(409).send({ error: "SHEET_CHANGED" });
        if ((await depot.relire(id, utilisateur, read as ReviewRequest)) === false) return reponse.code(409).send({ error: "SHEET_CHANGED" });
        const apres = await depot.lire(id);
        if (apres === null) return reponse.code(404).send({ error: "UNKNOWN_SHEET" });
        return servirFiche(reponse, apres, corps);
      } catch (erreur) {
        if (erreur instanceof BaseIndisponible) return indisponible(requete, reponse);
        throw erreur;
      }
    },
  );

  instance.post(
    "/api/sheets/:id/publish",
    { attachValidation: true, errorHandler: gererErreur, schema: nettoyer({ headers: SchemaEnTete, params: Type.Object({ id: Type.String() }), response: reponsesFiche }) },
    async (requete, reponse) => {
      if (requete.validationError !== undefined) return invalide(reponse);
      const utilisateur = await appelant(requete, reponse);
      if (utilisateur === null) return reponse;
      try {
        const id = (requete.params as { id: string }).id;
        const fiche = await depot.lire(id);
        if (fiche === null) return reponse.code(404).send({ error: "UNKNOWN_SHEET" });
        if (frozen(fiche)) return reponse.code(409).send({ error: "VERSION_FROZEN" });
        // Only the author of the sheet publishes it (author's decision of 2026-10-29). Like every identity check here, a guard of use on a
        // declarative header, not a protection, until the single sign-on exists.
        if (fiche.createdBy !== utilisateur) return reponse.code(403).send({ error: "NOT_AUTHOR" });
        if (fiche.state !== "reviewed") return reponse.code(409).send({ error: "NOT_REVIEWED" });
        if (fiche.managementQuestion === undefined || fiche.effect === undefined || fiche.cause === undefined) {
          return reponse.code(422).send({ error: "EFFECT_OR_CAUSE_MISSING" });
        }
        // A stale sheet is not frozen (A-66, R-20261112-30): no body is computed, nothing is stored.
        if (perimee(fiche)) {
          requete.log.error({ code: "DATA_DATE_STALE" }, "request refused");
          return reponse.code(409).send({ error: "DATA_DATE_STALE" });
        }
        // The freeze: the computed body as it is now, with the effect, the cause and the question as the table holds them, and the fingerprint
        // of that whole content, inserted once and never changed. The state is checked again in the transaction of the depot.
        verifierPublication?.({ chart: fiche.chart });
        // A correction is version n+1 of the version it replaces, and is refused when another correction was published first.
        let version: number | undefined;
        if (fiche.replaces !== undefined) {
          const former = await depot.lire(fiche.replaces);
          if (former === null || former.published === undefined || former.state === "replaced") return reponse.code(409).send({ error: "VERSION_REPLACED" });
          version = former.published.version + 1;
        }
        const readThreshold = oncePerRequest(lireSeuil);
        const body = await calculerCorps({ id: fiche.id, chart: fiche.chart, scope: fiche.scope, dataDate: fiche.dataDate }, undefined, readThreshold);
        const contenu: ContenuFige = {
          ...(version !== undefined && "method" in body ? { ...body, method: { ...body.method, version } } : body),
          effect: fiche.effect,
          cause: fiche.cause,
          managementQuestion: fiche.managementQuestion,
          maskingThreshold: await readThreshold(),
        };
        await depot.publier(id, {
          content: contenu,
          fingerprint: empreinte(contenu),
          publishedBy: utilisateur,
          ...(version === undefined ? {} : { version, replaces: fiche.replaces }),
        });
        const apres = await depot.lire(id);
        if (apres === null) return reponse.code(404).send({ error: "UNKNOWN_SHEET" });
        return servirFiche(reponse, apres, await corpsDe(apres, readThreshold));
      } catch (erreur) {
        if (erreur instanceof FicheDejaPubliee) return reponse.code(409).send({ error: "VERSION_FROZEN" });
        if (erreur instanceof SheetNoLongerPublished) return reponse.code(409).send({ error: "VERSION_REPLACED" });
        if (erreur instanceof BaseIndisponible) return indisponible(requete, reponse);
        throw erreur;
      }
    },
  );

  // ---- contest, correction and "to review" (mothra-slice-2, design D7, D8) ----------------------------------------------------------

  // What is added to the answer of a sheet at each reading, never frozen: its contests, the state `contested`, the version it corrects, and the
  // mention of a data date older than the one year the tickets are kept.
  async function lifeOf(fiche: FicheStockee): Promise<Record<string, unknown>> {
    const contests = (await (depot as Partial<DepotContests>).listContests?.(fiche.id)) ?? [];
    const open = contests.some((c) => c.closedCause === undefined);
    return {
      ...(contests.length === 0 ? {} : { contests: contests.map(({ id, contester, role, reason, text, date, closedCause }) => ({ id, contester, role: role ?? CONTESTER_ROLE, reason, text, date: date ?? aujourdhui(), ...(closedCause === undefined ? {} : { closedCause }) })) }),
      ...(open && fiche.state === "published" ? { state: "contested" } : {}),
      ...(fiche.replaces === undefined ? {} : { replaces: fiche.replaces }),
      ...(frozen(fiche) && daysBetween(fiche.dataDate, aujourdhui()) > TICKET_RETENTION_DAYS ? { fingerprintKept: true } : {}),
    };
  }

  const contestStorage = depot as typeof depot & DepotContests;

  instance.post(
    "/api/sheets/:id/versions/:version/contests",
    {
      attachValidation: true,
      errorHandler: gererErreur,
      schema: nettoyer({
        headers: SchemaEnTete,
        params: Type.Object({ id: Type.String(), version: Type.String() }),
        body: SchemaContestRequest,
        response: {
          // Every route declares a 200 schema (`exigerSchemaDeReponse`); this one answers 201.
          200: Type.Object({ contest: Type.Unsafe<Contest>({}) }),
          201: Type.Object({ contest: Type.Unsafe<Contest>({}) }),
          400: Type.Union([Erreur("INVALID_REQUEST"), SchemaTexteRefuse]),
          404: Type.Union([Erreur("UNKNOWN_SHEET"), Erreur("NOT_FOUND")]),
          409: Type.Union([Erreur("NOT_PUBLISHED"), Erreur("VERSION_REPLACED")]),
          503: Erreur("DATABASE_UNAVAILABLE"),
        },
      }),
    },
    async (requete, reponse) => {
      if (requete.validationError !== undefined) return invalide(reponse);
      const utilisateur = await appelant(requete, reponse);
      if (utilisateur === null) return reponse;
      const { id, version } = requete.params as { id: string; version: string };
      const { reason, text } = requete.body as { reason: ContestReason; text: string };
      // The same check as the other written texts (length, names), answered 400 here (D7).
      // A text of blanks only says nothing, and the database refuses it: refused here, nothing written.
      if (text.trim() === "") return invalide(reponse);
      const checked = verifierTexteEcrit(text, motifsNoms);
      if (!checked.ok) {
        requete.log.error({ code: "TEXT_REFUSED", field: "text", reason: checked.reason }, "request refused");
        const refused =
          checked.reason === "too_long"
            ? { error: "TEXT_REFUSED", field: "effect", reason: checked.reason, count: checked.count, max: checked.max }
            : { error: "TEXT_REFUSED", field: "effect", reason: checked.reason };
        return reponse.code(400).send(refused);
      }
      try {
        const fiche = await depot.lire(id);
        if (fiche === null || (fiche.published !== undefined && String(fiche.published.version) !== version)) {
          return reponse.code(404).send({ error: "UNKNOWN_SHEET" });
        }
        // A kind closed on real data answers as its reading does, before anything is written (audit R-912, I7).
        verifierLecture?.({ chart: fiche.chart, published: fiche.published !== undefined });
        if (fiche.state === "replaced") return reponse.code(409).send({ error: "VERSION_REPLACED" });
        if (fiche.state !== "published" || fiche.published === undefined) return reponse.code(409).send({ error: "NOT_PUBLISHED" });
        const contest = await contestStorage.addContest({ sheet: id, version: fiche.published.version, contester: utilisateur, role: CONTESTER_ROLE, reason, text: text.trim() });
        return reponse.code(201).send({ contest });
      } catch (erreur) {
        if (erreur instanceof SheetNoLongerPublished) return reponse.code(409).send({ error: "VERSION_REPLACED" });
        if (erreur instanceof BaseIndisponible) return indisponible(requete, reponse);
        throw erreur;
      }
    },
  );

  instance.post(
    "/api/sheets/:id/contests/:contest/withdraw",
    {
      attachValidation: true,
      errorHandler: gererErreur,
      schema: nettoyer({
        headers: SchemaEnTete,
        params: Type.Object({ id: Type.String(), contest: Type.String() }),
        response: {
          200: Type.Object({ contest: Type.Unsafe<Contest>({}) }),
          400: Erreur("INVALID_REQUEST"),
          403: Type.Union([Erreur("NOT_CONTESTER"), Erreur("UNKNOWN_USER"), Erreur("ROLE_REQUIRED")]),
          404: Erreur("UNKNOWN_SHEET"),
          409: Erreur("CONTEST_CLOSED"),
          503: Erreur("DATABASE_UNAVAILABLE"),
        },
      }),
    },
    async (requete, reponse) => {
      if (requete.validationError !== undefined) return invalide(reponse);
      const utilisateur = await appelant(requete, reponse);
      if (utilisateur === null) return reponse;
      const { id, contest: contestId } = requete.params as { id: string; contest: string };
      try {
        const contest = (await contestStorage.listContests(id)).find((c) => c.id === contestId);
        if (contest === undefined) return reponse.code(404).send({ error: "UNKNOWN_SHEET" });
        if (contest.contester !== utilisateur) return reponse.code(403).send({ error: "NOT_CONTESTER" });
        if (contest.closedCause !== undefined) return reponse.code(409).send({ error: "CONTEST_CLOSED" });
        // A correction may have closed it since the list was read: the closing written is that one.
        if ((await contestStorage.closeContest(contestId, "withdrawn")) === false) return reponse.code(409).send({ error: "CONTEST_CLOSED" });
        return reponse.code(200).send({ contest: { ...contest, closedCause: "withdrawn" } });
      } catch (erreur) {
        if (erreur instanceof BaseIndisponible) return indisponible(requete, reponse);
        throw erreur;
      }
    },
  );

  instance.post(
    "/api/sheets/:id/corrections",
    {
      attachValidation: true,
      errorHandler: gererErreur,
      schema: nettoyer({
        headers: SchemaEnTete,
        params: Type.Object({ id: Type.String() }),
        response: {
          200: Type.Object({ id: Type.String(), state: Type.Literal("draft"), version: Type.Number(), replaces: Type.String() }),
          201: Type.Object({ id: Type.String(), state: Type.Literal("draft"), version: Type.Number(), replaces: Type.String() }),
          400: Erreur("INVALID_REQUEST"),
          404: Type.Union([Erreur("UNKNOWN_SHEET"), Erreur("NOT_FOUND")]),
          409: Type.Union([Erreur("NOT_CONTESTED"), Erreur("VERSION_REPLACED"), Erreur("THRESHOLDS_NOT_SET")]),
          503: Erreur("DATABASE_UNAVAILABLE"),
        },
      }),
    },
    async (requete, reponse) => {
      if (requete.validationError !== undefined) return invalide(reponse);
      const utilisateur = await appelant(requete, reponse);
      if (utilisateur === null) return reponse;
      const { id } = requete.params as { id: string };
      try {
        const fiche = await depot.lire(id);
        if (fiche === null) return reponse.code(404).send({ error: "UNKNOWN_SHEET" });
        if (fiche.state === "replaced") return reponse.code(409).send({ error: "VERSION_REPLACED" });
        const open = (await contestStorage.listContests(id)).some((c) => c.closedCause === undefined);
        if (!open || fiche.published === undefined) return reponse.code(409).send({ error: "NOT_CONTESTED" });
        // The gates of a creation.
        if (verifierCreation !== undefined) await verifierCreation({ chart: fiche.chart, scope: fiche.scope });
        const draft = await depot.creer({
          chart: fiche.chart,
          scope: fiche.scope,
          dataDate: aujourdhui(),
          managementQuestion: fiche.managementQuestion,
          effect: fiche.effect,
          cause: fiche.cause,
          createdBy: utilisateur,
          replaces: fiche.id,
        });
        return reponse.code(201).send({ id: draft, state: "draft" as const, version: fiche.published.version + 1, replaces: fiche.id });
      } catch (erreur) {
        if (erreur instanceof BaseIndisponible) return indisponible(requete, reponse);
        throw erreur;
      }
    },
  );

  // The published sheets to review (D8): the verdict recomputed on today's data differs, or the data date is older than the admitted freshness
  // (skipped while that threshold is not frozen). Nothing is written on a sheet. A sheet that cannot be recomputed is left to the age criterion.
  // The home page asks this list at each visit: one pass reads each view once, and the requests that arrive during a pass share it. Without
  // both, the pass holds the view connections long enough for the start-up probe of the next page to stay unanswered.
  let pendingPass: Promise<ReturnType<typeof sheetsToReview>> | undefined;
  const listSheetsToReview = async (requete: FastifyRequest): Promise<ReturnType<typeof sheetsToReview>> => {
      const sharedReads: SharedViewReads = new Map();
      const readThreshold = oncePerRequest(lireSeuil);
      const today = aujourdhui();
      const freshness = (await depot.seuils()).filter((s) => s.code === "freshness_days").at(-1)?.value;
      // Every published sheet: the age criterion covers the oldest ones too, the bound stays on the list route.
      const published = await depot.lister("published", null);
      const sheets = [];
      for (const listed of published) {
        const fiche = await depot.lire(listed.id);
        if (fiche?.published === undefined || !("verdict" in fiche.published.content)) continue;
        const verdict = String(fiche.published.content.verdict);
        let recomputed = verdict;
        // Verdicts are compared under one setting only: masking changes no data, yet some kinds judge the visible months alone and change their
        // verdict with it. A version frozen without its setting is compared. The age criterion applies in every case.
        const { maskingThreshold } = fiche.published.content;
        if (maskingThreshold === undefined || maskingThreshold === (await readThreshold())) {
          try {
            const body = await calculerCorps({ id: fiche.id, chart: fiche.chart, scope: fiche.scope, dataDate: today }, sharedReads, readThreshold);
            // A masked verdict on either side is not compared either: listing the sheet would tell that a hidden verdict moved.
            if ("verdict" in body && verdict !== "masked" && body.verdict !== "masked") recomputed = String(body.verdict);
          } catch (erreur) {
            if (erreur instanceof BaseIndisponible) throw erreur;
            requete.log.error({ code: "INTERNAL" }, "verdict not recomputed");
          }
        }
        sheets.push({ id: fiche.id, version: fiche.published.version, state: "published", verdict, recomputedVerdict: recomputed, dataDate: fiche.dataDate });
      }
      return sheetsToReview({ sheets, today, ...(freshness === undefined ? {} : { freshnessDays: freshness }) });
  };

  instance.get("/api/sheets/to-review", { errorHandler: gererErreur, schema: nettoyer({ response: { 200: Type.Object({ sheets: Type.Array(Type.Object({ id: Type.String(), code: Type.Literal("to_review") })) }), 503: Erreur("DATABASE_UNAVAILABLE") } }) }, async (requete, reponse) => {
    try {
      pendingPass ??= listSheetsToReview(requete).finally(() => {
        pendingPass = undefined;
      });
      return { sheets: await pendingPass };
    } catch (erreur) {
      if (erreur instanceof BaseIndisponible) return indisponible(requete, reponse);
      throw erreur;
    }
  });

  instance.get("/api/thresholds", { errorHandler: gererErreur, schema: nettoyer({ response: { 200: SchemaReponseSeuils, 503: Erreur("DATABASE_UNAVAILABLE") } }) }, async (requete, reponse) => {
    try {
      return { thresholds: await depot.seuils() };
    } catch (erreur) {
      if (erreur instanceof BaseIndisponible) return indisponible(requete, reponse);
      throw erreur;
    }
  });

  instance.post(
    "/api/thresholds",
    {
      attachValidation: true,
      errorHandler: gererErreur,
      // R-20261107-29 decision 5 (a): the coercion of types is off for the value of this body only (the global validator keeps its own):
      // before the validation, a value that is not a number (null, "5", true, ["5"]) is refused, where the coercion would turn it into a number.
      // Replaces: the coercion of the value by the validator (null read as 0). Removal: permanent (A-63, bornes-seuils.ts).
      preValidation: async (requete, reponse) => {
        const corps = requete.body;
        if (typeof corps === "object" && corps !== null && "value" in corps && typeof corps.value !== "number") {
          return invalide(reponse);
        }
        return undefined;
      },
      schema: nettoyer({
        headers: SchemaEnTete,
        body: SchemaEntreeSeuil,
        response: { 200: SchemaReponseSeuils, 400: Erreur("INVALID_REQUEST"), 403: Type.Union([Erreur("UNKNOWN_USER"), Erreur("ROLE_REQUIRED")]), 422: Erreur("THRESHOLD_INCOMPLETE"), 503: Erreur("DATABASE_UNAVAILABLE") },
      }),
    },
    async (requete, reponse) => {
      if (requete.validationError !== undefined) return invalide(reponse);
      const entree = requete.body as { code: string; value: number; setOn?: string };
      // The author of a threshold is the user of the header, never a value of the body (the body schema declares no author field, and any
      // undeclared field is refused). An entry without its date is refused (D21), whatever else is wrong with it.
      if (entree.setOn === undefined) {
        requete.log.error({ code: "THRESHOLD_INCOMPLETE" }, "request refused");
        return reponse.code(422).send({ error: "THRESHOLD_INCOMPLETE" });
      }
      // Audit #629 A-63: the code is in the closed list, the value in the bounds of its code, the date not in the future.
      // Replaces: the free code (a pattern) and the free value. Removal: permanent (see contract/src/bornes-seuils.ts).
      if (
        !MOTIF_CODE_SEUIL.test(entree.code) ||
        !dateReelle(entree.setOn) ||
        !Number.isFinite(entree.value) ||
        !codeDeSeuilConnu(entree.code) ||
        !seuilDansLesBornes(entree.code, entree.value) ||
        entree.setOn > aujourdhui()
      ) {
        return invalide(reponse);
      }
      const utilisateur = await appelant(requete, reponse);
      if (utilisateur === null) return reponse;
      try {
        // A pair (lower, upper) that would not be ordered once this value is in force is refused before anything is stored, only when the
        // pair touches the code written: with an history already inconsistent, the write of another code goes through.
        // Replaces: the refusal on any inconsistent pair of the history, whatever the code written. Removal: permanent (A-63, bornes-seuils.ts).
        const apres = [...(await depot.seuils()), { code: entree.code, value: entree.value, setOn: entree.setOn }];
        if (couplesIncoherents(apres).includes(entree.code)) return invalide(reponse);
        await depot.ajouterSeuil({ code: entree.code, value: entree.value, setOn: entree.setOn, setBy: utilisateur, setByRole: "author" });
        return { thresholds: await depot.seuils() };
      } catch (erreur) {
        if (erreur instanceof BaseIndisponible) return indisponible(requete, reponse);
        throw erreur;
      }
    },
  );
}
