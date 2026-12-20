// The links of the sheets in progress list are standalone interactive targets: they reach the minimum target height (WCAG 2.5.8), like the empty-state link.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

const CSS = readFileSync(new URL("../src/styles/styles.css", import.meta.url), "utf8");

test("the link of the sheets list has the minimum target height and is laid out as a flex box", () => {
  const cible = /\.etat-vide \.lien,\s*\.liste-fiches \.lien,?\s*[^{]*\{[^}]*min-height: var\(--target-min\)/.test(CSS);
  assert.ok(cible, "min-height rule covers .liste-fiches .lien");
  assert.match(CSS, /\.liste-fiches \.lien \{\s*display: inline-flex;\s*align-items: center;/);
});
