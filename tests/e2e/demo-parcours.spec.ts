// Slice 1 of mothra-public-demo-local (task 4.1; design DM7, row E of "Tests"; scenario "Demo path walked"): written first by the tester agent, without reading
// the code. The demo path on the seeded synthetic dataset: home, each conviction page, its method face, the dashboard. On each screen exactly one
// `banner.synthetic`, no `banner.real`, no state `real_counts_not_shown`, no accessibility violation (axe); over the path, at least one verdict, one
// count from 1 to 4 shown as a number and one insufficient sample, and no masked cell (masking-optional). Texts read from the front catalogue (the only source of Mothra's texts).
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

// The expected item count of the witness team (rank 9) at the end of the last closed quarter, read from the dataset that seeds the demo (demo.py `construire`):
// stories created before that instant, not resolved by it and still before the commitment point at that instant (no status before it, or "To Do": the ready status is
// the commitment point, and "In Progress" and the later statuses are past it), as the view flow_app.v_team_backlog_age counts them.
const COMPTE_TEMOIN = `
import sys
sys.path.insert(0, sys.argv[1])
from datetime import datetime, timezone
import demo, tranche1
maintenant = datetime.fromisoformat(sys.argv[2]) if len(sys.argv) > 2 else datetime.now(timezone.utc)
fin = tranche1.debut_trimestre(maintenant, 0)
equipe = demo.equipes_de(demo.charger_organisation())[9]
print(sum(1 for t in demo.construire(maintenant) if t["equipe"] == equipe and t["type"] != "Epic" and t["cree"] < fin
          and (t["resolu"] is None or t["resolu"] >= fin)
          and [vers for d, _, vers in sorted(t["transitions"], key=lambda x: x[0]) if d < fin][-1:] in ([], ["To Do"])))
`;

test.beforeAll(() => {
  const r = spawnSync(process.execPath, [resolve(process.cwd(), "mothra/outils/graine.ts")], {
    env: { ...process.env, MOTHRA_E2E_URL: BASE },
    encoding: "utf8",
    input: "",
    timeout: 120000,
  });
  expect(r.status, "the seed program: " + r.stderr + r.stdout).toBe(0);
});

// Read only what is displayed: the loading state of the catalogue has left the screen (an instant read would see it).
async function attendreAffichage(page: Page, nom: string): Promise<void> {
  await expect(page.getByText(libelle("page.loading"), { exact: false }), nom + ": the screen finished loading").toHaveCount(0);
}

// masking-optional (spec "The demo path is walked end to end", "No mention of masking"): masking is off on the demo, so no screen holds a masked
// cell, and outside the settings screens none mentions masking.
async function verifierSansMasquage(page: Page, nom: string): Promise<void> {
  await expect(page.locator('[data-state="masked"], [data-etat="masked"], .cellule-masquee, .mesure-masquee, .fiche-part-masquee'), nom + ": no masked cell").toHaveCount(0);
  await expect(page.locator(".graphique text", { hasText: libelle("cellState.masked") }), nom + ": no masked label on a chart").toHaveCount(0);
  if (!page.url().includes("#/reglages")) expect(await page.locator("body").innerText(), nom + ": no mention of masking").not.toMatch(/\bmask(ed|ing)?\b/i);
}

// The counts from 1 to 4 shown as numbers on the screen: an item count next to a statistic (data-effectif) or a cell of the "Items" column.
function petitsComptes(page: Page): Promise<string[]> {
  return page.evaluate((colonne) => {
    const vus: string[] = [];
    for (const e of Array.from(document.querySelectorAll("[data-effectif]"))) if (/^[1-4]$/.test(e.getAttribute("data-effectif") ?? "")) vus.push((e.textContent ?? "").trim());
    for (const table of Array.from(document.querySelectorAll("table"))) {
      const rang = Array.from(table.querySelectorAll("thead th")).findIndex((th) => (th.textContent ?? "").trim() === colonne);
      if (rang < 0) continue;
      for (const ligne of Array.from(table.querySelectorAll("tbody tr"))) {
        const texte = (ligne.children[rang]?.textContent ?? "").trim();
        if (/^[1-4]$/.test(texte)) vus.push(texte);
      }
    }
    return vus;
  }, libelle("tableau.column.items"));
}

async function verifierEcran(page: Page, nom: string): Promise<void> {
  const synthetique = sansBalises(libelle("banner.synthetic")).trim();
  await expect(page.getByText(synthetique, { exact: false }), nom + ": exactly one synthetic banner").toHaveCount(1);
  await expect(page.locator('.banniere[data-jeu="real"]'), nom + ": no real banner").toHaveCount(0);
  await expect(page.getByText(libelle("banner.real"), { exact: true }), nom + ": no real banner text").toHaveCount(0);
  await attendreAffichage(page, nom);
  const corps = await page.locator("body").innerText();
  expect(corps, nom + ": no real_counts_not_shown state").not.toContain("real_counts_not_shown");
  await verifierSansMasquage(page, nom);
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
  await expect(page.locator('nav a[href="#/tableau"]'), "the dashboard entry is shown").toBeVisible();
  await expect(page.locator('nav a[href^="#/conviction/"]').first(), "the conviction entries are shown").toBeVisible();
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
  await expect(selecteur.locator('option:not([value=""])').first(), "dashboard: the teams are offered").toBeAttached();
  const equipes = await selecteur.locator("option").evaluateAll((os) => os.map((o) => (o as HTMLOptionElement).value).filter((v) => v !== ""));
  const comptes: string[] = [];
  expect(equipes.length, "the team filter offers teams").toBeGreaterThan(0);
  for (const equipe of equipes) {
    await page.goto(BASE + "/#/tableau?team=" + encodeURIComponent(equipe));
    await expect(page.locator('select[name="team"]')).toHaveValue(equipe);
    await verifierEcran(page, "dashboard " + equipe);
    comptes.push(...(await petitsComptes(page)));
    textes.push(await page.locator("body").innerText());
  }
  const tout = textes.join("\n");
  // Failure messages name the teams walked and what the path showed, so that a red run is readable (task 8.2).
  const etat = "teams walked: " + equipes.join(", ") + "; verdicts read in sheets: " + verdicts.join(", ");
  expect(tout, "at least one verdict over the path; " + etat).toMatch(new RegExp(["verdict.confirmed", "verdict.refuted", "verdict.not_settled"].map((k) => echapper(libelle(k))).join("|"), "i"));
  expect(comptes.length, "at least one count from 1 to 4 shown as a number over the path; " + etat).toBeGreaterThan(0);
  expect(tout, "at least one insufficient sample over the path; " + etat).toMatch(new RegExp(echapper(libelle("state.insufficient_sample")), "i"));
});

