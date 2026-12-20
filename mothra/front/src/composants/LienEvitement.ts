// The skip link of the shell (mothra-identity-navigation N3): the first focusable element of every screen of the shell, text `nav.skipToContent`, target the main content
// (the id is given by the shell). Out of sight until it takes the focus, then visible on screen with the focus ring. Activating it gives the real focus to the target (which
// takes it with `tabindex="-1"`) without changing the address of the screen (the screens are addressed by the hash). It is drawn once, by the shell: the start screen carries none,
// so the node that holds the first Tab stop is never replaced after the load.
// Replaces: nothing. Removal: permanent.
import { createElement as h } from "react";
import type { MouseEvent, ReactElement } from "react";
import { useIntl } from "react-intl";

export function LienEvitement({ cible }: { cible: string }): ReactElement {
  const intl = useIntl();
  const aller = (evenement: MouseEvent<HTMLAnchorElement>): void => {
    evenement.preventDefault();
    document.getElementById(cible)?.focus();
  };
  return h("a", { href: `#${cible}`, className: "lien-evitement", onClick: aller }, intl.formatMessage({ id: "nav.skipToContent" }));
}
