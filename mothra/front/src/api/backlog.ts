// The answer of the backlog panel (mothra-slice-2, design D4) and its query. The type is the contract's; the real reader is in http.ts.
import type { BacklogAgeAnswer } from "@mothra/contract";

import type { FiltresEcran } from "./filtres.ts";

export type BacklogReader = (filters: FiltresEcran) => Promise<BacklogAgeAnswer>;

export function backlogQuery(filters: FiltresEcran, read: BacklogReader) {
  return {
    queryKey: ["backlog_age", filters.team ?? "product", filters.from, filters.to],
    queryFn: () => read(filters),
    retry: false,
    refetchOnWindowFocus: false,
  };
}
