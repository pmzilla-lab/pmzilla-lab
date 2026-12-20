// chimera#18 (R-20261209-119): the sources that do their own mapping of a failed fetch (accounts, Big Room, organisation, view reader) give
// SERVER_UNREACHABLE too, never INTERNAL. The fetch is injected and always fails: no network, one call per reader.
import assert from "node:assert/strict";
import { test } from "node:test";

import { lireMoiHttp, sourceComptesHttp } from "../src/api/comptes.ts";
import { sourceBigRoomHttp, sourceEvenementHttp } from "../src/api/bigRoom.ts";
import { sourceOrganisationHttp } from "../src/api/organisation.ts";
import { ErreurApi, lireVue } from "../src/api/vue.ts";

let appels = 0;
const echec = (async () => {
  appels += 1;
  throw new TypeError("Failed to fetch");
}) as unknown as typeof fetch;
const utilisateur = () => "agile-lead-1";

async function code(lancer: () => Promise<unknown>): Promise<unknown> {
  try {
    const r = await lancer();
    return (r as { ok?: boolean; code?: string }).ok === false ? (r as { code: string }).code : "NO_FAILURE";
  } catch (e) {
    return e instanceof ErreurApi ? e.code : "NOT_ERREURAPI";
  }
}

test("accounts: readers and actions give SERVER_UNREACHABLE when the fetch fails", async () => {
  const s = sourceComptesHttp(utilisateur, echec);
  const cas: Array<[string, () => Promise<unknown>]> = [
    ["lireMoi", () => lireMoiHttp(utilisateur, echec)],
    ["lister", () => s.lister()],
    ["creer", () => s.creer("a", ["reviewer"] as never)],
    ["changerRoles", () => s.changerRoles("a", ["reviewer"] as never)],
    ["supprimer", () => s.supprimer("a")],
  ];
  for (const [nom, lancer] of cas) {
    appels = 0;
    assert.equal(await code(lancer), "SERVER_UNREACHABLE", nom);
    assert.equal(appels, 1, nom);
  }
});

test("Big Room: list, products, event plan and save give SERVER_UNREACHABLE when the fetch fails", async () => {
  const b = sourceBigRoomHttp(utilisateur, echec);
  const e = sourceEvenementHttp(utilisateur, echec);
  const calendrier = { debut: "2027-01-04", fin: "2027-03-26", iterations: [] } as never;
  const cas: Array<[string, () => Promise<unknown>]> = [
    ["produits", () => b.produits!()],
    ["lister", () => b.lister()],
    ["enregistrer-creation", () => b.enregistrer(calendrier, undefined)],
    ["enregistrer-modification", () => b.enregistrer(calendrier, "r1")],
    ["lireDocuments", () => e.lireDocuments!("r1", "d" as never)],
    ["lirePlan", () => e.lirePlan("r1")],
    ["ecrireDate", () => e.ecrireDate("r1", "2027-02-01")],
    ["lirePropositionDate", () => e.lirePropositionDate!("r1")],
    ["lirePropositionAnnee", () => e.lirePropositionAnnee!("2027")],
    ["lireAnnee", () => e.lireAnnee("2027")],
  ];
  for (const [nom, lancer] of cas) {
    appels = 0;
    assert.equal(await code(lancer), "SERVER_UNREACHABLE", nom);
    assert.equal(appels, 1, nom);
  }
});

test("organisation: read and writes give SERVER_UNREACHABLE when the fetch fails", async () => {
  const o = sourceOrganisationHttp(utilisateur, echec);
  const cas: Array<[string, () => Promise<unknown>]> = [
    ["lire", () => o.lire()],
    ["creerProduit", () => o.creerProduit("p")],
    ["retirerProduit", () => o.retirerProduit("p1")],
    ["creerValueStream", () => o.creerValueStream("p1", "v")],
    ["retirerValueStream", () => o.retirerValueStream("v1")],
    ["rattacher", () => o.rattacher("t1", "v1")],
  ];
  for (const [nom, lancer] of cas) {
    appels = 0;
    assert.equal(await code(lancer), "SERVER_UNREACHABLE", nom);
    assert.equal(appels, 1, nom);
  }
});

test("the view reader gives SERVER_UNREACHABLE when the fetch fails, and keeps INTERNAL for an answer that arrives without a code", async () => {
  appels = 0;
  assert.equal(await code(() => lireVue("v_x", echec)), "SERVER_UNREACHABLE");
  assert.equal(appels, 1);
  const reponse = (async () => new Response("", { status: 500 })) as unknown as typeof fetch;
  assert.equal(await code(() => lireVue("v_x", reponse)), "INTERNAL");
});
