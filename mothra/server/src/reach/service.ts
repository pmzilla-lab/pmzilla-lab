// The service layer of the reach (mothra-reach-by-release, D3): the releases the caller can read, their last declaration, and the masked reading of
// the contract. A release is readable when one of its teams is among the teams seen in the import. Nothing of a team, a name or an account goes out.
import { reachByRelease } from "@mothra/contract/reach";
import type { ReachReading } from "@mothra/contract/reach";

import type { DepotBigRoom, ReleaseStockee } from "../big-room/depot.ts";
import type { DepotReach } from "./depot.ts";

export function isReadable(release: Pick<ReleaseStockee, "teams">, seenTeams: ReadonlySet<string>): boolean {
  return release.teams.some((team) => seenTeams.has(team));
}

export async function readProductReach(reach: DepotReach, bigRoom: DepotBigRoom, product: string, threshold: number | null): Promise<ReachReading> {
  const seen = new Set((await bigRoom.lireOrganisation()).equipesVues);
  const releases = (await bigRoom.lireReleases()).filter((r) => r.productId === product && isReadable(r, seen));
  const rows = releases.length === 0 ? [] : await reach.lireDernieresDeclarations(releases.map((r) => r.id));
  const last = new Map(rows.map((row) => [row.release, row]));
  return reachByRelease({
    threshold,
    releases: releases.map((r) => ({ release: r.id, releaseDate: r.debut, declaration: last.get(r.id) ?? null })),
  });
}
