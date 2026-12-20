// Slice 1 of mothra-public-demo-local (task 4.1; design DM7, row E of "Tests"; scenario "Demo path walked"): written first by the tester agent, without reading
// the code. The demo path on the seeded synthetic dataset: home, each conviction page, its method face, the dashboard. On each screen exactly one
// `banner.synthetic`, no `banner.realReduced`, no state `real_counts_not_shown`, no accessibility violation (axe); over the path, at least one verdict, one
// masked cell and one insufficient sample. Texts read from the front catalogue (the only source of Mothra's texts).
// Rewritten (task 8.1, after the review of 2026-12-15, B1 and B2): the published sheets are read from the server (GET /api/sheets?state=published),
// each is opened at its sheet address (#/conviction/<kind>/<id>, never the empty state) then its method face, the verdict is read in the sheet's verdict
// badge (article.gabarit-fiche .badge[data-etat], BadgeVerdict.ts:51), and the dashboard is walked for each team of the filter. Nothing of the first version is removed or loosened; the expected
// insufficient sample stays (never replaced by masked).
// Assumptions of the tester, to confirm and never to weaken: the setup runs the seed program (`mothra/outils/graine.ts`, task 5.1) as a process with
// the address of the server and DBTEST_PORT; the pages are those of the application (hash routes read from the navigation links); axe is
// `@axe-core/playwright`, to be added to the end-to-end dependencies if absent (WCAG 2.2 AA tags).
import { spawnSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import AxeBuilder from "../../mothra/node_modules/@axe-core/playwright";
import { expect, test } from "../../mothra/node_modules/@playwright/test";
import type { Page } from "../../mothra/node_modules/@playwright/test";

const BASE = process.env.MOTHRA_E2E_URL ?? "";

function libelle(cle: string): string {
  const catalogue = JSON.parse(readFileSync(resolve(process.cwd(), "mothra/front/src/i18n/en.json"), "utf8")) as Record<string, string>;
  const texte = catalogue[cle];
  if (typeof texte !== "string" || texte.trim() === "") throw new Error("front catalogue: key absent or empty: " + cle);
  return texte;
}
const echapper = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
const sansBalises = (s: string) => s.replace(/<[^>]*>/g, "");

test.beforeAll(() => {
  const r = spawnSync(process.execPath, [resolve(process.cwd(), "mothra/outils/graine.ts")], {
    env: { ...process.env, MOTHRA_E2E_URL: BASE },
    encoding: "utf8",
    input: "",
    timeout: 120000,
  });
  expect(r.status, "the seed program: " + r.stderr + r.stdout).toBe(0);
});

async function verifierEcran(page: Page, nom: string): Promise<void> {
  const synthetique = sansBalises(libelle("banner.synthetic")).trim();
  await expect(page.getByText(synthetique, { exact: false }), nom + ": exactly one synthetic banner").toHaveCount(1);
  await expect(page.getByText(sansBalises(libelle("banner.realReduced")).trim(), { exact: false }), nom + ": no reduced real banner").toHaveCount(0);
  const corps = await page.locator("body").innerText();
  expect(corps, nom + ": no real_counts_not_shown state").not.toContain("real_counts_not_shown");
  const resultat = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze();
  expect(resultat.violations.map((v) => v.id), nom + ": accessibility violations").toEqual([]);
}

test("the demo path is walked: home, each conviction page and method face, the dashboard; synthetic banner once, no real-data state, no axe violation", async ({ page }) => {
  // Hypothesis to confirm (Amelia's diagnosis): the 30 s default is too short for a walk of every published sheet, its method face, and the dashboard of each demo team, each with an axe scan.
  test.setTimeout(180000);
  const textes: string[] = [];
  await page.goto(BASE + "/#/");
  await verifierEcran(page, "home");
  textes.push(await page.locator("body").innerText());
  const liens = await page.locator("nav a").evaluateAll((as) => as.map((a) => (a as HTMLAnchorElement).getAttribute("href") ?? "").filter((h) => h.startsWith("#/")));
  expect(liens.length, "the navigation offers the convictions and the dashboard").toBeGreaterThanOrEqual(3);
  for (const lien of [...new Set(liens)]) {
    await page.goto(BASE + "/" + lien);
    await verifierEcran(page, lien);
    textes.push(await page.locator("body").innerText());
  }

  // Published sheets, read from the server: every served conviction shows its sheet (never the empty state), then its method face.
  const lecture = await page.request.get(BASE + "/api/sheets?state=published");
  expect(lecture.status(), "the published sheets are readable").toBe(200);
  const publiees = ((await lecture.json()) as { sheets: Array<{ id: string; chart: string }> }).sheets;
  expect(publiees.length, "the seed published at least one sheet").toBeGreaterThan(0);
  const verdicts: string[] = [];
  const vide = sansBalises(libelle("conviction.empty")).trim();
  for (const fiche of publiees) {
    const adresse = "#/conviction/" + fiche.chart + "/" + fiche.id;
    await page.goto(BASE + "/" + adresse);
    await expect(page.locator("article.gabarit-fiche"), adresse + ": a sheet is shown").toBeVisible();
    await expect(page.getByText(vide, { exact: false }), adresse + ": not the empty state").toHaveCount(0);
    const verdict = page.locator("article.gabarit-fiche .badge[data-etat]").first();
    await expect(verdict, adresse + ": the verdict element").toBeVisible();
    verdicts.push((await verdict.getAttribute("data-etat")) ?? "");
    await verifierEcran(page, adresse);
    textes.push(await page.locator("body").innerText());
    const bouton = page.getByRole("button", { name: libelle("fiche.method.show") });
    await bouton.click();
    await expect(page.getByRole("button", { name: libelle("fiche.method.hide") }), adresse + ": the method face opens").toHaveAttribute("aria-expanded", "true");
    await expect(page.getByText(libelle("fiche.method.title"), { exact: true }).first(), adresse + ": the method face is shown").toBeVisible();
    await verifierEcran(page, adresse + " (method)");
    textes.push(await page.locator("body").innerText());
  }
  expect(verdicts.filter((v) => ["confirmed", "refuted", "not_settled"].includes(v)).length, "at least one verdict read in a sheet's verdict badge").toBeGreaterThan(0);

  // The dashboard, for each team of the filter.
  await page.goto(BASE + "/#/tableau");
  const selecteur = page.locator('select[name="team"]');
  await expect(selecteur).toBeVisible();
  const equipes = await selecteur.locator("option").evaluateAll((os) => os.map((o) => (o as HTMLOptionElement).value).filter((v) => v !== ""));
  expect(equipes.length, "the team filter offers teams").toBeGreaterThan(0);
  for (const equipe of equipes) {
    await page.goto(BASE + "/#/tableau?team=" + encodeURIComponent(equipe));
    await expect(page.locator('select[name="team"]')).toHaveValue(equipe);
    await verifierEcran(page, "dashboard " + equipe);
    textes.push(await page.locator("body").innerText());
  }
  const tout = textes.join("\n");
  // Failure messages name the teams walked and what the path showed, so that a red run is readable (task 8.2).
  const etat = "teams walked: " + equipes.join(", ") + "; verdicts read in sheets: " + verdicts.join(", ");
  expect(tout, "at least one verdict over the path; " + etat).toMatch(new RegExp(["verdict.confirmed", "verdict.refuted", "verdict.not_settled"].map((k) => echapper(libelle(k))).join("|"), "i"));
  expect(tout, "at least one masked cell over the path; " + etat).toContain(libelle("cellState.masked"));
  expect(tout, "at least one insufficient sample over the path; " + etat).toMatch(new RegExp(echapper(libelle("state.insufficient_sample")), "i"));
});
