// The accounts page of the administrator (mothra-local-accounts task 11.1; L8, L10, L11): the accounts by identifier with the labels of their roles,
// the creation of an account, the grantable roles of each, and the deletion of the accounts other than the administrator's. Built from catalogue
// text only. It shows an identifier and role labels, nothing else of an account; `admin` is never offered as a role, and the deletion is not offered
// on the account that holds the stored `admin` (the server refuses it anyway, `ADMIN_PROTECTED`). Every refusal is told through the catalogue.
// The note `accounts.localNotice` is shown once. The page decides no right: the application mounts it for the administrator only.
import { useQuery, useQueryClient } from "@tanstack/react-query";
import type { QueryClient } from "@tanstack/react-query";
import { createElement as h, Fragment, useState } from "react";
import type { FormEvent, ReactElement } from "react";
import { useIntl } from "react-intl";

import { ROLES_ATTRIBUABLES } from "@mothra/contract/roles";

import { CLE_COMPTES, optionsComptes } from "../api/comptes.ts";
import type { Compte, ResultatCompte, SourceComptes } from "../api/comptes.ts";
import { ErreurApi } from "../api/vue.ts";
import { ErreurAvecReessai } from "../composants/ErreurAvecReessai.ts";
import { BandeauMarque } from "../composants/BandeauMarque.ts";
import { CLES_ROLES } from "../i18n/roles.ts";
import { cleErreur } from "./PageSquelette.ts";

export interface ActionsComptes {
  creer: (id: string, roles: readonly string[]) => Promise<ResultatCompte>;
  changerRoles: (id: string, roles: readonly string[]) => Promise<ResultatCompte>;
  supprimer: (id: string) => Promise<ResultatCompte>;
}

// The three actions of the page: each calls the source, and after a success marks the list to be read again.
export function actionsDeComptes(source: SourceComptes, client: QueryClient): ActionsComptes {
  const apres = async (resultat: Promise<ResultatCompte>): Promise<ResultatCompte> => {
    const issue = await resultat;
    if (issue.ok) await client.invalidateQueries({ queryKey: [...CLE_COMPTES] });
    return issue;
  };
  return {
    creer: (id, roles) => apres(source.creer(id, roles)),
    changerRoles: (id, roles) => apres(source.changerRoles(id, roles)),
    supprimer: (id) => apres(source.supprimer(id)),
  };
}

type RoleOffert = (typeof ROLES_ATTRIBUABLES)[number];

// The boxes of the grantable roles; the selection is the caller's state.
function CasesRoles({ choisis, surChangement }: { choisis: ReadonlySet<RoleOffert>; surChangement: (roles: ReadonlySet<RoleOffert>) => void }): ReactElement {
  const intl = useIntl();
  return h(
    "fieldset",
    { className: "comptes-roles" },
    h("legend", null, intl.formatMessage({ id: "accounts.roles.legend" })),
    ROLES_ATTRIBUABLES.map((role) =>
      h(
        "label",
        { key: role, className: "comptes-role" },
        h("input", {
          type: "checkbox",
          value: role,
          checked: choisis.has(role),
          onChange: () => {
            const suivants = new Set(choisis);
            if (!suivants.delete(role)) suivants.add(role);
            surChangement(suivants);
          },
        }),
        intl.formatMessage({ id: CLES_ROLES[role] }),
      ),
    ),
  );
}

function FormulaireCreation({ actions, surRefus }: { actions: ActionsComptes; surRefus: (code: string | undefined) => void }): ReactElement {
  const intl = useIntl();
  const [id, changerId] = useState("");
  const [roles, changerRoles] = useState<ReadonlySet<RoleOffert>>(new Set());
  const soumettre = async (evenement: FormEvent<HTMLFormElement>): Promise<void> => {
    evenement.preventDefault();
    const issue = await actions.creer(id, ROLES_ATTRIBUABLES.filter((r) => roles.has(r)));
    surRefus(issue.ok ? undefined : issue.code);
    if (issue.ok) {
      changerId("");
      changerRoles(new Set());
    }
  };
  return h(
    "form",
    { className: "comptes-creation", onSubmit: soumettre },
    h(
      "label",
      null,
      intl.formatMessage({ id: "accounts.id.label" }),
      h("input", { type: "text", value: id, onChange: (e) => changerId(e.target.value), autoComplete: "off", spellCheck: false }),
    ),
    h(CasesRoles, { choisis: roles, surChangement: changerRoles }),
    h("button", { type: "submit", className: "bouton" }, intl.formatMessage({ id: "accounts.create" })),
  );
}

