// Task 7.4: the view reader and the error messages of slice 0 (design D8), from the route GET /api/views/:view. The server is another package:
// it is simulated here by a fake fetch and a fake reader. The status by team page and section of the skeleton are removed (R-20261101-28);
// the tests that asserted them were removed with them.
import assert from "node:assert/strict";
import { test } from "node:test";
import { createElement as h } from "react";

import { CODES_ERREUR, ErreurApi, lireVue, optionsVue } from "../src/api/vue.ts";
import { SchemaReponseVue } from "@mothra/contract";
import type { ReponseVue } from "@mothra/contract";
import Value from "typebox/value";

import type { LecteurVue } from "../src/api/vue.ts";
import { ContenuVue } from "../src/pages/PageSquelette.ts";
import { rendre, texte } from "./rendu.ts";
import { lignesLeadCycle, reponseVueServie } from "./reponses-contrat.ts";

// The answer of the contract (19.9, R-20261105-29): three rows of v_team_status, one count under the floor (masked), one just at the floor.
const REPONSE: ReponseVue = reponseVueServie();

test("the fake answer of these tests is a well-formed answer of the contract, and a malformed one is refused by its schema", () => {
  assert.equal(Value.Check(SchemaReponseVue, REPONSE), true);
  // masking-optional D3, D6: no threshold, or a whole number from 2 to 20.
  assert.equal(Value.Check(SchemaReponseVue, { ...REPONSE, threshold: null }), true);
  assert.equal(Value.Check(SchemaReponseVue, { ...REPONSE, threshold: 4 }), true);
  assert.equal(Value.Check(SchemaReponseVue, { ...REPONSE, threshold: 1 }), false);
  assert.equal(Value.Check(SchemaReponseVue, { ...REPONSE, threshold: 21 }), false);
  assert.equal(Value.Check(SchemaReponseVue, { ...REPONSE, columns: [{ name: "team" }] }), false);
  assert.equal(Value.Check(SchemaReponseVue, { ...REPONSE, rows: [{ tickets: { state: "masked", threshold: 5, value: 3 } }] }), false);
});

function lecteurSimule(): { lire: LecteurVue; appels: string[] } {
  const appels: string[] = [];
  return {
    appels,
    lire: async (vue) => {
      appels.push(vue);
      return REPONSE;
    },
  };
}

