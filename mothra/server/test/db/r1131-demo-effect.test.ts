// R-1131, task 3.1 (R-20261227-176): the effect of the change on the demo is measured by PLAYING the seeded sheets, not by reading the code.
// The real demo seed publishes its sheets on the demo profile, through the routes and the real calculation, and each sheet and the lead time
// dashboard are read with masking at 5 (the number of task 3.1; the other thresholds are those the seed records) by two servers: the reference
// one, the Mothra tree of `git merge-base HEAD main` unpacked in a temporary folder, and the one of this worktree. Two passes: sheets published
// with masking off (as the demo opens), then published with masking already on.
// The report names every value readable on the reference and no longer readable here, by sheet and by team. It does not judge: the test fails
// only when the measure itself proves nothing. A temporary proof: skipped once the reference holds the change, or without the report folder.
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { existsSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, rmSync, symlinkSync, writeFileSync } from "node:fs";
import { homedir, tmpdir } from "node:os";
import { join } from "node:path";
import { test } from "node:test";
import { fileURLToPath, pathToFileURL } from "node:url";

import { identifiantEquipe } from "@mothra/contract/equipe";

import { lireEnvironnement } from "../../src/config/index.ts";
import { contrat, sautBaseJetable } from "../aide.ts";
import { creerBaseJetable } from "./base-jetable.ts";
import type { BaseJetable } from "./base-jetable.ts";

const ROOT = fileURLToPath(new URL("../../../../", import.meta.url));
const REPORT_FOLDER = join(homedir(), "PMZilla-Lab/brouillons/nuit/demo-r1131");
const MASKING = 5;

function run(command: string, args: string[]): string {
  const done = spawnSync(command, args, { cwd: ROOT, encoding: "utf8" });
  assert.equal(done.status, 0, command + " " + args[0] + " failed: " + String(done.stderr).slice(-300));
  return done.stdout.trim();
}

function skipped(): string | false {
  const database = sautBaseJetable();
  if (database !== false) return database;
  if (!existsSync(REPORT_FOLDER)) return "no report folder on this machine";
  const base = spawnSync("git", ["merge-base", "HEAD", "main"], { cwd: ROOT, encoding: "utf8" });
  if (base.status !== 0) return "no main to compare with";
  const rule = spawnSync("git", ["show", base.stdout.trim() + ":mothra/contract/src/regle-petits-nombres.ts"], { cwd: ROOT, encoding: "utf8" });
  return rule.stdout.includes("hideSubtractions") ? "main already holds R-1131: nothing to compare" : false;
}

interface Side {
  name: string;
  folder: string;
  server: typeof import("../../src/routes/serveur.ts");
  views: typeof import("../../src/db/base.ts");
  storage: typeof import("../../src/db/stockage.ts");
  body: typeof import("../../src/fiches/corps.ts");
  table: typeof import("../../src/fiches/tableau.ts");
  seed: typeof import("../../../outils/graine.ts");
  contract: typeof contrat;
}

async function load(name: string, folder: string): Promise<Side> {
  const at = async <T>(path: string): Promise<T> => (await import(pathToFileURL(join(folder, path)).href)) as T;
  const { chargerContrat } = await at<typeof import("@mothra/contract")>("mothra/contract/src/index.ts");
  return {
    name,
    folder,
    server: await at("mothra/server/src/routes/serveur.ts"),
    views: await at("mothra/server/src/db/base.ts"),
    storage: await at("mothra/server/src/db/stockage.ts"),
    body: await at("mothra/server/src/fiches/corps.ts"),
    table: await at("mothra/server/src/fiches/tableau.ts"),
    seed: await at("mothra/outils/graine.ts"),
    contract: chargerContrat(pathToFileURL(join(folder, "contrats/vues.json"))),
  };
}

// The reference tree, with its own @mothra packages and the third-party packages of this worktree.
function unpackReference(commit: string, folder: string): void {
  const archive = join(folder, "reference.tar");
  run("git", ["archive", "--format=tar", "--output=" + archive, commit, "mothra", "contrats", "tests/mothra_donnees"]);
  run("tar", ["-xf", archive, "-C", folder]);
  const modules = join(folder, "mothra/node_modules");
  mkdirSync(join(modules, "@mothra"), { recursive: true });
  for (const entry of readdirSync(join(ROOT, "mothra/node_modules"))) {
    if (entry !== "@mothra") symlinkSync(join(ROOT, "mothra/node_modules", entry), join(modules, entry));
  }
  for (const own of ["contract", "server", "front"]) symlinkSync(join(folder, "mothra", own), join(modules, "@mothra", own));
}

interface Server {
  setting: { value: number | null };
  call(method: string, url: string, user?: string, payload?: unknown): Promise<{ statut: number; corps: unknown }>;
  close(): Promise<void>;
}

const today = new Date().toISOString().slice(0, 10);