// Step of the WIP-age conviction (mothra-conviction-wip-age, task 7.2; spec "WIP-age conviction is a catalogue entry"): the demo seed publishes a sheet of the kind `wip_age`; its page is walked
// like the others: shown (never the empty state), its verdict badge, its method face, one synthetic banner, no real-data state, no accessibility violation. Added after the path above, which is not changed.
test("the demo path includes the WIP-age sheet: published by the seed, shown, verdict badge, method face, synthetic banner once, no axe violation", async ({ page }) => {
  test.setTimeout(60000);
  const lecture = await page.request.get(BASE + "/api/sheets?state=published");
  expect(lecture.status(), "the published sheets are readable").toBe(200);
  const age = ((await lecture.json()) as { sheets: Array<{ id: string; chart: string }> }).sheets.filter((f) => f.chart === "wip_age");
  expect(age.length, "the seed published a sheet of the kind wip_age").toBeGreaterThan(0);
  const adresse = "#/conviction/wip_age/" + age[0].id;
  await page.goto(BASE + "/" + adresse);
  await expect(page.locator("article.gabarit-fiche"), adresse + ": a sheet is shown").toBeVisible();
  await expect(page.getByText(sansBalises(libelle("conviction.empty")).trim(), { exact: false }), adresse + ": not the empty state").toHaveCount(0);
  await expect(page.locator("article.gabarit-fiche .badge[data-etat]").first(), adresse + ": the verdict element").toBeVisible();
  await verifierEcran(page, adresse);
  await page.getByRole("button", { name: libelle("fiche.method.show") }).click();
  await expect(page.getByRole("button", { name: libelle("fiche.method.hide") }), adresse + ": the method face opens").toHaveAttribute("aria-expanded", "true");
  await verifierEcran(page, adresse + " (method)");
});

// Slice 1 of mothra-conviction-wip-age (task 10.3; design "Demo"): the published wip_age sheet of the demo shows reading 2 with its atypical and dormant lines, a masked
// statistic and a verdict read on the data (not insufficient_data). Added after the steps above, which are not changed.
test("the demo WIP-age sheet shows reading 2: atypical and dormant lines, a masked statistic, a verdict other than insufficient_data; no axe violation", async ({ page }) => {
  test.setTimeout(60000);
  const lecture = await page.request.get(BASE + "/api/sheets?state=published");
  const age = ((await lecture.json()) as { sheets: Array<{ id: string; chart: string }> }).sheets.filter((f) => f.chart === "wip_age");
  expect(age.length, "the seed published a sheet of the kind wip_age").toBeGreaterThan(0);
  const adresse = "#/conviction/wip_age/" + age[0].id;
  await page.goto(BASE + "/" + adresse);
  const fiche = page.locator("article.gabarit-fiche");
  await expect(fiche, adresse + ": a sheet is shown").toBeVisible();
  await expect(fiche.locator(".badge[data-etat]").first(), adresse + ": verdict").toHaveAttribute("data-etat", /^(inconclusive|contradicted)$/);
  const texte = await fiche.innerText();
  for (const attendu of ["age of the work in progress at each month end", "older than the P85 cycle time", "dormant items shown apart", "statistic on too few items"]) {
    expect(texte, adresse + ": " + attendu).toContain(attendu);
  }
  await verifierEcran(page, adresse + " (reading 2)");
});

// Slice 0 of mothra-conviction-hypothesis-criterion (task 3.3; row E of "Tests"; scenario "Demo walk"), written before the code: the step of the walk that
// opens the hypothesis 1 conviction page of the demo and reads the block "Hypothesis tested". Added after the walk above, which is untouched. Texts are read
// from the front catalogue; a rule is found by the text of its catalogue key before its first placeholder, never by a copied wording. Assumptions of the
// tester, to confirm and never to weaken: the block is a section whose heading is conviction.hypothesis.title; the mark of the rule met is the text of
// conviction.criterion.met placed after the rule it marks and before the next one; the mention of a threshold modified after reading on the method face
// is the text of fiche.thresholdModifiedLine before its first colon. The demo adds no data (design H-9): the seed already holds the thresholds.
const avant = (cle: string, coupe: string) => libelle(cle).split(coupe)[0].trim();

