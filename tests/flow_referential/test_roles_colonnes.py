"""
Tests des drapeaux de colonne de tools/flow_referential.py (change des rôles de colonne du référentiel, tâche 3.1, conception R2 à R5 ; le rôle de colonne
est retiré par le change mothra-cycle-preparation-removal, D5), sans base :
`Colonne.engagement_epic` et `Statut.gouvernance` avec leurs défauts, le code `epic_commitment_column`
ajouté après les six des définitions (les quinze codes d'avant gardent leur ordre), aucune valeur dans un message (chaînes sentinelles),
et `ecrire` avec une fausse connexion : les insertions portent le rôle et les deux drapeaux, aucune instruction pour un référentiel refusé.

    bash tests/run_all.sh flow_referential
"""
from __future__ import annotations

import dataclasses
import re
import sys
import unittest
from pathlib import Path

DOSSIER = Path(__file__).resolve().parent
sys.path.insert(0, str(DOSSIER))
sys.path.insert(0, str(DOSSIER.parents[1] / "tools"))
import flow_referential as fr  # noqa: E402
import test_flow_referential as base  # noqa: E402

CODES_D_AVANT = base.CODES[:15]               # les quinze codes d'avant : neuf du référentiel, six des définitions
CODES_ROLES = ("epic_commitment_column",)
PREFIXE_MESSAGE = base.PREFIXE_MESSAGE


def avec_colonne(ref: fr.Referentiel, indice: int, **changements) -> fr.Referentiel:
    return base.remplacer(ref, "colonnes", indice, **changements)


def constats(ref: fr.Referentiel) -> list[str]:
    return list(fr.valider(ref, base.declarees(ref)))


class Defauts(unittest.TestCase):
    def test_colonne_sans_role_ni_drapeau_par_defaut(self):
        c = fr.Colonne("t-col", 1, True, False, False, True)
        self.assertFalse(hasattr(c, "role"))
        self.assertIs(c.engagement_epic, False)

    def test_statut_sans_drapeau_de_gouvernance_par_defaut(self):
        self.assertIs(fr.Statut("t-st", "t-col").gouvernance, False)

    def test_les_champs_nouveaux_sont_en_fin_de_structure(self):
        # les appels positionnels existants gardent leur sens
        self.assertEqual([f.name for f in dataclasses.fields(fr.Colonne)][:6],
                         ["nom", "position", "depart", "revue_passee", "pret", "active"])
        self.assertEqual([f.name for f in dataclasses.fields(fr.Statut)][:2], ["statut", "colonne"])

    def test_le_referentiel_de_base_reste_valide_sans_role(self):
        self.assertEqual(constats(base.valide()), [])


class Codes(unittest.TestCase):
    def test_le_code_vient_apres_les_six_des_definitions(self):
        self.assertEqual(tuple(fr.CODES), CODES_D_AVANT + CODES_ROLES)
        self.assertNotIn("column_role", fr.CODES)

    def test_les_quinze_codes_d_avant_gardent_leur_ordre(self):
        self.assertEqual(len(CODES_D_AVANT), 15)
        self.assertEqual(tuple(fr.CODES[:15]), CODES_D_AVANT)

    def test_le_code_est_distinct_du_code_des_drapeaux_des_statuts_de_flux(self):
        self.assertNotIn("commitment_flag", CODES_ROLES)
        self.assertIn("commitment_flag", fr.CODES)


class EpicCommitmentColumn(unittest.TestCase):
    def test_aucune_colonne_marquee_valide(self):
        self.assertEqual(constats(base.valide()), [])

    def test_une_colonne_marquee_valide(self):
        for indice in range(4):
            with self.subTest(indice=indice):
                self.assertEqual(constats(avec_colonne(base.valide(), indice, engagement_epic=True)), [])

    def test_deux_colonnes_marquees(self):
        ref = avec_colonne(avec_colonne(base.valide(), 1, engagement_epic=True), 3, engagement_epic=True)
        self.assertEqual(constats(ref), ["epic_commitment_column"])

    def test_trois_colonnes_marquees_un_seul_constat(self):
        ref = base.valide()
        for indice in (0, 1, 3):
            ref = avec_colonne(ref, indice, engagement_epic=True)
        self.assertEqual(constats(ref), ["epic_commitment_column"])

    def test_le_drapeau_n_est_deduit_d_aucun_autre(self):
        # la colonne de départ, Ready ou « revue passée » sans le drapeau : valide, sans colonne d'engagement
        ref = base.valide()
        self.assertFalse(any(c.engagement_epic for c in ref.colonnes))
        self.assertEqual(constats(ref), [])

    def test_le_drapeau_se_combine_avec_les_autres_drapeaux(self):
        ref = avec_colonne(base.valide(), 2, engagement_epic=True)     # la colonne Ready
        self.assertEqual(constats(ref), [])


