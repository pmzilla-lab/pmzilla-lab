// The routes of the big room planning, need 1a (mothra-bigroom-release-calendar, task 3.6; design BR2, BR3, BR5, section "Exit codes"):
// `GET`, `POST` and `PUT /api/big-room/releases`. The calendar is checked by `verifierCalendrier` of the contract before any storage; a refused
// calendar stores nothing and the answer holds its code only. No route of the module reads or writes the size scale or a load threshold: the release
// copies them at its creation, in the storage (BR4, BR48). The right of each route is its entry in the matrix of the server (`serveur.ts`).
// Logs: a code only, never a date, a list or an identifier.
import { SchemaNomRefuse } from "@mothra/contract";
import { LONGUEUR_ITERATION_NEUTRE, avertissementsDateEvenement, composerCalendrierAnnuel, composerDonneesDocuments, debutAvecVendredi, equipesDeLaRelease, estDateValide, premierLundiDeLAnnee, proposerAnnee, proposerDateEvenement, verifierCalendrier } from "@mothra/contract/big-room";
import type { CataloguesModele, CycleDuCalendrier } from "@mothra/contract/big-room";
import type { FastifyError, FastifyInstance, FastifyReply, FastifyRequest } from "fastify";
import Type from "typebox";

import { BaseIndisponible } from "../db/acces.ts";
import type { DepotBigRoom, EvenementStocke, ReleaseStockee } from "../big-room/depot.ts";
import { cataloguesDuFront, lireFeries, lireFichierModele } from "../big-room/modele.ts";
import type { Modele } from "../big-room/modele.ts";
import { LIMITE_NOM_RELEASE, nomAccepte, requeteInvalide } from "./noms-libres.ts";
import { Reponse500, SchemaInterne } from "./refus-masquage.ts";
import { nettoyer } from "./serveur.ts";

export interface OptionsBigRoom {
  depot: DepotBigRoom;
  // The patterns of the lists of names, for the control of the display name of a release (BR50); absent, no list.
  motifsNoms?: readonly RegExp[];
  // The configured length of an iteration, in days (BR3): the neutral length while absent.
  longueurIteration?: number;
  // The two data files of the deployment configuration (mothra-bigroom-event-plan, BR9, BR25): the big room model and the holiday calendars, read at start.
  // Absent or null: the model is invalid (the routes of the event plan answer 500 BIG_ROOM_MODEL_INVALID) and no holiday is known.
  fichierModele?: string | null;
  fichierFeries?: string | null;
  // The catalogues the label variants are checked against (default: the two catalogues of the front, read as files).
  catalogues?: CataloguesModele;
}

// The only account role that writes the calendar: the rows keep this role, never the identifier of the account (Q9, R-20261116-52).
const ROLE_ECRIVAIN = "agile_lead";

export const ROUTE_RELEASES = "/api/big-room/releases";
// The active products and their active value streams, for the form of a release (need 1b): names and identifiers, no team, for the account role agile_lead.
export const ROUTE_PRODUITS = "/api/big-room/products";
export const ROUTE_CALENDRIER_ANNUEL = "/api/big-room/annual-calendar";
// The caller's header and its identifier pattern, as `fiches.ts` defines them: copied, not imported, because `fiches.ts` and `serveur.ts` import each other
// and this module is loaded in the middle of that cycle (an imported constant would still be uninitialised when the schemas below are built).
const EN_TETE_UTILISATEUR = "x-mothra-user";
const MOTIF_UTILISATEUR = /^[a-z0-9][a-z0-9_-]{0,63}$/;
const MOTIF_DATE = "^\\d{4}-\\d{2}-\\d{2}$";
const MAX_ITERATIONS = 60;

