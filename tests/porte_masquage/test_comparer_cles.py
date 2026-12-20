"""
masking-cross-measure, tâche 1.2 (spec tooling-masking-gate ; design D1, D3, D4, D5) : le compte croisé par clé, le mode sans prédiction, la vue nouvelle, `analyser_lignes` et `assembler_mesure`
de tools/porte_masquage.py.

    bash tests/run_all.sh porte_masquage

Écrit depuis la spécification seule, avant le code. Formes supposées : voir tests/porte_masquage/aide_cles.py.
"""
import copy
import unittest

from aide_cles import cle, empreinte, masquees, mesure_cles, publiees, texte_arbre, vue_mesure
from aide_porte import outil, prediction


def vue_de(resultat, nom="v_demo"):
    trouvees = [v for v in resultat["vues"] if v["vue"] == nom]
    assert len(trouvees) == 1, resultat["vues"]
    return trouvees[0]


def invariant(*vues):
    return outil().comparer(None, mesure_cles(*vues))


def predite(demasquees="aucune", mini=0, maxi=15, vue="v_demo"):
    return prediction([{"vue": vue, "masquees_ecart_pct": {"min": mini, "max": maxi}, "demasquees": demasquees}])


class CompteCroise(unittest.TestCase):
    def test_cellule_echangee_a_compte_egal(self):
        """Scénario « Cell swapped at equal count » : même nombre de masquées, mais une clé masquée sur main est publiée au sommet et une autre est masquée à la place : demasquees 1, cause `demasquees-interdites`."""
        r = invariant(vue_mesure(main=masquees(1, 2) + publiees(3), branche=masquees(1, 3) + publiees(2)))
        v = vue_de(r)
        self.assertEqual((v["demasquees"], v["inconnues"], v["cause"]), (1, 0, "demasquees-interdites"))
        self.assertIs(r["conforme"], False)

    def test_branche_neutre(self):
        """Scénario « Neutral branch » : chaque clé masquée sur main est masquée au sommet : demasquees 0, inconnues 0, aucune cause."""
        r = invariant(vue_mesure(main=masquees(1, 2) + publiees(3), branche=masquees(1, 2) + publiees(3)))
        v = vue_de(r)
        self.assertEqual((v["demasquees"], v["inconnues"], v["cause"]), (0, 0, None))
        self.assertIs(r["conforme"], True)

    def test_cle_absente_au_sommet(self):
        """Scénario « Key absent at the tip » : une clé masquée sur main sans ligne au sommet, aucune clé publiée : inconnues 1, cause `demasquees-inconnues`."""
        r = invariant(vue_mesure(main=masquees(1, 2), branche=masquees(1)))
        v = vue_de(r)
        self.assertEqual((v["demasquees"], v["inconnues"], v["cause"]), (0, 1, "demasquees-inconnues"))
        self.assertIs(r["conforme"], False)

    def test_cle_ambigue_a_main_ou_au_sommet(self):
        """Scénario « Ambiguous key » : la même clé (vue, colonne, empreinte) deux fois dans un arbre : elle compte dans `inconnues`, la porte n'est pas conforme."""
        a_main = invariant(vue_mesure(main=masquees(1) + masquees(1) + publiees(2), branche=masquees(1) + publiees(2)))
        self.assertEqual((vue_de(a_main)["inconnues"], a_main["conforme"]), (1, False))
        au_sommet = invariant(vue_mesure(main=masquees(1, 2), branche=masquees(1) + masquees(1) + masquees(2)))
        self.assertEqual((vue_de(au_sommet)["inconnues"], vue_de(au_sommet)["cause"]), (1, "demasquees-inconnues"))

    def test_plus_de_masquage_n_est_jamais_une_cause(self):
        """Scénario « More masking » : le sommet masque toutes les clés masquées sur main et une de plus : aucune cause."""
        r = invariant(vue_mesure(main=masquees(1, 2) + publiees(3), branche=masquees(1, 2, 3)))
        v = vue_de(r)
        self.assertEqual((v["demasquees"], v["inconnues"], v["cause"]), (0, 0, None))

    def test_une_cle_publiee_l_emporte_sur_une_cle_inconnue(self):
        """D3 : `demasquees-interdites` quand demasquees > 0, sinon `demasquees-inconnues` : un refus plutôt qu'une impossibilité."""
        r = invariant(vue_mesure(main=masquees(1, 2, 3), branche=masquees(1) + publiees(2)))
        v = vue_de(r)
        self.assertEqual((v["demasquees"], v["inconnues"], v["cause"]), (1, 1, "demasquees-interdites"))

    def test_la_colonne_fait_partie_de_la_cle(self):
        """D1 : la clé est (vue, colonne, empreinte) : la même empreinte dans une autre colonne n'est pas la même cellule."""
        r = invariant(vue_mesure(main=masquees(1, colonne="a"), branche=publiees(1, colonne="a") + masquees(1, colonne="b")))
        self.assertEqual((vue_de(r)["demasquees"], vue_de(r)["cause"]), (1, "demasquees-interdites"))

    def test_une_cle_publiee_sur_main_n_est_pas_surveillee(self):
        """Seules les clés masquées sur main comptent : une cellule publiée sur main puis masquée au sommet, ou absente, ne cause rien."""
        r = invariant(vue_mesure(main=publiees(1, 2) + masquees(3), branche=masquees(1) + masquees(3)))
        self.assertIsNone(vue_de(r)["cause"])

    def test_aucun_compte_de_masquees_ne_decide(self):
        """Exigence « SHALL NOT decide from numbers of masked cells » : des comptes faux (cle_* identiques) ne changent pas la décision des clés."""
        entree = vue_mesure(main=masquees(1, 2), branche=masquees(1) + publiees(2))
        entree["masquees_main"], entree["masquees_branche"] = 2, 2      # compte égal : le nombre ne dit rien
        self.assertEqual(vue_de(invariant(entree))["cause"], "demasquees-interdites")

    def test_une_vue_de_main_absente_du_sommet_a_toutes_ses_cles_inconnues(self):
        """D3 : « A view of `main` absent from the tip's measure has all its masked keys unknown »."""
        r = invariant(vue_mesure(vue="v_perdue", main=masquees(1, 2) + publiees(3), branche=None))
        v = vue_de(r, "v_perdue")
        self.assertEqual((v["demasquees"], v["inconnues"], v["cause"]), (0, 2, "demasquees-inconnues"))
        self.assertIs(r["conforme"], False)

    def test_une_vue_de_main_sans_cle_masquee_absente_du_sommet_ne_cause_rien(self):
        r = invariant(vue_mesure(vue="v_perdue", main=publiees(3), branche=None))
        self.assertEqual((vue_de(r, "v_perdue")["inconnues"], vue_de(r, "v_perdue")["cause"]), (0, None))

    def test_les_entiers_demasquees_et_inconnues_sont_toujours_presents(self):
        r = invariant(vue_mesure(main=masquees(1), branche=masquees(1)))
        for cle_ in ("demasquees", "inconnues"):
            self.assertIs(type(vue_de(r)[cle_]), int)

    def test_le_mode_est_invariant_sans_prediction_et_prediction_avec(self):
        m = mesure_cles(vue_mesure(main=masquees(1), branche=masquees(1)))
        self.assertEqual(outil().comparer(None, m)["mode"], "invariant")
        self.assertEqual(outil().comparer(predite(), m)["mode"], "prediction")

    def test_pure_les_entrees_ne_changent_pas(self):
        m = mesure_cles(vue_mesure(main=masquees(1, 2), branche=masquees(1) + publiees(2)))
        avant = copy.deepcopy(m)
        outil().comparer(None, m)
        self.assertEqual(m, avant)