class Gouvernance(unittest.TestCase):
    def test_statut_de_gouvernance_apres_la_colonne_d_engagement_valide(self):
        ref = avec_colonne(base.valide(), 1, engagement_epic=True)
        statuts = list(ref.statuts)
        statuts[2] = fr.Statut("t-st-c", "t-col-c", gouvernance=True)      # colonne 3, après la colonne 2 marquée
        ref = dataclasses.replace(ref, statuts=tuple(statuts))
        self.assertEqual(constats(ref), [])

    def test_statut_de_gouvernance_avant_la_colonne_d_engagement_valide(self):
        ref = avec_colonne(base.valide(), 2, engagement_epic=True)
        statuts = list(ref.statuts)
        statuts[0] = fr.Statut("t-st-a", "t-col-a", gouvernance=True)
        ref = dataclasses.replace(ref, statuts=tuple(statuts))
        self.assertEqual(constats(ref), [])

    def test_statut_de_gouvernance_sans_colonne_d_engagement_valide(self):
        statuts = list(base.valide().statuts)
        statuts[1] = fr.Statut("t-st-b", "t-col-b", gouvernance=True)
        self.assertEqual(constats(dataclasses.replace(base.valide(), statuts=tuple(statuts))), [])

    def test_le_drapeau_d_un_statut_ne_change_pas_les_autres_regles(self):
        statuts = list(base.valide().statuts)
        statuts.append(fr.Statut("t-st-a", "t-col-b", gouvernance=True))       # un statut donné deux fois reste refusé
        self.assertEqual(constats(dataclasses.replace(base.valide(), statuts=tuple(statuts))), ["status_column"])


class Constats(unittest.TestCase):

    def test_le_nouveau_code_suit_les_anciens(self):
        ref = avec_colonne(avec_colonne(base.valide(), 0, depart=False), 1, engagement_epic=True)
        ref = avec_colonne(ref, 2, engagement_epic=True)
        self.assertEqual(constats(ref), ["start_column", "epic_commitment_column"])

    def test_aucun_message_ne_porte_une_valeur(self):
        ref = avec_colonne(base.valide(), 0, engagement_epic=True)
        ref = base.remplacer(ref, "colonnes", 1, nom="SENTINELLE-COLONNE", engagement_epic=True)
        ref = dataclasses.replace(ref, statuts=(fr.Statut("SENTINELLE-STATUT", "SENTINELLE-COLONNE", gouvernance=True),))
        conn = base.FausseConnexion()
        with self.assertRaises(fr.ReferentielInvalide) as refus:
            fr.ecrire(conn, ref, base.declarees(ref))
        message = str(refus.exception)
        for sentinelle in ("SENTINELLE-COLONNE", "SENTINELLE-STATUT"):
            self.assertNotIn(sentinelle, message)
        self.assertIn("epic_commitment_column", message)
        self.assertTrue(message.startswith(PREFIXE_MESSAGE))


def _colonnes_et_valeurs(sql: str, params) -> dict:
    """Les valeurs d'un INSERT rangées par nom de colonne (la liste des colonnes est lue dans l'instruction)."""
    noms = [n.strip() for n in re.search(r"\(([^)]*)\)\s*VALUES", sql).group(1).split(",")]
    return dict(zip(noms, params))