function serve(side: Side, base: BaseJetable): Server {
  const config = base.configuration();
  const acces = side.views.creerAccesPostgres(config);
  const depot = side.storage.creerAccesStockage(config);
  const setting: { value: number | null } = { value: null };
  const lireSeuil = async () => setting.value;
  const dependencies = { acces, contrat: side.contract, lireSeuil, depot, identifiantEquipe, aujourdhui: () => today };
  const body = side.body.creerCalculCorps({ ...dependencies, mode: { jeu: "synthetic" } });
  const { app } = side.server.construireServeur({
    contrat: side.contract, acces, lireSeuil, journal: false,
    fiches: { depot, calculerCorps: body.calculerCorps, verifierCreation: body.verifierCreation, motifsNoms: [], aujourdhui: () => today },
    tableaux: { ...side.table.creerCalculTableau(dependencies), mode: { jeu: "synthetic" } },
  });
  return {
    setting,
    call: async (method, url, user = "author-synth", payload) => {
      const r = await app.inject({ method: method as "GET" | "POST", url, headers: { "x-mothra-user": user }, payload: payload as object | undefined });
      return { statut: r.statusCode, corps: r.body === "" ? null : (r.json() as unknown) };
    },
    close: async () => {
      await app.close();
      await depot.fermer();
      await acces.fermer();
    },
  };
}

interface Seeded {
  id: string;
  label: string;
  team: string;
}

function teamNames(): Map<string, string> {
  const organisation = JSON.parse(readFileSync(join(ROOT, "tests/mothra_donnees/demo_organisation.json"), "utf8")) as { value_streams: Array<{ equipes: string[] }> };
  return new Map(organisation.value_streams.flatMap((v) => v.equipes).map((name) => ["team." + identifiantEquipe(name), name]));
}

// The seed of one side, its created ids noted as they are answered.
async function seed(side: Side, server: Server): Promise<Seeded[]> {
  const names = teamNames();
  const seeded: Seeded[] = [];
  await side.seed.semer(async (q) => {
    const answer = await server.call(q.methode, q.url, q.utilisateur, q.corps);
    const id = (answer.corps as { id?: string } | null)?.id;
    if (q.methode === "POST" && q.url === "/api/sheets" && id !== undefined) {
      const { chart, scope } = q.corps as { chart: string; scope: string };
      const team = names.get(scope) ?? scope;
      seeded.push({ id, label: chart + " / " + team, team });
    }
    if (q.methode === "POST" && q.url.endsWith("/corrections") && id !== undefined) {
      const source = seeded.at(-1)!;
      seeded.push({ ...source, id, label: source.label + " (correction)" });
    }
    return answer;
  }, today);
  assert.ok(seeded.length >= 4, side.name + ": four seeded sheets or more, found " + seeded.length);
  return seeded;
}

type Leaves = Map<string, string | number | boolean | null>;

// Ids, dates and fingerprints differ from one publication to the other and are not values of the sheet.
const NOT_A_VALUE = /^(id|fingerprint|threshold|countsHiddenAt|maskedCells|thresholds)$|At$|By$/;

function leaves(value: unknown, path = "", out: Leaves = new Map()): Leaves {
  if (Array.isArray(value)) {
    value.forEach((v, i) => {
      const item = v as { name?: unknown; team?: unknown; quarter?: unknown } | null;
      const label = [item?.name, item?.team, item?.quarter].find((x) => typeof x === "string") ?? "";
      leaves(v, path + "[" + i + (label === "" ? "" : " " + String(label)) + "]", out);
    });
  } else if (value !== null && typeof value === "object") {
    for (const [k, v] of Object.entries(value)) if (!NOT_A_VALUE.test(k)) leaves(v, path + "." + k, out);
  } else out.set(path, value as string | number | boolean | null);
  return out;
}

async function read(server: Server, sheets: readonly Seeded[], masking: number | null): Promise<Leaves[]> {
  server.setting.value = masking;
  const out: Leaves[] = [];
  for (const url of [...sheets.map((s) => "/api/sheets/" + s.id), "/api/dashboards/lead_cycle"]) {
    const answer = await server.call("GET", url);
    assert.equal(answer.statut, 200, url + " " + JSON.stringify(answer.corps));
    out.push(leaves(answer.corps));
  }
  return out;
}

interface Difference {
  lost: string[];
  changed: string[];
}

// Lost: a number readable on the reference and no number here. Changed: everything else that differs (state, reason, verdict, rounding).
function compare(reference: Leaves, branch: Leaves): Difference {
  const out: Difference = { lost: [], changed: [] };
  for (const path of new Set([...reference.keys(), ...branch.keys()])) {
    const [a, b] = [reference.get(path), branch.get(path)];
    if (a === b) continue;
    if (typeof a === "number" && typeof b !== "number") out.lost.push(path + " = " + a);
    else out.changed.push(path + " : " + String(a ?? "(absent)") + " -> " + String(b ?? "(absent)"));
  }
  return out;
}

