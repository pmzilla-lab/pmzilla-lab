// The routes of the "Small numbers" setting (masking-optional D6), reserved to the designated administrator (action `manage_small_numbers`,
// guarded by the server). The body is checked by hand, so that nothing is coerced. Logs: a code only.
import { SEUIL_MAX, SEUIL_MIN, SEUIL_PROPOSE } from "@mothra/contract";
import type { ReglagePetitsNombres } from "@mothra/contract";
import type { FastifyError, FastifyInstance, FastifyReply, FastifyRequest } from "fastify";
import Type from "typebox";

import { BaseIndisponible } from "../db/acces.ts";
import type { SmallNumbersStorage } from "../small-numbers/storage.ts";
import { Reponse500 } from "./refus-masquage.ts";
import { nettoyer } from "./serveur.ts";

export const ROUTE_SMALL_NUMBERS = "/api/settings/small-numbers";

const errorSchema = <C extends string>(code: C) => Type.Object({ error: Type.Literal(code) }, { additionalProperties: false });
const settingSchema = Type.Object({ enabled: Type.Boolean(), threshold: Type.Integer() }, { additionalProperties: false });
const responses = { 200: settingSchema, 400: errorSchema("INVALID_REQUEST"), 500: Reponse500, 503: errorSchema("DATABASE_UNAVAILABLE") };

function parseSetting(body: unknown): ReglagePetitsNombres | null {
  if (typeof body !== "object" || body === null || Object.keys(body).length !== 2) return null;
  const { enabled, threshold } = body as Record<string, unknown>;
  if (typeof enabled !== "boolean" || typeof threshold !== "number" || !Number.isInteger(threshold)) return null;
  return threshold < SEUIL_MIN || threshold > SEUIL_MAX ? null : { enabled, threshold };
}

export function registerSmallNumbers(instance: FastifyInstance, storage: SmallNumbersStorage): void {
  const invalid = (request: FastifyRequest, reply: FastifyReply) => {
    request.log.error({ code: "INVALID_REQUEST" }, "request refused");
    return reply.code(400).send({ error: "INVALID_REQUEST" });
  };
  const errorHandler = (error: FastifyError, request: FastifyRequest, reply: FastifyReply) => {
    if (error instanceof BaseIndisponible) {
      request.log.error({ code: "DATABASE_UNAVAILABLE" }, "request failed");
      return reply.code(503).send({ error: "DATABASE_UNAVAILABLE" });
    }
    if (typeof error.statusCode === "number" && error.statusCode >= 400 && error.statusCode < 500) return invalid(request, reply);
    request.log.error({ code: "INTERNAL" }, "request failed");
    return reply.code(500).send({ error: "INTERNAL" });
  };

  instance.get(ROUTE_SMALL_NUMBERS, { errorHandler, schema: nettoyer({ response: responses }) }, async () => {
    const setting = await storage.readSmallNumbers();
    return setting ?? { enabled: false, threshold: SEUIL_PROPOSE };
  });

  instance.put(ROUTE_SMALL_NUMBERS, { errorHandler, schema: nettoyer({ body: Type.Unknown(), response: responses }) }, async (request, reply) => {
    const setting = parseSetting(request.body);
    if (setting === null) return invalid(request, reply);
    await storage.writeSmallNumbers(setting);
    return setting;
  });
}