test("the hypothesis 1 conviction page of the demo shows the block Hypothesis tested: counter-hypothesis, three rules with values, criterion date, the rule met by the verdict, no team, key or person; no axe violation", async ({ page }) => {
  test.setTimeout(120000);
  await page.goto(BASE + "/#/tableau");
  const selecteur = page.locator('select[name="team"]');
  await expect(selecteur).toBeVisible();
  await attendreAffichage(page, "dashboard");
  await expect(selecteur.locator('option:not([value=""])').first(), "dashboard: the teams are offered").toBeAttached();
  const nomsEquipes = (await selecteur.locator("option").allInnerTexts()).map((t) => t.trim()).filter((t) => t !== "" && t.length > 2);

  const lecture = await page.request.get(BASE + "/api/sheets?state=published");
  expect(lecture.status(), "the published sheets are readable").toBe(200);
  const publiees = ((await lecture.json()) as { sheets: Array<{ id: string; chart: string }> }).sheets;
  const h1 = publiees.filter((f) => f.chart === "lead_cycle_h1");
  expect(h1.length, "the demo holds a published hypothesis 1 sheet").toBeGreaterThan(0);

  const adresse = "#/conviction/lead_cycle_h1/" + h1[0].id;
  await page.goto(BASE + "/" + adresse);
  await expect(page.locator("article.gabarit-fiche"), adresse + ": a sheet is shown").toBeVisible();
  await expect(page.locator("article.gabarit-fiche .badge[data-etat]").first(), adresse + ": the verdict element").toBeVisible();
  const verdict = (await page.locator("article.gabarit-fiche .badge[data-etat]").first().getAttribute("data-etat")) ?? "";

  const titre = libelle("conviction.hypothesis.title");
  const bloc = page.locator("section", { has: page.getByRole("heading", { name: titre, exact: true }) }).first();
  await expect(bloc, adresse + ": the block " + titre).toBeVisible();
  await attendreAffichage(page, adresse);
  const t = await bloc.innerText();

  // The counter-hypothesis and the three rules, with a value each.
  expect(t, "the counter-hypothesis").toContain(libelle("conviction.counterHypothesis.lead_cycle_h1"));
  const ancres = (["holds", "fails", "sample"] as const).map((r) => avant("conviction.criterion.lead_cycle_h1." + r, "{"));
  const places = ancres.map((a) => t.indexOf(a));
  expect(places.every((p) => p >= 0), "the three rules are shown: " + ancres.join(" | ")).toBe(true);
  expect([...places].sort((a, b) => a - b), "in the order holds, fails, sample").toEqual(places);
  expect(t, "a ratio value in the rules").toMatch(/\d(\.\d+)?×/);
  // The criterion date.
  expect(t, "the criterion date").toContain(avant("conviction.criterion.title", "{"));
  expect(t, "a date follows it").toMatch(/\b20\d\d\b/);

  // Exactly the rule the closed table gives for the verdict badge of the same page is marked as met.
  const met = libelle("conviction.criterion.met");
  const attendue = verdict === "confirmed" ? 0 : verdict === "refuted" ? 1 : -1;
  const n = t.split(met).length - 1;
  expect(n, "verdict " + verdict + ": the mark appears once for a confirmed or refuted verdict, else never").toBe(attendue === -1 ? 0 : 1);
  if (attendue !== -1) {
    const place = t.indexOf(met);
    expect(place, "the mark follows its rule").toBeGreaterThan(places[attendue]);
    if (attendue + 1 < places.length) expect(place, "the mark comes before the next rule").toBeLessThan(places[attendue + 1]);
  }

  // No team, no ticket key, no person.
  // Audit R-912: the names are read as an Agile Lead, so that the check below never rests on a filter that shows none.
  const tableau = await page.request.get(BASE + "/api/dashboards/lead_cycle", { headers: { "x-mothra-user": "lead-a" } });
  const vraisNoms = ((await tableau.json()) as { teams: Array<{ team?: string }> }).teams.flatMap((s) => s.team ?? []);
  expect(vraisNoms.length, "an Agile Lead gets the team names (the pass sets MOTHRA_SHOW_TEAM_NAMES)").toBeGreaterThan(0);
  for (const nom of vraisNoms) expect(t, "no team name in the block: " + nom).not.toContain(nom);
  for (const nom of nomsEquipes) expect(t, "no team name in the block: " + nom).not.toContain(nom);
  expect(t, "no ticket key in the block").not.toMatch(/\b[A-Z][A-Z0-9]+-\d+\b/);

  await verifierEcran(page, adresse + " (hypothesis block)");

  // The mention after the reading is shown exactly when the method face shows the mention of a threshold modified after reading.
  const mention = libelle("conviction.criterion.setAfterReading");
  const dansLeBloc = t.includes(mention);
  await page.getByRole("button", { name: libelle("fiche.method.show") }).click();
  await expect(page.getByRole("button", { name: libelle("fiche.method.hide") })).toHaveAttribute("aria-expanded", "true");
  await attendreAffichage(page, adresse + " (method)");
  const methode = await page.locator("article.gabarit-fiche").innerText();
  // R-1109: either mention, on the thresholds named by the three rules of the criterion only (CONVICTION_CRITERIA, lead_cycle_h1).
  const annonces = [avant("fiche.thresholdModifiedLine", ":"), avant("fiche.thresholdFirstSetAfterReadingLine", ",")];
  let annonce = false;
  for (const code of ["h1_upper", "h1_lower", "sample_median_min_items", "sample_p85_min_items"]) {
    const lignes = page.locator("article.gabarit-fiche tr").filter({ hasText: libelle("fiche.threshold." + code) });
    await expect(lignes, "the method face lists the threshold " + code).not.toHaveCount(0);
    const texteLignes = (await lignes.allInnerTexts()).join("\n");
    annonce ||= annonces.some((a) => texteLignes.includes(a));
  }
  expect(methode, "the method face is read").toContain(libelle("fiche.threshold.h1_upper"));
  expect(dansLeBloc, "the mention " + mention + " is in the block exactly when a threshold of the criterion shows a mention on the method face").toBe(annonce);
});

// Task 6.2 of mothra-reach-by-release (spec "The demo walks the reach page", design "Demo"; WCAG 2.2 AA on the touched screen): the step is added after the path above, which stays untouched.
// The organiser (lead-a) opens "Reach by release" of the demo product: the three-level help, the small counts shown, the undeclared release, the trend line and the limits; declares the undeclared release and
// sees it change state. The page is never empty. Assumptions of the tester, to confirm and never to weaken: the menu entry is a link named by `reach.menu` (hash route #/reach); the product choice is a
// select labelled by `reach.product.label` (the demo product is its only option, selected); the table of releases is a table named by `reach.table.caption`; with masking off no cell shows the text of
// `reach.cell.under_threshold`; the trend is a figure or image named by `reach.trend.title`; the declaration form has a select labelled `reach.declare.release`, a number field per level labelled by the
// level label, a button named `reach.declare.submit` and a status announcing `reach.declare.done`; the seed program (mothra/outils/graine.ts) plants the four releases of the design in the product.
async function identifier(page: Page, identifiant: string): Promise<void> {
  await page.getByLabel(libelle("app.identity.label"), { exact: true }).fill(identifiant);
  await page.getByRole("button", { name: libelle("app.identity.save"), exact: true }).click();
  await expect(page.getByRole("status").filter({ hasText: libelle("app.identity.saved") })).toBeVisible();
}

