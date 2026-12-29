// The reach of the work by release in the front (mothra-reach-by-release, design D2, D3): the client of the product reading and of the declaration.
// It only carries: the masking, the shares and the trend are the server's answer (the contract), kept as received; a refusal is a code.
import type { ReachCounts, ReachReading } from "@mothra/contract/reach";

import { corpsJson, envoyer, EN_TETE_UTILISATEUR, objet, refusDe } from "./http.ts";
import type { Utilisateur } from "./http.ts";
import { ErreurApi } from "./vue.ts";

export interface SourceReach {
  // The products offered to the page (the list of the big room planning, injected by the entry of the bundle); absent, none.
  products?: () => Promise<ReadonlyArray<{ id: string; name: string }>>;
  read: (product: string) => Promise<ReachReading>;
  declare: (release: string, counts: ReachCounts) => Promise<{ ok: true } | { ok: false; code: string }>;
}

export const CLE_REACH = ["reach"] as const;
const routeProduit = (product: string): string => "/api/reach/products/" + encodeURIComponent(product);
const routeDeclarations = (release: string): string => "/api/reach/releases/" + encodeURIComponent(release) + "/declarations";

function headers(utilisateur: Utilisateur, withBody: boolean): Record<string, string> {
  const h: Record<string, string> = { accept: "application/json" };
  if (withBody) h["content-type"] = "application/json";
  const identifiant = utilisateur();
  if (identifiant !== undefined && identifiant !== "") h[EN_TETE_UTILISATEUR] = identifiant;
  return h;
}

async function refusal(reponse: Response): Promise<string> {
  const { code } = await refusDe(reponse);
  return code === "TEXT_REFUSED" ? "INTERNAL" : code;
}

export function sourceReachHttp(utilisateur: Utilisateur, appeler: typeof fetch = fetch): SourceReach {
  return {
    read: async (product) => {
      const reponse = await envoyer(appeler, routeProduit(product), { method: "GET", headers: headers(utilisateur, false) });
      if (reponse === undefined) throw new ErreurApi("SERVER_UNREACHABLE");
      if (!reponse.ok) {
        const { code } = await refusDe(reponse);
        throw new ErreurApi(code === "TEXT_REFUSED" ? "INTERNAL" : code);
      }
      const body = objet(await corpsJson(reponse));
      if (body === undefined || !Array.isArray(body.releases) || !Array.isArray(body.limits) || !Array.isArray(body.competingExplanations) || objet(body.trend) === undefined) {
        throw new ErreurApi("INTERNAL");
      }
      return body as unknown as ReachReading;
    },
    declare: async (release, counts) => {
      const reponse = await envoyer(appeler, routeDeclarations(release), { method: "POST", headers: headers(utilisateur, true), body: JSON.stringify(counts) });
      if (reponse === undefined) return { ok: false, code: "SERVER_UNREACHABLE" };
      return reponse.ok ? { ok: true } : { ok: false, code: await refusal(reponse) };
    },
  };
}
