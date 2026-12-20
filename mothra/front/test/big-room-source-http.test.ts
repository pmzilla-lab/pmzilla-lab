// Review 251-1a (P7): the client of the release calendar (`sourceBigRoomHttp`) had no test; the PUT path was exercised by no level. Level U with an injected
// fetch, no network, like http.test.ts: the method and the address of the list, the creation and the modification, the header and the body, the code of a
// refusal (a 422 calendar code, a 403, an answer that is not JSON) and the rejection of a malformed body.
import assert from "node:assert/strict";
import { test } from "node:test";

import { ROUTE_RELEASES, sourceBigRoomHttp } from "../src/api/bigRoom.ts";
import { EN_TETE_UTILISATEUR } from "../src/api/http.ts";
import { ErreurApi } from "../src/api/vue.ts";

interface Appel {
  url: string;
  methode: string | undefined;
  entetes: Record<string, string>;
  corps: unknown;
}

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

const CALENDRIER = {
  debut: "2027-01-04",
  fin: "2027-01-29",
  iterations: [
    { debut: "2027-01-04", fin: "2027-01-15" },
    { debut: "2027-01-18", fin: "2027-01-29" },
  ],
};
const RELEASE = { id: "12", ...CALENDRIER };

test("the route is the one of the design", () => {
  assert.equal(ROUTE_RELEASES, "/api/big-room/releases");
});

test("create: POST on the route, the account header, a JSON body of the dates only, the release read back", async () => {
  const { appeler, appels } = faux(json(RELEASE, 201));
  const issue = await sourceBigRoomHttp(() => "lead-a", appeler).enregistrer({ ...CALENDRIER, iterations: [...CALENDRIER.iterations] });
  assert.deepEqual(issue, { ok: true, release: RELEASE });
  assert.equal(appels.length, 1);
  assert.equal(appels[0]!.url, "/api/big-room/releases");
  assert.equal(appels[0]!.methode, "POST");
  assert.equal(appels[0]!.entetes[EN_TETE_UTILISATEUR], "lead-a");
  assert.equal(appels[0]!.entetes["content-type"], "application/json");
  assert.deepEqual(appels[0]!.corps, CALENDRIER);
});

test("modify: PUT on the route followed by the identifier, encoded, with the same body", async () => {
  const { appeler, appels } = faux(json(RELEASE), json(RELEASE));
  const source = sourceBigRoomHttp(() => "lead-a", appeler);
  const issue = await source.enregistrer(CALENDRIER, "12");
  assert.deepEqual(issue, { ok: true, release: RELEASE });
  assert.equal(appels[0]!.url, "/api/big-room/releases/12");
  assert.equal(appels[0]!.methode, "PUT");
  assert.deepEqual(appels[0]!.corps, CALENDRIER);
  await source.enregistrer(CALENDRIER, "a/b 1");
  assert.equal(appels[1]!.url, "/api/big-room/releases/a%2Fb%201");
  assert.equal(appels[1]!.methode, "PUT");
});

test("the body carries the dates and nothing else of what the page holds", async () => {
  const { appeler, appels } = faux(json(RELEASE, 201));
  const trop = { ...CALENDRIER, iterations: [{ debut: "2027-01-04", fin: "2027-01-15", extra: "x" }, CALENDRIER.iterations[1]!], autre: 1 };
  await sourceBigRoomHttp(() => "lead-a", appeler).enregistrer(trop as never);
  assert.deepEqual(appels[0]!.corps, { debut: "2027-01-04", fin: "2027-01-29", iterations: CALENDRIER.iterations });
});

test("no account header when no identifier is declared", async () => {
  const { appeler, appels } = faux(json(RELEASE, 201));
  await sourceBigRoomHttp(() => undefined, appeler).enregistrer(CALENDRIER);
  assert.equal(EN_TETE_UTILISATEUR in appels[0]!.entetes, false);
});

test("a refusal is returned with its code, as the server wrote it: a calendar code (422), a role code (403)", async () => {
  const { appeler } = faux(json({ error: "CALENDAR_GAP" }, 422), json({ error: "ROLE_REQUIRED" }, 403), json({ error: "RELEASE_UNKNOWN" }, 404));
  const source = sourceBigRoomHttp(() => "lead-a", appeler);
  assert.deepEqual(await source.enregistrer(CALENDRIER), { ok: false, code: "CALENDAR_GAP" });
  assert.deepEqual(await source.enregistrer(CALENDRIER, "12"), { ok: false, code: "ROLE_REQUIRED" });
  assert.deepEqual(await source.enregistrer(CALENDRIER, "99"), { ok: false, code: "RELEASE_UNKNOWN" });
});

test("a refusal that is not JSON, a network failure and a malformed release body are the internal error, never a text of the server", async () => {
  const { appeler } = faux(new Response("<html>boom</html>", { status: 500 }), new Error("network"), json({ id: 12, debut: "2027-01-04" }, 201), json({ ...RELEASE, iterations: [{ debut: "2027-01-04" }] }, 201));
  const source = sourceBigRoomHttp(() => "lead-a", appeler);
  assert.deepEqual(await source.enregistrer(CALENDRIER), { ok: false, code: "INTERNAL" });
  assert.deepEqual(await source.enregistrer(CALENDRIER), { ok: false, code: "SERVER_UNREACHABLE" });
  assert.deepEqual(await source.enregistrer(CALENDRIER), { ok: false, code: "INTERNAL" });
  assert.deepEqual(await source.enregistrer(CALENDRIER), { ok: false, code: "INTERNAL" });
});

test("list: GET on the route, the releases read back with their iterations", async () => {
  const { appeler, appels } = faux(json({ releases: [RELEASE, { id: "13", ...CALENDRIER, extra: "x" }] }));
  const releases = await sourceBigRoomHttp(() => "lead-a", appeler).lister();
  assert.equal(appels[0]!.url, "/api/big-room/releases");
  assert.equal(appels[0]!.methode, "GET");
  assert.equal(appels[0]!.entetes[EN_TETE_UTILISATEUR], "lead-a");
  assert.deepEqual(releases, [RELEASE, { id: "13", ...CALENDRIER }]);
});

test("list: a refusal is raised as an ErreurApi with its code; a body that is not a list of releases is the internal error", async () => {
  const { appeler } = faux(json({ error: "ROLE_REQUIRED" }, 403), json({ releases: "x" }), json({ releases: [{ id: "1" }] }), new Error("network"));
  const source = sourceBigRoomHttp(() => "lead-a", appeler);
  await assert.rejects(source.lister(), (e: unknown) => e instanceof ErreurApi && e.code === "ROLE_REQUIRED");
  await assert.rejects(source.lister(), (e: unknown) => e instanceof ErreurApi && e.code === "INTERNAL");
  await assert.rejects(source.lister(), (e: unknown) => e instanceof ErreurApi && e.code === "INTERNAL");
  await assert.rejects(source.lister(), (e: unknown) => e instanceof ErreurApi && e.code === "SERVER_UNREACHABLE");
});
