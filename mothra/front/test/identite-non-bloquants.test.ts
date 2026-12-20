// Non-blocking points of round 2 of the identity review (reserve 352): the Escape tooltips, the chart resize and its single listener.
// No browser and no DOM library in the front unit level: the checks read the sources (comments removed), like the other static tests of the package.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

const FRONT = new URL("..", import.meta.url).pathname;
const sansCommentaires = (s: string): string => s.replace(/\/\*[\s\S]*?\*\//g, "").replace(/^\s*\/\/.*$/gm, "").replace(/\s\/\/ .*$/gm, "");
const lire = (chemin: string): string => sansCommentaires(readFileSync(`${FRONT}${chemin}`, "utf8"));

// ---- (1) Escape closes the tooltips of the collapsed column, without moving the focus (WCAG 1.4.13) ---------------------------

test("reserve 352 (1): Escape sets the closed state, and only that, in the side column", () => {
  const nav = lire("src/composants/NavigationLaterale.ts");
  const gestionnaire = /onKeyDown:[^\n]*\n?/.exec(nav)?.[0] ?? "";
  assert.match(gestionnaire, /key\s*===\s*"Escape"[^;]*changerFermees\(true\)/, "Escape ferme les bulles");
  assert.doesNotMatch(gestionnaire, /\.focus\(|\.blur\(|preventDefault|stopPropagation/, "Escape ne déplace pas le focus");
  assert.match(nav, /fermees\s*\?\s*"nav-bulles-fermees"/, "l'état fermé se traduit par la classe nav-bulles-fermees");
  assert.match(nav, /onFocus:\s*\(\)\s*=>\s*changerFermees\(false\)/, "le focus suivant rouvre les bulles");
  assert.match(nav, /onMouseOver:\s*\(\)\s*=>\s*changerFermees\(false\)/, "le survol suivant rouvre les bulles");
});

test("reserve 352 (1): every rule that shows a collapsed label excludes the closed state", () => {
  const css = sansCommentaires(readFileSync(`${FRONT}src/styles/styles.css`, "utf8"));
  const regles = [...css.matchAll(/([^{}]*\.nav-etiquette[^{}]*)\{([^}]*)\}/g)];
  const visibles = regles.filter(([, , corps]) => /position:\s*absolute/.test(corps) && /clip:\s*auto/.test(corps));
  assert.ok(visibles.length > 0, "aucune règle d'affichage de la bulle trouvée");
  for (const [, selecteurs] of visibles) {
    for (const s of selecteurs.split(",").map((x) => x.trim()).filter((x) => x !== "")) {
      assert.match(s, /\.nav-laterale-repliee:not\(\.nav-bulles-fermees\)/, `bulle sans exclusion de l'état fermé : ${s}`);
    }
  }
  assert.ok(css.includes(".nav-bulles-fermees"), "la classe d'état fermé est portée par la feuille");
});

// ---- (2) the chart follows its container without a reload ---------------------------------------------------------------------

test("reserve 352 (2): the chart is resized by an observer of its container, released at cleanup", () => {
  const src = lire("src/composants/Graphique.ts");
  assert.match(src, /new ResizeObserver\(/, "un observateur de taille");
  assert.match(src, /\.observe\(element\)/, "il observe le conteneur du graphique");
  assert.match(src, /\.resize\(\)/, "il redimensionne l'instance");
  assert.match(src, /observateur\??\.disconnect\(\)/, "il est libéré au nettoyage");
  assert.match(src, /dispose\(\)/, "l'instance est libérée au nettoyage");
});

// ---- (4) one resize path at a time: no double listener ------------------------------------------------------------------------

test("reserve 352 (4): the window resize listener exists only as a fallback when there is no ResizeObserver", () => {
  const src = lire("src/composants/Graphique.ts");
  const ajouts = [...src.matchAll(/window\.addEventListener\("resize"/g)];
  const retraits = [...src.matchAll(/window\.removeEventListener\("resize"/g)];
  assert.equal(ajouts.length, retraits.length, "chaque écouteur ajouté est retiré");
  for (const ajout of ajouts) {
    const avant = src.slice(0, ajout.index ?? 0).split("\n").slice(-4).join("\n");
    assert.match(avant, /observateur\s*===\s*undefined|!observateur|observateur\s*==\s*null/, "écouteur de fenêtre non gardé : l'observateur et lui redimensionnent deux fois");
  }
});
