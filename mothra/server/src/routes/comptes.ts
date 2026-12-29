// The account routes and `GET /api/me` (design L8, L5, L4, task 9.1): `GET /api/accounts`, `POST /api/accounts`, `PUT /api/accounts/:id/roles`
// and `DELETE /api/accounts/:id`, all reserved to the administrator (the action `manage_accounts`, checked by the one guard of the server before the
// handler runs), and `GET /api/me`, which any known caller reads for themselves (`read_self`). Request and response schemas come from the
// contract; codes only in the answers. The roles accepted in a body are the grantable ones (`admin` is outside the schema: 400, and the `admin` row
// is never written nor removed by a route). The identifier judge refuses the shape of an e-mail address or of a ticket key and, with the judged
// names given by the caller (`motifsIdentifiants`: the patterns of the single source of names, served at start, task 9.4), a name as a whole word;
// the refusal says no reason and echoes nothing. This module reaches the storage through the interface `DepotComptes` only: no SQL, no driver, no
// environment. Logs: a code only, never an identifier nor a role.
import {
  SchemaChangementRoles,
  SchemaCompte,
  SchemaCompteSupprime,
  SchemaCreationCompte,
  SchemaListeComptes,
  identifiantRefuseParLaForme,
  ligneCorrespond,
  MOTIF_IDENTIFIANT_COMPTE,
} from "@mothra/contract";
import type { FastifyError, FastifyInstance, FastifyReply, FastifyRequest } from "fastify";
import Type from "typebox";

import { BaseIndisponible } from "../db/acces.ts";
import type { CompteStocke, DepotComptes, DepotContests, DepotUtilisateurs, SheetStore } from "../fiches/depot.ts";
import { EN_TETE_UTILISATEUR, MOTIF_UTILISATEUR } from "./fiches.ts";
import { estAdministrateurDesigne, nettoyer } from "./serveur.ts";

export interface OptionsComptes {
  depot: DepotComptes & DepotUtilisateurs;
  // The compiled patterns of the judged names (the single source of names, task 9.4): an identifier that holds one as a whole word is refused.
  // Never a list the routes read themselves. Without names (a test, or before task 9.4), the shapes alone are judged.
  motifsIdentifiants: readonly RegExp[];
}

const Erreur = <C extends string>(code: C) => Type.Object({ error: Type.Literal(code) }, { additionalProperties: false });

// The only role refused in Hydra (design L13; R-20261115-78, K1 and K2): `management` stays a grantable role of the contract and passes the request
// schema; the condition refuses it, on both routes that write roles, after the role guard and before any read or write of the storage.
// Replaces: nothing. Removal: by the change that reserves the exploration routes, in the same branch (L13), with the same refusal of the tool.
const ROLE_REFUSE_DANS_HYDRA = "management";

// The functions of the storage the routes need; a storage that lacks one is refused at registration (no fallback that would grant or hide an account).
const FONCTIONS_REQUISES = ["rolesDe", "estAdministrateur", "listerComptes", "creerCompte", "definirRoles", "supprimerCompte"] as const;

// The answer of an account: the declared fields and nothing else.
const vue = (compte: CompteStocke): CompteStocke => ({ id: compte.id, roles: [...compte.roles], admin: compte.admin });

// Any 4xx error of the framework (malformed JSON, unsupported media type, body too large) is an invalid request (400), a code and no framework
// text; anything else is INTERNAL, as everywhere.
const gererErreur = (erreur: FastifyError, requete: FastifyRequest, reponse: FastifyReply) => {
  const statut = erreur.statusCode;
  if (typeof statut === "number" && statut >= 400 && statut < 500) {
    requete.log.error({ code: "INVALID_REQUEST" }, "request refused");
    return reponse.code(400).send({ error: "INVALID_REQUEST" });
  }
  requete.log.error({ code: "INTERNAL" }, "request failed");
  return reponse.code(500).send({ error: "INTERNAL" });
};

// The part of the sheet storage that says which identifiers the sheets still hold.
export type CitingSheets = Pick<SheetStore, "lister" | "lire"> & Partial<DepotContests>;

const STORED_STATES = ["draft", "reviewed", "published", "replaced"] as const;

