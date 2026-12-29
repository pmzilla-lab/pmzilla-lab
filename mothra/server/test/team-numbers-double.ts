// The lasting team numbers over memory (mothra-bigroom-team-labels, R-1114), written first by the tester agent. Assumption the spec leaves open (a single
// place to correct, never to weaken a test): the storage function is `numerosEquipes(teams): Promise<Map<string, number>>`, offered by the storage of the
// organisation page and by the storage of the sheets (one object with the real storage). Invented identifiers only.
export class TeamNumbersMemory {
  stored = new Map<string, number>();
  failure: Error | null = null;

  async numerosEquipes(teams: readonly string[]): Promise<Map<string, number>> {
    if (this.failure !== null) throw this.failure;
    for (const team of teams) if (!this.stored.has(team)) this.stored.set(team, Math.max(0, ...this.stored.values()) + 1);
    return new Map(teams.map((team) => [team, this.stored.get(team)!]));
  }
}
