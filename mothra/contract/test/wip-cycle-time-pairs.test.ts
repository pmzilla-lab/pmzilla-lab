// Conviction "a high work in progress lengthens the cycle time" (golem#23), slice 0, tasks 2.1: pairs, spread, rank association.
// Written before the code: the module ../src/wip-cycle-time.ts and the shared rank function ../src/spearman.ts do not exist yet.
// Synthetic inputs only. Masked terms are null: a masked value is never read, never estimated (masking under 5).
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import { test } from "node:test";

import { wipLevelSpread, wipCycleTimePairs, pairsRho } from "../src/wip-cycle-time.ts";
import { rangsMoyens, rhoDeSpearman } from "../src/spearman.ts";

// One entry per month end E1..En: the work in progress at Ek and the median cycle time of the month that ends at Ek (the one of E1 is not used).
const fins = (wip: Array<number | null>, medianes: Array<number | null>) => wip.map((w, i) => ({ wip: w, medianFinDeMois: medianes[i] }));

test("la paire k lit le travail en cours à E(k-1) et la médiane du mois qui finit à Ek, jamais le travail en cours à Ek", () => {
  const lues = wipCycleTimePairs(fins([10, 20, 30, 40], [null, 5, 6, 7]));
  assert.deepEqual(lues.paires, [
    { fin: 2, wip: 10, medianeCycle: 5 },
    { fin: 3, wip: 20, medianeCycle: 6 },
    { fin: 4, wip: 30, medianeCycle: 7 },
  ]);
  assert.equal(lues.masked_pairs_left_out, 0);
});

test("neuf fins de mois, la médiane du mois après la quatrième masquée : sept paires visibles, masked_pairs_left_out vaut 1", () => {
  const wip = [10, 11, 12, 13, 14, 15, 16, 17, 18];
  const medianes = [null, 20, 21, 22, null, 24, 25, 26, 27];
  const lues = wipCycleTimePairs(fins(wip, medianes));
  assert.equal(lues.paires.length, 7);
  assert.equal(lues.masked_pairs_left_out, 1);
  assert.equal(lues.paires.some((p) => p.fin === 5), false);
  for (const p of lues.paires) assert.equal(Number.isFinite(p.wip) && Number.isFinite(p.medianeCycle), true);
});

test("un travail en cours masqué écarte la paire qui le lit ; deux termes masqués dans une paire la comptent une seule fois", () => {
  const wip = [10, null, 12, 13];
  const medianes = [null, 5, null, 7];
  const lues = wipCycleTimePairs(fins(wip, medianes));
  // pair 2 reads W(E1)=10 and T(E2)=5: visible; pair 3 reads W(E2)=null and T(E3)=null: one pair left out; pair 4 reads W(E3)=12 and T(E4)=7.
  assert.deepEqual(lues.paires.map((p) => p.fin), [2, 4]);
  assert.equal(lues.masked_pairs_left_out, 1);
});

test("l'écart de niveau : (max - min) / médiane des travaux en cours visibles, en pour cent", () => {
  assert.equal(wipLevelSpread([{ wip: 8, medianeCycle: 1 }, { wip: 10, medianeCycle: 2 }, { wip: 12, medianeCycle: 3 }]), 40);
  assert.equal(wipLevelSpread([{ wip: 10, medianeCycle: 1 }, { wip: 10, medianeCycle: 2 }]), 0);
});

test("égalités dans le travail en cours : 10, 12, 12, 14, 16, 18 donne le rang 2,5 aux deux 12 et rho 0,99", () => {
  assert.deepEqual(rangsMoyens([10, 12, 12, 14, 16, 18]), [1, 2.5, 2.5, 4, 5, 6]);
  const paires = [10, 12, 12, 14, 16, 18].map((wip, i) => ({ fin: i + 2, wip, medianeCycle: 20 + 2 * i }));
  const rho = pairsRho(paires, 6);
  assert.notEqual(rho, null);
  assert.equal(Math.round((rho as number) * 100) / 100, 0.99);
  assert.equal(rhoDeSpearman([10, 12, 12, 14, 16, 18], [20, 22, 24, 26, 28, 30]), rho);
});

test("une fonction de rang unique : le module du cycle importe celle de ../src/spearman.ts et n'en définit pas de seconde", () => {
  const dossier = new URL("../src/", import.meta.url);
  const definisseurs = readdirSync(dossier)
    .filter((f) => f.endsWith(".ts"))
    .filter((f) => /function\s+(rangsMoyens|rhoDeSpearman|spearman)\b|const\s+(rangsMoyens|rhoDeSpearman|spearman)\s*=/.test(readFileSync(new URL(f, dossier), "utf8")));
  assert.deepEqual(definisseurs, ["spearman.ts"]);
  const source = readFileSync(new URL("wip-cycle-time.ts", dossier), "utf8");
  assert.match(source, /from "\.\/spearman\.ts"/);
  assert.doesNotMatch(source, /Math\.sqrt|function\s+rang|function\s+rank/i);
});

test("cycle de travail plat : toutes les médianes visibles égales, rho vaut 0 (pas d'association positive)", () => {
  const paires = [5, 6, 7, 8, 9, 10, 11, 12].map((wip, i) => ({ fin: i + 2, wip, medianeCycle: 30 }));
  assert.equal(pairsRho(paires, 6), 0);
});

test("sous le minimum de paires visibles, aucun rho : null, jamais 0 ni une estimation", () => {
  const cinq = [1, 2, 3, 4, 5].map((wip, i) => ({ fin: i + 2, wip, medianeCycle: 10 + i }));
  assert.equal(pairsRho(cinq, 6), null);
  assert.notEqual(pairsRho([...cinq, { fin: 7, wip: 6, medianeCycle: 15 }], 6), null);
});
