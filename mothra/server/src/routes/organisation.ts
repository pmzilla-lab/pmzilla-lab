// The organisation page of the big room planning, need 1b (mothra-bigroom-release-calendar, task 3.17; design BR45, BR48): the products, their value streams and
// the attachment of the teams seen in the import to a value stream. Reserved to the designated administrator (the action `manage_organisation` of the rights
// matrix of the server). Every refusal is decided before any storage, in the order: schema (400), role (403, the guard), free name (400), then the reads.
// Logs: a code only, never a name, an identifier or a team.
import { SchemaNomRefuse } from "@mothra/contract";
import type { FastifyError, FastifyInstance, FastifyReply, FastifyRequest } from "fastify";
import Type from "typebox";

import { BaseIndisponible } from "../db/acces.ts";
import { NomDejaUtilise } from "../organisation/depot.ts";
import type { DepotOrganisation } from "../organisation/depot.ts";
import type { DepotUtilisateurs } from "../fiches/depot.ts";
import { LIMITE_NOM_PRODUIT, nomAccepte, requeteInvalide } from "./noms-libres.ts";
import { Reponse500 } from "./refus-masquage.ts";
import { nettoyer } from "./serveur.ts";

// The team-names setting of the instance and the names of the teams seen in the import (R-20261205-22): the opaque identifier is what the page works with, the
// name or else the lasting number is what it shows.
export interface NomsEquipes {
  ouvert(): boolean;
  nom(equipe: string): string | undefined;
}

export interface OptionsOrganisation {
  depot: DepotOrganisation;
  motifsNoms: readonly RegExp[];
  nomsEquipes: NomsEquipes;
}

export const ROUTE_ORGANISATION = "/api/organisation";
// As `big-room.ts`: the header and its pattern are copied, `serveur.ts` and this module import each other.
const EN_TETE_UTILISATEUR = "x-mothra-user";
const MOTIF_UTILISATEUR = /^[a-z0-9][a-z0-9_-]{0,63}$/;

const Erreur = <C extends string>(code: C) => Type.Object({ error: Type.Literal(code) }, { additionalProperties: false });
const SchemaEnTete = Type.Object({ [EN_TETE_UTILISATEUR]: Type.String({ pattern: MOTIF_UTILISATEUR.source }) });
const Identifiant = Type.String({ minLength: 1, maxLength: 64 });
// The name is a text checked by the route (an empty, blank or non-text name is 400 INVALID_REQUEST): the schema only requires it, with no coercion.
const SchemaCorpsNom = Type.Object({ name: Type.Unknown() }, { additionalProperties: false });
const SchemaCorpsModif = Type.Object({ name: Type.Optional(Type.Unknown()), retired: Type.Optional(Type.Literal(true)) }, { additionalProperties: false, minProperties: 1 });
const SchemaCorpsEquipe = Type.Object({ valueStreamId: Identifiant }, { additionalProperties: false });
const SchemaId = Type.Object({ id: Type.String() }, { additionalProperties: false });
const SchemaVide = Type.Object({}, { additionalProperties: false });
const SchemaFlux = Type.Object(
  { id: Type.String(), name: Type.String(), retired: Type.Boolean(), teams: Type.Array(Type.String()) },
  { additionalProperties: false },
);
const SchemaProduit = Type.Object(
  { id: Type.String(), name: Type.String(), retired: Type.Boolean(), valueStreams: Type.Array(SchemaFlux) },
  { additionalProperties: false },
);
const SchemaEquipe = Type.Object(
  { id: Type.String(), name: Type.Optional(Type.String()), teamNumber: Type.Optional(Type.Integer()), valueStreamId: Type.Union([Type.String(), Type.Null()]) },
  { additionalProperties: false },
);
const SchemaPage = Type.Object({ products: Type.Array(SchemaProduit), teams: Type.Array(SchemaEquipe) }, { additionalProperties: false });
const reponsesEcriture = (corps: unknown) => ({
  200: corps,
  400: Type.Union([Erreur("INVALID_REQUEST"), SchemaNomRefuse]),
  409: Erreur("PRODUCT_NAME_EXISTS"),
  422: Type.Union([Erreur("PRODUCT_UNKNOWN"), Erreur("TEAM_UNKNOWN")]),
  500: Reponse500,
  503: Erreur("DATABASE_UNAVAILABLE"),
});

