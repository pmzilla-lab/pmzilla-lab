// Slice 2 of mothra-public-demo-complete-dataset (task 5.2; design DD8, row U of "Tests"; scenarios "Big room planned" (call order) and "Second run of the big room
// seed"): written first by the tester agent, without reading the code to write. Level U: the big room part of the seed with a stateful fake server and a fake client,
// no database. Everything is invented (names of tests/mothra_donnees/demo_organisation.json, dates of the fake).
// Assumptions of the tester, to confirm and never to weaken: the big room part is the exported `semerBigRoom(client, aujourdhui?)` of `mothra/outils/graine.ts`, run after
// `semer` by the program (so `semer` alone, whose tests answer `{}` to any other route, never touches the organisation or the big room routes: a test below keeps that);
// the routes are those of main after 1b and event-plan: GET /api/big-room/products (answers { products: [{ id, name, valueStreams: [{ id, name }] }] }), POST
// /api/organisation/products and /api/organisation/products/:id/value-streams (body { name }, answer { id }), PUT /api/organisation/teams/:teamId (body { valueStreamId }),
// GET /api/big-room/annual-calendar/proposal?year=YYYY (answers { releases: [{ debut, fin, iterations }] }), POST /api/big-room/releases (body { name, productId,
// valueStreamIds, debut, fin, iterations }, answer { id }), GET /api/big-room/releases/:id/event-date-proposal (answers { date }), PUT /api/big-room/releases/:id/event-date
// (body { date }); the administrator writes the organisation (admin-a), the agile lead the release (lead-a); a team is attached by "identifiantEquipe(name)" (opaque
// identifier, DD8). The product of the same name already present stops the part as done (idempotence). Open point P1 (scope of lead-a over the twelve teams) is not tested here.
import assert from "node:assert/strict";
import { randomUUID } from "node:crypto";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { test } from "node:test";

import { identifiantEquipe } from "@mothra/contract";

const GRAINE = fileURLToPath(new URL("../../outils/graine.ts", import.meta.url));
const ORGANISATION = fileURLToPath(new URL("../../../tests/mothra_donnees/demo_organisation.json", import.meta.url));
const AUJOURDHUI = "2026-12-14";
const PROPOSITION = { debut: "2027-01-04", fin: "2027-01-29", iterations: [{ debut: "2027-01-04", fin: "2027-01-15" }, { debut: "2027-01-18", fin: "2027-01-29" }] };
// The release that follows the current one (event-date-proposal answers null without a following release: decision of the lead, point P1 of DD8).
const SUIVANTE = { debut: "2027-02-01", fin: "2027-02-26", iterations: [{ debut: "2027-02-01", fin: "2027-02-12" }, { debut: "2027-02-15", fin: "2027-02-26" }] };

interface Requete { methode: string; url: string; utilisateur: string; corps?: unknown }
interface Flux { id: string; name: string }
interface Produit { id: string; name: string; valueStreams: Flux[] }

function organisation(): { produit: string; value_streams: Array<{ nom: string; equipes: string[] }> } {
  return JSON.parse(readFileSync(ORGANISATION, "utf8"));
}