class Ecrire(unittest.TestCase):
    def ref_avec_roles(self) -> fr.Referentiel:
        ref = avec_colonne(base.valide(), 3, engagement_epic=True)
        statuts = list(ref.statuts)
        statuts[0] = fr.Statut("t-st-a", "t-col-a", gouvernance=True)
        return dataclasses.replace(ref, statuts=tuple(statuts))

    def inserts(self, conn, table: str):
        return [(sql, params) for sql, params in zip(conn.instructions, conn.parametres)
                if re.match(rf"INSERT INTO flow\.{table}\b", sql)]

    def test_les_insertions_de_colonnes_portent_le_drapeau_et_aucun_role(self):
        conn = base.FausseConnexion()
        ref = self.ref_avec_roles()
        fr.ecrire(conn, ref, base.declarees(ref))
        lignes = [_colonnes_et_valeurs(sql, params) for sql, params in self.inserts(conn, "ref_dw_columns")]
        self.assertEqual(len(lignes), 4)
        for ligne in lignes:
            self.assertNotIn("column_role", ligne)
            self.assertIn("is_epic_commitment", ligne)
        par_nom = {ligne["name"]: ligne for ligne in lignes}
        self.assertEqual({n: l["is_epic_commitment"] for n, l in par_nom.items()},
                         {"t-col-a": False, "t-col-b": False, "t-col-c": False, "t-col-d": True})

    def test_les_insertions_de_colonnes_gardent_les_quatre_drapeaux_d_avant(self):
        conn = base.FausseConnexion()
        ref = self.ref_avec_roles()
        fr.ecrire(conn, ref, base.declarees(ref))
        par_nom = {l["name"]: l for l in (_colonnes_et_valeurs(s, p) for s, p in self.inserts(conn, "ref_dw_columns"))}
        self.assertEqual((par_nom["t-col-a"]["is_start"], par_nom["t-col-a"]["is_active"], par_nom["t-col-c"]["is_ready"]),
                         (True, True, True))
        self.assertEqual(par_nom["t-col-b"]["is_review_passed"], True)

    def test_les_insertions_de_statuts_portent_le_drapeau_de_gouvernance(self):
        conn = base.FausseConnexion()
        ref = self.ref_avec_roles()
        fr.ecrire(conn, ref, base.declarees(ref))
        lignes = [_colonnes_et_valeurs(sql, params) for sql, params in self.inserts(conn, "ref_dw_statuses")]
        self.assertEqual(len(lignes), 4)
        self.assertTrue(all("is_governance" in ligne for ligne in lignes))
        self.assertEqual({l["status"]: l["is_governance"] for l in lignes},
                         {"t-st-a": True, "t-st-b": False, "t-st-c": False, "t-st-d": False})

    def test_sans_colonne_marquee_les_insertions_portent_des_drapeaux_faux_et_aucun_role(self):
        conn = base.FausseConnexion()
        ref = base.valide()
        fr.ecrire(conn, ref, base.declarees(ref))
        colonnes = [_colonnes_et_valeurs(s, p) for s, p in self.inserts(conn, "ref_dw_columns")]
        statuts = [_colonnes_et_valeurs(s, p) for s, p in self.inserts(conn, "ref_dw_statuses")]
        self.assertTrue(all("column_role" not in l and l["is_epic_commitment"] is False for l in colonnes))
        self.assertTrue(all(l["is_governance"] is False for l in statuts))

    def test_un_referentiel_refuse_n_envoie_aucune_instruction(self):
        for ref in (avec_colonne(avec_colonne(base.valide(), 0, engagement_epic=True), 1, engagement_epic=True),
                    avec_colonne(base.valide(), 0, depart=False)):
            with self.subTest():
                conn = base.FausseConnexion()
                with self.assertRaises(fr.ReferentielInvalide):
                    fr.ecrire(conn, ref, base.declarees(ref))
                self.assertEqual(conn.instructions, [])
                self.assertEqual(conn.evenements, [])

    def test_le_nombre_d_insertions_et_l_ordre_ne_changent_pas(self):
        conn = base.FausseConnexion()
        ref = self.ref_avec_roles()
        fr.ecrire(conn, ref, base.declarees(ref))
        insertions = [s for s in conn.ecritures() if s.startswith("INSERT")]
        self.assertEqual(len(insertions), 1 + len(ref.etiquettes) + len(ref.colonnes) + len(ref.statuts))
        self.assertTrue(insertions[-1].startswith("INSERT INTO flow.ref_state"))


if __name__ == "__main__":
    unittest.main()
