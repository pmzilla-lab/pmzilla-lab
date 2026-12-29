// Change mothra-conviction-page-published-sheet-fingerprint-e2e, requirement "The default team-name mode is walked end to end" (design D7, H-6).
// Project `empreinte` only (the server is restarted WITHOUT MOTHRA_SHOW_TEAM_NAMES by tools/e2e_steps.sh): the dashboard answer, the dashboard screen and a conviction
// page show opaque 16-hexadecimal team identifiers and no team name. The refused names are read from two files and no other: the invented names of
// mothra/server/test/listes/equipes-lisibles.yaml and the `equipes` of every value stream of tests/mothra_donnees/demo_organisation.json. Never skipped on a missing
// sheet: it fails with a named message. Accessibility (axe, WCAG 2.2 AA) on both screens.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import AxeBuilder from "../../mothra/node_modules/@axe-core/playwright";
import { expect, test } from "../../mothra/node_modules/@playwright/test";
import type { Page } from "../../mothra/node_modules/@playwright/test";

const BASE = process.env.MOTHRA_E2E_URL ?? "";
const HEX16 = /^[0-9a-f]{16}$/;

function noms(): string[] {
  const yaml = readFileSync(resolve(process.cwd(), "mothra/server/test/listes/equipes-lisibles.yaml"), "utf8");
  const invents = [...yaml.matchAll(/^\s*-\s*name:\s*(.+?)\s*$/gm)].map((m) => m[1].replace(/^["']|["']$/g, ""));
  const demo = JSON.parse(readFileSync(resolve(process.cwd(), "tests/mothra_donnees/demo_organisation.json"), "utf8")) as { value_streams: Array<{ equipes: string[] }> };
  const equipes = demo.value_streams.flatMap((v) => v.equipes);
  const tous = [...new Set([...invents, ...equipes])];
  expect(invents.length, "the invented names of the readable list are read").toBeGreaterThan(0);
  expect(equipes.length, "the demo team names are read").toBeGreaterThan(0);
  return tous;
}

function libelle(cle: string): string {
  const catalogue = JSON.parse(readFileSync(resolve(process.cwd(), "mothra/front/src/i18n/en.json"), "utf8")) as Record<string, string>;
  const texte = catalogue[cle];
  if (typeof texte !== "string" || texte.trim() === "") throw new Error("front catalogue: key absent or empty: " + cle);
  return texte;
}

function sansNom(texte: string, refuses: string[], ou: string): void {
  for (const nom of refuses) expect(texte.includes(nom), ou + ": no team name (" + nom.length + " characters refused)").toBe(false);
}

async function axe(page: Page, ou: string): Promise<void> {
  const resultat = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze();
  expect(resultat.violations.map((v) => v.id + " " + v.nodes.length), ou + ": no accessibility violation").toEqual([]);
}

test.beforeEach(() => {
  test.skip(BASE === "", "MOTHRA_E2E_URL is not set: no server, no walk");
});

test("No name in the dashboard answer", async ({ page }) => {
  const refuses = noms();
  const reponse = await page.request.get(BASE + "/api/dashboards/lead_cycle");
  expect(reponse.status(), "the dashboard answers").toBe(200);
  const corps = (await reponse.json()) as { teams: Array<Record<string, unknown>> };
  expect(corps.teams.length, "the dashboard serves teams").toBeGreaterThan(0);
  for (const serie of corps.teams) {
    expect("team" in serie, "no series carries the key team").toBe(false);
    expect(String(serie.teamId), "the team identifier is 16 hexadecimal characters").toMatch(HEX16);
  }
  sansNom(JSON.stringify(corps), refuses, "dashboard answer");
});

test("No name on the dashboard screen", async ({ page }) => {
  const refuses = noms();
  await page.goto(BASE + "/#/tableau");
  const selecteur = page.locator('select[name="team"]');
  await expect(selecteur).toBeVisible();
  await expect(page.getByText(libelle("page.loading"), { exact: false }), "the screen finished loading").toHaveCount(0);
  await expect(selecteur.locator('option:not([value=""])').first(), "the teams are offered").toBeAttached();
  const options = await selecteur.locator("option").evaluateAll((os) => os.map((o) => ({ valeur: (o as HTMLOptionElement).value, texte: o.textContent ?? "", label: o.getAttribute("label") ?? "" })));
  const equipes = options.filter((o) => o.valeur !== "");
  expect(equipes.length, "the team filter offers teams").toBeGreaterThan(0);
  for (const o of equipes) {
    sansNom(o.texte + "\n" + o.label, refuses, "team option");
    expect(o.texte + " " + o.label, "each team option shows a 16-hexadecimal identifier").toMatch(/[0-9a-f]{16}/);
  }
  sansNom(await page.locator("body").innerText(), refuses, "dashboard screen");
  await axe(page, "dashboard screen");
});

test("No name on a conviction page", async ({ page }) => {
  const refuses = noms();
  const lecture = await page.request.get(BASE + "/api/sheets?state=published");
  expect(lecture.status(), "the published sheets are readable").toBe(200);
  const publiees = ((await lecture.json()) as { sheets: Array<{ id: string; chart: string }> }).sheets;
  expect(publiees.length, "aucune fiche publiée dans le jeu e2e").toBeGreaterThan(0);
  const fiche = publiees[0];
  await page.goto(BASE + "/#/conviction/" + fiche.chart + "/" + fiche.id);
  await expect(page.locator("article.gabarit-fiche"), "a sheet is shown").toBeVisible();
  // The sheet frame is visible while the sheet is still loading: wait for its content before reading the page.
  await expect(page.getByText(libelle("page.loading"), { exact: false }), "the screen finished loading").toHaveCount(0);
  await expect(page.locator("article.gabarit-fiche .badge[data-etat]").first(), "the verdict element").toBeVisible();
  sansNom(await page.locator("body").innerText(), refuses, "conviction page");
  const modele = libelle("conviction.scope.team");
  const [avant, apres] = modele.split("{team}");
  const ligne = page.getByText(new RegExp("^" + avant.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + "[0-9a-f]{16}" + (apres ?? "").replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + "$"));
  await expect(ligne.first(), "the team line shows conviction.scope.team with a 16-hexadecimal identifier").toBeVisible();
  await axe(page, "conviction page");
});
