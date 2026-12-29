// R-814, task 28.3 of mothra-slice-2 (limits of D7: R-1106, R-1107), the check on the demo, beside the front test mothra/front/test/slice2-limits-front.test.ts.
// Specs (mothra-argument-sheets): "The screen shows no control for a contest or a correction it does not support" and "Work in progress sheets are neither reviewed
// nor published on screen": no button, link or field, active or disabled. Read in the main column: the identifier and the language sit in the navigation.
// Runs last (file name): it adds drafts and one corrected sheet to the throwaway database. Synthetic data only; texts read from the front catalogue.
// Replaces: nothing. Removal: with the lifting of the limits (R-1106, R-1107).
import { spawnSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import AxeBuilder from "../../mothra/node_modules/@axe-core/playwright";
import { expect, test } from "../../mothra/node_modules/@playwright/test";
import type { APIRequestContext, Page } from "../../mothra/node_modules/@playwright/test";

const BASE = process.env.MOTHRA_E2E_URL ?? "";
const AUTHOR = "author-synth";
const REVIEWER = "reviewer-synth";
const WIP_KINDS = ["wip_age", "wip_cycle_time"] as const;

function label(key: string): string {
  const text = (JSON.parse(readFileSync(resolve(process.cwd(), "mothra/front/src/i18n/en.json"), "utf8")) as Record<string, string>)[key];
  if (typeof text !== "string" || text.trim() === "") throw new Error("front catalogue: key absent or empty: " + key);
  return text;
}

// Copy of `identifiantEquipe` (mothra/contract/src/equipe.ts), not imported: this folder has no package of its own (see fiche-parcours.spec.ts).
function teamId(name: string): string {
  let h1 = 0xdeadbeef;
  let h2 = 0x41c6ce57;
  for (let i = 0; i < name.length; i += 1) {
    const c = name.charCodeAt(i);
    h1 = Math.imul(h1 ^ c, 2654435761);
    h2 = Math.imul(h2 ^ c, 1597334677);
  }
  h1 = Math.imul(h1 ^ (h1 >>> 16), 2246822507) ^ Math.imul(h2 ^ (h2 >>> 13), 3266489909);
  h2 = Math.imul(h2 ^ (h2 >>> 16), 2246822507) ^ Math.imul(h1 ^ (h1 >>> 13), 3266489909);
  const hex = (n: number) => (n >>> 0).toString(16).padStart(8, "0");
  return `${hex(h2)}${hex(h1)}`;
}

// The demo seed (idempotent): published sheets of both kinds of work in progress, with the thresholds.
test.beforeAll(() => {
  const r = spawnSync(process.execPath, [resolve(process.cwd(), "mothra/outils/graine.ts")], { env: { ...process.env, MOTHRA_E2E_URL: BASE }, encoding: "utf8", input: "", timeout: 120000 });
  expect(r.status, "the seed program: " + r.stderr + r.stdout).toBe(0);
});

async function post(request: APIRequestContext, path: string, user: string, data?: object): Promise<{ id: string }> {
  const answer = await request.post(BASE + path, { headers: { "x-mothra-user": user }, data });
  expect([200, 201], path + ": " + (await answer.text())).toContain(answer.status());
  return (await answer.json()) as { id: string };
}

async function identify(page: Page, user: string): Promise<void> {
  await page.getByLabel(label("app.identity.label"), { exact: true }).fill(user);
  await page.getByRole("button", { name: label("app.identity.save"), exact: true }).click();
  await expect(page.getByRole("status").filter({ hasText: label("app.identity.saved") })).toBeVisible();
}

async function noViolation(page: Page, name: string): Promise<void> {
  const result = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze();
  expect(result.violations.map((v) => v.id), name + ": accessibility violations").toEqual([]);
}

// The sheet is shown (never an empty page), and the only buttons and fields of the main column are those expected. `toHaveText` on the buttons
// counts the disabled ones too.
async function onlyControls(page: Page, address: string, buttons: string[]): Promise<void> {
  await page.goto(BASE + "/" + address);
  const main = page.locator("main");
  await expect(main.locator("article").first(), address + ": a sheet is shown").toBeVisible();
  await expect(main.locator("button, [role=button]"), address + ": the buttons").toHaveText(buttons.map(label));
  await expect(main.locator("form, input, textarea, select, [contenteditable=true]"), address + ": no field").toHaveCount(0);
  await expect(main.locator("section.fiche-contests"), address + ": no contest section").toHaveCount(0);
  for (const key of ["fiche.cycle.open", "fiche.cycle.contested"]) await expect(main.getByText(label(key), { exact: true }), address + ": " + key).toHaveCount(0);
}

test("published work in progress sheets of the demo: no control and no link to contest, withdraw or correct", async ({ page }) => {
  test.setTimeout(90000);
  const read = await page.request.get(BASE + "/api/sheets?state=published");
  expect(read.status()).toBe(200);
  const published = ((await read.json()) as { sheets: Array<{ id: string; chart: string }> }).sheets;
  await page.goto(BASE + "/#/");
  await identify(page, "lead-b");
  for (const kind of WIP_KINDS) {
    const sheet = published.find((s) => s.chart === kind);
    expect(sheet, "the demo holds a published sheet of kind " + kind).toBeDefined();
    for (const address of ["#/fiche/" + sheet!.id, "#/conviction/" + kind + "/" + sheet!.id]) {
      await onlyControls(page, address, ["fiche.method.show"]);
      await expect(page.locator('main a[href^="#/fiche/"]'), address + ": no link to the life cycle screen of a sheet").toHaveCount(0);
      await noViolation(page, address);
    }
  }
});

test("work in progress sheets not yet published: neither review nor publication on screen, draft then reviewed", async ({ page }) => {
  test.setTimeout(90000);
  await page.goto(BASE + "/#/");
  await identify(page, "lead-b");
  for (const kind of WIP_KINDS) {
    // A complete draft: without the management question, the effect and the cause, its review answers 422.
    const draft = { chart: kind, scope: "product", dataDate: new Date().toISOString().slice(0, 10), managementQuestion: "predictability", effect: { text: "Limits check effect: dates slip.", lang: "en" }, cause: { text: "Limits check cause: work piles up.", lang: "en" } };
    const { id } = await post(page.request, "/api/sheets", AUTHOR, draft);
    for (const state of ["draft", "reviewed"]) {
      if (state === "reviewed") await post(page.request, "/api/sheets/" + id + "/review", REVIEWER, { managementQuestion: draft.managementQuestion, effect: draft.effect, cause: draft.cause });
      for (const address of ["#/fiche/" + id, "#/conviction/" + kind + "/" + id]) {
        // A new load each time: the draft read before the review must not stay in memory.
        await page.goto("about:blank");
        await onlyControls(page, address, ["fiche.method.show"]);
        await expect(page.locator("main [data-etat-fiche]").first(), address + ": shown with its state").toHaveAttribute("data-etat-fiche", state);
        await expect(page.locator('main a[href^="#/fiche/"]'), address + " (" + state + "): no link to review or publish").toHaveCount(0);
      }
    }
  }
});

test("the draft of a correction shows the effect and the cause as plain text; a supported kind keeps its contest and correction controls", async ({ page }) => {
  test.setTimeout(120000);
  const organisation = JSON.parse(readFileSync(resolve(process.cwd(), "tests/mothra_donnees/demo_organisation.json"), "utf8")) as { value_streams: Array<{ equipes: string[] }> };
  const effect = "Limits check effect: dates slip.";
  const cause = "Limits check cause: backlog too old.";
  // The first team the server accepts for a backlog sheet.
  let id = "";
  for (const team of organisation.value_streams.flatMap((v) => v.equipes)) {
    const created = await page.request.post(BASE + "/api/sheets", { headers: { "x-mothra-user": AUTHOR }, data: { chart: "backlog_h2", scope: "team." + teamId(team), dataDate: new Date().toISOString().slice(0, 10), managementQuestion: "predictability", effect: { text: effect, lang: "en" }, cause: { text: cause, lang: "en" } } });
    if (created.status() === 200) { id = ((await created.json()) as { id: string }).id; break; }
  }
  expect(id, "a backlog_h2 sheet is drafted").not.toBe("");
  await post(page.request, "/api/sheets/" + id + "/review", REVIEWER, { managementQuestion: "predictability", effect: { text: effect, lang: "en" }, cause: { text: cause, lang: "en" } });
  await post(page.request, "/api/sheets/" + id + "/publish", AUTHOR);
  await post(page.request, "/api/sheets/" + id + "/versions/1/contests", "lead-b", { reason: "data_error", text: "Limits check contest." });

  // Without this, the absences above would pass on a screen that never offers any of these controls.
  await page.goto(BASE + "/#/fiche/" + id);
  await identify(page, "lead-b");
  const section = page.locator("section.fiche-contests");
  await expect(section.getByRole("button", { name: label("fiche.contest.submit") }), "the contest form of a supported kind").toBeVisible();
  await expect(section.getByRole("button", { name: label("fiche.contest.correct") }), "the correction of a contested sheet").toBeVisible();

  const correction = await post(page.request, "/api/sheets/" + id + "/corrections", AUTHOR);
  await identify(page, AUTHOR);
  const address = "#/fiche/" + correction.id;
  await onlyControls(page, address, ["fiche.method.show", "fiche.action.review"]);
  for (const text of [effect, cause]) await expect(page.locator("main").getByText(text).first(), address + ": shown as text").toBeVisible();
  await noViolation(page, address);
});