const Erreur = <C extends string>(code: C) => Type.Object({ error: Type.Literal(code) }, { additionalProperties: false });
const SchemaEnTete = Type.Object({ [EN_TETE_UTILISATEUR]: Type.String({ pattern: MOTIF_UTILISATEUR.source }) });
const SchemaDate = Type.String({ pattern: MOTIF_DATE });
const SchemaIteration = Type.Object({ debut: SchemaDate, fin: SchemaDate }, { additionalProperties: false });
// Need 1b: the display name, the product and the optional list of value streams are required or optional at every write; their form is checked by the route
// (no coercion by the schema: a number or a bare string is an invalid request), before any storage.
const SchemaCorps = Type.Object(
  {
    debut: SchemaDate,
    fin: SchemaDate,
    iterations: Type.Array(SchemaIteration, { maxItems: MAX_ITERATIONS }),
    // Required at every write, but checked by the route after the role (the guard answers 403 before a missing field is read as 400).
    name: Type.Optional(Type.Unknown()),
    productId: Type.Optional(Type.Unknown()),
    valueStreamIds: Type.Optional(Type.Unknown()),
  },
  { additionalProperties: false },
);
const SchemaRelease = Type.Object(
  {
    id: Type.String(),
    debut: Type.String(),
    fin: Type.String(),
    iterations: Type.Array(SchemaIteration),
    name: Type.Union([Type.String(), Type.Null()]),
    productId: Type.Union([Type.String(), Type.Null()]),
    valueStreamIds: Type.Array(Type.String()),
    teams: Type.Array(Type.String()),
  },
  { additionalProperties: false },
);
const SchemaListe = Type.Object({ releases: Type.Array(SchemaRelease) }, { additionalProperties: false });
const SchemaRefusCalendrier = Type.Union(
  [
    "RELEASE_DATES_INVALID", "ITERATION_DATES_INVALID", "ITERATION_OUTSIDE_RELEASE", "CALENDAR_OVERLAP", "CALENDAR_GAP", "RELEASE_UNKNOWN", "RELEASE_START_NO_FRIDAY", "RELEASE_COVERAGE_FIXED",
    "PRODUCT_UNKNOWN", "RELEASE_PRODUCTS_MIXED", "RELEASE_OUTSIDE_SCOPE",
  ].map((code) => Erreur(code)),
);
const SchemaProduits = Type.Object(
  {
    products: Type.Array(
      Type.Object(
        { id: Type.String(), name: Type.String(), valueStreams: Type.Array(Type.Object({ id: Type.String(), name: Type.String() }, { additionalProperties: false })) },
        { additionalProperties: false },
      ),
    ),
  },
  { additionalProperties: false },
);
const Reponse500Modele = Type.Union([SchemaInterne, Erreur("BIG_ROOM_MODEL_INVALID")]);
const SchemaAvertissements = Type.Array(Type.String());
const SchemaJalon = Type.Object(
  { label: Type.String(), role: Type.String(), necessity: Type.String(), date: Type.Union([Type.String(), Type.Null()]), code: Type.Union([Type.String(), Type.Null()]) },
  { additionalProperties: false },
);
// The sync occurrences carry their rank in the cycle (a number) and a reason code; the model's labels are never in an answer.
const SchemaSynchro = Type.Object(
  { type: Type.String(), rank: Type.Integer(), date: Type.String(), status: Type.String(), code: Type.Union([Type.String(), Type.Null()]), level: Type.Union([Type.Integer(), Type.Null()]) },
  { additionalProperties: false },
);
const SchemaPlan = Type.Object(
  { dateEvenement: Type.Union([Type.String(), Type.Null()]), avertissements: SchemaAvertissements, jalons: Type.Array(SchemaJalon), synchros: Type.Array(SchemaSynchro) },
  { additionalProperties: false },
);
const SchemaCycle = Type.Object(
  {
    id: Type.String(),
    debut: Type.String(),
    fin: Type.String(),
    dateEvenement: Type.Union([Type.String(), Type.Null()]),
    avertissements: SchemaAvertissements,
    jalons: Type.Array(SchemaJalon),
    synchros: Type.Array(SchemaSynchro),
  },
  { additionalProperties: false },
);
const SchemaAnnee = Type.Object({ cycles: Type.Array(SchemaCycle) }, { additionalProperties: false });
const SchemaDateEcrite = Type.Object({ dateEvenement: Type.String(), avertissements: SchemaAvertissements }, { additionalProperties: false });
const SchemaCorpsDate = Type.Object({ date: Type.String() }, { additionalProperties: false });
const SchemaParamsRelease = Type.Object({ releaseId: Type.String({ maxLength: 64 }) });
const SchemaPropositionDate = Type.Object({ date: Type.Union([Type.String(), Type.Null()]) }, { additionalProperties: false });
const SchemaPropositionAnnee = Type.Object(
  { releases: Type.Array(Type.Object({ debut: Type.String(), fin: Type.String(), iterations: Type.Array(SchemaIteration) }, { additionalProperties: false })) },
  { additionalProperties: false },
);
// The documents of the event (mothra-bigroom-event-documents, BR30 to BR34): codes, dates, times, durations, ranks and counts, never a catalogue text. The
// time zone is an identifier of the IANA database, a plain string (its slash is allowed).
export const DOCUMENTS_EVENEMENT = ["agenda", "invitations", "annual-calendar", "guide", "checklist"] as const;
const SchemaTexteOuNul = Type.Union([Type.String(), Type.Null()]);
const SchemaDocuments = Type.Object(
  {
    release: Type.Object({ id: Type.String() }, { additionalProperties: false }),
    eventDate: SchemaTexteOuNul,
    sequence: Type.Integer(),
    timeZone: Type.String(),
    mode: SchemaTexteOuNul,
    rules: Type.Array(Type.String()),
    days: Type.Array(
      Type.Object(
        {
          date: Type.String(),
          sessions: Type.Array(
            Type.Object(
              { session: Type.String(), start: Type.String(), end: Type.String(), minutes: Type.Integer(), role: Type.String(), audience: Type.Array(Type.String()) },
              { additionalProperties: false },
            ),
          ),
          warnings: Type.Array(Type.String()),
        },
        { additionalProperties: false },
      ),
    ),
    milestones: Type.Array(
      Type.Object(
        { milestone: Type.String(), role: Type.String(), date: SchemaTexteOuNul, necessity: Type.String(), code: SchemaTexteOuNul },
        { additionalProperties: false },
      ),
    ),
    syncs: Type.Array(
      Type.Object(
        { kind: Type.String(), level: Type.Union([Type.Integer(), Type.Null()]), date: Type.String(), start: SchemaTexteOuNul, minutes: Type.Union([Type.Integer(), Type.Null()]), code: SchemaTexteOuNul },
        { additionalProperties: false },
      ),
    ),
    readiness: Type.Object({ date: SchemaTexteOuNul, criteria: Type.Array(Type.String()) }, { additionalProperties: false }),
    roles: Type.Array(Type.String()),
  },
  { additionalProperties: false },
);
const SchemaParamsDocument = Type.Object({ releaseId: Type.String({ maxLength: 64 }), document: Type.Union(DOCUMENTS_EVENEMENT.map((d) => Type.Literal(d))) });
const SchemaAnneeDemandee = Type.Object({ year: Type.String({ pattern: "^(?!0000$)\\d{4}$" }) }, { additionalProperties: false });
const reponsesEvenement = {
  400: Erreur("INVALID_REQUEST"),
  409: Erreur("BIG_ROOM_RELEASE_WITHOUT_MODEL"),
  422: Erreur("RELEASE_UNKNOWN"),
  500: Reponse500Modele,
  503: Erreur("DATABASE_UNAVAILABLE"),
};

