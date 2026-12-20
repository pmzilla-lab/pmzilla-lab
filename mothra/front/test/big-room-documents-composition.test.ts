// Finding F2 of the review of slice G (argus-376), recommendation on H-1: the behaviour of the documents page on a zone unknown to the browser is proved by its
// effect, through the pure function the page calls for a click: composerFichiersDuClic(fichiers, donnees, catalogue, role), exported by
// mothra/front/src/pages/BigRoomDocuments.ts. It composes EVERY file of the click before any download and answers
//   { ok: true, textes: [{ nom, type, contenu }] }  or  { ok: false, code: "TIME_ZONE_UNSUPPORTED" | "INTERNAL" }.
// The page then downloads the texts (ok) clearing the refusal, or shows the code (not ok). Level U, no DOM. Red until the function exists.
import assert from "node:assert/strict";
import { test } from "node:test";

import { ErreurFuseauInconnu } from "@mothra/contract/big-room";

import * as page from "../src/pages/BigRoomDocuments.ts";

type Fichier = { nom: string; type: string; composer: (d: never, c: never, r: string) => string };
type Resultat = { ok: true; textes: { nom: string; type: string; contenu: string }[] } | { ok: false; code: string };
const composer = (): ((fichiers: Fichier[], donnees: unknown, catalogue: unknown, role: string) => Resultat) => {
  const f = (page as unknown as Record<string, unknown>)["composerFichiersDuClic"];
  assert.equal(typeof f, "function", "the page must export composerFichiersDuClic(fichiers, donnees, catalogue, role)");
  return f as never;
};
const ok = (nom: string, contenu: string): Fichier => ({ nom, type: "text/plain", composer: () => contenu });
const fuseau = (nom: string): Fichier => ({ nom, type: "text/calendar", composer: () => { throw new ErreurFuseauInconnu("Zone/Inconnue"); } });
const autre = (nom: string): Fichier => ({ nom, type: "text/plain", composer: () => { throw new Error("interne"); } });

test("an unknown zone refuses the click with TIME_ZONE_UNSUPPORTED and returns no text", () => {
  const r = composer()([fuseau("invitations.ics")], {}, {}, "");
  assert.deepEqual(r, { ok: false, code: "TIME_ZONE_UNSUPPORTED" });
});

test("an unknown zone on one file of several refuses the whole click: nothing is returned to download", () => {
  const r = composer()([ok("a.md", "texte"), fuseau("b.ics")], {}, {}, "");
  assert.deepEqual(r, { ok: false, code: "TIME_ZONE_UNSUPPORTED" });
});

test("any other failure is INTERNAL, never the zone message", () => {
  assert.deepEqual(composer()([autre("x.md")], {}, {}, ""), { ok: false, code: "INTERNAL" });
});

test("second click: the same data with the Markdown agenda after a refused calendar gives its text, so the refusal is cleared", () => {
  const compose = composer();
  assert.equal(compose([fuseau("invitations.ics")], {}, {}, "").ok, false);
  const r = compose([ok("agenda.md", "# agenda")], {}, {}, "");
  assert.deepEqual(r, { ok: true, textes: [{ nom: "agenda.md", type: "text/plain", contenu: "# agenda" }] });
});

test("a click whose files all compose returns every text in order", () => {
  const r = composer()([ok("a", "1"), ok("b", "2")], {}, {}, "");
  assert.ok(r.ok);
  assert.deepEqual(r.ok && r.textes.map((t) => t.nom), ["a", "b"]);
});