test("the reach page is walked: level help, small counts shown, undeclared release, trend line and limits; one declaration; WCAG 2.2 AA", async ({ page }) => {
  test.setTimeout(120000);
  expect((await page.goto(BASE + "/#/"))?.status()).toBe(200);
  await identifier(page, "lead-a");
  await page.getByRole("link", { name: libelle("reach.menu"), exact: true }).click();
  await expect(page.getByRole("heading", { level: 1, name: libelle("reach.title") })).toBeVisible();
  await expect(page.getByRole("heading", { level: 1 })).toHaveCount(1);

  // The three-level help: label, definition and generic example of each level.
  for (const niveau of ["solution", "need", "outcome"]) {
    for (const partie of ["label", "definition", "example"]) await expect(page.getByText(libelle("reach.level." + niveau + "." + partie), { exact: false }).first(), niveau + " " + partie).toBeVisible();
  }
  // The earlier walks leave other products and the page opens on the first one: the demo product is chosen explicitly (the spec sets no default).
  const produitDemo = (JSON.parse(readFileSync(resolve(process.cwd(), "tests/mothra_donnees/demo_organisation.json"), "utf8")) as { produit: string }).produit;
  await page.getByRole("combobox", { name: libelle("reach.product.label") }).selectOption({ label: produitDemo });
  // The demo product: four releases, one undeclared, every declared count shown (the second release declares 2), never an empty table.
  const tableau = page.getByRole("table", { name: libelle("reach.table.caption") });
  await expect(tableau).toBeVisible();
  await attendreAffichage(page, "reach");
  await expect(tableau.locator("tbody tr").first(), "the releases are shown").toBeVisible();
  expect(await tableau.locator("tbody tr").count(), "four releases of the demo product").toBe(4);
  await expect(tableau.getByText(libelle("reach.state.not_declared"), { exact: false })).toHaveCount(1);
  await expect(tableau.getByText(libelle("reach.cell.under_threshold"), { exact: false }), "no masked cell while masking is off").toHaveCount(0);
  // The cell holds the count and its share in a span, joined with no space in its text: count 2 of 14 (outcome of the second release), share 14 %.
  await expect(tableau.locator("tbody td.cellule-valeur").filter({ hasText: /^2\s*14\s*%$/ }), "the declared count of 2 is shown").toHaveCount(1);
  await verifierSansMasquage(page, "reach");
  await expect(page.getByRole("img", { name: libelle("reach.trend.title") }).or(page.getByRole("figure", { name: libelle("reach.trend.title") })), "the trend line from three releases").toBeVisible();
  // The limits and the reading criterion, as text.
  for (const limite of ["declared_not_measured", "indirect_indicator", "coverage_unknown", "competing_explanations"]) await expect(page.getByText(libelle("reach.limit." + limite), { exact: false }).first(), limite).toBeVisible();
  for (const x of ["product_mix", "epic_size", "season", "declarer_change"]) await expect(page.getByText(libelle("reach.explanation." + x), { exact: false }).first(), x).toBeVisible();
  await expect(page.getByText(libelle("reach.criterion"), { exact: false })).toBeVisible();
  // No ranking: nothing on the page orders or grades teams or people.
  await attendreAffichage(page, "reach");
  const corps = await page.locator("body").innerText();
  expect(corps).not.toMatch(/\b(?:ranking|leaderboard|best team|worst team)\b/i);
  expect(corps, "no estimate on the page").not.toMatch(/~\s*\d|<\s*5\b|≈/);

  // WCAG 2.2 AA: axe, one h1, a language, accessible names on the fields, keyboard path with a visible focus, targets of at least 24 by 24 px (2.5.8), reflow at 320 px (1.4.10).
  const axe = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze();
  expect(axe.violations.map((v) => v.id), "accessibility violations").toEqual([]);
  expect(await page.locator("html").getAttribute("lang")).toMatch(/^(?:en|fr)/);
  await expect(page.getByRole("button", { name: libelle("reach.declare.submit"), exact: true }), "the declaration form is shown").toBeVisible();
  for (const champ of await page.locator("form input, form select, form button").all()) {
    const nom = (await champ.getAttribute("aria-label")) ?? (await champ.evaluate((e) => (e as HTMLInputElement).labels?.[0]?.textContent ?? e.textContent ?? ""));
    expect((nom ?? "").trim(), "a form control without an accessible name").not.toBe("");
    const boite = await champ.boundingBox();
    if (boite !== null) expect(boite.width >= 24 && boite.height >= 24, "target size 2.5.8").toBe(true);
  }
  await page.keyboard.press("Tab");
  const focus = await page.evaluate(() => { const a = document.activeElement as HTMLElement | null; return a === null ? "" : getComputedStyle(a).outlineStyle + "|" + getComputedStyle(a).outlineWidth + "|" + getComputedStyle(a).boxShadow; });
  expect(focus, "a visible focus indicator").not.toMatch(/^none\|0px\|none$/);
  await page.setViewportSize({ width: 320, height: 800 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1), "reflow at 320 px without horizontal scroll of the page").toBe(true);
  await page.setViewportSize({ width: 1280, height: 800 });

  // One declaration: the undeclared release becomes declared; the form never shows the stored counts.
  await page.getByLabel(libelle("reach.declare.release")).selectOption({ index: 0 });
  await page.getByLabel(libelle("reach.level.solution.label"), { exact: true }).fill("6");
  await page.getByLabel(libelle("reach.level.need.label"), { exact: true }).fill("7");
  await page.getByLabel(libelle("reach.level.outcome.label"), { exact: true }).fill("9");
  await page.getByRole("button", { name: libelle("reach.declare.submit"), exact: true }).click();
  await expect(page.getByRole("status").filter({ hasText: libelle("reach.declare.done") })).toBeVisible();
  await expect(tableau.getByText(libelle("reach.state.not_declared"), { exact: false }), "the release shows as declared").toHaveCount(0);
  await expect(page.getByLabel(libelle("reach.level.solution.label"), { exact: true }), "stored counts are never shown back").toHaveValue("");
  const apres = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze();
  expect(apres.violations.map((v) => v.id), "accessibility violations after the declaration").toEqual([]);
});

test("the reach page is not offered to another role: a management account sees no menu entry and the route shows no table", async ({ page }) => {
  expect((await page.goto(BASE + "/#/"))?.status()).toBe(200);
  await identifier(page, "manager-a");
  await expect(page.getByRole("link", { name: libelle("reach.menu"), exact: true })).toHaveCount(0);
  await page.goto(BASE + "/#/reach");
  await expect(page.getByRole("table", { name: libelle("reach.table.caption") })).toHaveCount(0);
});

