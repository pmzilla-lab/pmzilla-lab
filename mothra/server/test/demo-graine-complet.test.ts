// Slice 1 of mothra-public-demo-complete-dataset (task 1.1; design DD7, row U of "Tests"; scenarios "Sheets published for every conviction" and
// "Second run of the seed"): written first by the tester agent, without reading the code. Level U: the seed with a stateful fake server and a fake
// client, no database. The tests of demo-graine.test.ts (outside the throwaway database, refused route) stay and are not touched.
// Assumptions of the tester, to confirm and never to weaken: `semer(client, aujourdhui?)` of `mothra/outils/graine.ts` as in demo-graine.test.ts; a sheet is
// created by POST /api/sheets with a body that carries `chart` and `scope` (the fields the sheet list answers), answered by 201 and an opaque `id`; it
// is published by POST /api/sheets/:id/publish; the published list is GET /api/sheets?state=published answering `{ sheets: [{ id, chart, scope }] }`;
// the demo teams and their value streams are read from tests/mothra_donnees/demo_organisation.json ({ produit, value_streams: [{ nom, equipes }] }),
// a team scope being `team.` followed by identifiantEquipe(<name>); the seed reads the same file (one source, DD1). The kinds seeded are the kinds
// the server computes: the contract list without epic_governance_wait (decision of 15/12, as in db/demo-graine.test.ts).
import assert from "node:assert/strict";
import { randomUUID } from "node:crypto";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { test } from "node:test";

import { identifiantEquipe } from "@mothra/contract";
import { SHEET_CHARTS } from "@mothra/contract/listes-fiche";

const GRAINE = fileURLToPath(new URL("../../outils/graine.ts", import.meta.url));
const ORGANISATION = fileURLToPath(new URL("../../../tests/mothra_donnees/demo_organisation.json", import.meta.url));
const AUJOURDHUI = "2026-12-14";

interface Requete { methode: string; url: string; utilisateur: string; corps?: unknown }
interface Fiche { id: string; chart: string; scope: string }

function organisation(): { produit: string; value_streams: Array<{ nom: string; equipes: string[] }> } {
  return JSON.parse(readFileSync(ORGANISATION, "utf8"));
}

// A fake server with a memory: sheets created, published; the list of the published ones answers from that memory.
function faussServeur() {
  const fiches = new Map<string, Fiche & { publiee: boolean }>();
  const journal: Requete[] = [];
  const client = async (q: Requete): Promise<{ statut: number; corps: unknown }> => {
    journal.push(q);
    if (q.methode === "GET" && q.url.startsWith("/api/thresholds")) {
      return { statut: 200, corps: { thresholds: ["h1_lower", "h1_upper", "sample_median_min_items", "sample_p85_min_items"].map((code) => ({ code, value: 5 })) } };
    }
    if (q.methode === "GET" && q.url.startsWith("/api/sheets")) {
      return { statut: 200, corps: { sheets: [...fiches.values()].filter((f) => f.publiee).map(({ id, chart, scope }) => ({ id, chart, scope })) } };
    }
    if (q.methode === "POST" && q.url === "/api/sheets") {
      const corps = q.corps as { chart: string; scope: string };
      const id = randomUUID();
      fiches.set(id, { id, chart: corps.chart, scope: corps.scope, publiee: false });
      return { statut: 201, corps: { id } };
    }
    const m = /^\/api\/sheets\/([^/]+)\/publish$/.exec(q.url);
    if (q.methode === "POST" && m) {
      const f = fiches.get(m[1]);
      if (f) f.publiee = true;
      return { statut: 200, corps: {} };
    }
    return { statut: 200, corps: {} };
  };
  return { client, fiches, journal, publiees: () => [...fiches.values()].filter((f) => f.publiee) };
}

async function semer(client: unknown): Promise<void> {
  const module = (await import(GRAINE)) as { semer?: (c: unknown, aujourdhui?: string) => Promise<unknown> };
  assert.equal(typeof module.semer, "function", "semer absent de mothra/outils/graine.ts");
  await module.semer!(client, AUJOURDHUI);
}

const AMORCES = SHEET_CHARTS.filter((g) => g !== "epic_governance_wait");

test("the seed publishes at least four sheets, one per computed conviction kind at least", async () => {
  const s = faussServeur();
  await semer(s.client);
  const publiees = s.publiees();
  assert.ok(publiees.length >= 4, "at least four published sheets, found " + publiees.length);
  for (const graphique of AMORCES) assert.ok(publiees.some((f) => f.chart === graphique), "no published sheet for " + graphique);
  assert.ok(!publiees.some((f) => f.chart === "epic_governance_wait"), "epic_governance_wait is not seeded");
});

test("the sheets sit on demo teams read from the organisation file, of two value streams or more", async () => {
  const s = faussServeur();
  await semer(s.client);
  const org = organisation();
  const valueStreamDe = new Map<string, string>();
  for (const vs of org.value_streams) for (const equipe of vs.equipes) valueStreamDe.set("team." + identifiantEquipe(equipe), vs.nom);
  const touchees = new Set<string>();
  const auProduit = ["wip_age", "wip_cycle_time"];
  for (const genre of auProduit) {
    const produit = s.publiees().filter((f) => f.chart === genre);
    assert.ok(produit.length >= 1 && produit.every((f) => f.scope === "product"), "the kind " + genre + " is seeded at the product scope, never on a team");
  }
  for (const f of s.publiees().filter((x) => !auProduit.includes(x.chart))) {
    const vs = valueStreamDe.get(f.scope);
    assert.ok(vs !== undefined, "scope " + f.scope + " is not a demo team of the organisation file");
    touchees.add(vs);
  }
  assert.ok(touchees.size >= 2, "the sheets cover two value streams or more, found " + touchees.size);
});

test("author-synth writes and reviewer-synth reviews: the author never reviews or publishes his own sheet", async () => {
  const s = faussServeur();
  await semer(s.client);
  const ecritures = s.journal.filter((q) => q.methode !== "GET");
  assert.ok(ecritures.length > 0);
  for (const q of ecritures) {
    if (q.url === "/api/sheets") assert.equal(q.utilisateur, "author-synth", q.url);
    else if (/\/review$/.test(q.url)) assert.equal(q.utilisateur, "reviewer-synth", q.url);
  }
});

test("a second run publishes nothing: no creation, no publication, the published count is unchanged", async () => {
  const s = faussServeur();
  await semer(s.client);
  const avant = s.publiees().length;
  const requetesAvant = s.journal.length;
  await semer(s.client);
  assert.equal(s.publiees().length, avant, "the number of published sheets is unchanged");
  const secondes = s.journal.slice(requetesAvant).filter((q) => q.methode !== "GET" && q.url.startsWith("/api/sheets"));
  assert.deepEqual(secondes.map((q) => q.methode + " " + q.url), [], "the second run creates, reviews and publishes no sheet");
});

test("every request of the seed stays on a route of the server (/api/)", async () => {
  const s = faussServeur();
  await semer(s.client);
  assert.ok(s.journal.length > 0);
  for (const q of s.journal) assert.ok(q.url.startsWith("/api/"), q.url);
});
