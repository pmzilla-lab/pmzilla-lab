// chimera#18, review of Argus (tour 1) B4: SERVER_UNREACHABLE is born only when no answer arrived (fetch failed). A code read from the BODY of an
// answer that did arrive is never trusted to be it: a proxy or a future server sending {"error":"SERVER_UNREACHABLE"} with a 5xx is INTERNAL.
import assert from "node:assert/strict";
import { test } from "node:test";

import { sourceBigRoomHttp, sourceEvenementHttp } from "../src/api/bigRoom.ts";
import { lireMoiHttp, sourceComptesHttp } from "../src/api/comptes.ts";
import { completerFicheHttp, creerFicheHttp, lireFicheHttp, lireLeadCycleHttp, lirePanneauHttp, listerFichesHttp, relireFicheHttp } from "../src/api/http.ts";
import { sourceOrganisationHttp } from "../src/api/organisation.ts";
import { ErreurApi, lireVue } from "../src/api/vue.ts";

const COPS = JSON.stringify({ error: "SERVER_UNREACHABLE" });
let appels = 0;
const reponse502 = (async () => {
  appels += 1;
  return new Response(COPS, { status: 502, headers: { "content-type": "application/json" } });
}) as unknown as typeof fetch;
const utilisateur = () => "agile-lead-1";

async function code(lancer: () => Promise<unknown>): Promise<unknown> {
  try {
    const r = await lancer();
    return (r as { ok?: boolean; code?: string }).ok === false ? (r as { code: string }).code : "NO_FAILURE";
  } catch (e) {
    const c = (e as { code?: unknown }).code;
    return e instanceof ErreurApi || typeof c === "string" ? c : "NOT_A_CODE_ERROR";
  }
}

test("a body {error: SERVER_UNREACHABLE} on a 502 is INTERNAL in the view reader and in every reader of the client", async () => {
  const cas: Array<[string, () => Promise<unknown>]> = [
    ["lireVue", () => lireVue("v_team_status", reponse502)],
    ["lead_cycle", () => lireLeadCycleHttp(reponse502)],
    ["fiche", () => lireFicheHttp("s1", reponse502)],
    ["liste", () => listerFichesHttp("draft", reponse502)],
    ["panneau", () => lirePanneauHttp("h1" as never, {} as never, reponse502)],
    ["creer", () => creerFicheHttp(utilisateur, reponse502)({} as never)],
    ["completer", () => completerFicheHttp("s1", {} as never, utilisateur, reponse502)],
    ["relire", () => relireFicheHttp("s1", utilisateur, reponse502)],
    ["lireMoi", () => lireMoiHttp(utilisateur, reponse502)],
  ];
  for (const [nom, lancer] of cas) {
    appels = 0;
    assert.equal(await code(lancer), "INTERNAL", nom);
    assert.equal(appels, 1, nom);
  }
});

test("the same body is INTERNAL in the accounts, Big Room and organisation sources (free-code sources included)", async () => {
  const comptes = sourceComptesHttp(utilisateur, reponse502);
  const grand = sourceBigRoomHttp(utilisateur, reponse502);
  const evenement = sourceEvenementHttp(utilisateur, reponse502);
  const organisation = sourceOrganisationHttp(utilisateur, reponse502);
  const calendrier = { debut: "2027-01-04", fin: "2027-03-26", iterations: [] } as never;
  const cas: Array<[string, () => Promise<unknown>]> = [
    ["comptes.lister", () => comptes.lister()],
    ["comptes.creer", () => comptes.creer("a", ["reviewer"] as never)],
    ["comptes.supprimer", () => comptes.supprimer("a")],
    ["bigRoom.lister", () => grand.lister()],
    ["bigRoom.produits", () => grand.produits!()],
    ["bigRoom.enregistrer-creation", () => grand.enregistrer(calendrier, undefined)],
    ["bigRoom.enregistrer-modification", () => grand.enregistrer(calendrier, "r1")],
    ["evenement.lirePlan", () => evenement.lirePlan("r1")],
    ["evenement.ecrireDate", () => evenement.ecrireDate("r1", "2027-02-01")],
    ["organisation.lire", () => organisation.lire()],
    ["organisation.creerProduit", () => organisation.creerProduit("P1")],
    ["organisation.rattacher", () => organisation.rattacher("team-a", "2")],
  ];
  for (const [nom, lancer] of cas) assert.equal(await code(lancer), "INTERNAL", nom);
});

test("the code SERVER_UNREACHABLE still comes from a failed fetch only (control of the two tests above)", async () => {
  const echec = (async () => {
    throw new TypeError("Failed to fetch");
  }) as unknown as typeof fetch;
  assert.equal(await code(() => lireVue("v_team_status", echec)), "SERVER_UNREACHABLE");
  assert.equal(await code(() => sourceOrganisationHttp(utilisateur, echec).lire()), "SERVER_UNREACHABLE");
});
