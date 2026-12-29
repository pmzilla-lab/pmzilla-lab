// masking-optional D5: the key kept in sessionStorage under mothra.accessKey goes out in x-mothra-key on both ways to the network.
import assert from "node:assert/strict";
import { test } from "node:test";
import { createElement as h } from "react";

import { lireLeadCycleHttp } from "../src/api/http.ts";
import { lireVue } from "../src/api/vue.ts";
import { enTeteCle, retenirCle } from "../src/api/cleAcces.ts";
import { catalogues } from "../src/i18n/langue.ts";
import { rendre, texte } from "./rendu.ts";

const CLE = "k".repeat(43);

async function entetes(appel: (f: typeof fetch) => Promise<unknown>, cle: string | null): Promise<Record<string, string>> {
  const avant = Object.getOwnPropertyDescriptor(globalThis, "sessionStorage");
  Object.defineProperty(globalThis, "sessionStorage", { configurable: true, value: { getItem: (n: string) => (n === "mothra.accessKey" ? cle : null) } });
  let vus: Record<string, string> = {};
  try {
    const faux = (async (_url: string, options: RequestInit = {}) => {
      vus = (options.headers ?? {}) as Record<string, string>;
      return new Response(JSON.stringify({ error: "ACCESS_KEY_REQUIRED" }), { status: 401 });
    }) as unknown as typeof fetch;
    await assert.rejects(appel(faux), { code: "ACCESS_KEY_REQUIRED" });
  } finally {
    if (avant === undefined) delete (globalThis as { sessionStorage?: unknown }).sessionStorage;
    else Object.defineProperty(globalThis, "sessionStorage", avant);
  }
  return vus;
}

for (const [nom, appel] of [
  ["a view", (f: typeof fetch) => lireVue("v_team_status", f)],
  ["the dashboard", (f: typeof fetch) => lireLeadCycleHttp(f)],
] as const) {
  test(`${nom}: the header carries the key, and the refusal keeps its code`, async () => {
    assert.equal((await entetes(appel, CLE))["x-mothra-key"], CLE);
  });
  test(`${nom}: without a key, no header`, async () => {
    assert.equal("x-mothra-key" in (await entetes(appel, null)), false);
  });
}

// Scenario "Key removed from the address bar".
function take(hash: string, store: (name: string, value: string) => void) {
  const replaced: string[] = [];
  const taken = retenirCle({ hash, pathname: "/", search: "?lang=en" }, (address) => void replaced.push(address), store);
  return { taken, replaced };
}

test("the key leaves the address bar and is kept under mothra.accessKey", () => {
  const stored: string[][] = [];
  const { taken, replaced } = take("#key=" + CLE, (name, value) => void stored.push([name, value]));
  assert.equal(taken, true);
  assert.deepEqual(replaced, ["/?lang=en#/"]);
  assert.deepEqual(stored, [["mothra.accessKey", CLE]]);
});

test("an address without a key: nothing replaced, nothing stored", () => {
  const stored: string[] = [];
  const { taken, replaced } = take("#/fiches", (name) => void stored.push(name));
  assert.equal(taken, false);
  assert.deepEqual([replaced, stored], [[], []]);
});

test("a browser that refuses its storage: the address is cleared and the key still goes out in the header", () => {
  const before = Object.getOwnPropertyDescriptor(globalThis, "sessionStorage");
  const refuse = () => {
    throw new Error("SecurityError");
  };
  Object.defineProperty(globalThis, "sessionStorage", { configurable: true, value: { getItem: refuse, setItem: refuse } });
  try {
    const other = "m".repeat(43);
    const { taken, replaced } = take("#key=" + other, refuse);
    assert.equal(taken, true);
    assert.deepEqual(replaced, ["/?lang=en#/"]);
    assert.deepEqual(enTeteCle(), { "x-mothra-key": other });
  } finally {
    if (before === undefined) delete (globalThis as { sessionStorage?: unknown }).sessionStorage;
    else Object.defineProperty(globalThis, "sessionStorage", before);
  }
});

// Scenario "Page without the key". Imported inside the test: until the page exists it fails alone.
test("the page without the key shows the label access.keyRequired and no figure, in both languages", async () => {
  const module = "../src/pages/PageCleRequise.ts";
  const { PageCleRequise } = await import(module);
  for (const langue of ["fr", "en"] as const) {
    const lu = texte(rendre(h(PageCleRequise), langue).replaceAll("&#x27;", "'"));
    assert.ok(lu.includes((catalogues[langue] as Record<string, string>)["access.keyRequired"]!), langue + " : " + lu);
    assert.doesNotMatch(lu, /\d/, langue);
  }
});
