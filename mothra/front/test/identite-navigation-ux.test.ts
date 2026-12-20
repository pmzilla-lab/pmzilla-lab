// Change mothra-identity-navigation, reading UX of the 14/12 (points 1 and 3): written first by the tester agent, from the UX reading only.
// Level U: the components rendered by the server renderer and static reads of the style sheet (a computed style is read by the end-to-end test of the same points).
// Assumptions of the tester, to confirm and never to weaken: the current entry keeps the documented class `nav-entree-courante` and `aria-current="page"` in both states;
// in the collapsed column a marker that is not a colour (a border on the start edge, an inset shadow, or a pseudo-element with content) is declared by a rule of
// `.nav-entree-courante` that applies collapsed (no `:not(.nav-laterale-repliee)`, no rule under the label); the controls of the bottom of the column (language, identifier,
// registration) are out of the tab order and out of the accessible tree when collapsed: the style sheet hides `.nav-bas` of the collapsed column with display: none or
// visibility: hidden, or the markup carries inert, hidden or aria-hidden.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createElement as h } from "react";
import { test } from "node:test";

import { NavigationLaterale } from "../src/composants/NavigationLaterale.ts";
import { rendre } from "./rendu.ts";

const FRONT = new URL("..", import.meta.url).pathname;
const css = readFileSync(`${FRONT}src/styles/styles.css`, "utf8").replace(/\/\*[\s\S]*?\*\//g, "");

const entrees = { accueilCourant: false, convictions: [], tableau: { courant: true }, fiches: { courant: false } };
const bas = h("div", null, h("select", { className: "langue" }), h("input", { type: "text" }), h("button", { type: "button" }, "save"));
const nav = (replie: boolean) => h(NavigationLaterale, { ...entrees, bas, replie, surBascule: () => undefined } as never);

function regles(): { selecteur: string; corps: string }[] {
  return [...css.matchAll(/([^{}]+)\{([^{}]*)\}/g)].map((m) => ({ selecteur: m[1]!.trim(), corps: m[2]! }));
}

for (const replie of [false, true]) {
  test(`${replie ? "collapsed" : "expanded"}: exactly one entry is current, with aria-current="page" and the documented class`, () => {
    const html = rendre(nav(replie), "en");
    assert.equal([...html.matchAll(/aria-current="page"/g)].length, 1);
    assert.match(html, /<a\b[^>]*class="[^"]*nav-entree-courante[^"]*"[^>]*aria-current="page"|<a\b[^>]*aria-current="page"[^>]*class="[^"]*nav-entree-courante[^"]*"/);
  });
}

test("the current entry is marked by something that is not a colour, in the collapsed column too (WCAG 1.4.1, 1.4.11)", () => {
  const candidates = regles().filter((r) => r.selecteur.split(",").some((s) => /\.nav-entree-courante\b/.test(s) && !/:not\(\.nav-laterale-repliee\)|nav-etiquette/.test(s)));
  assert.ok(candidates.length > 0, "no rule for .nav-entree-courante");
  const marque = candidates.some((r) => /(?:border-inline-start|border-left)\s*:\s*(?!none|0)[^;]+|box-shadow\s*:\s*inset[^;]+/.test(r.corps)) ||
    regles().some((r) => /\.nav-entree-courante(?:\s*|\.nav-[\w-]+)?::?(before|after)/.test(r.selecteur) && /content\s*:\s*(?!none)/.test(r.corps));
  assert.ok(marque, "the collapsed current entry differs from the others by colour and weight only: add a start-edge border, an inset shadow or a pseudo-element marker");
});

test("collapsed: the controls of the bottom of the column are out of the tab order and of the accessible tree", () => {
  const html = rendre(nav(true), "en");
  const cache = regles().some((r) => /\.nav-laterale-repliee\s+\.nav-bas\b/.test(r.selecteur) && /display\s*:\s*none|visibility\s*:\s*hidden/.test(r.corps));
  const balise = /<div\b[^>]*class="nav-bas"[^>]*>/.exec(html)?.[0] ?? "";
  assert.ok(cache || /\binert\b|\bhidden\b|aria-hidden="true"/.test(balise), "a hidden control that can take the focus gives an invisible focus (WCAG 2.4.7)");
});

test("expanded: the controls of the bottom of the column are reachable (no hiding rule outside the collapsed column)", () => {
  assert.ok(!regles().some((r) => /(^|,)\s*\.nav-bas\s*$/.test(r.selecteur) && /display\s*:\s*none|visibility\s*:\s*hidden/.test(r.corps)));
  assert.doesNotMatch(rendre(nav(false), "en"), /<div\b[^>]*class="nav-bas"[^>]*(inert|hidden|aria-hidden)/);
});
