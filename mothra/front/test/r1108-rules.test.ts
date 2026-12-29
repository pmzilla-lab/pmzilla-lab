// R-1108, the rules the author accepted on 27/12 (points 4 to 12 of the screen review), one test per rule, at the level of the common components,
// against DESIGN.md. Markup, stylesheet and sources only, no browser. Written after the code. Synthetic values only.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { createElement as h } from "react";
import { useIntl } from "react-intl";

import { BandeauMarque } from "../src/composants/BandeauMarque.ts";
import { ErreurAvecReessai } from "../src/composants/ErreurAvecReessai.ts";
import { explanationStateKey } from "../src/composants/Fiche.ts";
import { Graphique } from "../src/composants/Graphique.ts";
import { NavigationLaterale } from "../src/composants/NavigationLaterale.ts";
import { TableRegion } from "../src/composants/TableRegion.ts";
import { GabaritFiche } from "../src/gabarits/GabaritFiche.ts";
import { longDate, shortDate } from "../src/i18n/dates.ts";
import { catalogues } from "../src/i18n/langue.ts";
import { rendre } from "./rendu.ts";
import { sources } from "./statique.ts";

const FRONT = new URL("..", import.meta.url).pathname;
const LANGUAGES = ["en", "fr"] as const;
const CSS = readFileSync(`${FRONT}src/styles/styles.css`, "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
const RULES = [...CSS.matchAll(/([^{}]+)\{([^{}]*)\}/g)].map((m) => ({ selectors: m[1]!.split(",").map((s) => s.trim()), body: m[2]! }));
const declarations = (selector: string): string => RULES.filter((r) => r.selectors.includes(selector)).map((r) => r.body).join(";");
const front = sources(FRONT, "src", [".ts", ".tsx"]);

test("R-1108 rule 4: one drawing for every button, and a quiet variant for secondary actions and toggles", () => {
  const drawing = RULES.find((r) => r.selectors.includes(".bouton") && r.selectors.includes(".fiche-bouton") && /background:/.test(r.body));
  assert.ok(drawing !== undefined, "the two classes share one drawing");
  assert.doesNotMatch(declarations(".fiche-bouton").replace(drawing.body, ""), /background:|border:|padding:/);
  const quiet = RULES.find((r) => r.selectors.includes(".button-quiet"));
  assert.ok(quiet !== undefined && quiet.selectors.includes(".fiche-bouton[aria-expanded]"));
  assert.match(quiet.body, /background:\s*var\(--color-surface\)/);
  // A deletion or a withdrawal is never drawn as the main action.
  const destructive = front.flatMap((s) => s.contenu.split("\n").filter((l) => /h\("button"/.test(l) && /accounts\.delete|contest\.withdraw|admin\.retire"/.test(l)));
  assert.ok(destructive.length >= 3);
  for (const line of destructive) assert.match(line, /button-quiet/, line.trim().slice(0, 100));
});

test("R-1108 rule 5: two forms of a date, short and long, in the language of the screen, written in one place", () => {
  const Dates = () => {
    const intl = useIntl();
    return h("p", null, shortDate(intl, "2026-10-05") + "|" + longDate(intl, "2026-10-05") + "|" + shortDate(intl, "not-a-date"));
  };
  assert.match(rendre(h(Dates), "en"), />Oct 5, 2026\|October 5, 2026\|not-a-date</);
  assert.match(rendre(h(Dates), "fr"), />5 oct\. 2026\|5 octobre 2026\|not-a-date</);
  const others = front.filter((s) => s.nom !== "src/i18n/dates.ts" && /formatDate\(|dateStyle|toLocaleDateString/.test(s.contenu)).map((s) => s.nom);
  assert.deepEqual(others, []);
});

test("R-1108 rule 6: the collapsed menu keeps the language and the account as named icon buttons", () => {
  const entries = { accueilCourant: true, convictions: [], tableau: { courant: false }, fiches: { courant: false }, surBascule: () => undefined };
  for (const lang of LANGUAGES) {
    const nav = (replie: boolean) => rendre(h(NavigationLaterale, { ...entries, replie, shortcuts: { language: true, account: true } } as never), lang);
    const buttons = [...nav(true).matchAll(/<button\b[^>]*aria-expanded="false"[^>]*>[\s\S]*?<\/button>/g)].map((m) => m[0]);
    for (const key of ["language.label", "account.me.title"]) {
      const found = buttons.filter((b) => b.replace(/<[^>]*>/g, "").trim() === catalogues[lang][key]!.replaceAll("'", "&#x27;"));
      assert.equal(found.length, 1, lang + " " + key);
      assert.match(found[0]!, /<svg\b[^>]*aria-hidden="true"/, lang + " " + key);
    }
    assert.doesNotMatch(nav(false), /nav-shortcuts/, lang + ": expanded, the fields themselves are shown");
  }
});

test("R-1108 rule 7: the serif title is for the statement of a conviction only", () => {
  const serif = front.filter((s) => /famille: "heading"/.test(s.contenu)).map((s) => s.nom);
  assert.deepEqual(serif, ["src/gabarits/GabaritFiche.ts"]);
  assert.match(rendre(h(GabaritFiche, { enonce: "conviction.statement.lead_cycle_h1" }), "en"), /bandeau-titre-heading/);
  assert.match(rendre(h(BandeauMarque, { titre: "Title", famille: "display", taille: "petit" }), "en"), /bandeau-titre-display/);
});

test("R-1108 rule 8: one frame for every data table, reached by the keyboard and named, words never cut", () => {
  const html = rendre(h(TableRegion, { label: "Name" }, h("table")), "en");
  assert.equal(html, '<div class="tableau-conteneur" tabindex="0" role="region" aria-label="Name"><table></table></div>');
  assert.match(declarations(".tableau-conteneur"), /overflow-x:\s*auto/);
  assert.match(declarations(".tableau-conteneur"), /overflow-wrap:\s*normal/);
  const own = front.filter((s) => s.nom !== "src/composants/TableRegion.ts" && /"tableau-conteneur"/.test(s.contenu)).map((s) => s.nom);
  assert.deepEqual(own, []);
});

test("R-1108 rule 9: the clickable zone of a checkbox, box and label, is the 44 px minimum", () => {
  assert.match(declarations(".checkbox-label"), /min-height:\s*var\(--target-min\)/);
  const tokens = readFileSync(`${FRONT}DESIGN.md`, "utf8");
  assert.match(tokens, /\| target-min \| `2\.75rem` \|/);
  assert.match(tokens, /the box and its label together, never to the box alone/);
});

test("R-1108 rule 10: a measure not built yet reads not computed yet, apart from what can never be measured", () => {
  assert.equal(explanationStateKey("not_measurable", "no_measure_available"), "fiche.explanationState.not_computed");
  assert.equal(explanationStateKey("not_measurable", "no_person_data"), "fiche.explanationState.not_measurable");
  assert.equal(explanationStateKey("not_measurable", "masked"), "fiche.explanationState.not_measurable");
  assert.equal(explanationStateKey("ruled_out", undefined), "fiche.explanationState.ruled_out");
  assert.equal(catalogues.fr["fiche.explanationState.not_computed"], "Pas encore calculée");
  assert.ok(catalogues.en["fiche.explanationState.not_computed"]);
});

test("R-1108 rule 11: a chart with nothing to draw says so, never an empty frame and never why", () => {
  for (const lang of LANGUAGES) {
    const html = rendre(h(Graphique, { points: [] }), lang);
    assert.equal(html.replaceAll("&#x27;", "'"), `<p class="chart-empty">${catalogues[lang]["tableau.chart.empty"]}</p>`);
    assert.doesNotMatch(catalogues[lang]["tableau.chart.empty"]!, /mask|masqu|\d/i, lang);
  }
});

test("R-1108 rule 12: Retry on a failure a new reading can cure, never on a refusal", () => {
  const shown = (code: string) => rendre(h(ErreurAvecReessai, { code, reessayer: () => undefined }), "en").includes("<button");
  for (const code of ["SERVER_UNREACHABLE", "DATABASE_UNAVAILABLE", "INTERNAL"]) assert.equal(shown(code), true, code);
  for (const code of ["ROLE_REQUIRED", "INVALID_REQUEST", "ACCESS_KEY_REQUIRED", "NOT_FOUND"]) assert.equal(shown(code), false, code);
});
