// Change mothra-identity-navigation (task 1.1 tests first; design N1 to N4, rows U of "Tests"): written first by the tester agent, from the validated spec only.
// Level U: the components rendered by the server renderer under the catalogues, and static reads of the sources and the style sheet. Scenarios: Pictogram
// alone, Name outside the list, Collapse (render), Wide content, Not the administrator, Change of screen and Reload (static: nothing in browser storage),
// First Tab stop (render), Components in the catalogue, Reduced motion (style sheet).
// Fixed by the tester, never to weaken: the new files are `src/composants/Pictogramme.ts` (`Pictogramme({ nom })`, `NOMS_PICTOGRAMMES`),
// `BoutonRepli.ts`, `LienEvitement.ts`; `NavigationLaterale` takes `replie: boolean` and `surBascule: () => void`; the collapsed column carries the class
// `nav-laterale-repliee`; the collapse button has the class `nav-repli` and `aria-controls` the id of the `aside`; the shell (`Coquille`) renders the skip link
// first and gives `main` an `id` and `tabindex="-1"`; labels hidden visually carry the class `visuellement-cache` (never display: none).
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createElement as h } from "react";
import { test } from "node:test";

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";

import { Application } from "../src/Application.ts";
import { NavigationLaterale } from "../src/composants/NavigationLaterale.ts";
import { Coquille } from "../src/gabarits/Coquille.ts";
import { catalogues } from "../src/i18n/langue.ts";
import { rendre } from "./rendu.ts";

const FRONT = new URL("..", import.meta.url).pathname;
const en = catalogues.en;
const fr = catalogues.fr;
const NOMS = ["accueil", "convictions", "mesures", "fiches", "reglages", "big-room", "replier", "deplier", "langue", "compte"];

async function pictogramme(): Promise<{ Pictogramme: (p: { nom: string }) => import("react").ReactElement; NOMS_PICTOGRAMMES: readonly string[] }> {
  const m = (await import("../src/composants/Pictogramme.ts")) as Record<string, unknown>;
  assert.equal(typeof m.Pictogramme, "function", "Pictogramme absent de src/composants/Pictogramme.ts");
  return m as never;
}

const entrees = { accueilCourant: true, convictions: [{ genre: "lead_cycle_h1" as const, courante: false }, { genre: "epic_governance_wait" as const, courante: false }], tableau: { courant: false }, fiches: { courant: false } };
const nav = (replie: boolean, admin = false) => h(NavigationLaterale, { ...entrees, ...(admin ? { reglages: { courant: false } } : {}), replie, surBascule: () => undefined } as never);

test("the closed list of pictograms is exactly the ten names of the design, big-room, langue and compte included", async () => {
  const { NOMS_PICTOGRAMMES } = await pictogramme();
  assert.deepEqual([...NOMS_PICTOGRAMMES].sort(), [...NOMS].sort());
});

test("a pictogram is a decorative drawing: aria-hidden, no text, no title, no colour literal in its paths, the ink stroke in currentColor", async () => {
  const { Pictogramme } = await pictogramme();
  for (const nom of NOMS) {
    const html = rendre(h(Pictogramme, { nom }), "en");
    assert.match(html, /<svg\b[^>]*aria-hidden="true"/, nom);
    assert.doesNotMatch(html, /<text\b|<title\b|aria-label=|tabindex=/, nom);
    assert.doesNotMatch(html, /#[0-9a-fA-F]{3,8}\b|rgb\(|hsl\(/, `${nom}: a colour written in a path`);
    assert.match(html, /currentColor/, nom);
  }
});

test("a name outside the closed list is refused", async () => {
  const { Pictogramme } = await pictogramme();
  assert.throws(() => rendre(h(Pictogramme, { nom: "inconnu" }), "en"));
});

test("the two collapse pictograms are distinct drawings (no rotation of one)", async () => {
  const { Pictogramme } = await pictogramme();
  assert.notEqual(rendre(h(Pictogramme, { nom: "replier" }), "en"), rendre(h(Pictogramme, { nom: "deplier" }), "en"));
});

for (const replie of [false, true]) {
  const etat = replie ? "collapsed" : "expanded";
  test(`${etat}: every pictogram sits beside a written label inside its entry, none alone`, () => {
    const html = rendre(nav(replie, true), "en");
    const svgs = [...html.matchAll(/<(a|button)\b[^>]*>((?:(?!<\/\1>)[\s\S])*?)<\/\1>/g)].filter((m) => /<svg\b/.test(m[2]!));
    assert.ok(svgs.length >= 6, "every entry and the collapse button carry a pictogram");
    for (const m of svgs) {
      const texte = m[2]!.replace(/<svg[\s\S]*?<\/svg>/g, "").replace(/<[^>]*>/g, "").trim();
      assert.ok(texte.length > 0, `pictogram without a written label: ${m[0].slice(0, 80)}`);
    }
  });

  test(`${etat}: the collapse button has aria-controls, aria-expanded and the name of its state`, () => {
    const html = rendre(nav(replie), "en");
    const bouton = /<button\b[^>]*class="[^"]*nav-repli[^"]*"[^>]*>[\s\S]*?<\/button>/.exec(html)?.[0];
    assert.ok(bouton !== undefined, "no collapse button");
    assert.match(bouton, new RegExp(`aria-expanded="${replie ? "false" : "true"}"`));
    const id = /aria-controls="([^"]+)"/.exec(bouton)?.[1];
    assert.ok(id !== undefined && new RegExp(`<aside\\b[^>]*id="${id}"`).test(html), "aria-controls points at the column");
    assert.ok(bouton.replace(/<[^>]*>/g, "").includes(replie ? en["nav.expand"]! : en["nav.collapse"]!), "name of the state");
  });

  test(`${etat}: no Settings entry (Settings heading or accounts entry) for a user who is not the administrator`, () => {
    const html = rendre(nav(replie, false), "en");
    const reglages = en["admin.settings.title"];
    const comptes = en["accounts.title"];
    assert.ok(reglages !== undefined && reglages.length > 0, "key admin.settings.title is absent from the catalogue");
    assert.ok(comptes !== undefined && comptes.length > 0, "key accounts.title is absent from the catalogue");
    assert.ok(!html.includes(reglages));
    assert.ok(!html.includes(comptes));
  });

  test(`${etat}: every entry keeps its label in the accessible tree`, () => {
    for (const langue of ["en", "fr"] as const) {
      const html = rendre(nav(replie, true), langue);
      const c = catalogues[langue];
      for (const cle of ["nav.home", "nav.dashboard", "nav.sheets", "admin.settings.title"]) assert.ok(html.includes(c[cle]!), `${langue} ${cle}`);
      assert.doesNotMatch(html, /display:\s*none/, "a label is hidden visually, never with display: none");
    }
  });
}

