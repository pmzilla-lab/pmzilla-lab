// Task 6.1 of #714 (L10, L11): the label of a ROLE_REQUIRED refusal on a sheet action, and the five role labels, in both catalogues.
// Slice 0 has no threshold screen: the threshold half goes through the common path (`cleErreur`, then the catalogue). Nothing here calls the network.
import assert from "node:assert/strict";
import { test } from "node:test";
import { createElement as h } from "react";

import { ROLES } from "@mothra/contract/roles";

import { RefusFiche } from "../src/api/fiche.ts";
import { completerFicheHttp, creerFicheHttp, publierFicheHttp, relireFicheHttp } from "../src/api/http.ts";
import { Fiche } from "../src/composants/Fiche.ts";
import { CLES_ROLES } from "../src/i18n/roles.ts";
import { catalogues } from "../src/i18n/langue.ts";
import { ContenuTableau, ouvrirBrouillon } from "../src/pages/PageTableau.ts";
import { cleErreur } from "../src/pages/PageSquelette.ts";
import { ficheSimulee } from "./fiche-simulee.ts";
import { rendre, texte as texteDuMarquage } from "./rendu.ts";

const en = catalogues.en;
const fr = catalogues.fr;

function texte(html: string): string {
  return texteDuMarquage(html).replaceAll("&#x27;", "'");
}

const REFUS_EN = "Your account does not hold the role this action requires.";
const REFUS_FR = "Votre compte n'a pas le rôle que demande cette action.";

const ROLE_REQUIS = (): Response =>
  new Response(JSON.stringify({ error: "ROLE_REQUIRED" }), { status: 403, headers: { "content-type": "application/json" } });
const faux = ((): Promise<Response> => Promise.resolve(ROLE_REQUIS())) as unknown as typeof fetch;
const UTILISATEUR = () => "lead-b";
// R3 and R4 of the review of task 6.1 (R-20261117-22, Q3): the identifier of the caller is carried by the simulated sheet (as a field of its body a
// server could add) and by the answer of the server; a refusal must not show it. The control below is what turns the check red when it is shown.
const IDENTIFIANT = "lead-b";
const contientIdentifiant = (html: string): boolean => texte(html).includes(IDENTIFIANT);
const ficheAvecAuteur = (state: "draft" | "reviewed") => ficheSimulee({ state, createdBy: IDENTIFIANT } as never);
const ROLE_REQUIS_AVEC_UTILISATEUR = (): Response =>
  new Response(JSON.stringify({ error: "ROLE_REQUIRED", user: IDENTIFIANT }), { status: 403, headers: { "content-type": "application/json" } });

test("the identifier check is sensitive: a markup that shows the identifier is caught", () => {
  assert.equal(contientIdentifiant("<p>" + IDENTIFIANT + "</p>"), true);
  assert.equal(contientIdentifiant("<p>" + REFUS_EN + "</p>"), false);
  const html = rendre(h(Fiche, { fiche: ficheAvecAuteur("draft"), onRelire: () => ({ ok: true as const }) }), "en");
  assert.equal(contientIdentifiant(html + "<p>" + IDENTIFIANT + "</p>"), true);
});

test("the labels of ROLE_REQUIRED and of the five roles are the exact texts of L11, in both languages", () => {
  const attendus: Record<string, [string, string]> = {
    "error.ROLE_REQUIRED": [REFUS_EN, REFUS_FR],
    "role.agile_lead": ["Agile Lead", "Agile Lead"],
    "role.management": ["Management", "Direction"],
    "role.author": ["Author", "Auteur"],
    "role.reviewer": ["Reviewer", "Relecteur"],
    "role.admin": ["Administrator", "Administrateur"],
  };
  for (const [cle, [anglais, francais]] of Object.entries(attendus)) {
    assert.equal(en[cle], anglais, cle);
    assert.equal(fr[cle], francais, cle);
    assert.doesNotMatch(en[cle], /protection/i, cle);
    assert.doesNotMatch(fr[cle], /protection/i, cle);
  }
});

test("the role table holds one catalogue key per role of the contract, each present in both catalogues", () => {
  assert.deepEqual(Object.keys(CLES_ROLES).sort(), [...ROLES].sort());
  for (const role of ROLES) {
    assert.equal(CLES_ROLES[role], `role.${role}`);
    assert.ok(en[CLES_ROLES[role]] && fr[CLES_ROLES[role]], role);
  }
});

test("a ROLE_REQUIRED code is translated through the common path, never shown as the internal error", () => {
  assert.equal(cleErreur("ROLE_REQUIRED"), "error.ROLE_REQUIRED");
});

