// A section title of a page (mothra-pmzilla-identity I6): the `h2` of a section, the section motif before its text. The motif is decorative and
// never carries information; the heading keeps its text alone as its accessible name.
// Replaces: the bare `h2` of the section titles of the sheet. Removal: permanent while section titles carry the motif.
import { createElement as h } from "react";
import type { ReactElement, ReactNode } from "react";

import { MotifBarres } from "./MotifBarres.ts";

export function TitreSection({ classe, children }: { classe: string; children?: ReactNode }): ReactElement {
  return h("h2", { className: classe }, h(MotifBarres), children);
}
