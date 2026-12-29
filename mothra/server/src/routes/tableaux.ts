// The route of the dashboard "lead time against cycle time" (design D24, D29 additions of 2026-10-31, task 19.6): `GET /api/dashboards/lead_cycle`
// answers `ReponseLeadCycle` of the contract. Every answer of a dashboard goes through `servirTableau` of
// the service layer (a static test checks it): the route decides nothing and formats nothing.
// Codes only in the answers; the log holds a code.
import { SchemaReponseLeadCycle, SeuilsNonFixes } from "@mothra/contract";
import { dernierTrimestreClos, etiquetteTrimestre } from "@mothra/contract";
import type { BacklogAgeAnswer, ReponseLeadCycle } from "@mothra/contract";
import type { FastifyError, FastifyInstance, FastifyReply, FastifyRequest } from "fastify";
import Type from "typebox";

import { BaseIndisponible } from "../db/acces.ts";
import type { ReadBacklog } from "../fiches/backlog.ts";
import { servirTableau } from "../service.ts";
import type { ModeDonnees } from "../service.ts";
import { SchemaRefusFiltres, aujourdhui as utcToday, lireFiltres } from "./filtres.ts";
import { Reponse500 } from "./refus-masquage.ts";
import { nettoyer } from "./serveur.ts";
import { mayServeTeamNames } from "./team-names.ts";
import type { RolesSource } from "./team-names.ts";

export const ROUTE_TABLEAU_LEAD_CYCLE = "/api/dashboards/lead_cycle";

export interface OptionsTableaux {
  // The answer of the dashboard from the views (the contract's function over the answer of the view).
  calculerTableau(): Promise<ReponseLeadCycle>;
  // The dataset and the team-name setting, fixed at the start.
  mode: ModeDonnees;
  // For the tests only: replaces the service entry. The start never gives it: the entry is `servirTableau` of the service layer.
  servir?: (reponse: ReponseLeadCycle, mode: ModeDonnees) => ReponseLeadCycle;
  // Whether the route is switched off (the start check found a collision of team identifiers, D29, task 19.8); read at each request. Absent: on.
  desactivees?(): boolean;
  // The backlog panel (mothra-slice-2); absent, its route is not registered.
  readBacklog?: ReadBacklog;
  // The day of the reading, `YYYY-MM-DD` (default: the UTC date); a test fixes it.
  aujourdhui?: () => string;
}

export const ROUTE_BACKLOG_AGE = "/api/dashboards/backlog_age";

// `GET /api/dashboards/backlog_age` (mothra-slice-2, design D4): the parameters of the shared filter bar, a range being optional. The answer is
// already in its served form, built by the contract.
function registerBacklog(instance: FastifyInstance, options: OptionsTableaux, readBacklog: ReadBacklog, roles: RolesSource | undefined): void {
  const today = options.aujourdhui ?? (() => utcToday());
  instance.get(
    ROUTE_BACKLOG_AGE,
    {
      errorHandler: gererErreur,
      schema: nettoyer({
        querystring: Type.Object({ team: Type.Optional(Type.Unknown()), from: Type.Optional(Type.String()), to: Type.Optional(Type.String()) }, { additionalProperties: false }),
        response: { 200: Type.Unsafe<BacklogAgeAnswer>({}), 400: Erreur("INVALID_REQUEST"), 422: SchemaRefusFiltres, 500: Reponse500, 503: Erreur("DATABASE_UNAVAILABLE") },
      }),
    },
    async (requete, reponse) => {
      const date = today();
      const query = requete.query as { team?: unknown; from?: string; to?: string };
      const ranged = query.from !== undefined || query.to !== undefined;
      // Without a range, the scope alone is checked, against a range that is always admitted: the last closed quarter.
      const last = etiquetteTrimestre(dernierTrimestreClos(date));
      const filters = lireFiltres(ranged ? query : { ...query, from: last, to: last }, date);
      if (!filters.ok) {
        requete.log.error({ code: filters.code }, "request refused");
        return reponse.code(422).send({ error: filters.code });
      }
      try {
        const named = await mayServeTeamNames(requete, options.mode.afficherNoms === true, roles);
        return await readBacklog(filters.scope, ranged ? filters.periods : undefined, date, named);
      } catch (erreur) {
        if (erreur instanceof BaseIndisponible) {
          requete.log.error({ code: "DATABASE_UNAVAILABLE" }, "request failed");
          return reponse.code(503).send({ error: "DATABASE_UNAVAILABLE" });
        }
        throw erreur;
      }
    },
  );
}

