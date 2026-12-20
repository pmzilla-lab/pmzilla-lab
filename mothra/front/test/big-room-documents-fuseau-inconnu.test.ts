// Defect 2 of slice G (change mothra-bigroom-slice-g-fixes; requirement "A calendar file whose time zone the browser does not know is refused with its own
// message", scenario "Calendar file with a zone unknown to the browser"): written first by the tester agent. Level U. The front has no render tooling (no DOM, no
// component test): this file holds the label map and the catalogue keys. The behaviour of the page (refusal, no download, second click) is proved by
// big-room-documents-composition.test.ts (composerFichiersDuClic); the two source-regex tests were removed for it (H-10).
import assert from "node:assert/strict";
import { test } from "node:test";

import { messageDuRefus } from "../src/i18n/bigRoom.ts";
import { catalogues } from "../src/i18n/langue.ts";

const CODE = "TIME_ZONE_UNSUPPORTED";
const CLE = "bigRoom.doc.timeZoneUnsupported";

test("the label of the code is the key bigRoom.doc.timeZoneUnsupported, never the internal message", () => {
  const demandes: string[] = [];
  const intl = { formatMessage: (d: { id: string }) => (demandes.push(d.id), d.id) };
  const texte = messageDuRefus(intl as never, { code: CODE });
  assert.equal(texte, CLE);
  assert.deepEqual(demandes, [CLE]);
});

test("the key exists in both catalogues, with the texts of the design", () => {
  assert.equal(catalogues.en[CLE], "This calendar file cannot be made: this browser does not know the time zone of the big room model. The other documents are still available.");
  assert.equal(catalogues.fr[CLE], "Ce fichier de calendrier ne peut pas être produit : ce navigateur ne connaît pas le fuseau horaire du modèle du big room. Les autres documents restent disponibles.");
});

test("key parity of the bigRoom.doc keys, English and French", () => {
  const cles = (c: Record<string, string>) => Object.keys(c).filter((k) => k.startsWith("bigRoom.doc.")).sort();
  assert.ok(cles(catalogues.en).includes(CLE));
  assert.deepEqual(cles(catalogues.en), cles(catalogues.fr));
});
