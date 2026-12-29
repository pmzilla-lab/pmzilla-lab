// Task 8.2 of masking-optional (design D6, D7; "Option shown in its own path"): masking is turned on at 5 on the page "Small numbers", checked, turned off
// again, and reset after each test through the API. Written before the code by the tester agent, not run yet. Synthetic dataset only; texts read from the
// front catalogue. Assumptions (adapt the name, never weaken): address "#/reglages/petits-nombres"; one checkbox and one number field in one form with
// its submit button; the dashboard marks a masked cell as demo-all-pages.spec.ts reads it.
import { spawnSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import AxeBuilder from "../../mothra/node_modules/@axe-core/playwright";
import { expect, test } from "../../mothra/node_modules/@playwright/test";
import type { APIRequestContext, Page } from "../../mothra/node_modules/@playwright/test";

const BASE = process.env.MOTHRA_E2E_URL ?? "";
const ADDRESS = "#/reglages/petits-nombres";
const ROUTE = "/api/settings/small-numbers";
const ADMIN = { "x-mothra-user": "admin-a" };
const MASKED = '[data-state="masked"], [data-etat="masked"], .cellule-masquee, .mesure-masquee, .fiche-part-masquee';

function libelle(cle: string): string {
  const catalogue = JSON.parse(readFileSync(resolve(process.cwd(), "mothra/front/src/i18n/en.json"), "utf8")) as Record<string, string>;
  const texte = catalogue[cle];
  if (typeof texte !== "string" || texte.trim() === "") throw new Error("front catalogue: key absent or empty: " + cle);
  return texte;
}

test.beforeAll(() => {
  const r = spawnSync(process.execPath, [resolve(process.cwd(), "mothra/outils/graine.ts")], {
    env: { ...process.env, MOTHRA_E2E_URL: BASE },
    encoding: "utf8",
    input: "",
    timeout: 120000,
  });
  expect(r.status, "the seed program: " + r.stderr + r.stdout).toBe(0);
});

async function reset(request: APIRequestContext): Promise<void> {
  const r = await request.put(BASE + ROUTE, { headers: ADMIN, data: { enabled: false, threshold: 5 } });
  expect(r.status(), "the setting is reset").toBe(200);
}
test.afterEach(async ({ request }) => reset(request));

async function declarer(page: Page, identifiant: string): Promise<void> {
  await page.goto(BASE + "/#/");
  await page.getByLabel(libelle("app.identity.label"), { exact: true }).fill(identifiant);
  await page.getByRole("button", { name: libelle("app.identity.save"), exact: true }).click();
  await expect(page.getByRole("status").filter({ hasText: libelle("app.identity.saved") })).toBeVisible();
}

async function axe(page: Page, nom: string): Promise<void> {
  const r = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze();
  expect(r.violations.map((v) => v.id), nom + ": accessibility violations").toEqual([]);
}

async function stored(request: APIRequestContext): Promise<unknown> {
  const r = await request.get(BASE + ROUTE, { headers: ADMIN });
  expect(r.status()).toBe(200);
  return r.json();
}

// The dashboard of each demo team: the number of masked cells and of cells holding a number, over all of them.
async function walkDashboards(page: Page, nom: string): Promise<{ masked: number; numbers: number }> {
  await page.goto(BASE + "/#/tableau");
  const selector = page.locator('select[name="team"]');
  await expect(selector.locator('option:not([value=""])').first()).toBeAttached();
  const teams = await selector.locator("option").evaluateAll((os) => os.map((o) => (o as HTMLOptionElement).value).filter((v) => v !== ""));
  const total = { masked: 0, numbers: 0 };
  for (const team of teams) {
    await page.goto(BASE + "/#/tableau?team=" + encodeURIComponent(team));
    await expect(page.locator('select[name="team"]')).toHaveValue(team);
    await expect(page.getByText(libelle("page.loading"), { exact: false })).toHaveCount(0);
    await expect(page.locator("table tbody tr").first(), nom + ": the dashboard is not empty").toBeVisible();
    total.masked += await page.locator(MASKED).count();
    total.numbers += (await page.locator("table tbody td").allInnerTexts()).filter((t) => /^\d/.test(t.trim())).length;
  }
  return total;
}

test("the setting is off by default, refuses a value out of bounds, masks small numbers once on, and shows them again once off", async ({ page, request }) => {
  test.setTimeout(180000);
  await reset(request);
  await declarer(page, "admin-a");
  const before = await walkDashboards(page, "off");
  expect(before.masked, "off: no masked cell").toBe(0);
  expect(before.numbers, "off: numbers are shown").toBeGreaterThan(0);

  await page.goto(BASE + "/#/reglages");
  await page.getByRole("link", { name: libelle("admin.smallNumbers.title"), exact: true }).click();
  await expect(page).toHaveURL(new RegExp(ADDRESS + "$"));
  await expect(page.getByRole("heading", { level: 1, name: libelle("admin.smallNumbers.title") })).toBeVisible();
  await expect(page.getByText(libelle("admin.smallNumbers.intro"), { exact: true })).toBeVisible();
  await expect(page.getByText(libelle("admin.smallNumbers.limits"), { exact: true })).toBeVisible();
  const box = page.getByRole("checkbox", { name: libelle("admin.smallNumbers.enable"), exact: true });
  const number = page.getByLabel(libelle("admin.smallNumbers.threshold"), { exact: true });
  const submit = page.locator("form").filter({ has: box }).locator('button[type="submit"]');
  await expect(box, "off by default").not.toBeChecked();
  await expect(number, "the number is greyed while off").toBeDisabled();
  await axe(page, "page off");

  await box.check();
  await expect(number).toBeEnabled();
  await number.fill("1");
  await submit.click();
  await expect(page.getByRole("alert").filter({ hasText: libelle("admin.smallNumbers.range") })).toBeVisible();
  expect(await stored(request), "a refused value saves nothing").toMatchObject({ enabled: false });
  await axe(page, "page with a refused value");

  await number.fill("5");
  await submit.click();
  await expect(page.getByRole("status").filter({ hasText: libelle("admin.smallNumbers.saved") })).toBeVisible();
  expect(await stored(request)).toEqual({ enabled: true, threshold: 5 });
  await axe(page, "page on");

  const on = await walkDashboards(page, "on");
  expect(on.masked, "on: masked cells").toBeGreaterThan(0);
  expect(on.numbers, "on: the larger numbers stay").toBeGreaterThan(0);
  await axe(page, "dashboard with masked cells");

  await page.goto(BASE + "/" + ADDRESS);
  await expect(box).toBeChecked();
  await box.uncheck();
  await submit.click();
  await expect(page.getByRole("status").filter({ hasText: libelle("admin.smallNumbers.saved") })).toBeVisible();
  const after = await walkDashboards(page, "off again");
  expect(after, "off again: the same figures as before").toEqual(before);
});

test("another account has no entry to the setting, and its address does not open the page", async ({ page, request }) => {
  await declarer(page, "lead-a");
  await expect(page.locator("nav").getByRole("link", { name: libelle("admin.settings.title"), exact: true })).toHaveCount(0);
  await page.goto(BASE + "/" + ADDRESS);
  await expect(page.locator("nav").first()).toBeVisible();
  await expect(page.getByRole("checkbox", { name: libelle("admin.smallNumbers.enable"), exact: true })).toHaveCount(0);
  const r = await request.put(BASE + ROUTE, { headers: { "x-mothra-user": "lead-a" }, data: { enabled: true, threshold: 5 } });
  expect(r.status(), "the server refuses the other account").toBeGreaterThanOrEqual(400);
  expect(await stored(request)).toMatchObject({ enabled: false });
});