test("each API error code is shown as its translated message, in both languages, and never as the code", () => {
  const attendus: Record<string, [string, string]> = {
    UNKNOWN_VIEW: ["This view is not available.", "Cette vue n'est pas disponible."],
    DATABASE_UNAVAILABLE: ["The data is temporarily unavailable.Retry", "Les données sont momentanément indisponibles.Réessayer"],
    SERVER_UNREACHABLE: ["The server cannot be reached. Check that it is running, then retry.Retry", "Le serveur est injoignable. Vérifiez qu'il est démarré, puis réessayez.Réessayer"],
    INTERNAL: ["Something went wrong.Retry", "Une erreur s'est produite.Réessayer"],
    NOT_FOUND: ["This page does not exist.", "Cette page n'existe pas."],
    BUNDLE_MISSING: ["The application is not built yet.", "Application non construite pour le moment."],
    SELF_REVIEW_REFUSED: ["You cannot review your own sheet.", "Vous ne pouvez pas relire votre propre fiche."],
    NOT_REVIEWED: ["This sheet must be reviewed before it is published.", "Cette fiche doit être relue avant d'être publiée."],
    VERSION_FROZEN: ["A published version is frozen and cannot be changed.", "Une version publiée est figée et ne peut pas être modifiée."],
    UNKNOWN_USER: ["Unknown user.", "Utilisateur inconnu."],
    NOT_AUTHOR: ["Only the author of the draft can complete it.", "Seul l'auteur du brouillon peut le compléter."],
    NOT_DRAFT: ["This sheet is reviewed: a change would cancel the review.", "Cette fiche est relue : une modification annulerait la relecture."],
    SHEET_CHANGED: ["This sheet changed since you read it: read it again before reviewing it.", "Cette fiche a changé depuis votre lecture : relisez-la avant de la valider."],
    EFFECT_OR_CAUSE_MISSING: ["Review refused: write the effect and the cause first.", "Relecture refusée : écrivez d'abord l&#x27;effet et la cause."],
    NO_MANAGEMENT_QUESTION: ["Review refused: choose the management question first.", "Relecture refusée : choisissez d'abord la question de direction."],
    INVALID_REQUEST: ["This request is not valid.", "Cette demande n'est pas valide."],
    UNKNOWN_SHEET: ["This sheet does not exist.", "Cette fiche n'existe pas."],
    THRESHOLDS_NOT_SET: ["No sheet: a threshold this sheet reads is not set yet.", "Pas de fiche : un seuil que lit cette fiche n'est pas encore fixé."],
    DATA_DATE_OUT_OF_RANGE: ["The data date must be today or earlier, in the current quarter (UTC).", "La date des données doit être aujourd'hui ou antérieure, dans le trimestre en cours (UTC)."],
    DATA_DATE_STALE: ["The data date is no longer in the current quarter: create a new sheet.", "La date des données n'est plus dans le trimestre en cours : créez une nouvelle fiche."],
    ACCESS_KEY_REQUIRED: ["Open the address shown in the Terminal at start-up.", "Ouvrez l'adresse affichée dans le Terminal au démarrage."],
    ROLE_REQUIRED: ["Your account does not hold the role this action requires.", "Votre compte n'a pas le rôle que demande cette action."],
    UNKNOWN_ACCOUNT: ["This account does not exist.", "Ce compte n'existe pas."],
    ACCOUNT_EXISTS: ["An account with this identifier already exists.", "Un compte porte déjà cet identifiant."],
    ADMIN_PROTECTED: ["The administrator&#x27;s account cannot be deleted.", "Le compte de l'administrateur ne peut pas être supprimé."],
    IDENTIFIER_REFUSED: ["This identifier is refused: use a pseudonym, never a name or an address.", "Cet identifiant est refusé : utilisez un pseudonyme, jamais un nom ni une adresse."],
    ROLE_REFUSED_IN_HYDRA: [
      "The Management role cannot be granted yet: it will come with the management screens.",
      "Le rôle Direction ne peut pas encore être attribué : il arrivera avec les écrans de direction.",
    ],
  };
  for (const code of CODES_ERREUR) {
    const anglais = texte(rendre(h(ContenuVue, { etat: { genre: "erreur", code } }), "en"));
    const francais = texte(rendre(h(ContenuVue, { etat: { genre: "erreur", code } }), "fr")).replace("&#x27;", "'");
    assert.equal(anglais, attendus[code][0]);
    assert.equal(francais, attendus[code][1]);
  }
  assert.match(rendre(h(ContenuVue, { etat: { genre: "erreur", code: "X_UNKNOWN" } }), "en"), /role="alert"[^>]*>Something went wrong\./);
});

test("the reader calls the local route by a relative path, with the view name encoded", async () => {
  const demandes: string[] = [];
  const faux = (async (url: string) => {
    demandes.push(url);
    return new Response(JSON.stringify(REPONSE), { status: 200, headers: { "content-type": "application/json" } });
  }) as unknown as typeof fetch;
  const reponse = await lireVue("v_team_status", faux);
  assert.deepEqual(demandes, ["/api/views/v_team_status"]);
  assert.deepEqual(reponse, REPONSE);
  const fauxAutre = (async (url: string) => {
    demandes.push(url);
    return new Response(JSON.stringify({ ...REPONSE, view: "a/b?c" }), { status: 200, headers: { "content-type": "application/json" } });
  }) as unknown as typeof fetch;
  await lireVue("a/b?c", fauxAutre);
  assert.equal(demandes[1], "/api/views/a%2Fb%3Fc");
  assert.ok(demandes.every((d) => d.startsWith("/api/")));
});