const Erreur = <C extends string>(code: C) => Type.Object({ error: Type.Literal(code) }, { additionalProperties: false });

const gererErreur = (erreur: FastifyError, requete: FastifyRequest, reponse: FastifyReply) => {
  if (erreur instanceof SeuilsNonFixes) {
    requete.log.error({ code: "THRESHOLDS_NOT_SET" }, "request refused");
    return reponse.code(409).send({ error: "THRESHOLDS_NOT_SET" });
  }
  const statut = erreur.statusCode;
  if (typeof statut === "number" && statut >= 400 && statut < 500) {
    requete.log.error({ code: "INVALID_REQUEST" }, "request refused");
    return reponse.code(400).send({ error: "INVALID_REQUEST" });
  }
  requete.log.error({ code: "INTERNAL" }, "request failed");
  return reponse.code(500).send({ error: "INTERNAL" });
};

export function enregistrerTableaux(instance: FastifyInstance, options: OptionsTableaux, roles?: RolesSource): void {
  const { calculerTableau, mode, desactivees } = options;
  const servir = options.servir ?? servirTableau;
  // Cut after a collision of team identifiers, like the sheets (D29): the existing 404 of the application. The test is on the route found
  // by the router (its pattern, after the decoding of the path), never on the raw URL. The hook is added before the route.
  instance.addHook("onRequest", async (requete, reponse) => {
    const route = requete.routeOptions.url;
    // The backlog panel is closed on real data, before any validation or read (R-1117, decision of the author, 27/12): a reading made before
    // the started items left the view, minus one made after, can give a small count. Provisional: R-1123 reopens the panel.
    const closedOnRealData = mode.jeu === "real" && route === ROUTE_BACKLOG_AGE;
    if (closedOnRealData || (desactivees?.() === true && (route === ROUTE_TABLEAU_LEAD_CYCLE || route === ROUTE_BACKLOG_AGE))) {
      requete.log.error({ code: "NOT_FOUND" }, "request refused");
      // A text payload: the response schema of the route (which has no 404) must not serialize this answer.
      return reponse.code(404).type("application/json; charset=utf-8").send(JSON.stringify({ error: "NOT_FOUND" }));
    }
    return undefined;
  });
  if (options.readBacklog !== undefined) registerBacklog(instance, options, options.readBacklog, roles);
  instance.get(
    ROUTE_TABLEAU_LEAD_CYCLE,
    {
      errorHandler: gererErreur,
      schema: nettoyer({
        // No query parameter: any one is an invalid request.
        querystring: Type.Object({}, { additionalProperties: false }),
        response: {
          200: SchemaReponseLeadCycle,
          400: Erreur("INVALID_REQUEST"),
          409: Erreur("THRESHOLDS_NOT_SET"),
          500: Reponse500,
          503: Erreur("DATABASE_UNAVAILABLE"),
        },
      }),
    },
    async (requete, reponse) => {
      try {
        const afficherNoms = await mayServeTeamNames(requete, mode.afficherNoms === true, roles);
        return servir(await calculerTableau(), { ...mode, afficherNoms });
      } catch (erreur) {
        if (erreur instanceof BaseIndisponible) {
          requete.log.error({ code: "DATABASE_UNAVAILABLE" }, "request failed");
          return reponse.code(503).send({ error: "DATABASE_UNAVAILABLE" });
        }
        throw erreur;
      }
    },
  );
}