// Slice 2 (mothra-slice-2, task 32.1; spec "The demo walks slice 2"), written before the code and added after the walk above, which stays untouched. Hypotheses of the tester: the
// demo accounts lead-a and lead-b are two Agile Leads; the labels of design D9 are read on screen in English; the seed holds the witness teams. The "to review" box and the
// sheet older than its tickets are proved by the server and front tests (spec, scenario "Sheets of a past quarter outside the walk", H-23).
test("slice 2 of the demo: backlog panel, a hypothesis 2 sheet published, contested and corrected", async ({ page }) => {
  test.setTimeout(180000);
  const a = { "x-mothra-user": "lead-a" };
  const b = { "x-mothra-user": "lead-b" };
  await page.goto(BASE + "/#/tableau");
  const selector = page.locator('select[name="team"]');
  await expect(selector).toBeVisible();
  const teams = await selector.locator("option").evaluateAll((os) => os.map((o) => (o as HTMLOptionElement).value).filter((v) => v !== ""));
  // Audit R-912: the team names are served to an Agile Lead only; the filter is read as one.
  await page.goto(BASE + "/#/");
  await identifier(page, "lead-a");
  await page.goto(BASE + "/#/tableau");
  await expect(page.getByRole("heading", { name: /Backlog size and age/ }), "the backlog panel").toBeVisible();
  // Masking is off on the demo (masking-optional): the smallest witness backlog of the demo dataset (2 dormant items, none over a year) is shown as numbers. The screen shows
  // one team at a time, so the witness is chosen in the filter: team of rank 9 in the organisation file (demo.py TEMOINS_BACKLOG). Its last closed quarter holds these 2 items:
  // the open items the dataset places relative to the load instant are past the commitment point, so they are not backlog. The count is derived from demo.py, never fixed.
  // Cells of its row: items, mean age, median age, over a year, share over a year.
  const organisation = JSON.parse(readFileSync(resolve(process.cwd(), "tests/mothra_donnees/demo_organisation.json"), "utf8")) as { value_streams: Array<{ equipes: string[] }> };
  const temoin = organisation.value_streams.flatMap((v) => v.equipes)[9];
  const derivation = spawnSync("python3", ["-I", "-c", COMPTE_TEMOIN, resolve(process.cwd(), "tests/mothra_donnees")], { encoding: "utf8", timeout: 30000 });
  expect(derivation.status, "the witness count derived from demo.py: " + derivation.stderr).toBe(0);
  const attendu = Number(derivation.stdout.trim());
  expect(attendu, "the witness backlog is a small non-zero count").toBeGreaterThanOrEqual(2);
  expect(attendu, "the witness backlog stays under 5").toBeLessThan(5);
  await selector.selectOption({ label: temoin });
  const petit = page.locator('section[data-panel="backlog_h2"] tbody tr')
    .filter({ has: page.locator("th", { hasText: temoin }) })
    .filter({ has: page.locator("td:nth-of-type(3)", { hasText: new RegExp("^" + attendu + "$") }) });
  await expect(petit, "one quarter of the witness backlog holds " + attendu + " items").toHaveCount(1);
  await expect(petit.locator("td.cellule-valeur"), "the witness backlog of " + attendu + " items, unmasked").toHaveText([String(attendu), /^\d+(\.\d)?$/, /^\d+(\.\d)?$/, "0", "0"]);
  await verifierEcran(page, "backlog panel, witness team");

  // A witness team whose draft can be made: the first team the server accepts.
  let id = "";
  for (const team of teams) {
    const created = await page.request.post(BASE + "/api/sheets", { headers: a, data: { chart: "backlog_h2", scope: team.startsWith("team.") ? team : "team." + team, dataDate: new Date().toISOString().slice(0, 10), managementQuestion: "predictability", effect: { text: "Demo effect.", lang: "en" }, cause: { text: "Demo cause.", lang: "en" } } });
    if (created.status() === 200) { id = ((await created.json()) as { id: string }).id; break; }
  }
  expect(id, "a backlog_h2 sheet is drafted").not.toBe("");
  expect((await page.request.post(BASE + "/api/sheets/" + id + "/review", { headers: b, data: { managementQuestion: "predictability", effect: { text: "Demo effect.", lang: "en" }, cause: { text: "Demo cause.", lang: "en" } } })).status()).toBe(200);
  expect((await page.request.post(BASE + "/api/sheets/" + id + "/publish", { headers: a })).status()).toBe(200);
  const contested = await page.request.post(BASE + "/api/sheets/" + id + "/versions/1/contests", { headers: b, data: { reason: "data_error", text: "Demo contest." } });
  expect(contested.status()).toBe(201);
  const correction = await page.request.post(BASE + "/api/sheets/" + id + "/corrections", { headers: a });
  expect(correction.status()).toBe(201);
  const next = ((await correction.json()) as { id?: string }).id ?? id;
  expect((await page.request.post(BASE + "/api/sheets/" + next + "/review", { headers: b, data: { managementQuestion: "predictability", effect: { text: "Demo effect.", lang: "en" }, cause: { text: "Demo cause.", lang: "en" } } })).status()).toBe(200);
  expect((await page.request.post(BASE + "/api/sheets/" + next + "/publish", { headers: a })).status()).toBe(200);
  await page.goto(BASE + "/#/conviction/backlog_h2/" + id);
  await expect(page.locator("body"), "version 1 is replaced").toContainText(/replaced/i);
  await verifierEcran(page, "contested and corrected sheet");

});

// Slice 1 of mothra-conviction-wip-cycle-time (task 6.2; row E of "Tests"; scenario "Demo walk of the WIP-cycle-time conviction"), written before the seed and the
// data: the published wip_cycle_time sheet of the product. Added after the steps above, which are not changed. The verdict `contradicted` is read on the demo
// profile alone (mothra/server/test/db/demo-wip-cycle-time.test.ts): this run loads the witness dataset too, where the verdict differs (review of R-828, P1).
test("the demo WIP-cycle-time sheet: pairs with their counts of finished items, a pair without a value counted apart, six explanations not measurable, no team or key; no axe violation", async ({ page }) => {
  test.setTimeout(60000);
  const lecture = await page.request.get(BASE + "/api/sheets?state=published");
  expect(lecture.status(), "the published sheets are readable").toBe(200);
  const fiches = ((await lecture.json()) as { sheets: Array<{ id: string; chart: string }> }).sheets.filter((f) => f.chart === "wip_cycle_time");
  expect(fiches.length, "the seed published a sheet of the kind wip_cycle_time").toBeGreaterThan(0);
  const adresse = "#/conviction/wip_cycle_time/" + fiches[0].id;
  await page.goto(BASE + "/" + adresse);
  const fiche = page.locator("article.gabarit-fiche");
  await expect(fiche, adresse + ": a sheet is shown").toBeVisible();
  await expect(fiche.locator(".badge[data-etat]").first(), adresse + ": the verdict element").toBeVisible();
  await verifierEcran(page, adresse);

  // The month ends, with the count of finished items beside each median.
  const tableau = fiche.locator('table[data-lecture="wip_cycle_time_pairs"]');
  const entetes = (await tableau.locator("thead th").allInnerTexts()).map((t) => t.trim().toLowerCase());
  const colonne = (cle: string) => entetes.indexOf(libelle(cle).toLowerCase());
  const [effectif, mediane] = [colonne("fiche.wip_cycle.col.finished"), colonne("fiche.wip_cycle.col.median")];
  expect(effectif, "the column of the finished items").toBeGreaterThan(0);
  expect(mediane, "the column of the median").toBeGreaterThan(0);
  const lignes = await tableau.locator("tbody tr").evaluateAll((trs) => trs.map((tr) => Array.from(tr.children).map((c) => (c.textContent ?? "").trim())));
  const avecMediane = lignes.filter((l) => /^\d/.test(l[mediane]));
  expect(avecMediane.length, "at least eight months with a median").toBeGreaterThanOrEqual(8);
  for (const l of avecMediane) expect(l[effectif], l[0] + ": the count of finished items beside the median").toMatch(/^\d/);
  expect(await fiche.innerText(), "a pair without a value is counted apart").toMatch(new RegExp(echapper(libelle("fiche.wip_cycle.pairs_left_out").split("{")[0]) + "[1-9]"));

  await expect(fiche.locator("[data-explication]"), "six competing explanations").toHaveCount(6);
  await expect(fiche.locator('[data-explication][data-etat-explication="not_measurable"]'), "all not measurable").toHaveCount(6);

  const corps = await fiche.innerText();
  expect(corps, "no ticket key").not.toContain("SYN-");
  const organisation = JSON.parse(readFileSync(resolve(process.cwd(), "tests/mothra_donnees/demo_organisation.json"), "utf8")) as { value_streams: Array<{ equipes: string[] }> };
  for (const equipe of organisation.value_streams.flatMap((v) => v.equipes)) expect(corps, "no team: " + equipe).not.toContain(equipe);
  await page.getByRole("button", { name: libelle("fiche.method.show") }).click();
  await verifierEcran(page, adresse + " (method)");
});

