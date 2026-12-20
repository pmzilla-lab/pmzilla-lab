// Task 5.3 (mothra-pmzilla-identity, design I13): the favicon and the icon are generated from the geometry module and the role tokens `text` and
// `mark-bars`; the two tracked files equal a fresh generation, else `icônes périmées : <fichier> (régénérer)`; the generated files are exempt from
// the provenance check by exact name only; index.html links the favicon and MARQUE names the icon.
import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import { test } from "node:test";

import { genererIcones, iconesPerimees } from "../scripts/generer-icones.ts";
import type { Jetons } from "../scripts/generer-jetons.ts";
import { valeurJeton } from "../scripts/generer-jetons.ts";
import { BARRES, CORPS } from "../src/composants/silhouetteGeometrie.ts";
import { MARQUE } from "../src/marque.ts";

const FRONT = new URL("..", import.meta.url).pathname;
const DOSSIER = `${FRONT}public/logos/`;
const SOURCE = JSON.parse(readFileSync(`${FRONT}src/styles/tokens.json`, "utf8")) as Jetons;
const NOMS = ["pmzilla-favicon.svg", "pmzilla-icone.svg"];
// public/logos/ is excluded from the public edition (R-20261114-107): the freshness test skips when the folder is absent.
const SKIP_SANS_LOGOS = existsSync(DOSSIER) ? false : "public/logos/ absent (excluded from the public edition)";

test("the generation gives the favicon and the icon, square, from the geometry module; the favicon in the colour of text alone, the icon in text and mark-bars", () => {
  const icones = genererIcones(SOURCE);
  assert.deepEqual(Object.keys(icones).sort(), NOMS);
  const encre = valeurJeton(SOURCE, "text");
  const barres = valeurJeton(SOURCE, "mark-bars");
  assert.ok(encre !== undefined && barres !== undefined);
  for (const nom of NOMS) {
    const svg = icones[nom];
    assert.match(svg, /^<svg xmlns="http:\/\/www\.w3\.org\/2000\/svg" viewBox="[-\d. ]+"/, nom);
    const [, , largeur, hauteur] = /viewBox="([-\d. ]+)"/.exec(svg)![1].split(" ").map(Number);
    assert.equal(largeur, hauteur, `${nom} : pas carré`);
    assert.ok(svg.includes(`d="${CORPS}"`), nom);
    assert.equal((svg.match(/<rect\b/g) ?? []).length, BARRES.length, nom);
    const couleurs: string[] = [...new Set(svg.match(/#[0-9A-Fa-f]{6}\b/g) ?? [])].sort();
    // Scenario "One-colour favicon" (I13): every fill of the favicon is the value of the `text` token, nothing else; the icon keeps both roles.
    const attendues: string[] = nom === "pmzilla-favicon.svg" ? [encre] : [barres, encre].sort();
    assert.deepEqual(couleurs, attendues, `${nom} : couleurs hors du rôle`);
    if (nom === "pmzilla-favicon.svg") for (const [, valeur] of svg.matchAll(/fill="([^"]*)"/g)) assert.equal(valeur, encre, "favicon : un remplissage hors de text");
    assert.doesNotMatch(svg, /<metadata|c2pa|<image|<text|<rect[^>]*fill="none"/, nom);
  }
});

test("the script writes no colour and no path of its own", () => {
  const source = readFileSync(`${FRONT}scripts/generer-icones.ts`, "utf8").replace(/\/\/.*$/gm, "");
  assert.doesNotMatch(source, /#[0-9A-Fa-f]{6}\b|\bM\d+ \d+ C/);
});

test("a tracked file that differs from a fresh generation fails and names the file", () => {
  const frais = genererIcones(SOURCE);
  assert.deepEqual(iconesPerimees(frais, { ...frais }), []);
  assert.deepEqual(iconesPerimees(frais, { ...frais, "pmzilla-icone.svg": "<svg/>" }), ["icônes périmées : pmzilla-icone.svg (régénérer)"]);
  const sans = { ...frais };
  delete sans["pmzilla-favicon.svg"];
  assert.deepEqual(iconesPerimees(frais, sans), ["icônes périmées : pmzilla-favicon.svg (régénérer)"]);
});

test("the two tracked files equal a fresh generation", { skip: SKIP_SANS_LOGOS }, () => {
  const lus = Object.fromEntries(NOMS.map((nom) => [nom, readFileSync(`${DOSSIER}${nom}`, "utf8")]));
  assert.deepEqual(iconesPerimees(genererIcones(SOURCE), lus), []);
});

test("index.html links the generated favicon, MARQUE names the generated icon, the script npm is declared", () => {
  const html = readFileSync(`${FRONT}index.html`, "utf8");
  assert.match(html, /<link[^>]*rel="icon"[^>]*type="image\/svg\+xml"[^>]*href="\/logos\/pmzilla-favicon\.svg"/);
  assert.equal(MARQUE.icone, "/logos/pmzilla-icone.svg");
  const paquet = JSON.parse(readFileSync(`${FRONT}package.json`, "utf8")) as { scripts: Record<string, string> };
  assert.equal(paquet.scripts["generate-icons"], "node scripts/generer-icones.ts");
  assert.ok(!existsSync(`${DOSSIER}mothra-icone-clair.svg`) && !existsSync(`${DOSSIER}mothra-favicon.svg`), "fichiers Mothra à retirer");
});
