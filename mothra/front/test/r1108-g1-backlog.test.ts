// R-1108, defect G1 10 of the screen captures of 26/12: a sheet of hypothesis 2 names its team (mothra-front, "Team names are shown only when the
// server's setting is on": name, else opaque identifier, in the sheets). Written before the code: red until the front is fixed.
// The other half of the defect (figures as a raw indented list) has no rule in DESIGN.md: no test. Synthetic rows only.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { createElement as h } from "react";

import { identifiantEquipe, scopeFiche } from "@mothra/contract/equipe";

import type { ReponseFiche } from "../src/api/fiche.ts";
import { BacklogConviction } from "../src/composants/BacklogConviction.ts";
import { rendre, texte } from "./rendu.ts";

const LANGUAGES = ["en", "fr"] as const;
const TEAM = identifiantEquipe("Équipe Exemple");
const LINE = { en: "Team ", fr: "Équipe " } as const;
const quarter = (n: number) => ({ year: 2026, quarter: n });
const SHEET = {
  id: "7", state: "published", publishedOn: "2026-12-15", verdict: "not_settled", explanations: [],
  attachmentSignalShown: false, attachmentSignalReasons: [], managementQuestion: "predictability",
  backlog: { quarter: "2026-07-01", ageMeanDays: { state: "value", value: 40 }, ageMedianDays: { state: "value", value: 35 } },
  method: { method: "backlog_size_and_age", hypothesis: "h2", version: 1, dataDate: "2026-12-14", scope: { level: "team", id: scopeFiche({ kind: "team", team: TEAM }) }, period: { quarters: [quarter(1), quarter(2), quarter(3)] } },
} as unknown as ReponseFiche;

test("R-1108 defect 10: without a name in memory, the context line of a backlog sheet shows the opaque identifier of its team", () => {
  for (const lang of LANGUAGES) {
    const shown = texte(rendre(h(BacklogConviction, { fiche: SHEET }), lang));
    assert.ok(shown.includes(LINE[lang] + TEAM + " · "), lang);
  }
});

test("R-1108 defect 10: with the name in the dashboard answer in memory, the context line shows it", () => {
  const tableau = { teams: [{ teamId: TEAM, team: "Équipe Exemple" }] };
  for (const lang of LANGUAGES) {
    const shown = texte(rendre(h(BacklogConviction, { fiche: SHEET, tableau } as never), lang));
    assert.ok(shown.includes("Équipe Exemple · "), lang);
    assert.ok(!shown.includes(TEAM), lang);
  }
});

test("R-1108 defect 10: the conviction page hands the dashboard answer in memory to the backlog sheet", () => {
  const source = readFileSync(new URL("../src/pages/PageConviction.ts", import.meta.url), "utf8");
  assert.match(source, /h\(BacklogConviction, \{[^}]*\btableau\b/);
});
