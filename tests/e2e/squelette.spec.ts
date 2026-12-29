// Skeleton path of slice 0 (mothra-slices D12, task 8.2), on the synthetic dataset of the throwaway database: the page is served by the Mothra
// server at the address of MOTHRA_E2E_URL (the built bundle and the API from one address), and shows the status by team table with at least
// its small counts shown as numbers (masking off), labelled in the default language (English). The playwright package is imported by its path: this folder has no
// node_modules of its own, the package lives in mothra/node_modules (installed by npm ci).
import { expect, test } from "../../mothra/node_modules/@playwright/test";

const BASE = process.env.MOTHRA_E2E_URL ?? "";

// Copy of `identifiantEquipe` (mothra/contract/src/equipe.ts), not imported (same reason as CODES_REQUIS): the opaque identifier of a team name, to aim at a
// team by its name instead of by its rank (R-20261215-84: the dataset of the pass holds 21 teams, the first by identifier is no longer team C).
function identifiantEquipe(nom: string): string {
  let h1 = 0xdeadbeef;
  let h2 = 0x41c6ce57;
  for (let i = 0; i < nom.length; i += 1) {
    const c = nom.charCodeAt(i);
    h1 = Math.imul(h1 ^ c, 2654435761);
    h2 = Math.imul(h2 ^ c, 1597334677);
  }
  h1 = Math.imul(h1 ^ (h1 >>> 16), 2246822507) ^ Math.imul(h2 ^ (h2 >>> 13), 3266489909);
  h2 = Math.imul(h2 ^ (h2 >>> 16), 2246822507) ^ Math.imul(h1 ^ (h1 >>> 13), 3266489909);
  const hex = (n: number) => (n >>> 0).toString(16).padStart(8, "0");
  return `${hex(h2)}${hex(h1)}`;
}
// The team kept by this spec: team C of the generic set (A to D, no transition: verdict insufficient_sample for both hypotheses), counted rows of 0 tickets, under 5 (shown while masking is off).
const EQUIPE_VISEE = "équipe C";

// R-20261101-40 (Q156): the home no longer holds the status by team section; the path to the small counts goes through the table of the
// dashboard, reached from the side navigation, and the home is checked by its title.
test("the dashboard shows its table with its small counts as numbers, reached from the home", async ({ page }) => {
  const reponse = await page.goto(`${BASE}/`);
  expect(reponse?.status()).toBe(200);
  await expect(page.getByRole("heading", { name: "What the data say about our convictions" })).toBeVisible();
  // The mark of the side column (R-20261101-40): the shipped logo, named by its catalogue text, loaded from the served bundle.
  const logo = page.getByRole("complementary").getByRole("link", { name: "PMZilla Lab logo" }).getByRole("img", { name: "PMZilla Lab logo" });
  await expect(logo).toBeVisible();
  expect(await logo.evaluate((image: HTMLImageElement) => image.complete && image.naturalWidth > 0)).toBe(true);
  // The favicon (generated from the silhouette, mothra-pmzilla-identity I13): the linked address is on the same origin and the file loads.
  const adresseFavicon = await page.locator('link[rel="icon"]').getAttribute("href");
  expect(adresseFavicon).toMatch(/^\/logos\/pmzilla-favicon\.svg$/);
  const favicon = await page.request.get(`${BASE}${adresseFavicon}`);
  expect(favicon.status()).toBe(200);
  // The entry of the side navigation is named "Dashboard" (`nav.dashboard`, R-20261101-68 and -80); the locator follows it (R-20261101-40).
  await page.getByRole("navigation", { name: "Main navigation" }).getByRole("link", { name: "Dashboard" }).click();
  await expect(page.getByRole("heading", { name: "Lead time against cycle time" })).toBeVisible();
  // The screen holds several tables (the panels of the product scope have theirs): the one meant is the lead time / cycle time table,
  // told apart by its column header.
  const tableau = page.getByRole("table").filter({ has: page.getByRole("columnheader", { name: "Lead time (median, days)" }) });
  await expect(tableau).toBeVisible();
  // The table shows one team, the first by identifier (R-20261215-84: the dataset holds 21 teams, no longer team C): the team holding the witness cells is chosen by its name.
  await page.goto(`${BASE}/#/tableau?team=${identifiantEquipe(EQUIPE_VISEE)}`);
  await expect(page.locator('select[name="team"]')).toHaveValue(identifiantEquipe(EQUIPE_VISEE));
  await expect(tableau).toBeVisible();
  // masking-optional: masking is off by default, a count under 5 is shown as a number, none is masked. Team C has no transition: its counted rows hold 0 items.
  await expect(tableau.locator('td[data-state="value"]').first()).toBeVisible();
  await expect(tableau.locator('td[data-state="masked"]')).toHaveCount(0);
  const effectifs = await tableau.locator("tbody tr td:last-child").allInnerTexts();
  expect(effectifs.map((texte) => texte.trim()).filter((texte) => /^\d+$/.test(texte)), "the counts under 5 shown as numbers: " + effectifs.join(" | ")).toEqual(["0", "0"]);
});

test("a route of the front without an extension is served by the fallback to index.html", async ({ page }) => {
  const reponse = await page.goto(`${BASE}/sheets/12`);
  expect(reponse?.status()).toBe(200);
  await expect(page.getByRole("heading", { name: "What the data say about our convictions" })).toBeVisible();
});

test("an absent file with an extension answers the JSON 404, never index.html", async ({ request }) => {
  const reponse = await request.get(`${BASE}/assets/absent.js`);
  expect(reponse.status()).toBe(404);
  expect(await reponse.json()).toEqual({ error: "NOT_FOUND" });
});

test("the API answers from the same address and carries the security headers", async ({ request }) => {
  const reponse = await request.get(`${BASE}/api/views/v_team_status`);
  expect(reponse.status()).toBe(200);
  expect(reponse.headers()["x-content-type-options"]).toBe("nosniff");
  expect(reponse.headers()["access-control-allow-origin"]).toBeUndefined();
});
