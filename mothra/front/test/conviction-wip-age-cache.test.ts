// The WIP-age conviction (change mothra-conviction-wip-age), task 6.3, front side (design D11, exposure of the kind; H-15, H-16; review of
// 4768cfeba, findings 1, 2 and 7): before the page of the kind (task 7.2) the front offers no entry, button or route for `wip_age`, on either
// dataset, and lends it no method or hypothesis of another kind. The guard tests of the kinds served on the real dataset are NOT touched: they
// stay as they are and must stay green once the kind is hidden. Written before the code. Invented figures, no real data.
// Scenario: "Kind hidden before its page". Replaces: nothing. Removal: falls at task 7.2, which exposes the kind with its page (D11).
import assert from "node:assert/strict";
import { test } from "node:test";

import { GRAPHIQUES_DE_FICHE, METHODES } from "@mothra/contract/listes-fiche";
import type { GraphiqueDeFiche } from "@mothra/contract/listes-fiche";

import { convictionsServies } from "../src/Application.ts";
import { convictionDuHash } from "../src/api/adresse.ts";
import { CLES_CONVICTION, HYPOTHESE_DU_GENRE, genreDeFiche } from "../src/convictions.ts";
import { GENRES_DE_PORTEE_PRODUIT, graphiquesOfferts } from "../src/pages/PageTableau.ts";
import { sources } from "./statique.ts";

const FRONT = new URL("..", import.meta.url).pathname;
const CACHE = "wip_age" as unknown as GraphiqueDeFiche;

test("scenario Kind hidden before its page: wip_age is in no list of kinds the front draws from", () => {
  assert.ok(!(GRAPHIQUES_DE_FICHE as readonly string[]).includes("wip_age"));
  assert.ok(!GENRES_DE_PORTEE_PRODUIT.includes(CACHE), "not a product-level kind of the front before its page either");
  assert.deepEqual([...GENRES_DE_PORTEE_PRODUIT], ["epic_governance_wait"], "the list of the product-level kinds is as it was");
});

test("scenario Kind hidden before its page: no menu entry on either dataset, even if the kind is handed to the served-kinds filter", () => {
  for (const reel of [false, true]) {
    assert.ok(!convictionsServies(reel).includes(CACHE), "reel=" + String(reel));
    assert.ok(!convictionsServies(reel, [...GRAPHIQUES_DE_FICHE, CACHE]).includes(CACHE), "handed, reel=" + String(reel));
    assert.deepEqual(convictionsServies(reel, [CACHE]), [], "only the hidden kind handed, reel=" + String(reel));
  }
});

test("scenario Kind hidden before its page: the team form offers no wip_age button on either dataset, none enabled and none drawn disabled", () => {
  for (const reel of [false, true]) {
    assert.ok(!graphiquesOfferts(reel).includes(CACHE), "reel=" + String(reel));
  }
});

test("scenario Kind hidden before its page: no route, whether the address names a sheet of the kind or not", () => {
  assert.equal(convictionDuHash("#/conviction/wip_age"), undefined);
  assert.equal(convictionDuHash("#/conviction/wip_age/12"), undefined);
  assert.deepEqual(convictionDuHash("#/conviction/lead_cycle_h1"), { genre: "lead_cycle_h1" });
});

test("H-16: the tables that map a method and a hypothesis to a kind have no entry for wip_age, and no kind is lent to it", () => {
  assert.ok(!Object.keys(HYPOTHESE_DU_GENRE).includes("wip_age"));
  assert.ok(!Object.keys(CLES_CONVICTION).includes("wip_age"));
  // No sheet of any existing method, under the hypothesis that the provisional table gave to the kind, is classed as wip_age.
  for (const method of METHODES) {
    for (const hypothesis of ["h2", "h1_first_half", "h1_second_half", "h5"]) {
      const genre = genreDeFiche({ method: { method, hypothesis: hypothesis as never } });
      assert.notEqual(genre as string | undefined, "wip_age", method + " " + hypothesis);
    }
  }
  assert.equal(genreDeFiche({ method: { method: METHODES[0], hypothesis: "h2" as never } }), undefined);
});

test("scenario Kind hidden before its page: no source of the front names the kind outside a comment and the catalogues (the exposure is one commit, task 7.2)", () => {
  const trouves: string[] = [];
  for (const s of sources(FRONT, "src", [".ts", ".tsx"])) {
    const code = s.contenu.replace(/\/\*[\s\S]*?\*\//g, "").replace(/\/\/[^\n]*/g, "");
    if (/\bwip_age\b/.test(code)) trouves.push(s.nom);
  }
  assert.deepEqual(trouves, []);
});
