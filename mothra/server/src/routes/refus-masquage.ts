// The answer of the refusal of a closed view on real data (design V2, task 15.4a): HTTP 500 with the code and the reason of CP5, codes only,
// no view name, no count; the log holds the code and the reason only. One place, called by every route that reads a view.
// Replaces: nothing. Removal: with the entries of the list (V1).
import type { FastifyReply, FastifyRequest } from "fastify";
import Type from "typebox";

export const SchemaMaskingRefused = Type.Object(
  { error: Type.Literal("MASKING_REFUSED"), reason: Type.Literal("masking_not_guaranteed") },
  { additionalProperties: false },
);

export const SchemaInterne = Type.Object({ error: Type.Literal("INTERNAL") }, { additionalProperties: false });

// The 500 answers a route declares: the internal error and the refusal.
export const Reponse500 = Type.Union([SchemaInterne, SchemaMaskingRefused]);

export function repondreRefusMasquage(requete: FastifyRequest, reponse: FastifyReply) {
  requete.log.error({ code: "MASKING_REFUSED", reason: "masking_not_guaranteed" }, "request refused");
  return reponse.code(500).send({ error: "MASKING_REFUSED", reason: "masking_not_guaranteed" });
}
