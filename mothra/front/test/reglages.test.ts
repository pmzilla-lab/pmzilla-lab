// Unit tests of the Settings entry (mothra-bigroom-release-calendar, task 3.25, BR48): the entry replaces the accounts entry of the side navigation, the page holds
// the link to the accounts page and the reminder, the address is a screen of its own. Own tests of the code of the task; no network, no database.
import assert from "node:assert/strict";
import { test } from "node:test";
import { createElement as h } from "react";

import { ecranDuHash } from "../src/Application.ts";
import { ADRESSE_COMPTES, ADRESSE_REGLAGES } from "../src/api/adresse.ts";
import { NavigationLaterale } from "../src/composants/NavigationLaterale.ts";
import { catalogues } from "../src/i18n/langue.ts";
import { PageReglages } from "../src/pages/PageReglages.ts";
import { cleTitreEcran } from "../src/titreDocument.ts";
import { rendre } from "./rendu.ts";

test("the Settings address is a screen of its own, distinct from the accounts address", () => {
  assert.equal(ADRESSE_REGLAGES, "#/reglages");
  assert.equal(ecranDuHash("#/reglages"), "reglages");
  assert.equal(ecranDuHash(ADRESSE_COMPTES), "comptes");
  assert.equal(cleTitreEcran("reglages"), "admin.settings.title");
});

test("the side navigation offers the Settings entry when asked, current on its screen, and no direct accounts entry", () => {
  const avec = rendre(h(NavigationLaterale, { accueilCourant: false, convictions: [], reglages: { courant: true } }), "en");
  assert.match(avec, /<a href="#\/reglages" class="nav-entree nav-entree-courante" aria-current="page">(?:<svg(?:(?!<\/svg>)[\s\S])*<\/svg>)<span class="nav-etiquette">Settings<\/span><\/a>/);
  assert.doesNotMatch(avec, /href="#\/comptes"/);
  const sans = rendre(h(NavigationLaterale, { accueilCourant: true, convictions: [] }), "en");
  assert.doesNotMatch(sans, /href="#\/reglages"/);
});

test("the Settings page holds the accounts link and the reminder, in each language, with one level-one heading", () => {
  for (const langue of ["en", "fr"] as const) {
    const html = rendre(h(PageReglages, {}), langue);
    const c = catalogues[langue];
    assert.ok(html.includes(`href="#/comptes"`), langue);
    assert.ok(html.includes(c["accounts.title"]!), langue);
    assert.ok(html.replaceAll("&#x27;", "'").includes(c["bigRoom.admin.reminder"]!), langue);
    assert.equal((html.match(/<h1\b/g) ?? []).length, 1, langue);
  }
});
