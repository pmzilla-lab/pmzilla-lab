// mothra-local-accounts, final review P2 (revues/fin.md, R-20261220-01): "My account" (MonCompte, mothra/front/src/composants/MonCompte.ts) is a
// component of the design system: it is in the catalogue in its three states (without role, with roles, refusal), with one French specimen (with roles), and
// DESIGN.md describes it (line 3 of the checklist, R-20261103-18).
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import type { Jetons } from "../scripts/generer-jetons.ts";
import { genererCatalogue } from "../scripts/catalogue.ts";

const FRONT = new URL("..", import.meta.url).pathname;
const SOURCE = JSON.parse(readFileSync(`${FRONT}src/styles/tokens.json`, "utf8")) as Jetons;
const PAGE = genererCatalogue(SOURCE, "");

test("the catalogue holds the section My account with its three states", () => {
  assert.ok(PAGE.includes("My account"), "section My account absente");
  for (const titre of ["my account without role", "my account with roles", "my account refusal"]) {
    assert.ok(PAGE.includes(`<figcaption>${titre}</figcaption>`), `spécimen absent : ${titre}`);
  }
  assert.ok(PAGE.includes('class="mon-compte"'), "le composant MonCompte n'est pas rendu");
});

function corps(titre: string): string {
  const debut = PAGE.indexOf(`<figcaption>${titre}</figcaption>`);
  assert.ok(debut >= 0, `spécimen absent : ${titre}`);
  const fin = PAGE.indexOf("</figure>", debut);
  return PAGE.slice(debut, fin);
}

test("the catalogue shows My account in French as Mon compte, inside the French specimen", () => {
  const fr = corps("my account with roles (French)");
  assert.ok(fr.includes("Mon compte"), "titre français absent du spécimen");
  assert.ok(fr.includes("Rôles :"), "libellé des rôles français absent du spécimen");
  assert.ok(!fr.includes("My account"), "titre anglais dans le spécimen français");
  assert.ok(corps("my account with roles").includes("My account"), "titre anglais absent du spécimen anglais");
});

test("the refusal specimen shows the translated alert, the other states show none", () => {
  const refus = corps("my account refusal");
  assert.ok(/role="alert"/.test(refus), "alerte absente du spécimen refus");
  assert.ok(refus.includes("Unknown user."), "message traduit absent du spécimen refus");
  for (const titre of ["my account without role", "my account with roles", "my account with roles (French)"]) {
    assert.ok(!/role="alert"/.test(corps(titre)), `alerte inattendue : ${titre}`);
  }
});

test("DESIGN.md names the MonCompte component", () => {
  const design = readFileSync(`${FRONT}DESIGN.md`, "utf8");
  assert.ok(design.includes("MonCompte"), "MonCompte absent de DESIGN.md");
});