test("collapsed: the column carries its collapsed class and the labels are visually hidden; expanded: neither", () => {
  assert.match(rendre(nav(true), "en"), /nav-laterale-repliee/);
  assert.match(rendre(nav(true), "en"), /visuellement-cache/);
  assert.doesNotMatch(rendre(nav(false), "en"), /nav-laterale-repliee|visuellement-cache/);
});

test("the catalogues hold the two button names and the skip link in both languages", () => {
  assert.equal(en["nav.collapse"], "Collapse the menu");
  assert.equal(fr["nav.collapse"], "Replier le menu");
  assert.equal(en["nav.expand"], "Expand the menu");
  assert.equal(fr["nav.expand"], "Déplier le menu");
  assert.equal(en["nav.skipToContent"], "Skip to content");
  assert.equal(fr["nav.skipToContent"], "Aller au contenu");
});

test("the skip link is the first focusable element of the shell and targets the main content, which can take focus", () => {
  const html = rendre(h(Coquille, { navigation: nav(false), jeu: "synthetic", children: h("p", null, "x") }), "en");
  const premier = /<(a|button|input|select|textarea)\b[^>]*>/.exec(html)?.[0];
  assert.ok(premier !== undefined && premier.startsWith("<a"), "the first focusable element is a link");
  const cible = /href="#([^"]+)"/.exec(premier)?.[1];
  assert.ok(cible !== undefined, "the skip link targets an id");
  const apres = html.slice(html.indexOf(premier));
  assert.ok(apres.slice(premier.length).replace(/<[^>]*>/g, " ").trimStart().startsWith(en["nav.skipToContent"]!), "its text is nav.skipToContent");
  assert.match(html, new RegExp(`<main\\b[^>]*id="${cible}"[^>]*tabindex="-1"|<main\\b[^>]*tabindex="-1"[^>]*id="${cible}"`));
});

test("the collapsed state is never written to nor read from browser storage", () => {
  for (const f of ["src/composants/BoutonRepli.ts", "src/composants/NavigationLaterale.ts", "src/gabarits/Coquille.ts", "src/Application.ts"]) {   // Application.ts holds the state (useState)
    const source = readFileSync(`${FRONT}${f}`, "utf8").replace(/\/\/.*$/gm, "");
    assert.doesNotMatch(source, /localStorage|sessionStorage|indexedDB|document\.cookie/, f);
  }
});

test("the application renders the side column expanded at load, on every screen (state kept in the shell, expanded at each load)", () => {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  for (const ecran of ["squelette", "fiches"] as const) {
    const html = rendre(h(QueryClientProvider, { client }, h(Application, { ecranInitial: ecran })), "en");
    assert.match(html, /<button[^>]*class="nav-repli"[^>]*aria-expanded="true"|<button[^>]*aria-expanded="true"[^>]*class="nav-repli"/, ecran);
    assert.doesNotMatch(html, /nav-laterale-repliee/, ecran);
    assert.doesNotMatch(html, /coquille-principal-large/, ecran);
  }
});

test("the component catalogue shows Pictogramme, BoutonRepli (expanded and collapsed) and LienEvitement (at rest and focused)", () => {
  const source = readFileSync(`${FRONT}scripts/catalogue.ts`, "utf8");
  for (const nom of ["Pictogramme", "BoutonRepli", "LienEvitement"]) assert.match(source, new RegExp(`\\b${nom}\\b`), nom);
});

test("reduced motion: the style sheet sets every transition to none under prefers-reduced-motion, and writes a transition only through the motion token", () => {
  const css = readFileSync(`${FRONT}src/styles/styles.css`, "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
  assert.match(css, /@media\s*\(prefers-reduced-motion:\s*reduce\)[\s\S]*?transition:\s*none/);
  for (const [i, ligne] of css.split("\n").entries()) {
    if (/\btransition\s*:/.test(ligne) && !/var\(--motion-duration\)|:\s*none/.test(ligne)) assert.fail(`styles.css:${i + 1}: a transition outside the motion token`);
  }
});

test("targets and focus: the navigation entries and the collapse button read the minimum target token, and no rule removes the focus outline", () => {
  const css = readFileSync(`${FRONT}src/styles/styles.css`, "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
  for (const sel of [".nav-entree", ".nav-repli"]) {
    const regle = new RegExp(`${sel.replace(".", "\\.")}\\s*\\{[^}]*\\}`).exec(css)?.[0];
    assert.ok(regle !== undefined, `rule ${sel} absent`);
    assert.match(regle, /min-height:\s*var\(--target-min\)/, sel);
  }
  assert.doesNotMatch(css, /outline:\s*(none|0)\s*;(?![^}]*box-shadow)/, "a rule removes the outline without a ring");
});