function faussServeur() {
  const produits: Produit[] = [];
  const rattachements = new Map<string, string>();
  const releases: Array<{ id: string; corps: Record<string, unknown>; date: string | null }> = [];
  const journal: Requete[] = [];
  const fiches = new Map<string, { id: string; chart: string; scope: string; publiee: boolean }>();
  const client = async (q: Requete): Promise<{ statut: number; corps: unknown }> => {
    journal.push(q);
    // The sheets part (as demo-graine-complet.test.ts): thresholds, sheets, publication.
    if (q.methode === "GET" && q.url.startsWith("/api/thresholds")) {
      return { statut: 200, corps: { thresholds: ["h1_lower", "h1_upper", "sample_median_min_items", "sample_p85_min_items"].map((code) => ({ code, value: 5 })) } };
    }
    if (q.methode === "GET" && q.url.startsWith("/api/sheets")) return { statut: 200, corps: { sheets: [...fiches.values()].filter((x) => x.publiee) } };
    if (q.methode === "POST" && q.url === "/api/sheets") {
      const id = randomUUID();
      fiches.set(id, { id, chart: (q.corps as { chart: string }).chart, scope: (q.corps as { scope: string }).scope, publiee: false });
      return { statut: 201, corps: { id } };
    }
    const pub = /^\/api\/sheets\/([^/]+)\/publish$/.exec(q.url);
    if (q.methode === "POST" && pub) {
      const x = fiches.get(pub[1]);
      if (x) x.publiee = true;
      return { statut: 200, corps: {} };
    }
    if (q.methode === "GET" && q.url === "/api/big-room/products") return { statut: 200, corps: { products: produits } };
    if (q.methode === "POST" && q.url === "/api/organisation/products") {
      const p = { id: randomUUID(), name: (q.corps as { name: string }).name, valueStreams: [] };
      produits.push(p);
      return { statut: 201, corps: { id: p.id } };
    }
    const vs = /^\/api\/organisation\/products\/([^/]+)\/value-streams$/.exec(q.url);
    if (q.methode === "POST" && vs) {
      const f = { id: randomUUID(), name: (q.corps as { name: string }).name };
      produits.find((p) => p.id === vs[1])?.valueStreams.push(f);
      return { statut: 201, corps: { id: f.id } };
    }
    const eq = /^\/api\/organisation\/teams\/([^/]+)$/.exec(q.url);
    if (q.methode === "PUT" && eq) {
      rattachements.set(eq[1], (q.corps as { valueStreamId: string }).valueStreamId);
      return { statut: 200, corps: {} };
    }
    if (q.methode === "GET" && q.url.startsWith("/api/big-room/annual-calendar/proposal")) return { statut: 200, corps: { releases: [PROPOSITION, SUIVANTE] } };
    if (q.methode === "POST" && q.url === "/api/big-room/releases") {
      const r = { id: randomUUID(), corps: q.corps as Record<string, unknown>, date: null };
      releases.push(r);
      return { statut: 201, corps: { id: r.id } };
    }
    const prop = /^\/api\/big-room\/releases\/([^/]+)\/event-date-proposal$/.exec(q.url);
    if (q.methode === "GET" && prop) {
      // A date only when a release follows; null for the last one.
      const rang = releases.findIndex((x) => x.id === prop[1]);
      return { statut: 200, corps: { date: rang >= 0 && rang < releases.length - 1 ? "2027-02-08" : null } };
    }
    const dat = /^\/api\/big-room\/releases\/([^/]+)\/event-date$/.exec(q.url);
    if (q.methode === "PUT" && dat) {
      const r = releases.find((x) => x.id === dat[1]);
      if (r) r.date = (q.corps as { date: string }).date;
      return { statut: 200, corps: { dateEvenement: (q.corps as { date: string }).date, avertissements: [] } };
    }
    return { statut: 200, corps: {} };
  };
  return { client, produits, rattachements, releases, journal };
}

async function module() {
  return (await import(GRAINE)) as { semerBigRoom?: (c: unknown, aujourdhui?: string) => Promise<unknown>; semer?: (c: unknown, aujourdhui?: string) => Promise<unknown> };
}
async function semerBigRoom(client: unknown): Promise<void> {
  const m = await module();
  assert.equal(typeof m.semerBigRoom, "function", "semerBigRoom absent de mothra/outils/graine.ts");
  await m.semerBigRoom!(client, AUJOURDHUI);
}

