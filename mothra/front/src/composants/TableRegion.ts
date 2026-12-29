// The scrolling frame of every data table (R-1108): the page never scrolls sideways, the table scrolls in its own frame, which the keyboard reaches
// (tabindex 0, WCAG 1.4.10 and 2.1.1) and which has a name (4.1.2). The label is the text of the catalogue, given by the caller.
// Replaces: the frame written again in each table. Removal: permanent while the front shows data tables.
import { createElement as h } from "react";
import type { ReactElement, ReactNode } from "react";

export function TableRegion({ label, children }: { label: string; children?: ReactNode }): ReactElement {
  return h("div", { className: "tableau-conteneur", tabIndex: 0, role: "region", "aria-label": label }, children);
}