test("the HTTP client keeps a 403 ROLE_REQUIRED as its code on the four sheet actions", async () => {
  await assert.rejects(
    () => creerFicheHttp(UTILISATEUR, faux)({ chart: "lead_cycle_h1", scope: "team-a", dataDate: "2026-10-27" } as never),
    (erreur: unknown) => erreur instanceof RefusFiche && erreur.code === "ROLE_REQUIRED",
  );
  assert.deepEqual(await completerFicheHttp("sheet-1", { managementQuestion: "predictability" }, UTILISATEUR, faux), { ok: false, code: "ROLE_REQUIRED" });
  assert.deepEqual(await relireFicheHttp("sheet-1", UTILISATEUR, faux), { ok: false, code: "ROLE_REQUIRED" });
  assert.deepEqual(await publierFicheHttp("sheet-1", UTILISATEUR, faux), { ok: false, code: "ROLE_REQUIRED" });
});

test("a refused review shows the label of ROLE_REQUIRED through the sheet, never the code nor the identifier the sheet carries", () => {
  for (const [langue, attendu] of [["en", REFUS_EN], ["fr", REFUS_FR]] as const) {
    const html = rendre(h(Fiche, { fiche: ficheAvecAuteur("draft"), onRelire: () => ({ ok: true as const }), refusInitial: "ROLE_REQUIRED" }), langue);
    assert.match(html, /role="alert"/);
    assert.ok(texte(html).includes(attendu), langue);
    assert.doesNotMatch(texte(html), /ROLE_REQUIRED/);
    assert.equal(contientIdentifiant(html), false, langue);
  }
});

test("a refused publication of a reviewed sheet shows the label of ROLE_REQUIRED too, never the code nor the identifier", () => {
  for (const [langue, attendu, bouton] of [["en", REFUS_EN, "Publish"], ["fr", REFUS_FR, fr["fiche.action.publish"]]] as const) {
    const html = rendre(h(Fiche, { fiche: ficheAvecAuteur("reviewed"), onPublier: () => ({ ok: true as const }), refusInitial: "ROLE_REQUIRED" }), langue);
    assert.ok(texte(html).includes(bouton), "the publication action is on the screen: " + langue);
    assert.match(html, /role="alert"/);
    assert.ok(texte(html).includes(attendu), langue);
    assert.doesNotMatch(texte(html), /ROLE_REQUIRED/);
    assert.equal(contientIdentifiant(html), false, langue);
  }
});

test("a refused completion shows the label of ROLE_REQUIRED in the completion panel, in each language", () => {
  const completer = () => ({ ok: true }) as never;
  for (const [langue, attendu] of [["en", REFUS_EN], ["fr", REFUS_FR]] as const) {
    const html = rendre(
      h(Fiche, { fiche: ficheAvecAuteur("draft"), estAuteur: true, onCompleter: completer, refusCompletionInitial: { code: "ROLE_REQUIRED" } }),
      langue,
    );
    assert.ok(texte(html).includes(attendu), langue);
    assert.doesNotMatch(texte(html), /ROLE_REQUIRED/);
    assert.equal(contientIdentifiant(html), false, langue);
  }
});

test("a refused creation shows the label of ROLE_REQUIRED and keeps the form open", async () => {
  // The refusal goes through the real client, the server's answer carrying the caller's identifier.
  const avecUtilisateur = ((): Promise<Response> => Promise.resolve(ROLE_REQUIS_AVEC_UTILISATEUR())) as unknown as typeof fetch;
  const creer = creerFicheHttp(UTILISATEUR, avecUtilisateur);
  const etat = await ouvrirBrouillon(creer, "Team A", "2026-10-27", "lead_cycle_h5");
  assert.deepEqual(etat, { genre: "erreur", code: "ROLE_REQUIRED" });
  const reponse = { threshold: 5, dataDate: "2026-10-27", product: [], teams: [] };
  for (const [langue, attendu] of [["en", REFUS_EN], ["fr", REFUS_FR]] as const) {
    const html = rendre(
      h(ContenuTableau, { reponse, portee: "Team A", surPortee: () => undefined, fiche: etat, surFaire: () => undefined, surCreer: () => undefined, simulee: false }),
      langue,
    );
    assert.ok(texte(html).includes(attendu), langue);
    assert.doesNotMatch(texte(html), /ROLE_REQUIRED/);
    assert.equal(contientIdentifiant(html), false, langue);
  }
});