const reponses = {
  200: SchemaRelease,
  400: Type.Union([Erreur("INVALID_REQUEST"), SchemaNomRefuse]),
  422: SchemaRefusCalendrier,
  500: Reponse500,
  503: Erreur("DATABASE_UNAVAILABLE"),
};

// A request the schema refuses (undeclared field, bad form, header): an invalid request, the value never echoed; anything else is internal.
const gererErreur = (erreur: FastifyError, requete: FastifyRequest, reponse: FastifyReply) => {
  const statut = erreur.statusCode;
  if (typeof statut === "number" && statut >= 400 && statut < 500) {
    requete.log.error({ code: "INVALID_REQUEST" }, "request refused");
    return reponse.code(400).send({ error: "INVALID_REQUEST" });
  }
  requete.log.error({ code: "INTERNAL" }, "request failed");
  return reponse.code(500).send({ error: "INTERNAL" });
};

const enReponse = (release: ReleaseStockee) => ({
  id: release.id,
  debut: release.debut,
  fin: release.fin,
  iterations: release.iterations.map((i) => ({ debut: i.debut, fin: i.fin })),
  name: release.name,
  productId: release.productId,
  valueStreamIds: release.valueStreamIds,
  teams: release.teams,
});

type CorpsRelease = { debut: string; fin: string; iterations: Array<{ debut: string; fin: string }>; name: unknown; productId: unknown; valueStreamIds?: unknown };

// The list of value streams: absent (all the active ones), or a non-empty list of non-empty texts.
const listeDeFlux = (valeur: unknown): valeur is string[] | undefined =>
  valeur === undefined || (Array.isArray(valeur) && valeur.length > 0 && valeur.every((v) => typeof v === "string" && v !== ""));

