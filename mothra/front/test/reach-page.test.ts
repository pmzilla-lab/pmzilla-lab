// Task 5.1 (requirements "The reach is product-level and ranks nothing", "The reach routes are closed on real data" for the menu entry): static checks of the front sources of the page
// "Reach by release". Level U, written first by the tester agent, without reading the code. Red by construction: the page and its source do not exist yet. Assumptions of the tester, to
// confirm and never to weaken: the page is `mothra/front/src/pages/PageReach.ts`, its data source `mothra/front/src/api/reach.ts`; the application offers the page, and its menu entry, only when
// a reach source is given AND the account holds `read_reach` (like the big room with `manage_big_room_calendar`), the source being absent on the real dataset; the hash route is `#/reach`.
import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import { test } from "node:test";

const SRC = new URL("../src/", import.meta.url);
const lire = (chemin: string) => (existsSync(new URL(chemin, SRC)) ? readFileSync(new URL(chemin, SRC), "utf8") : "");

test("the page and its data source exist", () => {
  assert.ok(existsSync(new URL("pages/PageReach.ts", SRC)), "pages/PageReach.ts");
  assert.ok(existsSync(new URL("api/reach.ts", SRC)), "api/reach.ts");
});

test("the menu entry is offered only with a reach source and the right to read the reach, so it is hidden on real data", () => {
  const app = lire("Application.ts");
  assert.match(app, /read_reach/, "the right is read from the roles");
  assert.match(app, /PageReach/);
  assert.match(app, /#\/reach|ADRESSE_REACH/);
  assert.match(app, /reach\s*!==\s*undefined\s*&&[^;\n]*read_reach|read_reach[^;\n]*&&[^;\n]*reach\s*!==\s*undefined/, "offered only with a source and the right");
});

test("the source of the data reads the product reading and posts the declaration, and nothing else", () => {
  const api = lire("api/reach.ts");
  assert.match(api, /\/api\/reach\/products\//);
  assert.match(api, /\/api\/reach\/releases\/[^"'`]*\/declarations|declarations/);
  assert.doesNotMatch(api, /scope=team|\/api\/reach\/teams/);
});

test("the page computes no mask, no share and no trend: it shows the cells of the answer", () => {
  const page = lire("pages/PageReach.ts");
  assert.ok(page.length > 0);
  assert.doesNotMatch(page, /Math\.round|\/\s*total|threshold\s*[<>]|\.reduce\(/, "the rules live in the contract, never in a component");
  assert.match(page, /reach\.state\.not_declared/);
  assert.match(page, /reach\.cell\.under_threshold/);
  assert.match(page, /reach\.reason\.too_few_releases/);
});

test("the declaration form never shows stored counts: its fields are empty at every opening", () => {
  const page = lire("pages/PageReach.ts");
  assert.doesNotMatch(page, /defaultValue\s*:\s*[^"'\s]/, "no field is pre-filled from the answer");
  assert.match(page, /reach\.level\.\$\{|reach\.level\./);
});

test("the page carries no colour or word that grades: no red-green class, no rank", () => {
  const page = lire("pages/PageReach.ts");
  assert.doesNotMatch(page, /\b(?:good|bad|success|danger|warning)\b/i);
});
