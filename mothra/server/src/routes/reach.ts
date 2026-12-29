// The routes of the reach of the work by release (mothra-reach-by-release, design D2, D3, D7): the declaration and the product reading, both for the
// account role `agile_lead` (the matrix of `serveur.ts`). On the real dataset both answer 404 NOT_FOUND before any validation, role check or
// storage access (H-11). Logs: a code only, never a value of the request.
import type { LireSeuil } from "@mothra/contract";
import { validateReachDeclaration } from "@mothra/contract/reach";
import type { FastifyError, FastifyInstance, FastifyReply, FastifyRequest } from "fastify";
import Type from "typebox";

import type { DepotBigRoom } from "../big-room/depot.ts";
import { BaseIndisponible } from "../db/acces.ts";
import type { DepotReach } from "../reach/depot.ts";
import { isReadable, readProductReach } from "../reach/service.ts";
import { nettoyer } from "./serveur.ts";

export interface OptionsReach {
  depot: DepotReach;
  // The dataset fixed at the start: `real` closes both routes. Removal: by a dated decision of the author, in its own change.
  jeu: "synthetic" | "real";
}

export const ROUTE_DECLARATIONS = "/api/reach/releases/:release/declarations";
export const ROUTE_REACH_PRODUCT = "/api/reach/products/:product";

// The caller's header and its pattern, copied as in `big-room.ts` (import cycle with `serveur.ts`).
const EN_TETE_UTILISATEUR = "x-mothra-user";
const MOTIF_UTILISATEUR = /^[a-z0-9][a-z0-9_-]{0,63}$/;

const Erreur = <C extends string>(code: C) => Type.Object({ error: Type.Literal(code) }, { additionalProperties: false });
const SchemaEnTete = Type.Object({ [EN_TETE_UTILISATEUR]: Type.String({ pattern: MOTIF_UTILISATEUR.source }) });
const SchemaCell = Type.Object(
  { state: Type.String(), value: Type.Optional(Type.Integer()), reason: Type.Optional(Type.String()) },
  { additionalProperties: false },
);
const SchemaCells = Type.Object({ solution: SchemaCell, need: SchemaCell, outcome: SchemaCell }, { additionalProperties: false });
const SchemaReading = Type.Object(
  {
    product: Type.String(),
    releases: Type.Array(
      Type.Object(
        {
          release: Type.String(),
          releaseDate: Type.String(),
          state: Type.String(),
          total: Type.Optional(SchemaCell),
          counts: Type.Optional(SchemaCells),
          shares: Type.Optional(SchemaCells),
        },
        { additionalProperties: false },
      ),
    ),
    trend: Type.Object({ drawn: Type.Boolean(), reason: Type.Optional(Type.String()), heldBackByMasking: Type.Optional(Type.Boolean()), gaps: Type.Array(Type.String()) }, { additionalProperties: false }),
    limits: Type.Array(Type.String()),
    competingExplanations: Type.Array(Type.String()),
  },
  { additionalProperties: false },
);
const SchemaDeclared = Type.Object({ release: Type.String(), declaredAt: Type.String() }, { additionalProperties: false });

export function registerReach(instance: FastifyInstance, options: OptionsReach, bigRoom: DepotBigRoom, lireSeuil: LireSeuil): void {
  const { depot } = options;
  const closed = async (requete: FastifyRequest, reponse: FastifyReply) => {
    if (options.jeu !== "synthetic") {
      requete.log.error({ code: "NOT_FOUND" }, "request refused");
      return reponse.code(404).send({ error: "NOT_FOUND" });
    }
    return undefined;
  };
  const refuse = (requete: FastifyRequest, reponse: FastifyReply, status: 400 | 403 | 404, code: string) => {
    requete.log.error({ code }, "request refused");
    return reponse.code(status).send({ error: code });
  };
  const failed = (requete: FastifyRequest, reponse: FastifyReply, erreur: unknown) => {
    if (!(erreur instanceof BaseIndisponible)) throw erreur;
    requete.log.error({ code: "DATABASE_UNAVAILABLE" }, "request failed");
    return reponse.code(503).send({ error: "DATABASE_UNAVAILABLE" });
  };
  const errorHandler = (erreur: FastifyError, requete: FastifyRequest, reponse: FastifyReply) => {
    const status = erreur.statusCode;
    if (typeof status === "number" && status >= 400 && status < 500) return refuse(requete, reponse, 400, "INVALID_REQUEST");
    requete.log.error({ code: "INTERNAL" }, "request failed");
    return reponse.code(500).send({ error: "INTERNAL" });
  };
  const errors = {
    400: Erreur("INVALID_REQUEST"),
    404: Erreur("NOT_FOUND"),
    503: Erreur("DATABASE_UNAVAILABLE"),
  };

  instance.post(
    ROUTE_DECLARATIONS,
    {
      schema: nettoyer({
        headers: SchemaEnTete,
        params: Type.Object({ release: Type.String({ maxLength: 64 }) }),
        body: Type.Unknown(),
        response: { 200: SchemaDeclared, 201: SchemaDeclared, ...errors },
      }),
      onRequest: closed,
      errorHandler,
    },
    async (requete, reponse) => {
      const verdict = validateReachDeclaration(requete.body);
      if (!verdict.ok) return refuse(requete, reponse, 400, verdict.code);
      const { release } = requete.params as { release: string };
      try {
        const stored = await bigRoom.lireRelease(release);
        if (stored === null) return refuse(requete, reponse, 404, "NOT_FOUND");
        const seen = new Set((await bigRoom.lireOrganisation()).equipesVues);
        if (!isReadable(stored, seen)) return refuse(requete, reponse, 403, "OUTSIDE_WRITE_SCOPE");
        const { declaredAt } = await depot.insererDeclaration(release, verdict.counts);
        return reponse.code(201).send({ release, declaredAt });
      } catch (erreur) {
        return failed(requete, reponse, erreur);
      }
    },
  );

  instance.get(
    ROUTE_REACH_PRODUCT,
    {
      schema: nettoyer({
        headers: SchemaEnTete,
        params: Type.Object({ product: Type.String({ maxLength: 64 }) }),
        querystring: Type.Object({ scope: Type.Optional(Type.String()) }, { additionalProperties: false }),
        response: { 200: SchemaReading, ...errors },
      }),
      onRequest: closed,
      errorHandler,
    },
    async (requete, reponse) => {
      // The product scope only (H-4): any other value of `scope`, the empty one included, is refused.
      const { scope } = requete.query as { scope?: string };
      if (scope !== undefined && scope !== "product") return refuse(requete, reponse, 400, "INVALID_REQUEST");
      const { product } = requete.params as { product: string };
      try {
        return { product, ...(await readProductReach(depot, bigRoom, product, await lireSeuil())) };
      } catch (erreur) {
        return failed(requete, reponse, erreur);
      }
    },
  );
}
