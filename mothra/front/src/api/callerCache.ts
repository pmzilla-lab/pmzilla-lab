// What the server answers depends on the caller (a team name goes to an Agile Lead only): no answer read for the previous identifier stays in
// memory, a mounted page included. An unused answer is removed; a shown one is emptied, then read again. The reading of the caller is read again.
// Replaces: the removal of the accounts list alone at a change of identifier. Removal: with single sign-on, when the caller no longer changes in a tab.
import type { Query, QueryClient } from "@tanstack/react-query";

import { CLE_MOI } from "./comptes.ts";

export function dropPreviousCallerAnswers(client: QueryClient): void {
  const answered = (query: Query): boolean => query.queryKey[0] !== CLE_MOI[0];
  client.removeQueries({ type: "inactive", predicate: answered });
  void client.resetQueries({ predicate: answered });
  void client.invalidateQueries({ queryKey: [...CLE_MOI] });
}
