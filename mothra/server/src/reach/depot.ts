// The storage of the reach declarations (mothra-reach-by-release, design D2): insert only, the last row of a release is the one read.
import type { ReachCounts } from "@mothra/contract/reach";

export interface DeclarationStockee extends ReachCounts {
  release: string;
  declaredAt: string;
}

export interface DepotReach {
  insererDeclaration(release: string, counts: ReachCounts): Promise<{ declaredAt: string }>;
  lireDernieresDeclarations(releases: string[]): Promise<DeclarationStockee[]>;
}
