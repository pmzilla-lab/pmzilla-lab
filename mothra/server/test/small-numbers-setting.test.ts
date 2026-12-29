// masking-optional, task 7.1 (D6): routes, right and service of the "Small numbers" setting. Storage double, no database.
import assert from "node:assert/strict";
import { test } from "node:test";

import { MATRICE_DROITS } from "../src/routes/serveur.ts";
import { ADMIN, ROUTE, Storage, call, mount } from "./small-numbers-aide.ts";

test("both routes of the setting hold the action manage_small_numbers", () => {
  assert.equal(MATRICE_DROITS["GET " + ROUTE], "manage_small_numbers");
  assert.equal(MATRICE_DROITS["PUT " + ROUTE], "manage_small_numbers");
});

test("with no row, masking is off and the proposed number is 5", async () => {
  const { app } = mount(new Storage());
  const r = await call(app, "GET", ROUTE, ADMIN);
  await app.close();
  assert.equal(r.status, 200, r.raw);
  assert.equal(r.body.enabled, false);
  assert.equal(r.body.threshold, 5);
});

test("the administrator turns masking on with 2 and with 20, then off: the number is kept", async () => {
  const storage = new Storage();
  const { app } = mount(storage);
  for (const setting of [{ enabled: true, threshold: 2 }, { enabled: true, threshold: 20 }, { enabled: true, threshold: 7 }, { enabled: false, threshold: 7 }]) {
    const put = await call(app, "PUT", ROUTE, ADMIN, setting);
    assert.equal(put.status, 200, put.raw);
    assert.deepEqual(storage.setting, setting);
    const get = await call(app, "GET", ROUTE, ADMIN);
    assert.deepEqual({ enabled: get.body.enabled, threshold: get.body.threshold }, setting);
  }
  await app.close();
});

test("Refused values: 400 INVALID_REQUEST, nothing stored", async () => {
  const storage = new Storage({ enabled: true, threshold: 7 });
  const { app } = mount(storage);
  const bodies: unknown[] = [0, 1, 21, -3, 4.5, "7", null].map((threshold) => ({ enabled: true, threshold }));
  bodies.push({ enabled: true }, { threshold: 7 }, { enabled: "true", threshold: 7 }, { enabled: true, threshold: 7, extra: 1 });
  for (const body of bodies) {
    const r = await call(app, "PUT", ROUTE, ADMIN, body);
    assert.equal(r.status, 400, JSON.stringify(body) + " " + r.raw);
    assert.deepEqual(r.body, { error: "INVALID_REQUEST" });
  }
  await app.close();
  assert.deepEqual(storage.writes, []);
  assert.deepEqual(storage.setting, { enabled: true, threshold: 7 });
});

test("Other account: 403, the setting neither read nor written", async () => {
  const storage = new Storage();
  storage.utilisateurs.add("admin-other");
  storage.roles.set("admin-other", ["admin", "agile_lead"]); // holds admin, is not the designated administrator
  const { app } = mount(storage);
  for (const user of ["agile-lead-1", "admin-other"]) {
    for (const method of ["GET", "PUT"] as const) {
      const r = await call(app, method, ROUTE, user, method === "PUT" ? { enabled: true, threshold: 3 } : undefined);
      assert.equal(r.status, 403, method + " " + user + " " + r.raw);
      assert.deepEqual(r.body, { error: "ROLE_REQUIRED" });
    }
  }
  const unknown = await call(app, "PUT", ROUTE, "nobody", { enabled: true, threshold: 3 });
  assert.equal(unknown.status, 403, unknown.raw);
  assert.deepEqual(unknown.body, { error: "UNKNOWN_USER" });
  await app.close();
  assert.equal(storage.reads, 0);
  assert.deepEqual(storage.writes, []);
});

test("a storage that cannot be read or written answers 503 DATABASE_UNAVAILABLE", async () => {
  const storage = new Storage();
  const { app } = mount(storage);
  storage.readFails = true;
  storage.writeFails = true;
  for (const r of [await call(app, "GET", ROUTE, ADMIN), await call(app, "PUT", ROUTE, ADMIN, { enabled: true, threshold: 3 })]) {
    assert.equal(r.status, 503, r.raw);
    assert.deepEqual(r.body, { error: "DATABASE_UNAVAILABLE" });
  }
  await app.close();
});
