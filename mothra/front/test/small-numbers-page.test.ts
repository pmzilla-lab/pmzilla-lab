// Task 8.1 of masking-optional (design D7; spec "The page explains masking and its limit"): the page "Small numbers", its texts, its entry under Settings
// and the reminder of the Settings page. Written before the code by the tester agent. Names assumed where the spec gives none (adapt the name, never
// weaken): address "#/reglages/petits-nombres", screen "petitsNombres", component src/pages/PageSmallNumbers.ts exporting PageSmallNumbers({ source }),
// source { lire(), enregistrer(setting) }. The behaviour of the control (off by default, refused value, saving) is in tests/e2e/option-masquage-parcours.spec.ts.
import assert from "node:assert/strict";
import { test } from "node:test";

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createElement as h } from "react";

import { ecranDuHash } from "../src/Application.ts";
import { catalogues } from "../src/i18n/langue.ts";
import { LIENS_REGLAGES } from "../src/pages/PageReglages.ts";
import { cleTitreEcran } from "../src/titreDocument.ts";
import { rendre, texte } from "./rendu.ts";

const ADDRESS = "#/reglages/petits-nombres";

// The texts of design D7, written here, not read from the catalogue.
const D7: ReadonlyArray<readonly [string, string, string]> = [
  ["admin.smallNumbers.title", "Small numbers", "Petits nombres"],
  [
    "admin.smallNumbers.intro",
    'A figure computed on very few items can make a person or a piece of work recognisable. By default, all figures are shown. If you turn masking on, figures computed on fewer items than the number you choose, zero included, are replaced with "masked", for everyone using the application. A total or a share with a masked part is masked too.',
    "Un chiffre calculé sur très peu d'éléments peut permettre de reconnaître une personne ou un travail précis. Par défaut, tous les chiffres sont affichés. Si vous activez le masquage, les chiffres calculés sur moins d'éléments que le nombre choisi, zéro compris, sont remplacés par « masqué », pour tous les utilisateurs de l'application. Un total ou une part dont un élément est masqué l'est aussi.",
  ],
  [
    "admin.smallNumbers.limits",
    "Some verdicts may then be impossible to reach. A masked figure can sometimes be worked out from the other figures shown.",
    "Des verdicts peuvent alors devenir impossibles à établir. Un chiffre masqué peut parfois se déduire des autres chiffres affichés.",
  ],
  ["admin.smallNumbers.enable", "Mask small numbers", "Masquer les petits nombres"],
  ["admin.smallNumbers.threshold", "Mask below this number of items", "Masquer en dessous de ce nombre d'éléments"],
  ["admin.smallNumbers.range", "Enter a whole number from 2 to 20.", "Saisissez un nombre entier de 2 à 20."],
  ["admin.smallNumbers.saved", "Setting saved.", "Réglage enregistré."],
  [
    "bigRoom.admin.reminder",
    "A secret, the Jira scope and the other protections cannot be edited here.",
    "Un secret, le périmètre Jira et les autres protections ne se modifient pas ici.",
  ],
];

test("the texts of the page are those of design D7 in both catalogues, and none writes the floor in full", () => {
  for (const [key, english, french] of D7) {
    assert.equal(catalogues.en[key], english, "en " + key);
    assert.equal(catalogues.fr[key], french, "fr " + key);
    assert.doesNotMatch(english + " " + french, /\b5\b|\bfive\b|\bcinq\b/i, key);
  }
});

test("the page is the third entry under Settings, a screen of its own titled by its heading", () => {
  assert.deepEqual(LIENS_REGLAGES.map((l) => l.adresse), ["#/reglages/organisation", "#/comptes", ADDRESS]);
  assert.equal(LIENS_REGLAGES[2]?.cle, "admin.smallNumbers.title");
  assert.equal(ecranDuHash(ADDRESS) as string, "petitsNombres");
  assert.equal(cleTitreEcran("petitsNombres" as never), "admin.smallNumbers.title");
});

test("the page explains masking and its limit before the control, with one level-one heading, in each language", async () => {
  const path = "../src/pages/PageSmallNumbers.ts";
  const { PageSmallNumbers } = (await import(path)) as { PageSmallNumbers: (p: { source: unknown }) => never };
  const source = { lire: () => new Promise<never>(() => {}), enregistrer: () => new Promise<never>(() => {}) };
  for (const langue of ["en", "fr"] as const) {
    const html = rendre(h(QueryClientProvider, { client: new QueryClient() }, h(PageSmallNumbers, { source })), langue).replaceAll("&#x27;", "'").replaceAll("&quot;", '"');
    const c = catalogues[langue];
    assert.equal((html.match(/<h1\b/g) ?? []).length, 1, langue);
    assert.ok(texte(html).includes(c["admin.smallNumbers.title"]!), langue + " title");
    const control = html.search(/<input\b/);
    for (const key of ["admin.smallNumbers.intro", "admin.smallNumbers.limits"]) {
      const at = html.indexOf(c[key]!);
      assert.ok(at >= 0, langue + " " + key);
      assert.ok(control < 0 || at < control, langue + " " + key + " before the control");
    }
  }
});
