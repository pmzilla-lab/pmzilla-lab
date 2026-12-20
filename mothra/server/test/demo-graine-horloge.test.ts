// Unit test of the clock of the demo seed (mothra-public-demo-local, slice 1): the data date of the sheets follows the clock given to `semer`, not the machine's.
import assert from "node:assert/strict";
import { test } from "node:test";

import { semer } from "../../outils/graine.ts";

async function dateEnvoyee(horloge?: string): Promise<string[]> {
  const dates: string[] = [];
  const client = async (requete: { methode: string; url: string; corps?: unknown }) => {
    if (requete.methode === "GET") return { statut: 200, corps: { sheets: [], thresholds: [] } };
    if (requete.url === "/api/sheets") {
      dates.push(String((requete.corps as { dataDate?: unknown }).dataDate));
      return { statut: 422, corps: { error: "STOP" } };
    }
    return { statut: 200, corps: {} };
  };
  await (horloge === undefined ? semer(client) : semer(client, horloge)).catch(() => undefined);
  return dates;
}

test("the data date is the first day of the quarter of the given clock", async () => {
  assert.deepEqual(await dateEnvoyee("2026-12-14"), ["2026-10-01"]);
  assert.deepEqual(await dateEnvoyee("2027-01-01"), ["2027-01-01"]);
  assert.deepEqual(await dateEnvoyee("2027-05-31"), ["2027-04-01"]);
});

test("without a clock, the UTC day of the machine gives the quarter", async () => {
  const jour = new Date().toISOString().slice(0, 10);
  const mois = Math.floor((Number(jour.slice(5, 7)) - 1) / 3) * 3 + 1;
  assert.deepEqual(await dateEnvoyee(), [`${jour.slice(0, 4)}-${String(mois).padStart(2, "0")}-01`]);
});

test("a malformed clock is refused before any request", async () => {
  assert.deepEqual(await dateEnvoyee("hier"), []);
});