test("the big room part creates the demo product, its four value streams and attaches the twelve demo teams by their opaque identifiers", async () => {
  const s = faussServeur();
  await semerBigRoom(s.client);
  const org = organisation();
  assert.equal(s.produits.length, 1, "one product");
  assert.equal(s.produits[0].name, org.produit);
  assert.deepEqual(s.produits[0].valueStreams.map((f) => f.name).sort(), org.value_streams.map((v) => v.nom).sort());
  const idDe = new Map(s.produits[0].valueStreams.map((f) => [f.name, f.id]));
  assert.equal(s.rattachements.size, 13, "thirteen teams attached (twelve and the no-data witness)");
  for (const vs of org.value_streams) for (const equipe of vs.equipes) assert.equal(s.rattachements.get(identifiantEquipe(equipe)), idDe.get(vs.nom), equipe);
});

test("two consecutive releases on the whole product take the proposed iterations; the event date is set on the current one only", async () => {
  const s = faussServeur();
  await semerBigRoom(s.client);
  assert.equal(s.releases.length, 2, "the current release and the next one");
  const corps = s.releases[0].corps as { name: string; productId: string; valueStreamIds: string[]; debut: string; fin: string; iterations: unknown };
  assert.equal(corps.productId, s.produits[0].id);
  assert.deepEqual([...corps.valueStreamIds].sort(), s.produits[0].valueStreams.map((f) => f.id).sort(), "the release covers the four value streams");
  assert.deepEqual({ debut: corps.debut, fin: corps.fin, iterations: corps.iterations }, PROPOSITION, "the proposed calendar of iterations");
  assert.ok(corps.name.startsWith("Démo "), "fiction mark on the release name");
  assert.ok(corps.name.length <= 40, "a name of 40 characters at most");
  const suivante = s.releases[1].corps as { name: string; productId: string; valueStreamIds: string[]; debut: string; fin: string; iterations: unknown };
  assert.deepEqual({ debut: suivante.debut, fin: suivante.fin, iterations: suivante.iterations }, SUIVANTE, "the next release takes the following proposed calendar");
  assert.ok(suivante.debut > corps.fin, "the releases are consecutive, in order");
  assert.equal(suivante.productId, s.produits[0].id);
  assert.deepEqual([...suivante.valueStreamIds].sort(), [...corps.valueStreamIds].sort(), "the next release covers the same value streams");
  assert.notEqual(suivante.name, corps.name, "two distinct names");
  assert.ok(suivante.name.startsWith("Démo ") && suivante.name.length <= 40, "fiction mark and 40 characters at most on the next name");
  assert.equal(s.releases[0].date, "2027-02-08", "the proposed event date is set on the current release");
  assert.equal(s.releases[1].date, null, "no event date on the last release: no proposal without a following release");
});