// A request the schema refuses (undeclared field, bad form, header): an invalid request, the value never echoed; anything else is internal.
const gererErreur = (erreur: FastifyError, requete: FastifyRequest, reponse: FastifyReply) => {
  const statut = erreur.statusCode;
  if (typeof statut === "number" && statut >= 400 && statut < 500) return requeteInvalide(requete, reponse);
  requete.log.error({ code: "INTERNAL" }, "request failed");
  return reponse.code(500).send({ error: "INTERNAL" });
};

export function enregistrerOrganisation(instance: FastifyInstance, options: OptionsOrganisation, roles: Pick<DepotUtilisateurs, "rolesDe">): void {
  const { depot, motifsNoms, nomsEquipes } = options;
  if (typeof (depot as Partial<DepotOrganisation>).lireOrganisation !== "function") {
    throw new Error("depot obligatoire : les routes de l'organisation ne sont jamais enregistrées sans leur stockage");
  }
  const refus = (requete: FastifyRequest, reponse: FastifyReply, statut: 409 | 422, code: string) => {
    requete.log.error({ code }, "request refused");
    return reponse.code(statut).send({ error: code });
  };
  // Runs the handler; a storage failure is 503 and a name taken between the read and the write (the unique index) is 409.
  const proteger = async (requete: FastifyRequest, reponse: FastifyReply, corps: () => Promise<unknown>) => {
    try {
      return await corps();
    } catch (erreur) {
      if (erreur instanceof NomDejaUtilise) return refus(requete, reponse, 409, "PRODUCT_NAME_EXISTS");
      if (!(erreur instanceof BaseIndisponible)) throw erreur;
      requete.log.error({ code: "DATABASE_UNAVAILABLE" }, "request failed");
      return reponse.code(503).send({ error: "DATABASE_UNAVAILABLE" });
    }
  };
  const entete = { headers: SchemaEnTete };

  instance.get(
    ROUTE_ORGANISATION,
    { schema: nettoyer({ ...entete, response: { 200: SchemaPage, 400: Erreur("INVALID_REQUEST"), 500: Reponse500, 503: Erreur("DATABASE_UNAVAILABLE") } }), errorHandler: gererErreur },
    async (requete, reponse) =>
      proteger(requete, reponse, async () => {
        const org = await depot.lireOrganisation();
        // The names of the teams: the setting open and the caller holds the account role agile_lead (R-20261205-22); otherwise the lasting number.
        const appelant = String(requete.headers[EN_TETE_UTILISATEUR]);
        const avecNoms = nomsEquipes.ouvert() && (await roles.rolesDe(appelant)).includes("agile_lead");
        const rattachees = new Map<string, string>();
        for (const p of org.produits) for (const f of p.valueStreams) for (const t of f.teams) rattachees.set(t, f.id);
        const vues = [...new Set(org.equipesVues)];
        const numbers = await depot.numerosEquipes(vues);
        // The unattached teams first, then by number for every caller (design D6).
        const rank = (id: string) => numbers.get(id)!;
        vues.sort((a, b) => Number(rattachees.has(a)) - Number(rattachees.has(b)) || rank(a) - rank(b));
        const equipes = vues.map((id) => {
          const nom = avecNoms ? nomsEquipes.nom(id) : undefined;
          return { id, ...(nom === undefined ? { teamNumber: rank(id) } : { name: nom }), valueStreamId: rattachees.get(id) ?? null };
        });
        return { products: org.produits, teams: equipes };
      }),
  );

  instance.post(
    ROUTE_ORGANISATION + "/products",
    { schema: nettoyer({ ...entete, body: SchemaCorpsNom, response: reponsesEcriture(SchemaId) }), errorHandler: gererErreur },
    async (requete, reponse) => {
      const nom = nomAccepte((requete.body as { name: unknown }).name, LIMITE_NOM_PRODUIT, motifsNoms, requete, reponse);
      if (nom === null) return reponse;
      return proteger(requete, reponse, async () => {
        const org = await depot.lireOrganisation();
        if (org.produits.some((p) => !p.retired && p.name === nom)) return refus(requete, reponse, 409, "PRODUCT_NAME_EXISTS");
        return { id: await depot.creerProduit(nom) };
      });
    },
  );

  instance.put(
    ROUTE_ORGANISATION + "/products/:productId",
    { schema: nettoyer({ ...entete, params: Type.Object({ productId: Identifiant }), body: SchemaCorpsModif, response: reponsesEcriture(SchemaVide) }), errorHandler: gererErreur },
    async (requete, reponse) => {
      const corps = requete.body as { name?: unknown; retired?: true };
      const nom = corps.name === undefined ? undefined : nomAccepte(corps.name, LIMITE_NOM_PRODUIT, motifsNoms, requete, reponse);
      if (nom === null) return reponse;
      const id = (requete.params as { productId: string }).productId;
      return proteger(requete, reponse, async () => {
        const org = await depot.lireOrganisation();
        const produit = org.produits.find((p) => p.id === id && !p.retired);
        if (produit === undefined) return refus(requete, reponse, 422, "PRODUCT_UNKNOWN");
        if (nom !== undefined && org.produits.some((p) => !p.retired && p.id !== id && p.name === nom)) return refus(requete, reponse, 409, "PRODUCT_NAME_EXISTS");
        if (nom !== undefined) await depot.renommerProduit(id, nom);
        if (corps.retired === true) await depot.retirerProduit(id);
        return {};
      });
    },
  );

  instance.post(
    ROUTE_ORGANISATION + "/products/:productId/value-streams",
    { schema: nettoyer({ ...entete, params: Type.Object({ productId: Identifiant }), body: SchemaCorpsNom, response: reponsesEcriture(SchemaId) }), errorHandler: gererErreur },
    async (requete, reponse) => {
      const nom = nomAccepte((requete.body as { name: unknown }).name, LIMITE_NOM_PRODUIT, motifsNoms, requete, reponse);
      if (nom === null) return reponse;
      const id = (requete.params as { productId: string }).productId;
      return proteger(requete, reponse, async () => {
        const produit = (await depot.lireOrganisation()).produits.find((p) => p.id === id && !p.retired);
        if (produit === undefined) return refus(requete, reponse, 422, "PRODUCT_UNKNOWN");
        if (produit.valueStreams.some((f) => !f.retired && f.name === nom)) return refus(requete, reponse, 409, "PRODUCT_NAME_EXISTS");
        return { id: await depot.creerValueStream(id, nom) };
      });
    },
  );

  instance.put(
    ROUTE_ORGANISATION + "/value-streams/:valueStreamId",
    { schema: nettoyer({ ...entete, params: Type.Object({ valueStreamId: Identifiant }), body: SchemaCorpsModif, response: reponsesEcriture(SchemaVide) }), errorHandler: gererErreur },
    async (requete, reponse) => {
      const corps = requete.body as { name?: unknown; retired?: true };
      const nom = corps.name === undefined ? undefined : nomAccepte(corps.name, LIMITE_NOM_PRODUIT, motifsNoms, requete, reponse);
      if (nom === null) return reponse;
      const id = (requete.params as { valueStreamId: string }).valueStreamId;
      return proteger(requete, reponse, async () => {
        const org = await depot.lireOrganisation();
        const produit = org.produits.find((p) => p.valueStreams.some((f) => f.id === id && !f.retired));
        if (produit === undefined) return refus(requete, reponse, 422, "PRODUCT_UNKNOWN");
        if (nom !== undefined && produit.valueStreams.some((f) => !f.retired && f.id !== id && f.name === nom)) return refus(requete, reponse, 409, "PRODUCT_NAME_EXISTS");
        if (nom !== undefined) await depot.renommerValueStream(id, nom);
        if (corps.retired === true) await depot.retirerValueStream(id);
        return {};
      });
    },
  );

  instance.put(
    ROUTE_ORGANISATION + "/teams/:teamId",
    { schema: nettoyer({ ...entete, params: Type.Object({ teamId: Identifiant }), body: SchemaCorpsEquipe, response: reponsesEcriture(SchemaVide) }), errorHandler: gererErreur },
    async (requete, reponse) => {
      const equipe = (requete.params as { teamId: string }).teamId;
      const flux = (requete.body as { valueStreamId: string }).valueStreamId;
      return proteger(requete, reponse, async () => {
        const org = await depot.lireOrganisation();
        // The identifier is never echoed: the code alone.
        if (!org.equipesVues.includes(equipe)) return refus(requete, reponse, 422, "TEAM_UNKNOWN");
        if (!org.produits.some((p) => !p.retired && p.valueStreams.some((f) => f.id === flux && !f.retired))) return refus(requete, reponse, 422, "PRODUCT_UNKNOWN");
        await depot.rattacherEquipe(equipe, flux);
        return {};
      });
    },
  );
}