// Authority over a sheet is the equality of the identifier, and a deleted account leaves its identifier in the sheets: an identifier still
// held by a sheet or a contest is not given to a new account.
async function identifierCited(sheets: CitingSheets, identifier: string): Promise<boolean> {
  for (const state of STORED_STATES) {
    for (const { id } of await sheets.lister(state, null)) {
      const sheet = await sheets.lire(id);
      if (sheet !== null && [sheet.createdBy, sheet.reviewedBy, sheet.published?.publishedBy].includes(identifier)) return true;
      const contests = (await sheets.listContests?.(id)) ?? [];
      if (contests.some((contest) => contest.contester === identifier)) return true;
    }
  }
  return false;
}

export function enregistrerComptes(instance: FastifyInstance, options: OptionsComptes, administrateur: string | null, sheets?: CitingSheets): void {
  const { depot, motifsIdentifiants } = options;
  // Refusal by default (as the sheet routes, task 5.3): a storage without the roles or the account functions would leave the routes without source.
  for (const fonction of FONCTIONS_REQUISES) {
    if (typeof (depot as unknown as Record<string, unknown>)[fonction] !== "function") {
      throw new Error(`${fonction} obligatoire : les routes des comptes ne sont jamais enregistrées sur un stockage sans les fonctions des comptes`);
    }
  }

  // The header, declared in the schema of every route: a missing or malformed value is a schema violation, answered 400 like any other. Built here,
  // never at the top of the module: `fiches.ts`, which owns the pattern, imports the server module, which imports this one (a cycle of imports
  // where a constant of `fiches.ts` is not yet initialised when this module is evaluated).
  const SchemaEnTete = Type.Object({ [EN_TETE_UTILISATEUR]: Type.String({ pattern: MOTIF_UTILISATEUR.source }) });
  const SchemaIdentifiantDeChemin = Type.Object({ id: Type.String({ pattern: `^${MOTIF_IDENTIFIANT_COMPTE}$` }) });
  const invalide = (reponse: FastifyReply) => reponse.code(400).send({ error: "INVALID_REQUEST" });
  const indisponible = (requete: FastifyRequest, reponse: FastifyReply) => {
    requete.log.error({ code: "DATABASE_UNAVAILABLE" }, "request failed");
    return reponse.code(503).send({ error: "DATABASE_UNAVAILABLE" });
  };
  const refuser = (requete: FastifyRequest, reponse: FastifyReply, statut: 404 | 409 | 422, code: string) => {
    // A code only, never the identifier nor a role.
    requete.log.error({ code }, "request refused");
    return reponse.code(statut).send({ error: code });
  };
  // The identifier judge (L8): the shape of a ticket key or of an e-mail address, then the judged names as whole words.
  const identifiantRefuse = (identifiant: string): boolean => identifiantRefuseParLaForme(identifiant) || ligneCorrespond(motifsIdentifiants, identifiant);

  const reponses403 = Type.Union([Erreur("UNKNOWN_USER"), Erreur("ROLE_REQUIRED")]);

  instance.get(
    "/api/accounts",
    {
      attachValidation: true,
      errorHandler: gererErreur,
      schema: nettoyer({
        headers: SchemaEnTete,
        response: { 200: SchemaListeComptes, 400: Erreur("INVALID_REQUEST"), 403: reponses403, 503: Erreur("DATABASE_UNAVAILABLE") },
      }),
    },
    async (requete, reponse) => {
      if (requete.validationError !== undefined) return invalide(reponse);
      try {
        return { accounts: (await depot.listerComptes()).map(vue) };
      } catch (erreur) {
        if (erreur instanceof BaseIndisponible) return indisponible(requete, reponse);
        throw erreur;
      }
    },
  );

  instance.post(
    "/api/accounts",
    {
      attachValidation: true,
      errorHandler: gererErreur,
      schema: nettoyer({
        headers: SchemaEnTete,
        body: SchemaCreationCompte,
        response: {
          200: SchemaCompte,
          400: Erreur("INVALID_REQUEST"),
          403: reponses403,
          409: Erreur("ACCOUNT_EXISTS"),
          422: Type.Union([Erreur("IDENTIFIER_REFUSED"), Erreur("ROLE_REFUSED_IN_HYDRA")]),
          503: Erreur("DATABASE_UNAVAILABLE"),
        },
      }),
    },
    async (requete, reponse) => {
      if (requete.validationError !== undefined) return invalide(reponse);
      const { id, roles } = requete.body as { id: string; roles: string[] };
      // After the guard (ROLE_REQUIRED first) and the request schema, before any read or write: the role refused in Hydra (L13), then the identifier
      // judge, then the existing account.
      if (roles.includes(ROLE_REFUSE_DANS_HYDRA)) return refuser(requete, reponse, 422, "ROLE_REFUSED_IN_HYDRA");
      if (identifiantRefuse(id)) return refuser(requete, reponse, 422, "IDENTIFIER_REFUSED");
      try {
        if (sheets !== undefined && (await identifierCited(sheets, id))) return refuser(requete, reponse, 409, "ACCOUNT_EXISTS");
        const compte = await depot.creerCompte(id, roles);
        if (compte === null) return refuser(requete, reponse, 409, "ACCOUNT_EXISTS");
        return vue(compte);
      } catch (erreur) {
        if (erreur instanceof BaseIndisponible) return indisponible(requete, reponse);
        throw erreur;
      }
    },
  );

  instance.put(
    "/api/accounts/:id/roles",
    {
      attachValidation: true,
      errorHandler: gererErreur,
      schema: nettoyer({
        headers: SchemaEnTete,
        params: SchemaIdentifiantDeChemin,
        body: SchemaChangementRoles,
        response: {
          200: SchemaCompte,
          400: Erreur("INVALID_REQUEST"),
          403: reponses403,
          404: Erreur("UNKNOWN_ACCOUNT"),
          422: Erreur("ROLE_REFUSED_IN_HYDRA"),
          503: Erreur("DATABASE_UNAVAILABLE"),
        },
      }),
    },
    async (requete, reponse) => {
      if (requete.validationError !== undefined) return invalide(reponse);
      const { id } = requete.params as { id: string };
      const { roles } = requete.body as { roles: string[] };
      // The role refused in Hydra (L13): before the account is looked up, so before UNKNOWN_ACCOUNT, and nothing is written.
      if (roles.includes(ROLE_REFUSE_DANS_HYDRA)) return refuser(requete, reponse, 422, "ROLE_REFUSED_IN_HYDRA");
      try {
        const compte = await depot.definirRoles(id, roles);
        if (compte === null) return refuser(requete, reponse, 404, "UNKNOWN_ACCOUNT");
        return vue(compte);
      } catch (erreur) {
        if (erreur instanceof BaseIndisponible) return indisponible(requete, reponse);
        throw erreur;
      }
    },
  );

  instance.delete(
    "/api/accounts/:id",
    {
      attachValidation: true,
      errorHandler: gererErreur,
      schema: nettoyer({
        headers: SchemaEnTete,
        params: SchemaIdentifiantDeChemin,
        response: {
          200: SchemaCompteSupprime,
          400: Erreur("INVALID_REQUEST"),
          403: reponses403,
          404: Erreur("UNKNOWN_ACCOUNT"),
          409: Erreur("ADMIN_PROTECTED"),
          503: Erreur("DATABASE_UNAVAILABLE"),
        },
      }),
    },
    async (requete, reponse) => {
      if (requete.validationError !== undefined) return invalide(reponse);
      const { id } = requete.params as { id: string };
      try {
        const resultat = await depot.supprimerCompte(id);
        if (resultat === "unknown") return refuser(requete, reponse, 404, "UNKNOWN_ACCOUNT");
        if (resultat === "admin_protected") return refuser(requete, reponse, 409, "ADMIN_PROTECTED");
        return { deleted: true as const };
      } catch (erreur) {
        if (erreur instanceof BaseIndisponible) return indisponible(requete, reponse);
        throw erreur;
      }
    },
  );

  // The caller reads their own roles (`read_self`): the guard has already answered 400, UNKNOWN_USER; never another identifier than the header's.
  instance.get(
    "/api/me",
    {
      attachValidation: true,
      errorHandler: gererErreur,
      schema: nettoyer({
        headers: SchemaEnTete,
        response: { 200: SchemaCompte, 400: Erreur("INVALID_REQUEST"), 403: reponses403, 503: Erreur("DATABASE_UNAVAILABLE") },
      }),
    },
    async (requete, reponse) => {
      if (requete.validationError !== undefined) return invalide(reponse);
      const identifiant = requete.headers[EN_TETE_UTILISATEUR];
      if (typeof identifiant !== "string" || !MOTIF_UTILISATEUR.test(identifiant)) return invalide(reponse);
      try {
        const roles = await depot.rolesDe(identifiant);
        return { id: identifiant, roles, admin: await estAdministrateurDesigne(depot, identifiant, administrateur) };
      } catch (erreur) {
        if (erreur instanceof BaseIndisponible) return indisponible(requete, reponse);
        throw erreur;
      }
    },
  );
}