class ModeInvariantSansBande(unittest.TestCase):
    def test_sans_prediction_aucune_bande_n_est_appliquee(self):
        """D4 : « every view of `main` is checked by D3, without band » : 2 masquées sur main, 30 au sommet (toutes les clés de main masquées) : conforme."""
        beaucoup = masquees(*range(1, 31))
        r = invariant(vue_mesure(main=masquees(1, 2), branche=beaucoup))
        self.assertIs(r["conforme"], True)

    def test_zero_masquee_sur_main_n_est_pas_un_ecart_infini(self):
        r = invariant(vue_mesure(main=publiees(1, 2), branche=masquees(1, 2)))
        self.assertIsNone(vue_de(r)["cause"])


class PredictionAucuneDecidee(unittest.TestCase):
    def test_aucune_dans_la_bande_avec_cles_neutres_est_conforme(self):
        """Scénario « Predicted aucune now decided » : la vue prédite `aucune` est dans sa bande, demasquees 0 et inconnues 0 : conforme, jamais `demasquees-inconnues`."""
        main = masquees(*range(1, 28)) + publiees(*range(100, 173))
        branche = masquees(*range(1, 31)) + publiees(*range(100, 170))
        r = outil().comparer(predite(), mesure_cles(vue_mesure(main=main, branche=branche)))
        v = vue_de(r)
        self.assertEqual((v["demasquees"], v["inconnues"], v["cause"]), (0, 0, None))
        self.assertIs(r["conforme"], True)

    def test_aucune_avec_une_cle_publiee_dans_la_bande_est_refusee(self):
        main = masquees(*range(1, 28)) + publiees(*range(100, 173))
        branche = masquees(*range(2, 31)) + publiees(1, *range(100, 170))      # la clé 1 est publiée, 29 masquées (dans 0 à 15 %)
        r = outil().comparer(predite(), mesure_cles(vue_mesure(main=main, branche=branche)))
        self.assertEqual((vue_de(r)["cause"], vue_de(r)["demasquees"]), ("demasquees-interdites", 1))

    def test_aucune_avec_une_cle_inconnue_n_est_jamais_conforme(self):
        # Dans la bande 0 à 15 (la bande passe avant l'inconnu, spec : « SHALL NOT … let an unknown key hide a gap of band ») : 20 masquées sur main, 20 au sommet dont la clé 20 de main absente.
        r = outil().comparer(predite(), mesure_cles(vue_mesure(main=masquees(*range(1, 21)), branche=masquees(*range(1, 20)) + masquees(100))))
        self.assertEqual((vue_de(r)["cause"], vue_de(r)["inconnues"], r["conforme"]), ("demasquees-inconnues", 1, False))

    def test_la_bande_reste_appliquee_avec_une_prediction(self):
        """Exigence « SHALL NOT … let an unknown key hide a gap of band » : hors bande et clé inconnue : la cause est `hors-bande`."""
        main = masquees(*range(1, 28))
        branche = masquees(*range(1, 26)) + masquees(*range(200, 220))      # 45 masquées dont 2 clés de main absentes
        r = outil().comparer(predite(), mesure_cles(vue_mesure(main=main, branche=branche)))
        self.assertEqual(vue_de(r)["cause"], "hors-bande")

    def test_permises_accepte_une_cle_publiee_dans_la_bande(self):
        p = predite(demasquees="permises")
        p["decision"] = "R-20261130-99"
        main = masquees(1, 2, 3, 4, 5)
        r = outil().comparer(p, mesure_cles(vue_mesure(main=main, branche=masquees(2, 3, 4, 5, 6) + publiees(1))))
        self.assertIs(r["conforme"], True)