test("the writes follow the order: product, value streams, attachments, release, event date; each by its account", async () => {
  const s = faussServeur();
  await semerBigRoom(s.client);
  const rang = (re: RegExp, methode: string) => s.journal.findIndex((q) => q.methode === methode && re.test(q.url));
  const ordre = [
    rang(/^\/api\/organisation\/products$/, "POST"),
    rang(/value-streams$/, "POST"),
    rang(/^\/api\/organisation\/teams\//, "PUT"),
    rang(/^\/api\/big-room\/releases$/, "POST"),
    rang(/event-date$/, "PUT"),
  ];
  assert.ok(ordre.every((n) => n >= 0), "every step is called: " + ordre.join(","));
  assert.deepEqual([...ordre].sort((a, b) => a - b), ordre, "route order");
  for (const q of s.journal.filter((r) => r.methode !== "GET")) {
    if (q.url.startsWith("/api/organisation/")) assert.equal(q.utilisateur, "admin-a", q.url);
    else assert.equal(q.utilisateur, "lead-a", q.url);
    assert.ok(q.url.startsWith("/api/"), q.url);
  }
});

test("a second run creates no product, value stream, attachment or release", async () => {
  const s = faussServeur();
  await semerBigRoom(s.client);
  const avant = s.journal.length;
  await semerBigRoom(s.client);
  assert.equal(s.produits.length, 1);
  assert.equal(s.produits[0].valueStreams.length, 4);
  assert.equal(s.releases.length, 2);
  assert.deepEqual(s.journal.slice(avant).filter((q) => q.methode !== "GET").map((q) => q.methode + " " + q.url), [], "the second run writes nothing");
});

test("the sheets part alone never touches the organisation or the big room routes", async () => {
  const s = faussServeur();
  const m = await module();
  assert.equal(typeof m.semer, "function");
  await m.semer!(s.client, AUJOURDHUI);
  assert.deepEqual(s.journal.filter((q) => /^\/api\/(organisation|big-room)/.test(q.url)).map((q) => q.url), []);
});

test("a refused route stops the big room part with the route and the code, never a value", async () => {
  const s = faussServeur();
  const refuse = async (q: Requete) => (q.url === "/api/organisation/products" && q.methode === "POST" ? { statut: 403, corps: { error: "FORBIDDEN" } } : s.client(q));
  const m = await module();
  assert.equal(typeof m.semerBigRoom, "function", "semerBigRoom absent de mothra/outils/graine.ts");
  await assert.rejects(() => m.semerBigRoom!(refuse, AUJOURDHUI), (e: Error) => /\/api\/organisation\/products/.test(e.message) && /FORBIDDEN/.test(e.message) && !/Démo/.test(e.message));
});

// Task 5.4 (amended DD8 of 2026-12-23, row U "choice of the cycles"; requirement "The current release of the demo is the cycle in progress"): the clock is fixed by the
// argument of `semerBigRoom`; the fake answers the cycles of the requested year only. Every date is invented.
const cycleDe = (debut: string, fin: string) => ({ debut, fin, iterations: [{ debut, fin }] });
const C1 = cycleDe("2026-01-05", "2026-06-26");
const C2 = cycleDe("2026-09-07", "2026-12-18");
const D1 = cycleDe("2027-01-04", "2027-03-26");
const D2 = cycleDe("2027-04-05", "2027-06-25");
const CYCLES_PAR_ANNEE: Record<string, Array<ReturnType<typeof cycleDe>>> = { "2026": [C1, C2], "2027": [D1, D2] };

async function choixDesCycles(jour: string) {
  const s = faussServeur();
  const client = async (q: Requete) => {
    const annee = /^\/api\/big-room\/annual-calendar\/proposal\?year=(\d{4})$/.exec(q.url)?.[1];
    return q.methode === "GET" && annee !== undefined ? { statut: 200, corps: { releases: CYCLES_PAR_ANNEE[annee] ?? [] } } : s.client(q);
  };
  const m = await module();
  assert.equal(typeof m.semerBigRoom, "function", "semerBigRoom absent de mothra/outils/graine.ts");
  await m.semerBigRoom!(client, jour);
  return s.releases;
}

const CHOIX: Array<[string, string, typeof C1, typeof C1]> = [
  ["a run day inside a cycle", "2026-02-10", C1, C2],
  ["the first day of a cycle", "2026-09-07", C2, D1],
  ["the last day of a cycle", "2026-06-26", C1, C2],
  ["a December day inside the last cycle of the year", "2026-12-14", C2, D1],
  ["the last day of the last cycle of the year, in December", "2026-12-18", C2, D1],
  ["a day between two cycles of one year", "2026-07-15", C2, D1],
  ["a December day after the last cycle of the year", "2026-12-23", D1, D2],
];
for (const [cas, jour, courante, suivante] of CHOIX) {
  test(`the first release is the cycle in progress or the next one to start: ${cas}`, async () => {
    const releases = await choixDesCycles(jour);
    assert.equal(releases.length, 2, "two releases");
    const dates = releases.map((r) => ({ debut: r.corps.debut, fin: r.corps.fin }));
    assert.deepEqual(dates, [courante, suivante].map((c) => ({ debut: c.debut, fin: c.fin })), "run day " + jour);
    assert.ok(String(dates[0].fin) >= jour, "the first release is not over on the run day");
    assert.notEqual(releases[0].date, null, "the proposed event date is set on the first release");
    assert.equal(releases[1].date, null, "no event date on the second release");
  });
}