// The coverage of the body: a non-empty product and a list of value streams that is absent or valid.
const couvertureValide = (corps: CorpsRelease): corps is CorpsRelease & { productId: string; valueStreamIds: string[] | undefined } =>
  typeof corps.productId === "string" && corps.productId !== "" && listeDeFlux(corps.valueStreamIds);

export function enregistrerBigRoom(instance: FastifyInstance, options: OptionsBigRoom): void {
  const { depot } = options;
  const motifsNoms = options.motifsNoms ?? [];
  const longueur = options.longueurIteration ?? LONGUEUR_ITERATION_NEUTRE;
  if (typeof (depot as Partial<DepotBigRoom>).creerRelease !== "function") {
    throw new Error("depot obligatoire : les routes du big room planning ne sont jamais enregistrées sans leur stockage");
  }
  const indisponible = (requete: FastifyRequest, reponse: FastifyReply, erreur: BaseIndisponible) => {
    // The code of the fault of the database only, when it gave one (BR50): never the name, never a date.
    requete.log.error({ code: "DATABASE_UNAVAILABLE", fault: erreur.codeBase }, "request failed");
    return reponse.code(503).send({ error: "DATABASE_UNAVAILABLE" });
  };
  const refus = (requete: FastifyRequest, reponse: FastifyReply, code: string) => {
    requete.log.error({ code }, "request refused");
    return reponse.code(422).send({ error: code });
  };

  // The model and the holiday calendars of the deployment configuration, read once at start; a fault is logged as a code and a position, never a value
  // (BR25, BR9). While the model is invalid, every route of the event plan answers 500 BIG_ROOM_MODEL_INVALID before any storage.
  const lecture = lireFichierModele(options.fichierModele, options.catalogues ?? cataloguesDuFront());
  if (!lecture.ok) instance.log.error({ code: "BIG_ROOM_MODEL_INVALID", positions: lecture.positions }, "big room model invalid");
  const modeleEnVigueur: Modele | null = lecture.ok ? lecture.modele : null;
  const feries = lireFeries(options.fichierFeries);
  const codeOrganisateur = (modele: Modele): string => (modele.calendars as { organiser: string }).organiser;
  // The start logs the code and the position of every missing calendar (the file, or the opaque code of a calendar), the variable absent included; never a date.
  const positionsLog = feries.fautes.map((f) => f.position);
  if (modeleEnVigueur !== null && !feries.calendriers.has(codeOrganisateur(modeleEnVigueur)) && !positionsLog.includes("(file)") && !positionsLog.includes(codeOrganisateur(modeleEnVigueur))) {
    positionsLog.push(codeOrganisateur(modeleEnVigueur));
  }
  for (const position of positionsLog) instance.log.error({ code: "HOLIDAY_CALENDAR_MISSING", position }, "holiday calendar missing");
  const feriesDuModele = (modele: Modele): string[] => [...(feries.calendriers.get(codeOrganisateur(modele)) ?? [])];
  // The organiser's calendar named by a model is missing from the file: the answers are computed with no holiday and carry this warning, never a refusal (BR27).
  const avecAvertissementFeries = (modele: Modele, avertissements: readonly string[]): string[] =>
    feries.calendriers.has(codeOrganisateur(modele)) ? [...avertissements] : [...avertissements, "holiday_calendar_missing"];
  // A Program Sync over a single group: one covered value stream (read from the storage of the release, never from the model), or three levels with fewer than
  // two groups of level 3 (BR28, BR33). A warning, never a refusal; a release that holds no covered stream (need 1a) is not warned.
  const avecAvertissementSynchro = (modele: Modele, release: { valueStreamIds?: readonly string[] }, avertissements: readonly string[]): string[] => {
    const m = modele as unknown as { levels: number; groups?: { level3: number }; syncs: { program: { active: boolean } } };
    const flux = release.valueStreamIds?.length ?? 0;
    const unSeulGroupe = (flux === 1 && m.levels >= 2) || (m.levels === 3 && flux > 0 && (m.groups?.level3 ?? 0) < 2);
    return m.levels >= 2 && m.syncs.program.active && unSeulGroupe ? [...avertissements, "program_sync_single_group"] : [...avertissements];
  };
  const congesDuModele = (modele: Modele) => modele.leavePeriods as Array<{ from: string; to: string }>;
  const modeleInvalide = (requete: FastifyRequest, reponse: FastifyReply) => {
    requete.log.error({ code: "BIG_ROOM_MODEL_INVALID" }, "request refused");
    return reponse.code(500).send({ error: "BIG_ROOM_MODEL_INVALID" });
  };
  const requeteInvalide = (requete: FastifyRequest, reponse: FastifyReply) => {
    requete.log.error({ code: "INVALID_REQUEST" }, "request refused");
    return reponse.code(400).send({ error: "INVALID_REQUEST" });
  };
  const enCycle = (evenement: EvenementStocke, modele: Modele): CycleDuCalendrier =>
    composerCalendrierAnnuel({
      modele,
      releases: [{ id: evenement.release.id, debut: evenement.release.debut, fin: evenement.release.fin, iterations: evenement.release.iterations, dateEvenement: evenement.dateEvenement }],
      feries: feriesDuModele(modele),
    }).cycles[0]!;
  const jalonsDe = (cycle: CycleDuCalendrier) => cycle.jalons.map((j) => ({ label: j.label, role: j.role, necessity: j.necessity, date: j.date, code: j.code ?? null }));
  const synchrosDe = (cycle: CycleDuCalendrier) => cycle.synchros.map((s) => ({ type: s.type, rank: s.iteration, date: s.date, status: s.status, code: s.code ?? null, level: s.level ?? null }));

  instance.get(
    ROUTE_RELEASES,
    { schema: nettoyer({ headers: SchemaEnTete, response: { 200: SchemaListe, 400: reponses[400], 500: reponses[500], 503: reponses[503] } }), errorHandler: gererErreur },
    async (requete, reponse) => {
      try {
        return { releases: (await depot.lireReleases()).map(enReponse) };
      } catch (erreur) {
        if (!(erreur instanceof BaseIndisponible)) throw erreur;
        return indisponible(requete, reponse, erreur);
      }
    },
  );

  instance.get(
    ROUTE_PRODUITS,
    { schema: nettoyer({ headers: SchemaEnTete, response: { 200: SchemaProduits, 400: reponses[400], 500: reponses[500], 503: reponses[503] } }), errorHandler: gererErreur },
    async (requete, reponse) => {
      try {
        const org = await depot.lireOrganisation();
        return {
          products: org.produits
            .filter((p) => !p.retired)
            .map((p) => ({ id: p.id, name: p.name, valueStreams: p.valueStreams.filter((f) => !f.retired).map((f) => ({ id: f.id, name: f.name })) })),
        };
      } catch (erreur) {
        if (!(erreur instanceof BaseIndisponible)) throw erreur;
        return indisponible(requete, reponse, erreur);
      }
    },
  );

  // The checks common to the creation and the edition, before any storage: the display name and the product (400 INVALID_REQUEST, 400 TEXT_REFUSED), the
  // calendar (422). Null when the answer was sent.
  const controler = (requete: FastifyRequest, reponse: FastifyReply, couvertureObligatoire = true) => {
    const corps = requete.body as CorpsRelease;
    const verdict = verifierCalendrier(corps);
    if (!verdict.ok) {
      void refus(requete, reponse, verdict.reason);
      return null;
    }
    if (!debutAvecVendredi({ debut: corps.debut, longueur })) {
      void refus(requete, reponse, "RELEASE_START_NO_FRIDAY");
      return null;
    }
    if (couvertureObligatoire && !couvertureValide(corps)) {
      requeteInvalide(requete, reponse);
      return null;
    }
    const nom = nomAccepte(corps.name, LIMITE_NOM_RELEASE, motifsNoms, requete, reponse);
    if (nom === null) return null;
    // Optional coverage (edit): the route checks it itself, after reading the release.
    return { corps, nom, produitId: corps.productId as string, valueStreamIds: corps.valueStreamIds as string[] | undefined };
  };

  // The value streams and teams of a release from its product within the scope (the teams seen in the import): the refusal code, or the choice to keep.
  const choisir = async (produitId: string, valueStreamIds: string[] | undefined) => {
    const org = await depot.lireOrganisation();
    return equipesDeLaRelease({
      produitId,
      ...(valueStreamIds === undefined ? {} : { valueStreamIds }),
      produits: org.produits.map((p) => ({ id: p.id, retired: p.retired })),
      valueStreams: org.produits.flatMap((p) => p.valueStreams.map((f) => ({ id: f.id, produitId: p.id, retired: f.retired, teams: f.teams }))),
      perimetre: org.equipesVues,
    });
  };

  instance.post(
    ROUTE_RELEASES,
    { schema: nettoyer({ headers: SchemaEnTete, body: SchemaCorps, response: reponses }), errorHandler: gererErreur },
    async (requete, reponse) => {
      const lu = controler(requete, reponse);
      if (lu === null) return reponse;
      try {
        const choix = await choisir(lu.produitId, lu.valueStreamIds);
        if (!choix.ok) return refus(requete, reponse, choix.reason);
        const { debut, fin, iterations } = lu.corps;
        // The model in force is copied into the release (BR25); without a valid model nothing is copied and the creation stays possible.
        return enReponse(await depot.creerRelease({ debut, fin, iterations, name: lu.nom, role: ROLE_ECRIVAIN, choix: { valueStreamIds: choix.valueStreams, equipes: choix.equipes }, ...(modeleEnVigueur === null ? {} : { modele: modeleEnVigueur }) }));
      } catch (erreur) {
        if (!(erreur instanceof BaseIndisponible)) throw erreur;
        return indisponible(requete, reponse, erreur);
      }
    },
  );

  instance.put(
    ROUTE_RELEASES + "/:releaseId",
    { schema: nettoyer({ headers: SchemaEnTete, params: Type.Object({ releaseId: Type.String({ maxLength: 64 }) }), body: SchemaCorps, response: reponses }), errorHandler: gererErreur },
    async (requete, reponse) => {
      const lu = controler(requete, reponse, false);
      if (lu === null) return reponse;
      const id = (requete.params as { releaseId: string }).releaseId;
      try {
        // A release that kept its product keeps its value streams and its teams; one of need 1a (no product yet) is completed: its teams are deduced now (D1b-3).
        const existante = await depot.lireRelease(id);
        if (existante === null) return refus(requete, reponse, "RELEASE_UNKNOWN");
        let choix: { valueStreamIds: readonly string[]; equipes: readonly string[] } | undefined;
        if (existante.productId !== null) {
          // The coverage is fixed once set (PF1): the body may omit it or repeat it; another product or set of value streams is refused.
          const { productId, valueStreamIds } = lu.corps;
          if ((productId !== undefined && (typeof productId !== "string" || productId === "")) || !listeDeFlux(valueStreamIds)) {
            requeteInvalide(requete, reponse);
            return reponse;
          }
          const demandes = new Set(valueStreamIds ?? []);
          const stockes = new Set(existante.valueStreamIds);
          const memes = valueStreamIds === undefined || (demandes.size === stockes.size && [...demandes].every((v) => stockes.has(v)));
          if ((productId !== undefined && productId !== existante.productId) || !memes) return refus(requete, reponse, "RELEASE_COVERAGE_FIXED");
        } else {
          if (!couvertureValide(lu.corps)) {
            requeteInvalide(requete, reponse);
            return reponse;
          }
          const verdict = await choisir(lu.corps.productId, lu.corps.valueStreamIds);
          if (!verdict.ok) return refus(requete, reponse, verdict.reason);
          choix = { valueStreamIds: verdict.valueStreams, equipes: verdict.equipes };
        }
        const { debut, fin, iterations } = lu.corps;
        const release = await depot.modifierRelease(id, { debut, fin, iterations, name: lu.nom, role: ROLE_ECRIVAIN, ...(choix === undefined ? {} : { choix }) });
        return release === null ? refus(requete, reponse, "RELEASE_UNKNOWN") : enReponse(release);
      } catch (erreur) {
        if (!(erreur instanceof BaseIndisponible)) throw erreur;
        return indisponible(requete, reponse, erreur);
      }
    },
  );

  // The event plan of a release (mothra-bigroom-event-plan, tasks 4.3 and 4.6): its event date, the warnings, the milestones and the syncs, from the model
  // copied into the release. A release without its copy answers 409 until the first write of its event date.
  instance.get(
    ROUTE_RELEASES + "/:releaseId/event-plan",
    { schema: nettoyer({ headers: SchemaEnTete, params: SchemaParamsRelease, response: { 200: SchemaPlan, ...reponsesEvenement } }), errorHandler: gererErreur },
    async (requete, reponse) => {
      if (modeleEnVigueur === null) return modeleInvalide(requete, reponse);
      try {
        const evenement = await depot.lireEvenement((requete.params as { releaseId: string }).releaseId);
        if (evenement === null) return refus(requete, reponse, "RELEASE_UNKNOWN");
        if (evenement.modele === null) {
          requete.log.error({ code: "BIG_ROOM_RELEASE_WITHOUT_MODEL" }, "request refused");
          return reponse.code(409).send({ error: "BIG_ROOM_RELEASE_WITHOUT_MODEL" });
        }
        const cycle = enCycle(evenement, evenement.modele);
        return { dateEvenement: cycle.dateEvenement, avertissements: avecAvertissementSynchro(evenement.modele, evenement.release, avecAvertissementFeries(evenement.modele, cycle.avertissements)), jalons: jalonsDe(cycle), synchros: synchrosDe(cycle) };
      } catch (erreur) {
        if (!(erreur instanceof BaseIndisponible)) throw erreur;
        return indisponible(requete, reponse, erreur);
      }
    },
  );

  // The event date, set by the organiser: dated, insert only, never refused for its placement (a holiday or a leave period is a warning code).
  instance.put(
    ROUTE_RELEASES + "/:releaseId/event-date",
    { schema: nettoyer({ headers: SchemaEnTete, params: SchemaParamsRelease, body: SchemaCorpsDate, response: { 200: SchemaDateEcrite, ...reponsesEvenement } }), errorHandler: gererErreur },
    async (requete, reponse) => {
      if (modeleEnVigueur === null) return modeleInvalide(requete, reponse);
      const { date } = requete.body as { date: string };
      if (!estDateValide(date)) return requeteInvalide(requete, reponse);
      try {
        const evenement = await depot.ecrireDateEvenement((requete.params as { releaseId: string }).releaseId, date, ROLE_ECRIVAIN, modeleEnVigueur);
        if (evenement === null) return refus(requete, reponse, "RELEASE_UNKNOWN");
        const modele = evenement.modele ?? modeleEnVigueur;
        return { dateEvenement: evenement.dateEvenement ?? date, avertissements: avecAvertissementFeries(modele, avertissementsDateEvenement({ date, feries: feriesDuModele(modele), conges: congesDuModele(modele) })) };
      } catch (erreur) {
        if (!(erreur instanceof BaseIndisponible)) throw erreur;
        return indisponible(requete, reponse, erreur);
      }
    },
  );

  // The annual calendar: the releases that start in the year, each with its event date, milestones and syncs, in the order of their start.
  instance.get(
    ROUTE_CALENDRIER_ANNUEL,
    { schema: nettoyer({ headers: SchemaEnTete, querystring: SchemaAnneeDemandee, response: { 200: SchemaAnnee, ...reponsesEvenement } }), errorHandler: gererErreur },
    async (requete, reponse) => {
      if (modeleEnVigueur === null) return modeleInvalide(requete, reponse);
      const { year } = requete.query as { year: string };
      try {
        // A release counts for the year when its dates overlap it; one without its copied model refuses the whole year, before any date is composed.
        const evenements = (await depot.lireEvenements(year)).filter((e) => e.release.debut <= `${year}-12-31` && e.release.fin >= `${year}-01-01`);
        if (evenements.some((e) => e.modele === null)) {
          requete.log.error({ code: "BIG_ROOM_RELEASE_WITHOUT_MODEL" }, "request refused");
          return reponse.code(409).send({ error: "BIG_ROOM_RELEASE_WITHOUT_MODEL" });
        }
        evenements.sort((a, b) => (a.release.debut < b.release.debut ? -1 : a.release.debut > b.release.debut ? 1 : 0));
        return {
          cycles: evenements.map((evenement) => {
            const modele = evenement.modele ?? modeleEnVigueur;
            const cycle = enCycle(evenement, modele);
            return { id: cycle.id, debut: cycle.debut, fin: cycle.fin, dateEvenement: cycle.dateEvenement, avertissements: avecAvertissementSynchro(modele, evenement.release, avecAvertissementFeries(modele, cycle.avertissements)), jalons: jalonsDe(cycle), synchros: synchrosDe(cycle) };
          }),
        };
      } catch (erreur) {
        if (!(erreur instanceof BaseIndisponible)) throw erreur;
        return indisponible(requete, reponse, erreur);
      }
    },
  );

  // The documents of the event (mothra-bigroom-event-documents, tasks 5.4): the data of the five documents of a release, from its copied model and its event
  // date only (no flow, no epic, no team, no capacity, no load), under a closed schema. The texts are composed in the browser, in the interface language. A
  // read: nothing is written and nothing leaves the server. The same data serve the five documents, the name in the path only being checked.
  instance.get(
    ROUTE_RELEASES + "/:releaseId/documents/:document",
    { schema: nettoyer({ headers: SchemaEnTete, params: SchemaParamsDocument, response: { 200: SchemaDocuments, ...reponsesEvenement } }), errorHandler: gererErreur },
    async (requete, reponse) => {
      if (modeleEnVigueur === null) return modeleInvalide(requete, reponse);
      try {
        const evenement = await depot.lireEvenement((requete.params as { releaseId: string }).releaseId);
        if (evenement === null) return refus(requete, reponse, "RELEASE_UNKNOWN");
        if (evenement.modele === null) {
          requete.log.error({ code: "BIG_ROOM_RELEASE_WITHOUT_MODEL" }, "request refused");
          return reponse.code(409).send({ error: "BIG_ROOM_RELEASE_WITHOUT_MODEL" });
        }
        const donnees = composerDonneesDocuments({
          modele: evenement.modele,
          release: { ...evenement.release, dateEvenement: evenement.dateEvenement },
          sequence: evenement.sequence ?? 0,
          feries: feriesDuModele(evenement.modele),
        });
        return {
          release: donnees.release,
          eventDate: donnees.eventDate,
          sequence: donnees.sequence,
          timeZone: donnees.timeZone,
          mode: donnees.agenda.mode ?? null,
          rules: [...(donnees.agenda.rules ?? [])],
          days: donnees.agenda.days.map((jour) => ({ date: jour.date ?? "", sessions: jour.sessions, warnings: jour.warnings })),
          milestones: donnees.milestones.map((m) => ({ milestone: m.milestone, role: m.role, date: m.date, necessity: m.necessity, code: m.code ?? null })),
          syncs: donnees.syncs.map((s) => ({ kind: s.kind, level: s.level, date: s.date ?? "", start: s.start, minutes: s.minutes, code: s.code ?? null })),
          readiness: { date: donnees.readiness.date, criteria: [...donnees.readiness.criteria] },
          roles: [...donnees.roles],
        };
      } catch (erreur) {
        if (!(erreur instanceof BaseIndisponible)) throw erreur;
        return indisponible(requete, reponse, erreur);
      }
    },
  );

  // The proposals (BR27): two reads that write nothing. The date proposal reads the copy of the release, or the model in force while it holds none (it precedes
  // the first write of the event date that poses the copy, so it is never a 409); a leave period never moves it.
  instance.get(
    ROUTE_RELEASES + "/:releaseId/event-date-proposal",
    { schema: nettoyer({ headers: SchemaEnTete, params: SchemaParamsRelease, response: { 200: SchemaPropositionDate, 400: reponsesEvenement[400], 422: reponsesEvenement[422], 500: Reponse500Modele, 503: reponsesEvenement[503] } }), errorHandler: gererErreur },
    async (requete, reponse) => {
      if (modeleEnVigueur === null) return modeleInvalide(requete, reponse);
      try {
        const evenement = await depot.lireEvenement((requete.params as { releaseId: string }).releaseId);
        if (evenement === null) return refus(requete, reponse, "RELEASE_UNKNOWN");
        const modele = evenement.modele ?? modeleEnVigueur;
        // The next cycle is the release that starts the earliest after the end of this one.
        const suivantes = (await depot.lireReleases(evenement.release.fin)).filter((r) => r.debut > evenement.release.fin).sort((a, b) => (a.debut < b.debut ? -1 : a.debut > b.debut ? 1 : 0));
        if (suivantes.length === 0) return { date: null };
        return { date: proposerDateEvenement({ debutCycleSuivant: suivantes[0]!.debut, feries: feriesDuModele(modele), conges: [] }) };
      } catch (erreur) {
        if (!(erreur instanceof BaseIndisponible)) throw erreur;
        return indisponible(requete, reponse, erreur);
      }
    },
  );

  instance.get(
    ROUTE_CALENDRIER_ANNUEL + "/proposal",
    { schema: nettoyer({ headers: SchemaEnTete, querystring: SchemaAnneeDemandee, response: { 200: SchemaPropositionAnnee, 400: reponsesEvenement[400], 500: Reponse500Modele } }), errorHandler: gererErreur },
    async (requete, reponse) => {
      if (modeleEnVigueur === null) return modeleInvalide(requete, reponse);
      const { year } = requete.query as { year: string };
      // The first cycle starts on the first Monday of the year; the number of cycles is the length of the cadence, never an input.
      const cadence = modeleEnVigueur.cadence as { iterationsPerCycle: number[]; transitionIterations: number; eventWeekWithoutIteration: boolean };
      return { releases: proposerAnnee({ debut: premierLundiDeLAnnee(Number(year)), longueur, cadence }) };
    },
  );
}
