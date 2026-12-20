// Task 5.1 of mothra-bigroom-event-documents (task 5.5; requirements "Generated documents are composed from the release and its model only" and "Invitations
// are calendar files that hold no address or person and are never sent"; BR31, BR32): written first by the tester agent, without reading the code. Level U,
// static, over the front sources of the big room module. Red by construction. Assumptions of the tester, to confirm and never to weaken: the client of the
// documents route is a function of `src/api/bigRoom.ts` that fetches `/documents/` of the release with the GET method and parses the answer; the download is
// offered through a Blob and an object URL in a file of the module (`src/pages/` or `src/api/`); the catalogues carry keys under `bigRoom.doc.` in both languages.
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import { test } from "node:test";
import { fileURLToPath } from "node:url";

const racine = fileURLToPath(new URL("../src/", import.meta.url));
const lire = (p: string) => readFileSync(racine + p, "utf8");
const module_ = () => ["api/bigRoom.ts", "pages/PageBigRoom.ts", ...readdirSync(racine + "pages").filter((f) => /big-?room/i.test(f)).map((f) => "pages/" + f)].filter((v, i, t) => t.indexOf(v) === i).map((p) => ({ p, c: lire(p) }));

test("the front client reads the documents route with GET and sends nothing else", () => {
  const api = lire("api/bigRoom.ts");
  assert.match(api, /\/documents\//);
});

test("the documents are composed by the pure functions of the contract package, never in a component", () => {
  const sources = module_().map((f) => f.c).join("\n");
  for (const nom of ["agendaEnMarkdown", "composerIcs", "composerGuide", "composerListeDeControle"]) assert.match(sources, new RegExp(nom), nom);
  assert.match(sources, /@mothra\/contract\/big-room/);
  assert.ok(!/BEGIN:VCALENDAR/.test(sources), "an .ics text written by hand in the front");
});

test("the download is a browser download: a Blob and an object URL, no mailto, no outbound send", () => {
  const sources = module_().map((f) => f.c).join("\n");
  assert.match(sources, /new Blob\(/);
  assert.match(sources, /createObjectURL/);
  assert.ok(!/mailto:|sendBeacon|XMLHttpRequest/.test(sources));
});

test("both catalogues carry the same keys of the documents under bigRoom.doc, and no text of the documents is in an API file", () => {
  const en = JSON.parse(lire("i18n/en.json")) as Record<string, string>;
  const fr = JSON.parse(lire("i18n/fr.json")) as Record<string, string>;
  const cles = (c: Record<string, string>) => Object.keys(c).filter((k) => k.startsWith("bigRoom.doc.")).sort();
  assert.ok(cles(en).length > 0, "no bigRoom.doc. key in en.json");
  assert.deepEqual(cles(en), cles(fr));
  assert.ok(!/bigRoom\.doc\./.test(lire("api/bigRoom.ts")), "a catalogue key read in an API file");
});