test("the reader turns an error body into its code, and anything else into INTERNAL", async () => {
  const repondre = (statut: number, corps: string) => (async () => new Response(corps, { status: statut })) as unknown as typeof fetch;
  const code = async (faux: typeof fetch): Promise<string> => {
    try {
      await lireVue("v_team_status", faux);
    } catch (erreur) {
      assert.ok(erreur instanceof ErreurApi);
      return erreur.code;
    }
    return "AUCUNE";
  };
  assert.equal(await code(repondre(404, JSON.stringify({ error: "UNKNOWN_VIEW" }))), "UNKNOWN_VIEW");
  assert.equal(await code(repondre(503, JSON.stringify({ error: "DATABASE_UNAVAILABLE" }))), "DATABASE_UNAVAILABLE");
  assert.equal(await code(repondre(500, JSON.stringify({ error: "INTERNAL" }))), "INTERNAL");
  assert.equal(await code(repondre(500, JSON.stringify({ error: "SOMETHING_ELSE", detail: "x" }))), "INTERNAL");
  assert.equal(await code(repondre(502, "<html>not json</html>")), "INTERNAL");
  assert.equal(await code((async () => { throw new TypeError("network"); }) as unknown as typeof fetch), "SERVER_UNREACHABLE");
});

test("a declared view is checked with its own schema: a count cell holding 3 is accepted; a negative count, a measure that is not a cell and a foreign column are refused", async () => {
  const repondre = (corps: unknown) => (async () => new Response(JSON.stringify(corps), { status: 200 })) as unknown as typeof fetch;
  const refuse = async (corps: unknown, vue: string): Promise<boolean> => {
    try {
      await lireVue(vue, repondre(corps));
    } catch (erreur) {
      return erreur instanceof ErreurApi && erreur.code === "INTERNAL";
    }
    return false;
  };
  const ligne = REPONSE.rows[0];
  // masking-optional D3: a small count is shown; a count stays a whole number of 0 or more (the generic union alone would accept a measure).
  assert.equal(await refuse({ ...REPONSE, rows: [{ ...ligne, tickets: { state: "value", value: 3 } }] }, "v_team_status"), false);
  assert.equal(await refuse({ ...REPONSE, rows: [{ ...ligne, tickets: { state: "value", value: -1 } }] }, "v_team_status"), true);
  assert.equal(await refuse({ ...REPONSE, rows: [{ ...ligne, tickets: { state: "value", value: 3.5 } }] }, "v_team_status"), true);
  // The view v_team_lead_time_throughput as the route serves it, from the synthetic rows of the contract module (first row: team-a, 2026-Q1).
  const debit = reponseVueServie("v_team_lead_time_throughput", lignesLeadCycle());
  assert.equal(await refuse(debit, "v_team_lead_time_throughput"), false);
  assert.equal(await refuse({ ...debit, rows: [{ ...debit.rows[0], throughput: { state: "value", value: 3 } }] }, "v_team_lead_time_throughput"), false);
  assert.equal(await refuse({ ...debit, rows: [{ ...debit.rows[0], throughput: { state: "value", value: 3.5 } }] }, "v_team_lead_time_throughput"), true);
  assert.equal(await refuse({ ...debit, rows: [{ ...debit.rows[0], lead_median_days: 3.5 }] }, "v_team_lead_time_throughput"), true);
  assert.equal(await refuse({ ...debit, rows: [{ ...debit.rows[0], extra: "x" }] }, "v_team_lead_time_throughput"), true);
});

test("an answer that is not the contract's, or is another view than the one asked, is an INTERNAL error", async () => {
  const repondre = (corps: unknown) => (async () => new Response(JSON.stringify(corps), { status: 200 })) as unknown as typeof fetch;
  const code = async (corps: unknown, vue = "v_team_status"): Promise<string> => {
    try {
      await lireVue(vue, repondre(corps));
    } catch (erreur) {
      assert.ok(erreur instanceof ErreurApi);
      return erreur.code;
    }
    return "AUCUNE";
  };
  assert.equal(await code({ state: "hidden" }), "INTERNAL");
  assert.equal(await code({ ...REPONSE, rows: [{ team: { objet: 1 }, tickets: { state: "value", value: 1 } }] }), "INTERNAL");
  assert.equal(await code({ ...REPONSE, view: "v_autre" }), "INTERNAL");
  assert.equal(await code(REPONSE), "AUCUNE");
});

test("the query options keep one key per view and do not retry an error answer", () => {
  const options = optionsVue("v_team_status", lecteurSimule().lire);
  assert.deepEqual(options.queryKey, ["view", "v_team_status"]);
  assert.equal(options.retry, false);
});
