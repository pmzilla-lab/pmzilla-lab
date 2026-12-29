// Tasks 29.1 and 29.2 (mothra-slice-2, design D8): the "to review" box of the home, and the mention on a sheet older than its tickets, on the
// faces of a lead_cycle_* sheet and of a backlog_h2 sheet. Invented values only.
import assert from "node:assert/strict";
import { test } from "node:test";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createElement as h } from "react";

import { BacklogConviction } from "../src/composants/BacklogConviction.ts";
import { Fiche } from "../src/composants/Fiche.ts";
import { FicheConviction } from "../src/composants/FicheConviction.ts";
import type { ReponseFiche } from "../src/api/fiche.ts";
import { catalogues } from "../src/i18n/langue.ts";
import { PageSquelette } from "../src/pages/PageSquelette.ts";
import { ficheSimulee } from "./fiche-simulee.ts";
import { ficheH5 } from "./fiches-h5.ts";
import { rendre, texte } from "./rendu.ts";

const LANGUES = ["en", "fr"] as const;
const MENTION = { en: "fingerprint kept, recomputation impossible after the purge", fr: "empreinte gardée, recalcul impossible après la purge" };
const BOX = { en: "To review", fr: "À revoir" };
const plain = (html: string) => texte(html).replaceAll("&#x27;", "'");

function home(rows: Array<{ id: string }>, lang: "en" | "fr"): string {
  const client = new QueryClient();
  client.setQueryData(["sheets", "to_review"], rows);
  return rendre(h(QueryClientProvider, { client }, h(PageSquelette, { toReview: async () => rows })), lang);
}

test("home box: one line and one link per sheet to review, none for an empty list", () => {
  for (const lang of LANGUES) {
    const html = home([{ id: "7" }, { id: "9" }], lang);
    const box = /<section class="to-review">.*?<\/section>/s.exec(html)?.[0] ?? "";
    assert.ok(plain(box).includes(BOX[lang]), lang);
    assert.equal(box.match(/<a\b[^>]*href="[^"]*(7|9)"/g)?.length, 2, box);
    assert.ok(!home([], lang).includes('class="to-review"'), lang);
  }
});

const kept = (f: ReponseFiche) => ({ ...f, state: "published", fingerprintKept: true }) as ReponseFiche;
const backlog = {
  id: "7",
  state: "published",
  publishedOn: "2025-09-20",
  verdict: "not_settled",
  explanations: [],
  attachmentSignalShown: false,
  attachmentSignalReasons: [],
  managementQuestion: "predictability",
  method: { method: "backlog_size_and_age", hypothesis: "h2", version: 1, dataDate: "2025-09-12", scope: { level: "team" }, period: { quarters: [{ year: 2025, quarter: 2 }] } },
} as unknown as ReponseFiche;

const faces: Array<[string, (f: ReponseFiche) => ReturnType<typeof h>, ReponseFiche]> = [
  ["lead_cycle_h1, reading screen", (fiche) => h(FicheConviction, { fiche, methodeOuverte: true }), ficheSimulee({})],
  ["lead_cycle_h5, reading screen", (fiche) => h(FicheConviction, { fiche, methodeOuverte: true }), ficheH5("not_settled")],
  ["lead_cycle_h5, life cycle screen", (fiche) => h(Fiche, { fiche, methodeOuverte: true }), ficheH5("not_settled")],
  ["backlog_h2", (fiche) => h(BacklogConviction, { fiche }), backlog],
];

for (const [name, face, sheet] of faces) {
  test("fingerprint kept: " + name + " says it in both languages, and only for an old sheet", () => {
    for (const lang of LANGUES) {
      assert.ok(plain(rendre(face(kept(sheet)), lang)).includes(MENTION[lang]), lang);
      assert.ok(!plain(rendre(face(sheet), lang)).includes(MENTION[lang]), lang);
    }
    assert.equal(catalogues.en["fiche.fingerprintKept"], MENTION.en);
  });
}
