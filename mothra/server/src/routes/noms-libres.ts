// The control of the free names of the big room planning (mothra-bigroom-release-calendar, need 1b, BR50, ADR 0011): a product, a value stream or a release
// display name. Decided before any storage. The answer holds the field, the reason and, for a length, the count and the limit: never the text, which is not
// logged either. Two answers: 400 INVALID_REQUEST (not a text, or empty after trimming) and 400 TEXT_REFUSED.
import { NOM_PRODUIT_LONGUEUR_MAX, NOM_RELEASE_LONGUEUR_MAX, verifierNomLibre } from "@mothra/contract";
import type { FastifyReply, FastifyRequest } from "fastify";

export const LIMITE_NOM_PRODUIT = NOM_PRODUIT_LONGUEUR_MAX;
export const LIMITE_NOM_RELEASE = NOM_RELEASE_LONGUEUR_MAX;

export function requeteInvalide(requete: FastifyRequest, reponse: FastifyReply) {
  requete.log.error({ code: "INVALID_REQUEST" }, "request refused");
  return reponse.code(400).send({ error: "INVALID_REQUEST" });
}

// The name trimmed when it is accepted; null when the answer was sent (the caller returns it).
export function nomAccepte(valeur: unknown, limite: number, motifs: readonly RegExp[], requete: FastifyRequest, reponse: FastifyReply): string | null {
  if (typeof valeur !== "string" || valeur.trim() === "") {
    requeteInvalide(requete, reponse);
    return null;
  }
  const nom = valeur.trim();
  const verdict = verifierNomLibre(nom, motifs, limite);
  if (verdict.ok) return nom;
  requete.log.error({ code: "TEXT_REFUSED", field: "name", reason: verdict.reason }, "request refused");
  void reponse.code(400).send(
    verdict.count === undefined
      ? { error: "TEXT_REFUSED", field: "name", reason: verdict.reason }
      : { error: "TEXT_REFUSED", field: "name", reason: verdict.reason, count: verdict.count, limit: verdict.limit },
  );
  return null;
}
