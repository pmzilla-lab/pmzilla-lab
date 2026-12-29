// The draw of the lasting team numbers (mothra-bigroom-team-labels, R-1114), written before the code by the tester agent. Level U: a pure function, invented
// names. Assumptions the spec leaves open (single places to correct, never to weaken a test): src/organisation/drawTeamNumbers.ts exports
// drawTeamNumbers(teamsWithoutNumber, highestStored, random = randomInt): Map<team, number>; each next number goes to the team at index random(n) of the
// n teams not yet numbered, kept in the order received.
import assert from "node:assert/strict";
import { test } from "node:test";

import { identifiantEquipe } from "@mothra/contract/equipe";

type Draw = (teams: readonly string[], highest: number, random?: (bound: number) => number) => Map<string, number>;

async function load(): Promise<Draw> {
  const path = "../src/organisation/drawTeamNumbers.ts";
  return ((await import(path)) as { drawTeamNumbers: Draw }).drawTeamNumbers;
}

test("Random order: the draw fixed to third, first, second numbers them 1, 2, 3 in that order", async () => {
  const draw = await load();
  const picks = [2, 0, 0];
  const bounds: number[] = [];
  const numbers = draw(["a", "b", "c"], 0, (bound) => {
    bounds.push(bound);
    return picks.shift()!;
  });
  assert.deepEqual(Object.fromEntries(numbers), { c: 1, a: 2, b: 3 });
  assert.ok(bounds.every((bound) => bound >= 1 && bound <= 3), String(bounds));
});

test("New team: with 1 to 3 held, the fourth gets 4 and no other number is given", async () => {
  const draw = await load();
  assert.deepEqual(Object.fromEntries(draw(["d"], 3)), { d: 4 });
});

test("Order of the names absent: over 200 draws from an empty storage, each of five teams gets the number 1 at least once", async () => {
  const draw = await load();
  const teams = ["Alpha", "Bravo", "Charlie", "Delta", "Echo"].map((name) => identifiantEquipe(name));
  const first = new Set<string>();
  for (let i = 0; i < 200; i += 1) {
    const numbers = draw(teams, 0);
    assert.deepEqual([...numbers.values()].sort(), [1, 2, 3, 4, 5]);
    for (const [team, number] of numbers) if (number === 1) first.add(team);
  }
  assert.equal(first.size, teams.length);
});