function LigneCompte({ compte, actions, surRefus }: { compte: Compte; actions: ActionsComptes; surRefus: (code: string | undefined) => void }): ReactElement {
  const intl = useIntl();
  const tenus = new Set<string>(compte.roles);
  const [roles, changerRoles] = useState<ReadonlySet<RoleOffert>>(new Set(ROLES_ATTRIBUABLES.filter((r) => tenus.has(r))));
  const enregistrer = async (): Promise<void> => {
    const issue = await actions.changerRoles(compte.id, ROLES_ATTRIBUABLES.filter((r) => roles.has(r)));
    surRefus(issue.ok ? undefined : issue.code);
  };
  const supprimer = async (): Promise<void> => {
    const issue = await actions.supprimer(compte.id);
    surRefus(issue.ok ? undefined : issue.code);
  };
  return h(
    "li",
    { className: "compte", "data-compte": compte.id },
    h("strong", null, compte.id),
    h(
      "p",
      { className: "tableau-date" },
      compte.roles.length === 0 ? intl.formatMessage({ id: "accounts.noRole" }) : compte.roles.map((role) => intl.formatMessage({ id: CLES_ROLES[role] })).join(", "),
    ),
    h(CasesRoles, { choisis: roles, surChangement: changerRoles }),
    h("button", { type: "button", className: "bouton", onClick: enregistrer }, intl.formatMessage({ id: "accounts.save" })),
    // The administrator's account is not offered for deletion.
    compte.admin ? null : h("button", { type: "button", className: "bouton", onClick: supprimer }, intl.formatMessage({ id: "accounts.delete" })),
  );
}

export interface PropsPageComptes {
  source: SourceComptes;
  // The code of a refusal already shown (a test fixes it).
  refusInitial?: string;
}

export function PageComptes({ source, refusInitial }: PropsPageComptes): ReactElement {
  const intl = useIntl();
  const client = useQueryClient();
  const requete = useQuery(optionsComptes(source.lister));
  const [refus, changerRefus] = useState<string | undefined>(refusInitial);
  const actions = actionsDeComptes(source, client);
  const codeListe = requete.isError ? (requete.error instanceof ErreurApi ? requete.error.code : "INTERNAL") : undefined;
  const code = refus ?? codeListe;
  let liste: ReactElement;
  if (requete.data === undefined) {
    liste = requete.isError ? h("span") : h("p", { role: "status" }, intl.formatMessage({ id: "page.loading" }));
  } else if (requete.data.length === 0) {
    liste = h("p", { className: "tableau-date" }, intl.formatMessage({ id: "accounts.empty" }));
  } else {
    liste = h("ul", { className: "liste-fiches" }, requete.data.map((compte) => h(LigneCompte, { key: compte.id, compte, actions, surRefus: changerRefus })));
  }
  return h(
    Fragment,
    null,
    h(BandeauMarque, { titre: intl.formatMessage({ id: "accounts.title" }), famille: "display", taille: "petit" }),
    h(
      "section",
      { className: "page" },
      h("p", { className: "tableau-date" }, intl.formatMessage({ id: "accounts.localNotice" })),
      code === undefined
        ? null
        : refus === undefined
          ? h(ErreurAvecReessai, { code, reessayer: () => void requete.refetch() })
          : h("p", { role: "alert", className: "page-erreur" }, intl.formatMessage({ id: cleErreur(code) })),
      h(FormulaireCreation, { actions, surRefus: changerRefus }),
      liste,
    ),
  );
}
