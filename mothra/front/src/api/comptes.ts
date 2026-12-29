// The local accounts in the front (mothra-local-accounts, design L8, L10; task 11.1): the reading of the caller (`GET /api/me`), the client of the
// four account routes, and the one place where the front asks the contract's right function whether an action is allowed. The front never decides
// a right itself and keeps no role beyond the screen: the answer of `/api/me` lives in the query cache of the screen only, and the server's answer
// stays the authority. An account is `{ id, roles, admin }` and nothing else; a refusal is a code of the catalogue, never a text of the server.
import { DROIT_REQUIS, ROLES, roleAutorise } from "@mothra/contract/roles";
import type { Action, ActionPetitsNombres, Role } from "@mothra/contract/roles";

import { corpsJson, envoyer, EN_TETE_UTILISATEUR, objet, refusDe } from "./http.ts";
import type { Utilisateur } from "./http.ts";
import { ErreurApi } from "./vue.ts";
import type { CodeErreur } from "./vue.ts";

export const ROUTE_MOI = "/api/me";
export const ROUTE_COMPTES = "/api/accounts";
// The cache keys: `["me"]` is read again after the identifier is saved, `["accounts"]` after each successful action.
export const CLE_MOI = ["me"] as const;
export const CLE_COMPTES = ["accounts"] as const;

export interface Compte {
  id: string;
  roles: readonly Role[];
  admin: boolean;
}
export type Moi = Compte;

export type ResultatCompte = { ok: true } | { ok: false; code: CodeErreur };

export interface SourceComptes {
  lister: () => Promise<Compte[]>;
  creer: (id: string, roles: readonly string[]) => Promise<ResultatCompte>;
  changerRoles: (id: string, roles: readonly string[]) => Promise<ResultatCompte>;
  supprimer: (id: string) => Promise<ResultatCompte>;
}

// Whether the caller's roles allow an action: the contract's function, asked here and nowhere else in the front. No known caller allows nothing.
export type Droits = (action: Action | ActionPetitsNombres) => boolean;
export function droitsDe(moi: Moi | undefined): Droits {
  return (action) => moi !== undefined && roleAutorise(moi.roles, action, moi.admin);
}

// The account role the contract's right table asks for an action; none for an action open to any known user (mothra-bigroom-role-notice D4).
export function requiredRole(action: Action): Role | undefined {
  const required = DROIT_REQUIS[action];
  return required === "any_known_user" ? undefined : required;
}

function estRole(valeur: unknown): valeur is Role {
  return typeof valeur === "string" && (ROLES as readonly string[]).includes(valeur);
}

// An account, or nothing when the body is not exactly that: nothing else of it is kept.
function compteDe(corps: unknown): Compte | undefined {
  const o = objet(corps);
  if (o === undefined || typeof o.id !== "string" || typeof o.admin !== "boolean" || !Array.isArray(o.roles) || !o.roles.every(estRole)) return undefined;
  return { id: o.id, roles: [...o.roles], admin: o.admin };
}

function entetes(utilisateur: Utilisateur, avecCorps: boolean): Record<string, string> {
  const e: Record<string, string> = { accept: "application/json" };
  if (avecCorps) e["content-type"] = "application/json";
  const identifiant = utilisateur();
  if (identifiant !== undefined && identifiant !== "") e[EN_TETE_UTILISATEUR] = identifiant;
  return e;
}

async function lever(reponse: Response): Promise<never> {
  const refus = await refusDe(reponse);
  throw new ErreurApi(refus.code === "TEXT_REFUSED" ? "INTERNAL" : refus.code);
}

// The caller, read with the identifier the user typed. A refusal is raised as an `ErreurApi` carrying its code (no identifier: 400, unknown: 403).
export async function lireMoiHttp(utilisateur: Utilisateur, appeler: typeof fetch = fetch): Promise<Moi> {
  const reponse = await envoyer(appeler, ROUTE_MOI, { method: "GET", headers: entetes(utilisateur, false) });
  if (reponse === undefined) throw new ErreurApi("SERVER_UNREACHABLE");
  if (!reponse.ok) return lever(reponse);
  const moi = compteDe(await corpsJson(reponse));
  if (moi === undefined) throw new ErreurApi("INTERNAL");
  return moi;
}

export function optionsMoi(lire: () => Promise<Moi>) {
  return { queryKey: CLE_MOI, queryFn: lire, retry: false, retryOnMount: false, refetchOnWindowFocus: false };
}

export function optionsComptes(lister: () => Promise<Compte[]>) {
  return { queryKey: CLE_COMPTES, queryFn: lister, retry: false, retryOnMount: false, refetchOnWindowFocus: false };
}

async function action(appeler: typeof fetch, url: string, options: RequestInit): Promise<ResultatCompte> {
  const reponse = await envoyer(appeler, url, options);
  if (reponse === undefined) return { ok: false, code: "SERVER_UNREACHABLE" };
  if (reponse.ok) return { ok: true };
  const refus = await refusDe(reponse);
  return { ok: false, code: refus.code === "TEXT_REFUSED" ? "INTERNAL" : refus.code };
}

// The real source of the accounts page: the four routes of L8.
export function sourceComptesHttp(utilisateur: Utilisateur, appeler: typeof fetch = fetch): SourceComptes {
  return {
    lister: async () => {
      const reponse = await envoyer(appeler, ROUTE_COMPTES, { method: "GET", headers: entetes(utilisateur, false) });
      if (reponse === undefined) throw new ErreurApi("SERVER_UNREACHABLE");
      if (!reponse.ok) return lever(reponse);
      const corps = objet(await corpsJson(reponse));
      const comptes = Array.isArray(corps?.accounts) ? corps.accounts.map(compteDe) : undefined;
      if (comptes === undefined || comptes.some((c) => c === undefined)) throw new ErreurApi("INTERNAL");
      return comptes as Compte[];
    },
    creer: (id, roles) => action(appeler, ROUTE_COMPTES, { method: "POST", headers: entetes(utilisateur, true), body: JSON.stringify({ id, roles }) }),
    changerRoles: (id, roles) =>
      action(appeler, ROUTE_COMPTES + "/" + encodeURIComponent(id) + "/roles", { method: "PUT", headers: entetes(utilisateur, true), body: JSON.stringify({ roles }) }),
    supprimer: (id) => action(appeler, ROUTE_COMPTES + "/" + encodeURIComponent(id), { method: "DELETE", headers: entetes(utilisateur, false) }),
  };
}
