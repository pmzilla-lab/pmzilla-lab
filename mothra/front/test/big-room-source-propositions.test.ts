// Gap (a) found by Ada's review of mothra-bigroom-event-plan (requirements "The event date is proposed and set by the organiser ..." and "The annual
// calendar is proposed ..."): the client of the event plan (`sourceEvenementHttp`) has no read of the two proposals, so the page cannot prefill the date
// field. Level U with an injected fetch, no network, like big-room-source-http.test.ts. Red by construction: the two reads do not exist.
// Assumptions of the tester, to confirm and never to weaken: the reads are `lirePropositionDate(id)` and `lirePropositionAnnee(annee)` of the source of the
// event plan; they call `GET /api/big-room/releases/<id>/event-date-proposal` (answer { date: string | null }) and
// `GET /api/big-room/annual-calendar/proposal?year=<yyyy>` (answer { releases: [{ debut, fin, iterations: [{ debut, fin }] }] }) with the account header and no
// body; a refusal is its code as the server wrote it; a body outside the closed answer is the internal error.
import assert from "node:assert/strict";
import { test } from "node:test";

import { sourceEvenementHttp } from "../src/api/bigRoom.ts";
import { EN_TETE_UTILISATEUR } from "../src/api/http.ts";

interface Appel { url: string; methode: string | undefined; entetes: Record<string, string>; corps: unknown }
function faux(...reponses: Array<Response | Error>): { appeler: typeof fetch; appels: Appel[] } {
  const appels: Appel[] = [];
  const appeler = (async (url: string, options: RequestInit = {}) => {
    appels.push({ url, methode: options.method, entetes: (options.headers ?? {}) as Record<string, string>, corps: typeof options.body === "string" ? JSON.parse(options.body) : undefined });
    const suivante = reponses.shift() ?? new Error("no answer left");
    if (suivante instanceof Error) throw suivante;
    return suivante;
  }) as unknown as typeof fetch;
  return { appeler, appels };
}
const json = (corps: unknown, status = 200) => new Response(JSON.stringify(corps), { status, headers: { "content-type": "application/json" } });
const source = (appeler: typeof fetch) => sourceEvenementHttp(() => "lead-a", appeler) as unknown as {
  lirePropositionDate: (id: string) => Promise<{ ok: boolean; valeur?: unknown; code?: string }>;
  lirePropositionAnnee: (annee: string) => Promise<{ ok: boolean; valeur?: unknown; code?: string }>;
};

test("the proposed event date: GET on the proposal of the release, the identifier encoded, the account header, no body", async () => {
  const { appeler, appels } = faux(json({ date: "2027-11-29" }));
  const issue = await source(appeler).lirePropositionDate("release 1");
  assert.deepEqual(issue, { ok: true, valeur: "2027-11-29" });
  assert.equal(appels[0]!.url, "/api/big-room/releases/release%201/event-date-proposal");
  assert.equal(appels[0]!.methode, "GET");
  assert.equal(appels[0]!.entetes[EN_TETE_UTILISATEUR], "lead-a");
  assert.equal(appels[0]!.corps, undefined);
});

test("no proposed event date: the answer null is read as null, not as a refusal", async () => {
  const { appeler } = faux(json({ date: null }));
  assert.deepEqual(await source(appeler).lirePropositionDate("r1"), { ok: true, valeur: null });
});

test("the proposed year: GET on the proposal with the year, the cycles read back with their iterations", async () => {
  const cycles = [{ debut: "2027-01-04", fin: "2027-01-15", iterations: [{ debut: "2027-01-04", fin: "2027-01-15" }] }];
  const { appeler, appels } = faux(json({ releases: cycles }));
  const issue = await source(appeler).lirePropositionAnnee("2027");
  assert.deepEqual(issue, { ok: true, valeur: cycles });
  assert.equal(appels[0]!.url, "/api/big-room/annual-calendar/proposal?year=2027");
  assert.equal(appels[0]!.methode, "GET");
});

test("a refusal is its code as the server wrote it, a body outside the closed answer is INTERNAL", async () => {
  const a = faux(json({ error: "ROLE_REQUIRED" }, 403), json({ error: "BIG_ROOM_MODEL_INVALID" }, 500), json({ date: 20270308 }), json({ releases: [{ debut: "2027-01-04" }] }), json({ date: "2027-11-29", surprise: "x" }));
  const s = source(a.appeler);
  assert.deepEqual(await s.lirePropositionDate("r1"), { ok: false, code: "ROLE_REQUIRED" });
  assert.deepEqual(await s.lirePropositionAnnee("2027"), { ok: false, code: "BIG_ROOM_MODEL_INVALID" });
  assert.deepEqual(await s.lirePropositionDate("r1"), { ok: false, code: "INTERNAL" });
  assert.deepEqual(await s.lirePropositionAnnee("2027"), { ok: false, code: "INTERNAL" });
  assert.deepEqual(await s.lirePropositionDate("r1"), { ok: false, code: "INTERNAL" }, "an undeclared field is outside the closed answer");
});
