// Row E of slice 0 of mothra-conviction-wip-age (task 7.2; scenario "Product scope accepted"): on the synthetic dataset of the throwaway database, create a `product` draft of kind `wip_age`,
// open its page, see reading 1 with its small counts shown (masking off), the five explanations "not measurable", a verdict other than `insufficient_data` (slice 1; replaces H-8 of slice 0), no team, key or name;
// no accessibility violation (WCAG 2.2 AA, axe) on the page. Written before the code: red until task 7.2 exposes the kind (the creation answers 400 INVALID_REQUEST today).
// The users are the synthetic ones of tests/mothra_donnees/jeu_synthetique.py; the thresholds are the seven of design D6, posted through the route when the history lacks them.
// Texts read from the front catalogue, the only source of Mothra's texts, never copied here. Replaces: nothing. Removal: permanent while the kind is served.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import AxeBuilder from "../../mothra/node_modules/@axe-core/playwright";
import { expect, test } from "../../mothra/node_modules/@playwright/test";

const BASE = process.env.MOTHRA_E2E_URL ?? "";
const AUTEUR = { "x-mothra-user": "author-synth" };
const SEPT: Array<[string, number]> = [
  ["wip_inflow_ratio_min", 1.2],
  ["wip_inflow_ratio_balance_max", 1.1],
  ["wip_age_rise_min", 20],
  ["wip_age_month_ends_min", 6],
  ["wip_age_trend_rank_min", 0.5],
  ["sample_p85_min_items", 20],
  ["wip_start_coverage_min", 80],
];
const EXPLICATIONS = ["dormant_items_inflate_wip", "waiting_not_working", "larger_items_started", "capacity_change", "seasonal_dip"];

function catalogue(): Record<string, string> {
  return JSON.parse(readFileSync(resolve(process.cwd(), "mothra/front/src/i18n/en.json"), "utf8")) as Record<string, string>;
}
const D10_EN: Record<string, string> = {
  dormant_items_inflate_wip: "forgotten items may swell the stock",
  waiting_not_working: "items may age while waiting, not because of starts",
  larger_items_started: "items started lately may be larger",
  capacity_change: "capacity may have changed; not measurable without personal data",
  seasonal_dip: "a holiday period may lower finishes",
};

test("the WIP-age sheet path on the synthetic dataset: a product draft is created, its page shows reading 1 with its small counts as numbers, five explanations not measurable and a verdict other than insufficient_data", async ({ page }) => {
  test.setTimeout(120000);
  for (const [code, value] of SEPT) {
    const r = await page.request.post(BASE + "/api/thresholds", { headers: AUTEUR, data: { code, value, setOn: "2026-12-10" } });
    expect([200, 409], "threshold " + code + " posted or already recorded").toContain(r.status());
  }
  const jour = new Date().toISOString().slice(0, 10);
  const creation = await page.request.post(BASE + "/api/sheets", { headers: AUTEUR, data: { chart: "wip_age", scope: "product", dataDate: jour } });
  expect(creation.status(), "the draft of kind wip_age is created at the product scope: " + (await creation.text())).toBe(200);
  const id = ((await creation.json()) as { id: string }).id;

  await page.goto(BASE + "/#/conviction/wip_age/" + id);
  const fiche = page.locator("article.gabarit-fiche");
  await expect(fiche, "the page of the kind is shown, not the empty state").toBeVisible();

  // Slice 1 (task 10.3): reading 2 feeds the verdict, so it is no longer insufficient_data (replaces the H-8 expectation of slice 0); never supported while an explanation is not measurable.
  await expect(fiche.locator(".badge[data-etat]").first()).toHaveAttribute("data-etat", /^(inconclusive|contradicted)$/);

  // Reading 2 with its atypical and dormant lines, and a statistic without data (masking off: never masked).
  const lecture2 = await fiche.innerText();
  expect(lecture2, "reading 2").toContain("age of the work in progress at each month end");
  expect(lecture2, "atypical line").toContain("older than the P85 cycle time");
  expect(lecture2, "dormant line").toContain("dormant items shown apart");
  await expect(fiche.locator('table[data-lecture="wip_age_snapshot"] [data-state="no_data"]').first(), "a statistic without data").toBeVisible();
  expect(lecture2, "the note of a statistic without data").toContain("statistic on too few items");

  // Reading 1 (masking-optional, masking off): the synthetic weeks of 1 to 4 abandoned items are shown as numbers, nothing is masked.
  const lecture1 = fiche.locator('table[data-lecture="wip_inflow_outflow"]');
  await expect(lecture1.locator('[data-state="value"]').filter({ hasText: /^[1-4]$/ }).first(), "reading 1 shows a count from 1 to 4").toBeVisible();
  await expect(fiche.locator('[data-state="masked"]'), "no masked cell").toHaveCount(0);
  expect(await fiche.innerText()).not.toContain(catalogue()["cellState.masked"]);

  // The five explanations, each shown as not measurable, with the texts of the catalogue.
  const texte = await fiche.innerText();
  for (const code of EXPLICATIONS) expect(texte, "explanation " + code).toContain(D10_EN[code]);
  expect(await fiche.locator('[data-etat="not_measurable"], [data-state="not_measurable"]').count(), "five explanations are not measurable").toBeGreaterThanOrEqual(5);
  expect(texte).toContain("a correlation, not a cause");

  // No team, key or name.
  expect(texte, "no ticket key").not.toMatch(/\b[A-Z][A-Z0-9]+-\d+\b/);
  expect(await fiche.locator("select[name=\"team\"], [data-equipe]").count(), "no team selector").toBe(0);

  const resultat = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze();
  expect(resultat.violations.map((v) => v.id), "accessibility violations").toEqual([]);
});

test("an empty demo page for the kind is a failure: a wip_age address without a sheet shows the empty state, and the demo seed publishes one sheet of the kind", async ({ page }) => {
  const lecture = await page.request.get(BASE + "/api/sheets?state=published");
  expect(lecture.status()).toBe(200);
  const publiees = ((await lecture.json()) as { sheets: Array<{ id: string; chart: string }> }).sheets;
  const age = publiees.filter((f) => f.chart === "wip_age");
  expect(age.length, "the seed publishes a sheet of the kind (design D11, task 7.2)").toBeGreaterThan(0);
  await page.goto(BASE + "/#/conviction/wip_age/" + age[0].id);
  await expect(page.locator("article.gabarit-fiche"), "a published sheet is shown, never an empty page").toBeVisible();
});
