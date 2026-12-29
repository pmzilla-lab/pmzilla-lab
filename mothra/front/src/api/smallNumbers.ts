// The "Small numbers" setting read and written by the front (masking-optional D6, D7). The server decides the right and the bounds; the front only
// carries the setting and the code of a refusal.
import type { ReglagePetitsNombres } from "@mothra/contract/petits-nombres";
import type { Query, QueryClient } from "@tanstack/react-query";

import { CLE_MOI } from "./comptes.ts";
import { corpsJson, envoyer, EN_TETE_UTILISATEUR, objet, refusDe } from "./http.ts";
import type { Utilisateur } from "./http.ts";
import { ErreurApi } from "./vue.ts";

export const ROUTE_SMALL_NUMBERS = "/api/settings/small-numbers";
export const SMALL_NUMBERS_KEY = ["smallNumbers"] as const;

export type SaveResult = { ok: true } | { ok: false; code: string };

export interface SmallNumbersSource {
  lire: () => Promise<ReglagePetitsNombres>;
  enregistrer: (setting: ReglagePetitsNombres) => Promise<SaveResult>;
}

export function smallNumbersOptions(read: SmallNumbersSource["lire"]) {
  return { queryKey: SMALL_NUMBERS_KEY, queryFn: read, retry: false, retryOnMount: false, refetchOnWindowFocus: false };
}

// After a save, every answer read under the former setting is dropped at once, the one shown included: it is emptied, then read again, so that no
// screen draws it meanwhile. The setting itself is only read again, and the caller is not concerned.
export function dropReadData(client: QueryClient): Promise<unknown> {
  const served = (q: Query): boolean => q.queryKey[0] !== CLE_MOI[0] && q.queryKey[0] !== SMALL_NUMBERS_KEY[0];
  client.removeQueries({ type: "inactive", predicate: served });
  return Promise.all([client.resetQueries({ predicate: served }), client.invalidateQueries({ queryKey: SMALL_NUMBERS_KEY })]);
}

export function smallNumbersHttpSource(user: Utilisateur, call: typeof fetch = fetch): SmallNumbersSource {
  const headers = (withBody: boolean): Record<string, string> => {
    const identifier = user();
    return {
      accept: "application/json",
      ...(withBody ? { "content-type": "application/json" } : {}),
      ...(identifier !== undefined && identifier !== "" ? { [EN_TETE_UTILISATEUR]: identifier } : {}),
    };
  };
  return {
    lire: async () => {
      const response = await envoyer(call, ROUTE_SMALL_NUMBERS, { method: "GET", headers: headers(false) });
      if (response === undefined) throw new ErreurApi("SERVER_UNREACHABLE");
      if (!response.ok) throw new ErreurApi((await refusDe(response)).code === "DATABASE_UNAVAILABLE" ? "DATABASE_UNAVAILABLE" : "INTERNAL");
      const body = objet(await corpsJson(response));
      if (typeof body?.enabled !== "boolean" || typeof body.threshold !== "number") throw new ErreurApi("INTERNAL");
      return { enabled: body.enabled, threshold: body.threshold };
    },
    enregistrer: async (setting) => {
      const response = await envoyer(call, ROUTE_SMALL_NUMBERS, { method: "PUT", headers: headers(true), body: JSON.stringify(setting) });
      if (response === undefined) return { ok: false, code: "SERVER_UNREACHABLE" };
      return response.ok ? { ok: true } : { ok: false, code: (await refusDe(response)).code };
    },
  };
}
