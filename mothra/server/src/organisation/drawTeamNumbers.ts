// The draw of the lasting team numbers (mothra-bigroom-team-labels, design D2): the next integers after the highest stored, dealt to the teams without a number in
// a random order. Neither a name nor the order of the identifiers decides: the caller receives the random source.
import { randomInt } from "node:crypto";

// `random(n)` is an index below `n`.
export function drawTeamNumbers(teamsWithoutNumber: readonly string[], highestStored: number, random: (bound: number) => number = randomInt): Map<string, number> {
  const left = [...teamsWithoutNumber];
  const numbers = new Map<string, number>();
  for (let next = highestStored + 1; left.length > 0; next += 1) {
    const [team] = left.splice(random(left.length), 1);
    numbers.set(team!, next);
  }
  return numbers;
}
