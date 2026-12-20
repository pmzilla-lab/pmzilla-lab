// Argus finding P3 on mothra-bigroom-event-plan (task 4.13; scenarios "Program Sync on a release covering one value stream" and "The event plan warns when the
// organiser's holiday calendar is missing"): written first by the tester agent, without changing any existing test. Level U, server rendering of the page.
// The warnings of the read of the event plan (`lirePlan`) are shown by the page whatever the annual calendar answers (here a refusal) and with no date written
// in this session, and are shown once. Red until the page renders `avertissements` of the plan it reads.
import assert from "node:assert/strict";
import { test } from "node:test";

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createElement as h } from "react";

import type { PlanLu, ReleaseLue, SourceEvenement } from "../src/api/bigRoom.ts";
import { catalogues } from "../src/i18n/langue.ts";
import type { Langue } from "../src/i18n/langue.ts";
import { PlanEvenement } from "../src/pages/PlanEvenement.ts";
import { rendre, texte } from "./rendu.ts";

const RELEASE: ReleaseLue = { id: "r1", debut: "2027-01-04", fin: "2027-01-29", iterations: [{ debut: "2027-01-04", fin: "2027-01-15" }, { debut: "2027-01-18", fin: "2027-01-29" }] };
const plan = (avertissements: string[]): PlanLu => ({ dateEvenement: "2027-01-11", avertissements, jalons: [], synchros: [] });
const source = (lu: PlanLu): SourceEvenement => ({
  lirePlan: async () => ({ ok: true, valeur: lu }),
  ecrireDate: async () => ({ ok: false, code: "INTERNAL" }),
  lireAnnee: async () => ({ ok: false, code: "BIG_ROOM_RELEASE_WITHOUT_MODEL" }),
});

// The query cache holds the answers the page would read: the plan, and the refusal of the annual calendar.
function rendue(lu: PlanLu, langue: Langue): string {
  const client = new QueryClient({ defaultOptions: { queries: { gcTime: Infinity } } });
  client.setQueryData(["big-room", "plan", RELEASE.id], { ok: true, valeur: lu });
  client.setQueryData(["big-room", "annee", "2027"], { ok: false, code: "BIG_ROOM_RELEASE_WITHOUT_MODEL" });
  return rendre(h(QueryClientProvider, { client }, h(PlanEvenement, { source: source(lu), release: RELEASE })), langue);
}
const occurrences = (t: string, motif: string): number => t.split(motif).length - 1;

for (const langue of ["en", "fr"] as const) {
  test(`the plan read shows program_sync_single_group and holiday_calendar_missing in ${langue}, with the annual calendar refused, once each`, () => {
    const html = rendue(plan(["program_sync_single_group", "holiday_calendar_missing"]), langue);
    const t = texte(html);
    const c = catalogues[langue] as Record<string, string>;
    for (const cle of ["bigRoom.warning.program_sync_single_group", "bigRoom.warning.holiday_calendar_missing"]) {
      assert.equal(occurrences(t, c[cle]!), 1, `${langue}: ${cle} is shown once`);
    }
  });
}

test("a plan read with no warning shows none of the two texts", () => {
  const t = texte(rendue(plan([]), "en"));
  const c = catalogues.en as Record<string, string>;
  for (const cle of ["bigRoom.warning.program_sync_single_group", "bigRoom.warning.holiday_calendar_missing"]) assert.equal(occurrences(t, c[cle]!), 0, cle);
});

test("the warnings of the plan read are announced to assistive technology (role status)", () => {
  const html = rendue(plan(["program_sync_single_group"]), "en");
  const c = catalogues.en as Record<string, string>;
  const motif = new RegExp(`<p[^>]*role="status"[^>]*>${c["bigRoom.warning.program_sync_single_group"]!.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}</p>`);
  assert.match(html, motif);
});
