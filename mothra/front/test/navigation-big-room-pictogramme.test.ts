// Reserve 346 (dedicated pictogram of the Big Room entry) and 347 (U test of the Big Room entry in the navigation), same need.
// Written first by the tester agent. Level U: NavigationLaterale rendered by the server renderer, static read of Pictogramme.ts.
// Fixed by the tester: the closed-list name is "big-room" (key of TRACES, drawn from the showcase pictogram set after Sally's check).
import assert from "node:assert/strict";
import { createElement as h } from "react";
import { test } from "node:test";

import { NavigationLaterale } from "../src/composants/NavigationLaterale.ts";
import { NOMS_PICTOGRAMMES } from "../src/composants/Pictogramme.ts";
import { Pictogramme } from "../src/composants/Pictogramme.ts";
import { ADRESSE_BIG_ROOM } from "../src/api/adresse.ts";
import { rendre } from "./rendu.ts";

const base = { accueilCourant: true, convictions: [], tableau: { courant: false }, fiches: { courant: false } };
const nav = (extra: Record<string, unknown>) => rendre(h(NavigationLaterale, { ...base, ...extra, replie: false, surBascule: () => undefined } as never), "en");
const entree = (html: string): string => {
  const m = html.match(new RegExp('<a\\b[^>]*href="' + ADRESSE_BIG_ROOM.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + '"[^>]*>[\\s\\S]*?</a>'));
  assert.ok(m, "Big Room entry absent");
  return m[0];
};

test("347: the Big Room entry is present with the right", () => {
  assert.match(nav({ bigRoom: { courant: false } }), new RegExp('href="' + ADRESSE_BIG_ROOM));
});

test("347: the Big Room entry is absent without the right", () => {
  assert.doesNotMatch(nav({}), new RegExp('href="' + ADRESSE_BIG_ROOM));
});

test("347: the Big Room entry draws a decorative pictogram (svg aria-hidden)", () => {
  const html = entree(nav({ bigRoom: { courant: false } }));
  assert.match(html, /<svg\b[^>]*aria-hidden="true"/);
});

test("346: big-room is in the closed list", () => {
  assert.ok((NOMS_PICTOGRAMMES as readonly string[]).includes("big-room"));
  assert.doesNotThrow(() => rendre(h(Pictogramme, { nom: "big-room" }), "en"));
});

test("346: the Big Room entry carries the big-room drawing, not the sheets one", () => {
  const dessin = (nom: string) => rendre(h(Pictogramme, { nom }), "en");
  const html = entree(nav({ bigRoom: { courant: false } }));
  assert.ok(html.includes(dessin("big-room")), "entry does not carry the big-room pictogram");
  assert.ok(!html.includes(dessin("fiches")), "entry still carries the fiches pictogram");
});
