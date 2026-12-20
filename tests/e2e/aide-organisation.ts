// Helper of the end-to-end passes of need 1b of mothra-bigroom-release-calendar (tasks 3.19 and 3.29, adaptation of the journey of task 3.9, O7): the
// administrator (admin-a) prepares a synthetic product, one value stream and the attachment of one team seen in the import, through the routes of the
// organisation page, so that the organiser (lead-a) can name a release on that product. Synthetic names only, made unique by a counter so that two tests of
// the same run never meet a name already used (PRODUCT_NAME_EXISTS). Assumptions: see tests/e2e/big-room-products.spec.ts.
import { expect } from "../../mothra/node_modules/@playwright/test";
import type { APIRequestContext } from "../../mothra/node_modules/@playwright/test";

export const EN_TETE = "x-mothra-user";
export const ADMINISTRATEUR = "admin-a";
export const ORGANISME = "/api/organisation";
let compteur = 0;

export interface ProduitSynthetique { produit: string; nomProduit: string; flux: string; nomFlux: string; equipe: string }

export async function produitSynthetique(base: string, request: APIRequestContext): Promise<ProduitSynthetique> {
  compteur += 1;
  const marque = Date.now().toString(36) + "-" + compteur;
  const nomProduit = "Produit Synthetique " + marque;
  const nomFlux = "Flux Synthetique " + marque;
  const h = { [EN_TETE]: ADMINISTRATEUR };
  const p = await request.post(base + ORGANISME + "/products", { headers: h, data: { name: nomProduit } });
  expect([200, 201], "creating the synthetic product").toContain(p.status());
  const produit = String(((await p.json()) as { id: string | number }).id);
  const f = await request.post(base + ORGANISME + "/products/" + produit + "/value-streams", { headers: h, data: { name: nomFlux } });
  expect([200, 201], "creating the synthetic value stream").toContain(f.status());
  const flux = String(((await f.json()) as { id: string | number }).id);
  const vues = await request.get(base + ORGANISME, { headers: h });
  expect(vues.status()).toBe(200);
  const equipes = ((await vues.json()) as { teams: Array<{ id: string }> }).teams;
  expect(equipes.length, "teams seen in the synthetic import").toBeGreaterThanOrEqual(1);
  const equipe = equipes[0]!.id;
  const a = await request.put(base + ORGANISME + "/teams/" + equipe, { headers: h, data: { valueStreamId: flux } });
  expect(a.status(), "attaching the synthetic team").toBe(200);
  return { produit, nomProduit, flux, nomFlux, equipe };
}
