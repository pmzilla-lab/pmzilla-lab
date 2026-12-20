// Task 5.1 (mothra-pmzilla-identity, design I4): the displayed name is PMZilla Lab, the document title of each screen is unique and never holds the
// former name, the logo and its accessible name come from the one point `marque.ts` and the catalogues.
import assert from "node:assert/strict";
import { existsSync } from "node:fs";
import { test } from "node:test";
import { createIntl } from "react-intl";

import { GRAPHIQUES_DE_FICHE } from "@mothra/contract/listes-fiche";

import { CLES_CONVICTION } from "../src/convictions.ts";
import { catalogues } from "../src/i18n/langue.ts";
import { MARQUE } from "../src/marque.ts";
import { cleTitreDemarrage, cleTitreEcran, titreDocument } from "../src/titreDocument.ts";

const FRONT = new URL("..", import.meta.url).pathname;

test("app.title is PMZilla Lab in both catalogues and no catalogue text holds the former name", () => {
  for (const langue of ["en", "fr"] as const) {
    assert.equal(catalogues[langue]["app.title"], "PMZilla Lab", langue);
    assert.equal(catalogues[langue]["app.title"], catalogues[langue][MARQUE.nom], langue);
    const trouves = Object.entries(catalogues[langue]).filter(([cle, texte]) => (cle.startsWith("app.") || cle.startsWith("logo.")) && /Mothra/.test(texte));
    assert.deepEqual(trouves, [], langue);
  }
});

test("the logo key becomes logo.pmzilla.alt with the texts of the design, and logo.mothra.alt is gone", () => {
  assert.equal(catalogues.en["logo.pmzilla.alt"], "PMZilla Lab logo");
  assert.equal(catalogues.fr["logo.pmzilla.alt"], "Logo de PMZilla Lab");
  for (const langue of ["en", "fr"] as const) assert.equal("logo.mothra.alt" in catalogues[langue], false, langue);
});

// public/logos/ is excluded from the public edition (R-20261114-107): this case skips when the folder is absent.
const SKIP_SANS_LOGOS = existsSync(`${FRONT}public/logos/`) ? false : "public/logos/ absent (excluded from the public edition)";

test("MARQUE names the PMZilla Lab logo, a file shipped in public/logos/", { skip: SKIP_SANS_LOGOS }, () => {
  assert.equal(MARQUE.logo, "/logos/pmzilla-logo-clair-transparent.svg");
  assert.ok(existsSync(`${FRONT}public${MARQUE.logo}`), "logo absent de public/logos/");
});

test("the document title of each screen is the screen title filled into app.documentTitle, unique per screen, never holding Mothra", () => {
  const ecrans = [
    cleTitreEcran("squelette"),
    cleTitreEcran("tableau"),
    ...GRAPHIQUES_DE_FICHE.map((genre) => cleTitreEcran("conviction", genre)),
    cleTitreEcran("fiches"),
    cleTitreEcran("fiche"),
    cleTitreEcran("comptes"),
    cleTitreDemarrage("sonde"),
    cleTitreDemarrage("echec"),
  ];
  assert.deepEqual(ecrans.slice(2, 2 + GRAPHIQUES_DE_FICHE.length), GRAPHIQUES_DE_FICHE.map((g) => CLES_CONVICTION[g].enonce));
  assert.deepEqual([...ecrans.slice(0, 2), ...ecrans.slice(2 + GRAPHIQUES_DE_FICHE.length)], [
    "home.title", "tableau.title", "fiche.list.title", "fiche.title", "accounts.title", "page.loading", "page.serverUnreachable",
  ]);
  for (const langue of ["en", "fr"] as const) {
    const messages = catalogues[langue];
    const intl = createIntl({ locale: langue, messages });
    const titres = ecrans.map((cle) => titreDocument(intl, cle));
    assert.equal(new Set(titres).size, titres.length, `titres de document non uniques (${langue})`);
    for (const [i, titre] of titres.entries()) {
      assert.equal(titre, `${messages[ecrans[i]]} · PMZilla Lab`, ecrans[i]);
      assert.doesNotMatch(titre, /Mothra/, ecrans[i]);
    }
  }
});
