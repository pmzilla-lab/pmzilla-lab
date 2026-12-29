// chimera#18, volet 2 (R-20261209-119): a fetch that fails (envoyer gives undefined) is the code SERVER_UNREACHABLE, no longer INTERNAL, shown with
// a Retry button. No automatic retry and no timeout in the front (out of scope): one call, one failure. The fetch is injected: no network.
import assert from "node:assert/strict";
import { test } from "node:test";
import { createElement as h } from "react";

import { RefusFiche } from "../src/api/fiche.ts";
import { completerFicheHttp, creerFicheHttp, lireFicheHttp, lireLeadCycleHttp, lirePanneauHttp, listerFichesHttp, relireFicheHttp } from "../src/api/http.ts";
import { CLES_ERREUR, CODES_ERREUR, ErreurApi, cleErreur } from "../src/api/vue.ts";
import { RefusPanneau } from "../src/api/panneaux.ts";
import { ErreurAvecReessai } from "../src/composants/ErreurAvecReessai.ts";
import { catalogues } from "../src/i18n/langue.ts";
import { rendre } from "./rendu.ts";

let appels = 0;
const echec = (async () => {
  appels += 1;
  throw new TypeError("Failed to fetch");
}) as unknown as typeof fetch;
const utilisateur = () => "agile-lead-1";

test("SERVER_UNREACHABLE is a code of the catalogue, translated in both languages, and an unknown code is still INTERNAL", () => {
  assert.ok((CODES_ERREUR as readonly string[]).includes("SERVER_UNREACHABLE"));
  assert.equal(cleErreur("SERVER_UNREACHABLE"), "error.SERVER_UNREACHABLE");
  assert.equal(CLES_ERREUR["SERVER_UNREACHABLE" as keyof typeof CLES_ERREUR], "error.SERVER_UNREACHABLE");
  for (const langue of ["en", "fr"] as const) {
    const texte = catalogues[langue]["error.SERVER_UNREACHABLE"];
    assert.ok(texte && texte !== "SERVER_UNREACHABLE", langue);
    assert.notEqual(texte, catalogues[langue]["error.INTERNAL"], "distinct du message interne");
  }
  assert.equal(cleErreur("NOT_A_CODE"), CLES_ERREUR.INTERNAL);
});

test("every reader and action of the client gives SERVER_UNREACHABLE when the fetch fails, with one call only (no automatic retry)", async () => {
  const lecteurs: Array<[string, () => Promise<unknown>, (e: unknown) => unknown]> = [
    ["lead_cycle", () => lireLeadCycleHttp(echec), (e) => (e as ErreurApi).code],
    ["fiche", () => lireFicheHttp("s1", echec), (e) => (e as ErreurApi).code],
    ["liste", () => listerFichesHttp("draft", echec), (e) => (e as ErreurApi).code],
    ["panneau", () => lirePanneauHttp("h1" as never, {} as never, echec), (e) => (e as RefusPanneau).code],
    ["creer", () => creerFicheHttp(utilisateur, echec)({} as never), (e) => (e as RefusFiche).code],
  ];
  for (const [nom, lancer, code] of lecteurs) {
    appels = 0;
    let erreur: unknown;
    try {
      await lancer();
    } catch (e) {
      erreur = e;
    }
    assert.ok(erreur !== undefined, nom);
    assert.equal(code(erreur), "SERVER_UNREACHABLE", nom);
    assert.equal(appels, 1, `${nom} : aucun nouvel essai automatique`);
  }
  appels = 0;
  assert.deepEqual(await completerFicheHttp("s1", {} as never, utilisateur, echec), { ok: false, code: "SERVER_UNREACHABLE" });
  assert.deepEqual(await relireFicheHttp("s1", utilisateur, echec), { ok: false, code: "SERVER_UNREACHABLE" });
  assert.equal(appels, 2);
});

test("an answer that arrives keeps its own code: a 500 without a body is still INTERNAL, not SERVER_UNREACHABLE", async () => {
  const reponse = (async () => new Response("", { status: 500 })) as unknown as typeof fetch;
  await assert.rejects(lireLeadCycleHttp(reponse), (e: unknown) => e instanceof ErreurApi && e.code === "INTERNAL");
});

test("SERVER_UNREACHABLE is shown with a Retry button in each language, and the retry button is the catalogue's", () => {
  for (const langue of ["en", "fr"] as const) {
    let relances = 0;
    const html = rendre(h(ErreurAvecReessai, { code: "SERVER_UNREACHABLE", reessayer: () => (relances += 1) }), langue).replaceAll("&#x27;", "'");
    assert.match(html, /role="alert"/, langue);
    assert.ok(html.includes(catalogues[langue]["error.SERVER_UNREACHABLE"]), langue);
    assert.match(html, /<button[^>]*type="button"[^>]*>/, langue);
    assert.ok(html.includes(`>${catalogues[langue]["page.retry"]}</button>`), langue);
    assert.equal(relances, 0, "rendre ne relance rien");
  }
});

test("a refusal of a right or of an input gets no Retry button: it is not cured by trying again", () => {
  const retryable = ["SERVER_UNREACHABLE", "DATABASE_UNAVAILABLE", "INTERNAL"];
  for (const code of CODES_ERREUR.filter((c) => !retryable.includes(c))) {
    const html = rendre(h(ErreurAvecReessai, { code, reessayer: () => undefined }), "en");
    assert.match(html, /role="alert"/, code);
    assert.ok(!html.includes("<button"), code);
  }
});

test("a failed database and a failed service get the Retry button (R-1108)", () => {
  for (const code of ["DATABASE_UNAVAILABLE", "INTERNAL"]) {
    const html = rendre(h(ErreurAvecReessai, { code, reessayer: () => undefined }), "en");
    assert.ok(html.includes(`>${catalogues.en["page.retry"]}</button>`), code);
  }
});
