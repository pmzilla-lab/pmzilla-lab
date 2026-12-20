// Task 4.3 (mothra-pmzilla-identity, design I3): the Outfit display family is pinned and inventoried, imported from the bundle for the weights of
// the answers only, and read through its token by the key figures; no font family literal is written in a rule.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

const FRONT = new URL("..", import.meta.url).pathname;
const RACINE_DEPOT = new URL("../../../", import.meta.url).pathname;

test("@fontsource/outfit is pinned exactly in the front package and inventoried in composants.yaml", () => {
  const paquet = JSON.parse(readFileSync(`${FRONT}package.json`, "utf8")) as { dependencies: Record<string, string> };
  assert.match(paquet.dependencies["@fontsource/outfit"] ?? "", /^\d+\.\d+\.\d+$/);
  const inventaire = readFileSync(`${RACINE_DEPOT}docs/pmzilla/composants.yaml`, "utf8");
  assert.match(inventaire, /name: "@fontsource\/outfit", kind: npm-package/);
});

test("the entry of the bundle imports the Outfit files of the weights 700 and 800, latin subset, and no other weight", () => {
  const entree = readFileSync(`${FRONT}src/main.ts`, "utf8");
  const importes = [...entree.matchAll(/^import "@fontsource\/outfit\/([^"]+)";$/gm)].map((m) => m[1]).sort();
  assert.deepEqual(importes, ["latin-700.css", "latin-800.css"]);
});

test("the key figure reads the display family token and no font family literal", () => {
  const css = readFileSync(`${FRONT}src/styles/styles.css`, "utf8");
  const regle = /\.chiffre-valeur\s*\{([^}]*)\}/.exec(css);
  assert.ok(regle, "règle .chiffre-valeur absente");
  assert.match(regle[1], /font-family:\s*var\(--font-family-display\)/);
  assert.doesNotMatch(css, /font-family:\s*["'A-Za-z][^;]*(?:Outfit|IBM Plex)/);
});