class VueNouvelle(unittest.TestCase):
    def nouvelle(self, dans_contrat=True, branche=None):
        return vue_mesure(vue="v_neuve", main=None, branche=masquees(1, 2) + publiees(3) if branche is None else branche, dans_contrat=dans_contrat)

    def test_vue_nouvelle_dans_le_contrat_passe_sans_bloquer(self):
        """Scénario « New view in the contract » : cause `vue-nouvelle` (non bloquante), la porte reste conforme."""
        r = invariant(self.nouvelle())
        v = vue_de(r, "v_neuve")
        self.assertEqual(v["cause"], "vue-nouvelle")
        self.assertIs(r["conforme"], True)

    def test_vue_nouvelle_hors_du_contrat_est_refusee(self):
        """Scénario « New view outside the contract » : cause `vue-non-predite`, non conforme."""
        r = invariant(self.nouvelle(dans_contrat=False))
        self.assertEqual((vue_de(r, "v_neuve")["cause"], r["conforme"]), ("vue-non-predite", False))

    def test_les_deux_modes_donnent_la_meme_decision(self):
        """D5 : « in both modes »."""
        for p in (None, predite(vue="v_autre")):
            with self.subTest(mode="invariant" if p is None else "prediction"):
                m = mesure_cles(vue_mesure(vue="v_autre", main=masquees(1), branche=masquees(1)), self.nouvelle())
                r = outil().comparer(p, m)
                self.assertEqual(vue_de(r, "v_neuve")["cause"], "vue-nouvelle")
                self.assertIs(r["conforme"], True)
                m2 = mesure_cles(vue_mesure(vue="v_autre", main=masquees(1), branche=masquees(1)), self.nouvelle(dans_contrat=False))
                self.assertEqual(vue_de(outil().comparer(p, m2), "v_neuve")["cause"], "vue-non-predite")

    def test_une_vue_nouvelle_ne_compte_pas_zero_masquee_sur_main(self):
        """Exigence « SHALL NOT count a new view as 0 masked cells on `main` » : ni `ecart-infini`, ni compte nul sur main dans la mesure assemblée."""
        r = outil().comparer(predite(vue="v_neuve"), mesure_cles(self.nouvelle()))
        self.assertNotEqual(vue_de(r, "v_neuve")["cause"], "ecart-infini")
        vues = outil().assembler_mesure({}, outil().analyser_lignes(texte_arbre({"v_neuve": (10, masquees(1, 2) + publiees(3))})))
        self.assertIsNone(vues[0]["masquees_main"])
        self.assertIsNone(vues[0]["cles_main"])


