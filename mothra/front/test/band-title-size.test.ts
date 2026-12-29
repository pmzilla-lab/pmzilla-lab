// The Outfit title of the band shrinks on a narrow screen (WCAG 1.4.10): a long word of a title is never broken, so at the full display size it
// pushed the page sideways at 320 px. The measure itself is the reflow journeys of tests/e2e.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

const css = readFileSync(new URL("../src/styles/styles.css", import.meta.url), "utf8");

test("the display title is bounded by the statement and display sizes, following the viewport between them", () => {
  const rule = /\.bandeau-titre-display \{([^}]*)\}/.exec(css)?.[1] ?? "";
  assert.match(rule, /font-size: clamp\(var\(--font-size-statement\), var\(--font-size-display-fluid\), var\(--font-size-display\)\);/);
});