// R-1048 (task of 25/12): the sheet of hypothesis 2 seeded on the large and old witness team (rank 6 of the organisation file, demo.py TEMOINS_BACKLOG: 36 recent and
// 24 old dormant items, thresholds 50 items and 25 %) says on the demonstration data that both upper thresholds are exceeded, and, since the explanation thresholds
// of R-1109, is "confirmed" (change mothra-public-demo-rebondine, task 3.2: the sheet of Notifications).
test("the demo backlog sheet of the large and old witness team says both upper thresholds are exceeded; no axe violation", async ({ page }) => {
  test.setTimeout(60000);
  const organisation = JSON.parse(readFileSync(resolve(process.cwd(), "tests/mothra_donnees/demo_organisation.json"), "utf8")) as { value_streams: Array<{ equipes: string[] }> };
  const temoin = organisation.value_streams.flatMap((v) => v.equipes)[6];
  // Audit R-912: the team names are served to an Agile Lead only; the filter is read as one.
  await page.goto(BASE + "/#/");
  await identifier(page, "lead-a");
  await page.goto(BASE + "/#/tableau");
  const option = page.locator('select[name="team"] option', { hasText: temoin });
  await expect(option, "the witness team is in the filter").toHaveCount(1);
  const valeur = (await option.getAttribute("value")) ?? "";
  const scope = valeur.startsWith("team.") ? valeur : "team." + valeur;
  const lecture = await page.request.get(BASE + "/api/sheets?state=published");
  expect(lecture.status(), "the published sheets are readable").toBe(200);
  const fiches = ((await lecture.json()) as { sheets: Array<{ id: string; chart: string; scope: string }> }).sheets.filter((f) => f.chart === "backlog_h2" && f.scope === scope);
  expect(fiches.length, "the seed published a backlog_h2 sheet for the witness team").toBeGreaterThan(0);
  const adresse = "#/conviction/backlog_h2/" + fiches[0].id;
  await page.goto(BASE + "/" + adresse);
  const fiche = page.locator("article.gabarit-fiche");
  await expect(fiche, adresse + ": a sheet is shown").toBeVisible();
  await expect(fiche.locator('[data-note="above_both_thresholds"]'), "both upper thresholds are exceeded").toHaveText(libelle("fiche.backlog.above_both_thresholds"));
  await expect(fiche.locator(".badge[data-etat]").first(), "the verdict of the sheet").toHaveAttribute("data-etat", "confirmed");
  await verifierEcran(page, adresse);
});

// R-814, end-of-slice review of slice 2, finding P1: accessibility of three states the demo data never draws. Added after the walk above, which is not changed.
// Two of them are simulated by intercepting the read, as in trois-trimestres.spec.ts: no route and no past date is opened in the application.
async function publishedSheets(page: Page): Promise<Array<{ id: string; chart: string }>> {
  const read = await page.request.get(BASE + "/api/sheets?state=published");
  expect(read.status(), "the published sheets are readable").toBe(200);
  return ((await read.json()) as { sheets: Array<{ id: string; chart: string }> }).sheets;
}

test("the home with its to-review box: one link per sheet, each leading to its sheet; no axe violation", async ({ page }) => {
  test.setTimeout(60000);
  const sheets = (await publishedSheets(page)).slice(0, 2);
  expect(sheets.length, "the demo holds two published sheets").toBe(2);
  await page.route("**/api/sheets/to-review", (route) => route.fulfill({ json: { sheets: sheets.map((s) => ({ id: s.id, code: "to_review" })) } }));
  await page.goto(BASE + "/#/");
  const box = page.locator("section.to-review");
  await expect(box, "the to-review box is drawn").toBeVisible();
  await expect(box.getByRole("link")).toHaveCount(2);
  await verifierEcran(page, "home with the to-review box");
  for (const [i, sheet] of sheets.entries()) {
    await page.goto(BASE + "/#/");
    await box.getByRole("link").nth(i).click();
    await expect(page, "link " + i).toHaveURL(new RegExp("#/fiche/" + echapper(sheet.id) + "$"));
    await attendreAffichage(page, "sheet " + sheet.id);
    await expect(page.getByRole("button", { name: libelle("fiche.method.show") }).first(), "the sheet is shown").toBeVisible();
  }
});

test("a sheet older than its tickets says that its fingerprint is kept; no axe violation", async ({ page }) => {
  test.setTimeout(60000);
  const sheet = (await publishedSheets(page)).find((s) => s.chart === "lead_cycle_h1");
  expect(sheet, "the demo holds a published hypothesis 1 sheet").toBeDefined();
  await page.route("**/api/sheets/" + sheet!.id, async (route) => {
    const origin = await route.fetch();
    await route.fulfill({ response: origin, json: { ...((await origin.json()) as object), fingerprintKept: true } });
  });
  const address = "#/conviction/lead_cycle_h1/" + sheet!.id;
  await page.goto(BASE + "/" + address);
  await expect(page.getByText(libelle("fiche.fingerprintKept"), { exact: true }), "the mention").toBeVisible();
  await verifierEcran(page, address + " (fingerprint kept)");
});

test("the screen of a contested sheet: contest list, form and buttons; no axe violation", async ({ page }) => {
  test.setTimeout(60000);
  const sheet = (await publishedSheets(page)).find((s) => s.chart === "backlog_h2");
  expect(sheet, "the demo holds a published backlog sheet").toBeDefined();
  const contests = BASE + "/api/sheets/" + sheet!.id;
  const headers = { "x-mothra-user": "lead-b" };
  const version = ((await (await page.request.get(contests)).json()) as { method: { version: number } }).method.version;
  const contested = await page.request.post(contests + "/versions/" + String(version) + "/contests", { headers, data: { reason: "data_error", text: "Demo contest for the screen." } });
  expect(contested.status(), await contested.text()).toBe(201);
  await page.goto(BASE + "/#/fiche/" + sheet!.id);
  const section = page.locator("section.fiche-contests");
  await expect(section, "the contest section").toBeVisible();
  await expect(section.locator("li").filter({ hasText: "Demo contest for the screen." })).toHaveCount(1);
  await expect(section.getByRole("button", { name: libelle("fiche.contest.submit") })).toBeVisible();
  await expect(section.getByRole("button", { name: libelle("fiche.contest.withdraw") }).first()).toBeVisible();
  await expect(section.getByRole("button", { name: libelle("fiche.contest.correct") })).toBeVisible();
  await verifierEcran(page, "contested sheet");
});

