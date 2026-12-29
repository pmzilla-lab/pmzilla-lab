// Incident of 22/12 (red e2e on main): `semerReach` took the latest end of every release, those of other products included, so that a release left by another
// end-to-end path (2029) emptied the proposal window and the seed stopped with INVALID_ANSWER. Level U: a fake server and a fake client, no database.
// Invented identifiers and dates; the product name comes from the demo organisation file.
// Replaces: nothing. Removal: permanent while the seed completes the releases of the demo product.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import { semerReach } from "../../outils/graine.ts";
import type { RequeteGraine } from "../../outils/graine.ts";

const organisation = JSON.parse(readFileSync(new URL("../../../tests/mothra_donnees/demo_organisation.json", import.meta.url), "utf8")) as { produit: string };

function cycle(month: string) {
  return { debut: month + "-05", fin: month + "-25", iterations: [{ debut: month + "-05", fin: month + "-25" }] };
}

test("the reach seed completes the demo product to four releases although another product holds a later release", async () => {
  const releases = [
    { id: "1", productId: "other", ...cycle("2029-01") },
    { id: "2", productId: "demo", ...cycle("2027-01") },
    { id: "3", productId: "demo", ...cycle("2027-02") },
  ];
  const declared: string[] = [];
  const client = async (q: RequeteGraine): Promise<{ statut: number; corps: unknown }> => {
    if (q.url === "/api/big-room/products") return { statut: 200, corps: { products: [{ id: "demo", name: organisation.produit, valueStreams: [{ id: "v1" }] }] } };
    if (q.url === "/api/reach/products/demo") {
      const own = releases.filter((r) => r.productId === "demo").map((r) => ({ release: r.id, state: declared.includes(r.id) ? "declared" : "not_declared" }));
      return { statut: 200, corps: { releases: own } };
    }
    if (q.url.startsWith("/api/big-room/annual-calendar/proposal")) {
      const year = q.url.slice(-4);
      return { statut: 200, corps: { releases: ["01", "02", "03", "04"].map((m) => cycle(year + "-" + m)) } };
    }
    if (q.url === "/api/big-room/releases" && q.methode === "GET") return { statut: 200, corps: { releases } };
    if (q.url === "/api/big-room/releases") {
      const id = String(releases.length + 1);
      releases.push({ id, ...(q.corps as { productId: string; debut: string; fin: string; iterations: Array<{ debut: string; fin: string }> }) });
      return { statut: 201, corps: { id } };
    }
    declared.push(/releases\/([^/]+)\/declarations$/.exec(q.url)![1]!);
    return { statut: 201, corps: {} };
  };
  await semerReach(client, "2026-12-22");
  assert.deepEqual(releases.filter((r) => r.productId === "demo").map((r) => r.debut), ["2027-01-05", "2027-02-05", "2027-03-05", "2027-04-05"]);
  assert.equal(declared.length, 3);
});