const isCount = (line: string): boolean => /\.(items|part|itemsOverYear)(\.value)? = /.test(line);

function report(title: string, sheets: readonly Seeded[], reference: Leaves[], branch: Leaves[]): string[] {
  const out = ["## " + title, ""];
  const teams = new Map<string, { counts: number; others: number; verdicts: number }>();
  const tally = (team: string, difference: Difference) => {
    const t = teams.get(team) ?? { counts: 0, others: 0, verdicts: 0 };
    t.counts += difference.lost.filter(isCount).length;
    t.others += difference.lost.filter((l) => !isCount(l)).length;
    t.verdicts += difference.changed.filter((l) => /^\.verdict(Hidden)? :/.test(l)).length;
    teams.set(team, t);
  };
  const labels = [...sheets.map((s) => s.label), "lead time dashboard"];
  labels.forEach((label, i) => {
    const difference = compare(reference[i]!, branch[i]!);
    const readable = [...reference[i]!.values()].filter((v) => typeof v === "number").length;
    out.push("### " + label, "", "Readable numbers on main: " + readable + "; no longer readable: " + difference.lost.length + "; other differences: " + difference.changed.length, "");
    out.push(...difference.lost.map((l) => "- MASKED " + l), ...difference.changed.map((l) => "- changed " + l), "");
    const sheet = sheets[i];
    if (sheet !== undefined) return tally(sheet.team, difference);
    // The dashboard: each difference goes to the team of its row.
    for (const line of difference.lost) {
      const row = /^\.teams\[\d+ ([^\]]+)\]/.exec(line)?.[1] ?? "dashboard";
      tally(teamNames().get("team." + row) ?? row, { lost: [line], changed: [] });
    }
  });
  out.push("### By team", "", "| Team or scope | Counts masked | Other numbers masked | Verdicts changed |", "|---|---|---|---|");
  for (const [team, t] of teams) out.push("| " + team + " | " + t.counts + " | " + t.others + " | " + t.verdicts + " |");
  const within = [...teams.values()].every((t) => t.counts <= 2 && t.others === 0 && t.verdicts === 0);
  out.push("", "Author's limit (at most 2 counts per team, no other number and no verdict hidden): " + (within ? "HELD" : "NOT HELD, show before the push"), "");
  return out;
}

test("R-1131 on the demo: the seeded sheets played on main and on the branch, the values the change masks written by sheet and by team", { skip: skipped() }, async () => {
  const commit = run("git", ["merge-base", "HEAD", "main"]);
  const folder = mkdtempSync(join(tmpdir(), "r1131-demo-"));
  const create = () => creerBaseJetable(lireEnvironnement(), undefined, { demo: true });
  try {
    unpackReference(commit, folder);
    const reference = await load("main", folder);
    const branch = await load("branch", ROOT);
    const text = ["# R-1131: effect on the demo, played", "", "Reference " + commit + ", branch " + run("git", ["rev-parse", "HEAD"]) + ", masking " + MASKING + ", " + today + ".", ""];

    // Pass 1: one publication with masking off, the same stored sheets read by both.
    let base = await create();
    const open: Server[] = [];
    try {
      const b = serve(branch, base);
      const a = serve(reference, base);
      open.push(a, b);
      const sheets = await seed(branch, b);
      // Control: with masking off both servers give the same values, so a difference at 5 comes from the masking.
      assert.deepEqual(await read(b, sheets, null), await read(a, sheets, null));
      const [onMain, onBranch] = [await read(a, sheets, MASKING), await read(b, sheets, MASKING)];
      assert.ok(onMain.some((l) => [...l.values()].includes("masked")), "masking at 5 is in force on the reference reading");
      text.push(...report("Published with masking off, read at " + MASKING, sheets, onMain, onBranch));
    } finally {
      for (const server of open) await server.close();
      await base.supprimer();
    }

    // Pass 2: each side publishes with masking on, on its own database, one after the other (the database roles are shared).
    const played: Array<{ sheets: Seeded[]; values: Leaves[] }> = [];
    for (const side of [reference, branch]) {
      base = await create();
      const server = serve(side, base);
      try {
        server.setting.value = MASKING;
        const sheets = await seed(side, server);
        played.push({ sheets, values: await read(server, sheets, MASKING) });
      } finally {
        await server.close();
        await base.supprimer();
      }
    }
    assert.deepEqual(played[1]!.sheets.map((s) => s.label), played[0]!.sheets.map((s) => s.label));
    text.push(...report("Published with masking at " + MASKING, played[1]!.sheets, played[0]!.values, played[1]!.values));

    writeFileSync(join(REPORT_FOLDER, "mesure-jouee.md"), text.join("\n") + "\n");
  } finally {
    rmSync(folder, { recursive: true, force: true });
  }
});
