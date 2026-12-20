// Unit tests of the DESIGN.md reader and of the tokens.json writer (mothra-pmzilla-identity I15, task 4.6), on fake files: the real DESIGN.md
// is read by the freshness tests, not here. Messages are those of I11.
import assert from "node:assert/strict";
import { test } from "node:test";

import { ErreurDesignMd, genererJson, lireComposants, analyserDesign, MARQUE_GENERE } from "../scripts/generer-jetons.ts";

const BON = [
  "# DESIGN.md",
  "",
  "## Raw",
  "| Name | Value | Rule |",
  "|---|---|---|",
  "| ink | `#16231C` | text colour of the brand |",
  "",
  "## Derived",
  "| Name | Value | Rule |",
  "|---|---|---|",
  "| ink-muted | `#5D6F65` | secondary text |",
  "",
  "## Light",
  "| Name | Value | Rule |",
  "|---|---|---|",
  "| text | `ink` | body text |",
  "",
  "## Scale",
  "| Name | Value | Rule |",
  "|---|---|---|",
  "| space-1 | `0.25rem` | smallest gap |",
  "| cell-color | `{text}` | a reference \\| with a pipe |",
  "",
  "## Pairs",
  "| Foreground | Background | Kind | Usage |",
  "|---|---|---|---|",
  "| text | text | text | body |",
  "",
  "## States",
  "| State | Label | Icon | Outline |",
  "|---|---|---|---|",
  "| state-error | state.error | alert | solid |",
  "| state-loading | page.loading | indicator | |",
  "",
  "## Components",
  "",
  "### Mascotte",
  "Decorative, aria-hidden.",
  "",
  "### Logo",
  "In NavigationLaterale only.",
  "",
].join("\n");

function refus(markdown: string): string {
  try {
    analyserDesign(markdown);
  } catch (e) {
    assert.ok(e instanceof ErreurDesignMd);
    return e.message;
  }
  return "";
}

test("DESIGN.md: the seven sections give the six parts of the token source, backticks stripped, an empty Outline left out", () => {
  const s = analyserDesign(BON);
  assert.deepEqual(s.raw, { ink: "#16231C" });
  assert.deepEqual(s.derived, { "ink-muted": "#5D6F65" });
  assert.deepEqual(s.light, { text: "ink" });
  assert.deepEqual(s.scale, { "space-1": "0.25rem", "cell-color": "{text}" });
  assert.deepEqual(s.pairs, [{ foreground: "text", background: "text", kind: "text", usage: "body" }]);
  assert.deepEqual(s.states, { "state-error": { label: "state.error", icon: "alert", outline: "solid" }, "state-loading": { label: "page.loading", icon: "indicator" } });
});

test("DESIGN.md: the JSON text opens with the mark in $comment, ends with a newline, and reads back to the same source", () => {
  const s = analyserDesign(BON);
  const json = genererJson(s);
  assert.ok(json.endsWith("}\n"));
  const lu = JSON.parse(json) as Record<string, unknown>;
  assert.equal(Object.keys(lu)[0], "$comment");
  assert.equal(lu.$comment, MARQUE_GENERE);
  delete lu.$comment;
  assert.deepEqual(lu, s);
});

test("DESIGN.md: the subsections of Components are read by name", () => {
  const c = lireComposants(BON);
  assert.deepEqual(Object.keys(c), ["Mascotte", "Logo"]);
  assert.match(c.Mascotte, /aria-hidden/);
  assert.match(c.Logo, /NavigationLaterale/);
});

test("DESIGN.md refusals: empty rule, duplicate name (line of the second row), malformed row, missing section", () => {
  assert.equal(refus(BON.replace("| ink | `#16231C` | text colour of the brand |", "| ink | `#16231C` | |")), "DESIGN.md:6 : règle manquante pour ink");
  assert.equal(refus(BON.replace("| text | `ink` | body text |", "| ink | `ink` | body text |")), "DESIGN.md:16 : jeton en double ink");
  assert.equal(refus(BON.replace("| space-1 | `0.25rem` | smallest gap |", "| space-1 | `0.25rem` |")), "DESIGN.md:21 : ligne de tableau invalide");
  assert.equal(refus(BON.replace("| text | text | text | body |", "| text | text | big | body |")), "DESIGN.md:27 : ligne de tableau invalide");
  assert.equal(refus(BON.replace("## Components", "## Notes")), "section manquante dans DESIGN.md : Components");
});