class AnalyserLignes(unittest.TestCase):
    def test_lit_les_lignes_de_compte_et_de_cle(self):
        """D3 : `analyser_lignes` lit les deux formes (compte `<cellules> <masquees>` sans marque, clé `<colonne> : <empreinte> : <état>`)."""
        cles = masquees(1, 2) + publiees(3)
        lues = outil().analyser_lignes(texte_arbre({"v_demo": (100, cles), "v_b": (5, [])}))
        self.assertEqual(lues["v_demo"]["cellules"], 100)
        self.assertEqual(lues["v_demo"]["masquees"], 2)
        self.assertEqual(sorted(tuple(c) for c in lues["v_demo"]["cles"]), sorted(cles))
        self.assertEqual((lues["v_b"]["cellules"], lues["v_b"]["masquees"], list(lues["v_b"]["cles"])), (5, 0, []))

    def test_la_marque_d_inconnu_n_existe_plus(self):
        """Scénario « No unknown mark » : une ligne de compte terminée par `-` n'est plus une ligne de mesure (aucune vue lue)."""
        self.assertEqual(outil().analyser_lignes("ci_passage : mesure masquage : v_demo : 100 27 -\n"), {})

    def test_une_ligne_a_trois_nombres_n_est_pas_une_ligne_de_mesure(self):
        self.assertEqual(outil().analyser_lignes("ci_passage : mesure masquage : v_demo : 100 27 0\n"), {})

    def test_une_empreinte_mal_formee_n_est_pas_une_cle(self):
        lues = outil().analyser_lignes("ci_passage : mesure masquage : v_demo : 10 1\nci_passage : cle masquage : v_demo : tickets : ABC : masquee\n")
        self.assertEqual(list(lues.get("v_demo", {}).get("cles", [])), [])


class Assembler(unittest.TestCase):
    def test_assemble_main_sommet_et_vues_perdues(self):
        """D3, D5 : une entrée par vue de main ou du sommet ; une vue de main absente du sommet a ses clés de branche à None (toutes inconnues), une vue du sommet absente de main a celles de main à None."""
        sur_main = outil().analyser_lignes(texte_arbre({"v_commune": (10, masquees(1) + publiees(2)), "v_perdue": (10, masquees(7))}))
        sur_sommet = outil().analyser_lignes(texte_arbre({"v_commune": (10, masquees(1, 2)), "v_neuve": (4, masquees(9))}))
        vues = {v["vue"]: v for v in outil().assembler_mesure(sur_main, sur_sommet)}
        self.assertEqual(set(vues), {"v_commune", "v_perdue", "v_neuve"})
        self.assertEqual((vues["v_commune"]["masquees_main"], vues["v_commune"]["masquees_branche"]), (1, 2))
        self.assertIsNone(vues["v_perdue"]["cles_branche"])
        self.assertIsNone(vues["v_perdue"]["masquees_branche"])
        self.assertIsNone(vues["v_neuve"]["cles_main"])


if __name__ == "__main__":
    unittest.main()