// R-814, finding P2 of the same review: the contest and the correction are made on the screen, and a refusal of the server is shown with its text.
// lead-b contests, lead-a is refused the withdrawal of another one's contest, then creates the correction (a draft: no published sheet changes).
test("contest and correction on the screen: the refusal of a withdrawal is told, then the correction draft is created", async ({ page }) => {
  test.setTimeout(90000);
  const sheet = (await publishedSheets(page)).find((s) => s.chart === "backlog_h2");
  expect(sheet, "the demo holds a published backlog sheet").toBeDefined();
  const address = BASE + "/#/fiche/" + sheet!.id;
  const section = page.locator("section.fiche-contests");
  const said = "Contest made on the screen.";
  await page.goto(address);
  await identifier(page, "lead-b");
  await section.locator('select[name="reason"]').selectOption("method_error");
  await section.locator('textarea[name="text"]').fill(said);
  await section.getByRole("button", { name: libelle("fiche.contest.submit") }).click();
  const line = section.locator("li").filter({ hasText: said });
  await expect(line, "the contest is listed").toHaveCount(1);

  await identifier(page, "lead-a");
  await line.getByRole("button", { name: libelle("fiche.contest.withdraw") }).click();
  await expect(section.getByRole("alert"), "the refusal").toHaveText(libelle("fiche.contest.error.NOT_CONTESTER"));
  await verifierEcran(page, "refused withdrawal");

  const drafts = async () => ((await (await page.request.get(BASE + "/api/sheets?state=draft")).json()) as { sheets: Array<{ id: string }> }).sheets.map((s) => s.id);
  const before = await drafts();
  await section.getByRole("button", { name: libelle("fiche.contest.correct") }).click();
  await expect.poll(async () => (await drafts()).length, { message: "one correction draft more" }).toBe(before.length + 1);
  const created = (await drafts()).filter((id) => !before.includes(id));
  expect(created, "one new draft").toHaveLength(1);
  expect(created[0]).not.toBe(sheet!.id);
  await expect(page, "the screen of the correction draft").toHaveURL(BASE + "/#/fiche/" + created[0]);
  await expect(page.locator('[data-etat-fiche="draft"]'), "a draft sheet is shown").toBeVisible();
  await expect(page.getByRole("alert"), "no refusal on the screen").toHaveCount(0);
});

// R-1112 (task 4.1 of mothra-conviction-published-sheets, scenario "Two teams"), added after the walk above, which is not changed: from the link of a
// conviction page to the list of its published sheets, then from a line of the list to the sheet.
test("the published sheets of a conviction: the link of its page, the list, then one sheet; no axe violation", async ({ page }) => {
  test.setTimeout(60000);
  const published = (await publishedSheets(page)).filter((s) => s.chart === "lead_cycle_h1");
  expect(published.length, "the demo holds a published hypothesis 1 sheet").toBeGreaterThan(0);
  await page.goto(BASE + "/#/conviction/lead_cycle_h1");
  await page.getByRole("link", { name: libelle("sheets.published.link"), exact: true }).click();
  await expect(page).toHaveURL(BASE + "/#/conviction-sheets/lead_cycle_h1");
  await expect(page.getByRole("heading", { level: 1, name: libelle("sheets.published.title") })).toBeVisible();
  const lines = page.locator('section.page a[href^="#/fiche/"]');
  await expect(lines.first(), "the list holds a sheet").toBeVisible();
  await verifierEcran(page, "published sheets of lead_cycle_h1");
  const target = (await lines.first().getAttribute("href")) ?? "";
  await lines.first().click();
  await expect(page).toHaveURL(BASE + "/" + target);
  await attendreAffichage(page, target);
  await expect(page.getByRole("button", { name: libelle("fiche.method.show") }).first(), "the sheet is shown").toBeVisible();
  await verifierEcran(page, target);
});

// R-835, task 4.2 of mothra-public-demo-rebondine (design D7; scenarios "Story walked", "Masking shown then removed", "Insufficient sample explained"), written
// before the code by the tester agent, not run. Added after the steps above, which are not changed. Teams are read from the organisation file, by rank (design D1);
// texts from the front catalogue.
function equipeDuRang(rang: number): string {
  const organisation = JSON.parse(readFileSync(resolve(process.cwd(), "tests/mothra_donnees/demo_organisation.json"), "utf8")) as { value_streams: Array<{ equipes: string[] }> };
  return organisation.value_streams.flatMap((v) => v.equipes)[rang];
}

async function ouvrirTableauDe(page: Page, rang: number): Promise<string> {
  const nom = equipeDuRang(rang);
  // Audit R-912: the team names are served to an Agile Lead only; the filter is read as one.
  await page.goto(BASE + "/#/");
  await identifier(page, "lead-a");
  await page.goto(BASE + "/#/tableau");
  const option = page.locator('select[name="team"] option', { hasText: nom });
  await expect(option, nom + ": in the team filter").toHaveCount(1);
  const valeur = (await option.getAttribute("value")) ?? "";
  await page.goto(BASE + "/#/tableau?team=" + encodeURIComponent(valeur));
  await expect(page.locator('select[name="team"]')).toHaveValue(valeur);
  await attendreAffichage(page, nom);
  return valeur;
}

// The rows of the lead time table, the three closed quarters from the oldest (the grouped row « Last three quarters » left out): quarter, lead time, cycle time, items.
async function trimestres(page: Page): Promise<string[][]> {
  const table = page.locator("table.tableau", { has: page.locator("thead th", { hasText: libelle("tableau.column.cycle") }) }).first();
  await expect(table.locator("tbody tr").first(), "the lead time table holds rows").toBeVisible();
  const lignes = await table.locator("tbody tr").evaluateAll((trs) => trs.map((tr) => Array.from(tr.children).map((c) => (c.textContent ?? "").trim())));
  const closes = lignes.filter((l) => l[0] !== libelle("tableau.quarter.lastThreeQuarters"));
  expect(closes.length, "the three closed quarters").toBe(3);
  return closes;
}

