// The organisation page of the administrator in the front (mothra-bigroom-release-calendar, need 1b, task 3.17; BR45): the client of the six routes of the
// page. It only carries: the server decides every rule (the roles, the names, the codes), the front shows the code it answers through the catalogue and keeps
// nothing in the browser memory. A refusal is a code, never a text of the server; a refused free name (`TEXT_REFUSED`) is a code too, with its reason.
import { corpsJson, envoyer, EN_TETE_UTILISATEUR, objet } from "./http.ts";
import type { Utilisateur } from "./http.ts";
import { ErreurApi } from "./vue.ts";

export const ROUTE_ORGANISATION = "/api/organisation";
// The cache key of the page, read again after each successful write.
export const CLE_ORGANISATION = ["organisation"] as const;

export interface FluxLu {
  id: string;
  name: string;
  retired: boolean;
  teams: readonly string[];
}
export interface ProduitLu {
  id: string;
  name: string;
  retired: boolean;
  valueStreams: readonly FluxLu[];
}
// A team seen in the import: its opaque identifier, its name when the server gave it (the setting open and the account role agile_lead), else its lasting number,
// and its value stream. An entry with neither is unreadable.
export interface EquipeLue {
  id: string;
  name?: string;
  teamNumber?: number;
  valueStreamId: string | null;
}
export interface OrganisationLue {
  products: readonly ProduitLu[];
  teams: readonly EquipeLue[];
}

// The code of a refusal; for a refused free name, its reason (`ticket_key`, `email`, `sensitive_name`, `too_long`) and, for a length, the count and the limit.
export type ResultatOrganisation = { ok: true } | { ok: false; code: string; reason?: string; count?: number; limit?: number };

export interface SourceOrganisation {
  lire: () => Promise<OrganisationLue>;
  creerProduit: (name: string) => Promise<ResultatOrganisation>;
  retirerProduit: (id: string) => Promise<ResultatOrganisation>;
  creerValueStream: (produitId: string, name: string) => Promise<ResultatOrganisation>;
  retirerValueStream: (id: string) => Promise<ResultatOrganisation>;
  rattacher: (equipe: string, valueStreamId: string) => Promise<ResultatOrganisation>;
}

function flux(valeur: unknown): FluxLu | undefined {
  const o = objet(valeur);
  if (o === undefined || typeof o.id !== "string" || typeof o.name !== "string" || typeof o.retired !== "boolean") return undefined;
  if (!Array.isArray(o.teams) || !o.teams.every((t) => typeof t === "string")) return undefined;
  return { id: o.id, name: o.name, retired: o.retired, teams: [...(o.teams as string[])] };
}

function produit(valeur: unknown): ProduitLu | undefined {
  const o = objet(valeur);
  if (o === undefined || typeof o.id !== "string" || typeof o.name !== "string" || typeof o.retired !== "boolean" || !Array.isArray(o.valueStreams)) return undefined;
  const fluxLus = o.valueStreams.map(flux);
  if (fluxLus.some((f) => f === undefined)) return undefined;
  return { id: o.id, name: o.name, retired: o.retired, valueStreams: fluxLus as FluxLu[] };
}

function equipe(valeur: unknown): EquipeLue | undefined {
  const o = objet(valeur);
  if (o === undefined || typeof o.id !== "string" || (o.valueStreamId !== null && typeof o.valueStreamId !== "string")) return undefined;
  const label = typeof o.name === "string" ? { name: o.name } : typeof o.teamNumber === "number" ? { teamNumber: o.teamNumber } : undefined;
  return label === undefined ? undefined : { id: o.id, ...label, valueStreamId: o.valueStreamId };
}

function entetes(utilisateur: Utilisateur, avecCorps: boolean): Record<string, string> {
  const e: Record<string, string> = { accept: "application/json" };
  if (avecCorps) e["content-type"] = "application/json";
  const identifiant = utilisateur();
  if (identifiant !== undefined && identifiant !== "") e[EN_TETE_UTILISATEUR] = identifiant;
  return e;
}

export function optionsOrganisation(lire: () => Promise<OrganisationLue>) {
  return { queryKey: CLE_ORGANISATION, queryFn: lire, retry: false, retryOnMount: false, refetchOnWindowFocus: false };
}

// The refusal as the server wrote it: its code, and the reason, the count and the limit of a refused name.
async function refus(reponse: Response): Promise<ResultatOrganisation> {
  const corps = objet(await corpsJson(reponse));
  const code = typeof corps?.error === "string" && corps.error !== "SERVER_UNREACHABLE" ? corps.error : "INTERNAL";
  return {
    ok: false,
    code,
    ...(typeof corps?.reason === "string" ? { reason: corps.reason } : {}),
    ...(typeof corps?.count === "number" ? { count: corps.count } : {}),
    ...(typeof corps?.limit === "number" ? { limit: corps.limit } : {}),
  };
}

export function sourceOrganisationHttp(utilisateur: Utilisateur, appeler: typeof fetch = fetch): SourceOrganisation {
  const ecrire = async (methode: "POST" | "PUT", url: string, corps: unknown): Promise<ResultatOrganisation> => {
    const reponse = await envoyer(appeler, url, { method: methode, headers: entetes(utilisateur, true), body: JSON.stringify(corps) });
    if (reponse === undefined) return { ok: false, code: "SERVER_UNREACHABLE" };
    return reponse.ok ? { ok: true } : refus(reponse);
  };
  const id = encodeURIComponent;
  return {
    lire: async () => {
      const reponse = await envoyer(appeler, ROUTE_ORGANISATION, { method: "GET", headers: entetes(utilisateur, false) });
      if (reponse === undefined) throw new ErreurApi("SERVER_UNREACHABLE");
      if (!reponse.ok) {
        const r = await refus(reponse);
        throw new ErreurApi(r.ok === false && r.code === "ROLE_REQUIRED" ? "ROLE_REQUIRED" : "INTERNAL");
      }
      const corps = objet(await corpsJson(reponse));
      const produits = Array.isArray(corps?.products) ? corps.products.map(produit) : undefined;
      const equipes = Array.isArray(corps?.teams) ? corps.teams.map(equipe) : undefined;
      if (produits === undefined || equipes === undefined || produits.some((p) => p === undefined) || equipes.some((e) => e === undefined)) throw new ErreurApi("INTERNAL");
      return { products: produits as ProduitLu[], teams: equipes as EquipeLue[] };
    },
    creerProduit: (name) => ecrire("POST", ROUTE_ORGANISATION + "/products", { name }),
    retirerProduit: (produitId) => ecrire("PUT", ROUTE_ORGANISATION + "/products/" + id(produitId), { retired: true }),
    creerValueStream: (produitId, name) => ecrire("POST", ROUTE_ORGANISATION + "/products/" + id(produitId) + "/value-streams", { name }),
    retirerValueStream: (valueStreamId) => ecrire("PUT", ROUTE_ORGANISATION + "/value-streams/" + id(valueStreamId), { retired: true }),
    rattacher: (equipeId, valueStreamId) => ecrire("PUT", ROUTE_ORGANISATION + "/teams/" + id(equipeId), { valueStreamId }),
  };
}
