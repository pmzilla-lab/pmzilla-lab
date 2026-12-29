// R-1108, the rest of defects G1 10, 11 and 14 of the screen captures of 26/12: figures as a raw indented list, buttons risen above the line of
// their fields, account blocks glued together. Written before the code: red until the front is fixed.
// Stylesheet and source text only (node built-ins, no rendering, no browser): the screens themselves stay to be seen on the captures.
// Not covered: "Administrator" above four unchecked boxes (second half of defect 14, no expected behaviour is written anywhere).
// Replaces: nothing. Removal: permanent while these three screens are served.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

const read = (path: string): string => readFileSync(new URL("../src/" + path, import.meta.url), "utf8");
const CSS = read("styles/styles.css").replace(/\/\*[\s\S]*?\*\//g, "");
const RULES = [...CSS.matchAll(/([^{}]+)\{([^{}]*)\}/g)].map((m) => ({ selectors: m[1]!.split(",").map((s) => s.trim().replace(/\s*>\s*/g, " > ")), body: m[2]! }));

// The value of the property as the cascade leaves it among these selectors: the most classes wins, then the later rule. No !important here.
function effective(selectors: readonly string[], property: string): string | undefined {
  const weight = (s: string): number => (s.match(/\.[\w-]+|\[[^\]]*\]/g) ?? []).length * 100 + (s.match(/(?:^|[ >])[a-z]+/g) ?? []).length;
  const declared = new RegExp("(?:^|;)\\s*" + property + "\\s*:\\s*([^;]+)");
  let best: { weight: number; value: string } | undefined;
  for (const rule of RULES) {
    const value = declared.exec(rule.body)?.[1]?.trim();
    if (value === undefined) continue;
    for (const selector of rule.selectors.filter((s) => selectors.includes(s))) {
      if (best === undefined || weight(selector) >= best.weight) best = { weight: weight(selector), value };
    }
  }
  return best?.value;
}

// ---- defect 11: a button in a row of fields stands on the line of the fields --------------------------------------------------------------------

const BUTTON_IN_A_ROW = [".bouton", ".big-room-champs .bouton", ".big-room-champs > .bouton", ".big-room-champs button", ".big-room-champs > button", ".big-room-champs > *"];

test("R-1108 defect 11: in a row of fields, a button is not pulled up to the top of the row", () => {
  assert.equal(effective([".big-room-champs"], "align-items"), "flex-end", "the row aligns its fields on their bottom");
  const own = effective(BUTTON_IN_A_ROW, "align-self");
  assert.ok(own === undefined || ["auto", "unset", "flex-end", "end"].includes(own), "align-self of the button: " + own);
});

test("R-1108 defect 11, guard: in the column of a form, a button keeps its own width", () => {
  const own = effective([".bouton", ".big-room-formulaire .bouton", ".big-room-formulaire > .bouton", ".big-room-formulaire > button"], "align-self");
  const column = effective([".big-room-formulaire"], "align-items");
  assert.ok(["flex-start", "start"].includes(own ?? "") || ["flex-start", "start"].includes(column ?? ""), "align-self " + own + ", align-items " + column);
});

// ---- defect 14: the accounts stand apart from one another, and the blocks of one account do too -------------------------------------------------

const ACCOUNTS = read("pages/PageComptes.ts");
const listClasses = (/h\("ul", \{ className: "([^"]+)"/.exec(ACCOUNTS)?.[1] ?? "").split(" ").filter(Boolean);
const itemClasses = (/"li",\s*\{[^}]*?className: "([^"]+)"/.exec(ACCOUNTS)?.[1] ?? "").split(" ").filter(Boolean);
const LIST = listClasses.map((c) => "." + c);
const ITEM = [
  "[data-compte]", "li[data-compte]",
  ...itemClasses.flatMap((c) => ["." + c, "li." + c]),
  ...LIST.flatMap((s) => [s + " li", s + " > li", s + " > [data-compte]", s + " [data-compte]"]),
];
const WIDE = /var\(--(?:space-[3-7]|section-gap)\)/;

test("R-1108 defect 14: two accounts are told apart by a wide step or a border, not by the narrow step of a list of links", () => {
  assert.ok(listClasses.length > 0, "the accounts stay in a list");
  const separated = [
    effective(LIST, "gap"),
    effective(ITEM, "padding"), effective(ITEM, "padding-block"), effective(ITEM, "margin-block"), effective(ITEM, "margin-bottom"),
  ].some((v) => v !== undefined && WIDE.test(v));
  const bordered = ["border", "border-top", "border-bottom", "border-block-start", "border-block-end"].some((p) => /var\(--border-width\)/.test(effective(ITEM, p) ?? ""));
  assert.ok(separated || bordered, "list gap: " + effective(LIST, "gap"));
});

test("R-1108 defect 14: inside one account, name, roles, boxes and buttons are spaced by the scale", () => {
  assert.match(effective(ITEM, "display") ?? "", /^(?:flex|grid)$/);
  assert.match(effective(ITEM, "gap") ?? "", /var\(--space-[1-7]\)/);
});

// ---- defect 10: the figures of a backlog sheet are not a raw indented list ----------------------------------------------------------------------

test("R-1108 defect 10: the values of the backlog figures lose the indent of the browser", () => {
  const source = read("composants/BacklogFigures.ts");
  const classes = [...source.matchAll(/className: "([^"]+)"/g)].flatMap((m) => m[1]!.split(" "));
  const selectors = classes.flatMap((c) => ["." + c + " dd", "." + c + " > dd", "." + c + " dl dd", "." + c + " dl > div > dd", "dd." + c]);
  const indent = effective(selectors, "margin") ?? effective(selectors, "margin-inline-start") ?? effective(selectors, "margin-left");
  assert.match(indent ?? "", /^0(?: |$)/, "margin of dd: " + indent);
});

test("R-1108 defect 10, guard: no rule hides a label or a value of the figures, a masked one included", () => {
  const hidden = RULES.filter((r) => r.selectors.some((s) => s.includes(".fiche-backlog")) && /display:\s*none|visibility:\s*hidden|text-indent:\s*-/.test(r.body));
  assert.deepEqual(hidden.map((r) => r.selectors.join(", ")), []);
});