async function fichePubliee(page: Page, chart: string, scope: string): Promise<string> {
  const trouvee = (await publishedSheets(page) as Array<{ id: string; chart: string; scope?: string }>).find((s) => s.chart === chart && (scope === "" || s.scope === scope));
  expect(trouvee, "a published sheet " + chart + " " + scope).toBeDefined();
  return "#/conviction/" + chart + "/" + trouvee!.id;
}

async function ouvrirFiche(page: Page, adresse: string): Promise<void> {
  await page.goto(BASE + "/" + adresse);
  await expect(page.locator("article.gabarit-fiche"), adresse + ": a sheet is shown").toBeVisible();
  await attendreAffichage(page, adresse);
}

const porteeEquipe = (valeur: string) => (valeur.startsWith("team.") ? valeur : "team." + valeur);

test("the story of the demo: blocked share, created against done, falling cycle time, the refuted then the confirmed sheet, the conclusion that names no team", async ({ page }) => {
  test.setTimeout(180000);
  // Contact: 8 of 20 done items blocked, in each closed quarter (design D3).
  await ouvrirTableauDe(page, 0);
  const bloques = page.locator('section[data-panel="blocked-share"] tbody tr');
  await expect(bloques, "Contact: three closed quarters in the blocked share").toHaveCount(3);
  for (let i = 0; i < 3; i++) await expect(bloques.nth(i).locator("td").last(), "Contact: share blocked, quarter " + i).toHaveText(libelle("tableau.panel.shareFormat").replace("{share}", "40"));
  await verifierEcran(page, "story: Contact");

  // Mobile: more created than done, in each closed quarter (design D4).
  await ouvrirTableauDe(page, 11);
  const flux = page.locator('section[data-panel="stories-inout"] tbody tr:not(.tableau-total)');
  await expect(flux, "Mobile: three closed quarters in created against done").toHaveCount(3);
  for (const l of await flux.evaluateAll((trs) => trs.map((tr) => Array.from(tr.children).map((c) => (c.textContent ?? "").trim())))) {
    expect(Number(l[1]), "Mobile " + l[0] + ": created more than done").toBeGreaterThan(Number(l[2]));
  }
  await verifierEcran(page, "story: Mobile");

  // Motivation: the median cycle time falls, 16, 8 then 3 days (design D2).
  await ouvrirTableauDe(page, 7);
  expect((await trimestres(page)).map((l) => /^\d+/.exec(l[2])?.[0]), "Motivation: median cycle time by quarter").toEqual(["16", "8", "3"]);
  await verifierEcran(page, "story: Motivation");

  // The sheet of Agenda, refuted, then the one of Catalogue, confirmed (its piece of R-1109 is on main).
  for (const [rang, etat] of [[1, "refuted"], [4, "confirmed"]] as const) {
    const scope = porteeEquipe(await ouvrirTableauDe(page, rang));
    const adresse = await fichePubliee(page, "lead_cycle_h1", scope);
    await ouvrirFiche(page, adresse);
    await expect(page.locator("article.gabarit-fiche .badge[data-etat]").first(), adresse + ": verdict").toHaveAttribute("data-etat", etat);
    await verifierEcran(page, adresse);
  }

  // The conclusion of the WIP-age sheet, at its head, naming no team (spec "A product sheet opens on its written conclusion").
  const adresse = await fichePubliee(page, "wip_age", "");
  await ouvrirFiche(page, adresse);
  const conclusion = page.locator('article.gabarit-fiche [data-block="conclusion"]');
  await expect(conclusion, adresse + ": the conclusion").toContainText("This is not true at the scale of the product");
  await expect(conclusion.locator("a"), "the conclusion holds no link").toHaveCount(0);
  for (let rang = 0; rang < 13; rang++) await expect(conclusion, "the conclusion names no team").not.toContainText(equipeDuRang(rang));
  await verifierEcran(page, adresse);
});

// The administrator turns masking on then off on the demo (scenario "Masking shown then removed"): Catalogue, the middle closed quarter of 4 items. While it is on,
// the cell reads the masked label with no value; the setting is reset whatever the outcome of the step.
test("masking shown then removed: the quarter of 4 items of Catalogue reads 4, then masked with no value, then 4 again", async ({ page, request }) => {
  test.setTimeout(120000);
  const reglage = BASE + "/api/settings/small-numbers";
  const admin = { "x-mothra-user": "admin-a" };
  const milieu = async () => {
    await ouvrirTableauDe(page, 4);
    return (await trimestres(page))[1];
  };
  const basculer = async (actif: boolean) => {
    await page.goto(BASE + "/#/");
    await identifier(page, "admin-a");
    await page.goto(BASE + "/#/reglages/petits-nombres");
    const case_ = page.getByRole("checkbox", { name: libelle("admin.smallNumbers.enable"), exact: true });
    if (actif) {
      await expect(case_, "masking is off when the demo opens").not.toBeChecked();
      await case_.check();
      await page.getByLabel(libelle("admin.smallNumbers.threshold"), { exact: true }).fill("5");
    } else {
      await case_.uncheck();
    }
    await page.locator("form").filter({ has: case_ }).locator('button[type="submit"]').click();
    await expect(page.getByRole("status").filter({ hasText: libelle("admin.smallNumbers.saved") })).toBeVisible();
  };

  expect((await milieu())[3], "before: 4 items").toBe("4");
  try {
    await basculer(true);
    const masque = await milieu();
    expect(masque[3], "masking on: the items cell").toBe(libelle("cellState.masked"));
    for (const i of [1, 2]) expect(masque[i], "masking on: no value in the column " + i + " of the masked quarter").not.toMatch(/\d/);
    const resultat = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze();
    expect(resultat.violations.map((v) => v.id), "masked dashboard: accessibility violations").toEqual([]);
    await basculer(false);
    expect((await milieu())[3], "after: 4 items again").toBe("4");
    await verifierEcran(page, "Catalogue after masking");
  } finally {
    const r = await request.put(reglage, { headers: admin, data: { enabled: false, threshold: 5 } });
    expect(r.status(), "the setting is reset").toBe(200);
  }
});

test("insufficient sample explained: the latest closed quarter of Capture, 5 items, reads the insufficient sample label", async ({ page }) => {
  test.setTimeout(60000);
  await ouvrirTableauDe(page, 5);
  const dernier = (await trimestres(page))[2];
  expect(dernier[3], "Capture: 5 items in the latest closed quarter").toBe("5");
  for (const i of [1, 2]) expect(dernier[i], "Capture: the column " + i + " reads the insufficient sample label").toContain(libelle("state.insufficient_sample"));
  await verifierEcran(page, "Capture dashboard");
});
