// Review 251-1a (delta): a stray brace in styles.css passed every test (the browser silently drops the rest of the sheet). The sheet must be read without error
// by the CSS parser already installed (postcss, a dependency of the bundler: no new dependency), and the rules of the big room planning must stand at the root
// of the sheet, not nested in another rule or lost after an unbalanced brace. Written first by the tester agent.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import postcss from "postcss";

const FRONT = new URL("..", import.meta.url).pathname;
const FEUILLE = readFileSync(`${FRONT}src/styles/styles.css`, "utf8");

test("the sheet is read by the CSS parser without error (no unclosed block, no stray closing brace)", () => {
  assert.doesNotThrow(() => postcss.parse(FEUILLE, { from: "styles.css" }));
});

test("the braces of the sheet are balanced, comments and strings left aside", () => {
  const sans = FEUILLE.replace(/\/\*[\s\S]*?\*\//g, "").replace(/"(?:[^"\\\n]|\\.)*"|'(?:[^'\\\n]|\\.)*'/g, '""');
  let profondeur = 0;
  for (const c of sans) {
    if (c === "{") profondeur++;
    if (c === "}") profondeur--;
    assert.ok(profondeur >= 0, "a closing brace has no opening brace");
  }
  assert.equal(profondeur, 0, "an opening brace is never closed");
});

const SELECTEURS_RACINE = [
  ".big-room-champs",
  ".big-room-champ",
  '.big-room-champ input[type="date"]',
  '.big-room-champ input[type="date"]:focus',
  '.big-room-champ input[type="date"]:focus-within',
  ".big-room-formulaire",
  ".big-room-release",
];

test("the rules of the big room planning stand at the root of the sheet, the date field focus ring included", () => {
  const racine = postcss.parse(FEUILLE, { from: "styles.css" });
  const selecteurs = new Set<string>();
  racine.each((n) => {
    if (n.type === "rule") for (const s of n.selectors) selecteurs.add(s.replace(/\s+/g, " ").trim());
  });
  for (const s of SELECTEURS_RACINE) assert.ok(selecteurs.has(s), `selector absent at the root of the sheet: ${s}`);
});

test("no rule of the sheet sits inside another rule (a lost brace nests the rules that follow it)", () => {
  const racine = postcss.parse(FEUILLE, { from: "styles.css" });
  const imbriquees: string[] = [];
  racine.walkRules((r) => {
    if (r.parent !== undefined && r.parent.type === "rule") imbriquees.push(r.selector);
  });
  assert.deepEqual(imbriquees, []);
});
