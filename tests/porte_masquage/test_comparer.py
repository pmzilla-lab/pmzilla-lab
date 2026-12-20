"""
trains-sans-auteur, tranche 2 (tâche 7.1 ; spec tooling-masking-gate ; design D8, D10) : la fonction pure `comparer(prediction, mesure)` de tools/porte_masquage.py.

    bash tests/run_all.sh porte_masquage

Écrit depuis la spécification seule, avant le code. Le module est importé dans chaque test : tant que tools/porte_masquage.py n'existe pas, chaque test échoue seul.
Formes supposées (à confirmer par la revue) : `comparer(prediction: dict, mesure: dict) -> dict` ; entrées = les formes de D8 (la prédiction) et de D9 (la mesure) ; résultat de D10,
`{"format": 1, "conforme": bool, "vues": [{"vue", "ecart_pct", "dans_la_bande", "demasquees", "cause"}]}` ; une entrée de `vues` par vue prédite puis par vue mesurée non prédite ; la clé
`cause` d'une vue conforme n'est pas testée ; `ecart_pct` est un nombre (flottant) en pourcent.
"""
import copy
import unittest

from aide_porte import entree, mesure, outil, prediction


def vue_de(resultat, nom):
    trouvees = [v for v in resultat["vues"] if v["vue"] == nom]
    assert len(trouvees) == 1, f"{nom} : {resultat['vues']}"
    return trouvees[0]


def bande(mini, maxi, vue="v_demo", demasquees="aucune"):
    return prediction([{"vue": vue, "masquees_ecart_pct": {"min": mini, "max": maxi}, "demasquees": demasquees}])


class DansLaBande(unittest.TestCase):
    def test_exemple_de_la_spec_27_et_30_dans_la_bande_0_a_15(self):
        """Scénario « Inside the band » : la bande est 0 à 15 %, 27 cellules masquées sur main et 30 sur la branche, aucune publiée : la vue est conforme."""
        r = outil().comparer(bande(0, 15), mesure(main=27, branche=30))
        self.assertIs(r["conforme"], True)
        self.assertIs(vue_de(r, "v_demo")["dans_la_bande"], True)

    def test_l_ecart_est_celui_de_la_formule_de_d10(self):
        """D10 : « (masquees_branche - masquees_main) / masquees_main × 100 » : 20 puis 22 donne 10."""
        r = outil().comparer(bande(0, 15), mesure(main=20, branche=22))
        self.assertAlmostEqual(vue_de(r, "v_demo")["ecart_pct"], 10.0)

    def test_le_resultat_porte_le_format_1(self):
        """D10 : le résultat est `{"format": 1, "conforme": …, "vues": […]}`."""
        r = outil().comparer(bande(0, 15), mesure())
        self.assertEqual(r["format"], 1)
        self.assertIn("vues", r)

    def test_les_bornes_de_la_bande_sont_dans_la_bande(self):
        """D8 : `min` ≤ `max` définit la bande ; D10 : « must be within the band » : 20 à 23 fait exactement 15, 20 à 20 fait 0 (bande 0 à 15) : conformes."""
        for branche in (20, 23):
            with self.subTest(branche=branche):
                self.assertIs(outil().comparer(bande(0, 15), mesure(main=20, branche=branche))["conforme"], True)

    def test_une_bande_negative_accepte_une_baisse(self):
        """D8 : `masquees_ecart_pct` est « the relative change … in percent » : une baisse de 20 à 18 fait -10, dans la bande -20 à 0."""
        # Au sommet 2 clés masquées sur main sont publiées : seule la prédiction `permises` l'autorise (le compte baisse de deux clés sans autre moyen que publier ou perdre une clé).
        p = bande(-20, 0, demasquees="permises")
        p["decision"] = "R-20261130-99"
        r = outil().comparer(p, mesure(main=20, branche=18, demasquees=2))
        self.assertIs(r["conforme"], True)
        self.assertAlmostEqual(vue_de(r, "v_demo")["ecart_pct"], -10.0)

    def test_zero_sur_zero_est_conforme(self):
        """D10 : « with masquees_main = 0: the change is 0 when masquees_branche is 0 » : conforme dans une bande qui contient 0."""
        r = outil().comparer(bande(0, 15), mesure(main=0, branche=0))
        self.assertIs(r["conforme"], True)
        self.assertAlmostEqual(vue_de(r, "v_demo")["ecart_pct"], 0.0)


class HorsDeLaBande(unittest.TestCase):
    def test_exemple_de_la_spec_27_et_36_hors_bande(self):
        """Scénario « Outside the band » : la même bande 0 à 15 % rencontre 27 et 36 : la vue n'est pas conforme, cause `hors-bande`."""
        r = outil().comparer(bande(0, 15), mesure(main=27, branche=36))
        self.assertIs(r["conforme"], False)
        v = vue_de(r, "v_demo")
        self.assertEqual((v["dans_la_bande"], v["cause"]), (False, "hors-bande"))

    def test_juste_au_dessus_du_maximum_est_refuse_sans_arrondi(self):
        """Exigence « The system SHALL NOT round a change into its band » : 2000 puis 2301 fait 15,05 %, hors de la bande 0 à 15."""
        r = outil().comparer(bande(0, 15), mesure(main=2000, branche=2301))
        self.assertEqual(vue_de(r, "v_demo")["cause"], "hors-bande")

    def test_juste_en_dessous_du_minimum_est_refuse(self):
        """Même exigence : 2000 puis 1999 fait -0,05 %, hors de la bande 0 à 15."""
        r = outil().comparer(bande(0, 15), mesure(main=2000, branche=1999, inconnues=1))
        self.assertEqual(vue_de(r, "v_demo")["cause"], "hors-bande")

    def test_une_baisse_hors_de_la_bande_est_refusee(self):
        """D10 : l'écart doit être dans la bande dans les deux sens : 27 puis 20 (-25,9 %) est hors de la bande 0 à 15."""
        r = outil().comparer(bande(0, 15), mesure(main=27, branche=20, inconnues=7))
        self.assertEqual(vue_de(r, "v_demo")["cause"], "hors-bande")

    def test_une_vue_hors_bande_suffit_pour_refuser_le_tout(self):
        """D10 : « for each view of the prediction » ; conforme seulement si chaque vue l'est."""
        p = prediction([{"vue": "v_a", "masquees_ecart_pct": {"min": 0, "max": 15}, "demasquees": "aucune"},
                        {"vue": "v_b", "masquees_ecart_pct": {"min": 0, "max": 15}, "demasquees": "aucune"}])
        m = mesure(vues=[entree("v_a", main=20, branche=21), entree("v_b", main=20, branche=40)])
        r = outil().comparer(p, m)
        self.assertIs(r["conforme"], False)
        self.assertIs(vue_de(r, "v_a")["dans_la_bande"], True)
        self.assertEqual(vue_de(r, "v_b")["cause"], "hors-bande")


class RienDeMasqueSurMain(unittest.TestCase):
    def test_exemple_de_la_spec_zero_puis_deux_est_ecart_infini(self):
        """Scénario « Nothing masked on main » : 0 cellule masquée sur main et 2 sur la branche : non conforme, cause `ecart-infini`."""
        r = outil().comparer(bande(0, 15), mesure(main=0, branche=2))
        self.assertIs(r["conforme"], False)
        self.assertEqual(vue_de(r, "v_demo")["cause"], "ecart-infini")

    def test_ecart_infini_refuse_quelle_que_soit_la_bande(self):
        """D10 : « reported `ecart-infini` and refuses, whatever the band » : même une bande -1000 à 1000000."""
        r = outil().comparer(bande(-1000, 1000000), mesure(main=0, branche=2))
        self.assertEqual(vue_de(r, "v_demo")["cause"], "ecart-infini")
        self.assertIs(r["conforme"], False)


class CellulesPubliees(unittest.TestCase):
    def test_aucune_refuse_une_cellule_publiee(self):
        """D10 : « `demasquees` must be 0 when the prediction says `aucune` » : une cellule publiée dans la bande est refusée, cause `demasquees-interdites`."""
        r = outil().comparer(bande(0, 15, demasquees="aucune"), mesure(main=27, branche=28, demasquees=1))   # une clé de main publiée, deux nouvelles masquées
        self.assertIs(r["conforme"], False)
        self.assertEqual(vue_de(r, "v_demo")["cause"], "demasquees-interdites")

    def test_aucune_accepte_zero_cellule_publiee(self):
        """D10 : zéro cellule publiée avec `aucune` : conforme."""
        self.assertIs(outil().comparer(bande(0, 15, demasquees="aucune"), mesure(main=27, branche=28, demasquees=0))["conforme"], True)

    def test_permises_accepte_des_cellules_publiees_avec_decision(self):
        """D8 : `permises` (avec une décision de l'auteur) autorise des cellules publiées ; D10 ne les refuse que pour `aucune`."""
        p = bande(0, 15, demasquees="permises")
        p["decision"] = "R-20261130-99"
        self.assertIs(outil().comparer(p, mesure(main=27, branche=28, demasquees=3))["conforme"], True)

    def test_aucune_avec_une_cle_inconnue_n_est_jamais_conforme(self):
        """B2 de la revue (tour 2), au format par clé : une clé masquée sur main sans ligne au sommet (inconnue) avec `aucune` : la vue n'est pas conforme, cause `demasquees-inconnues`, même dans la bande."""
        r = outil().comparer(bande(0, 15, demasquees="aucune"), mesure(main=27, branche=28, inconnues=1))
        self.assertIs(r["conforme"], False)
        self.assertEqual(vue_de(r, "v_demo")["cause"], "demasquees-inconnues")

    def test_permises_avec_une_cle_inconnue_reste_conforme(self):
        """B2 : la clé inconnue ne pèse que sur `aucune` ; avec `permises` la vue dans la bande reste conforme."""
        p = bande(0, 15, demasquees="permises")
        p["decision"] = "R-20261130-99"
        self.assertIs(outil().comparer(p, mesure(main=27, branche=28, inconnues=1))["conforme"], True)

    def test_un_ecart_de_bande_garde_sa_cause_meme_avec_une_cle_inconnue(self):
        """B2 : la cause d'un vrai écart (`hors-bande`) n'est pas masquée par la clé inconnue."""
        r = outil().comparer(bande(0, 15, demasquees="aucune"), mesure(main=27, branche=40, inconnues=1))
        self.assertEqual(vue_de(r, "v_demo")["cause"], "hors-bande")

    def test_analyser_lignes_ne_lit_pas_la_marque_d_inconnu(self):
        """Remplace le test de l'ancien format (la marque « - » lue comme inconnue) : au format par clé, une ligne de compte à trois nombres ou terminée par « - » n'est pas lue (une ligne d'une autre forme),
        la ligne de compte à deux nombres l'est."""
        lues = outil().analyser_lignes("ci_passage : mesure masquage : v_demo : 100 27 -\nci_passage : mesure masquage : v_a : 10 2 0\nci_passage : mesure masquage : v_b : 10 2\n")
        self.assertEqual(sorted(lues), ["v_b"])
        self.assertEqual((lues["v_b"]["cellules"], lues["v_b"]["masquees"]), (10, 2))

    def test_permises_ne_dispense_pas_de_la_bande(self):
        """D10 : la bande s'applique à chaque vue, quelle que soit la valeur de `demasquees`."""
        p = bande(0, 15, demasquees="permises")
        p["decision"] = "R-20261130-99"
        self.assertEqual(vue_de(outil().comparer(p, mesure(main=27, branche=40, demasquees=3)), "v_demo")["cause"], "hors-bande")


class VuesAbsentesOuNonPredites(unittest.TestCase):
    def test_une_vue_predite_absente_de_la_mesure_est_refusee(self):
        """D10 : « the view must be in the measure » ; cause `vue-absente-de-la-mesure` (D9 : « refused, never guessed »)."""
        r = outil().comparer(bande(0, 15, vue="v_autre"), mesure(vue="v_demo"))
        self.assertIs(r["conforme"], False)
        self.assertEqual(vue_de(r, "v_autre")["cause"], "vue-absente-de-la-mesure")

    def test_une_vue_mesuree_non_predite_est_rapportee_et_refusee(self):
        """D10 : « A view of the measure absent from the prediction is reported and refuses (the prediction is the closed list) » ; cause `vue-non-predite`."""
        m = mesure(vues=[entree("v_demo", main=27, branche=28), entree("v_en_plus", cellules=50, main=5, branche=5)])
        r = outil().comparer(bande(0, 15), m)
        self.assertIs(r["conforme"], False)
        self.assertEqual(vue_de(r, "v_en_plus")["cause"], "vue-non-predite")
        self.assertIs(vue_de(r, "v_demo")["dans_la_bande"], True)

    def test_une_prediction_et_une_mesure_sans_vue_ne_font_pas_planter(self):
        """Bord (sans phrase de la spec propre, D10 « for each view ») : aucune vue des deux côtés ne lève pas d'exception ; le résultat a une liste `vues` vide."""
        r = outil().comparer(prediction([]), mesure(vues=[]))
        self.assertEqual(r["vues"], [])


class Purete(unittest.TestCase):
    def test_les_entrees_ne_sont_pas_modifiees(self):
        """D10 : « One pure function »."""
        p, m = bande(0, 15), mesure(main=27, branche=36)
        avant = (copy.deepcopy(p), copy.deepcopy(m))
        outil().comparer(p, m)
        self.assertEqual((p, m), avant)

    def test_deux_appels_donnent_le_meme_resultat(self):
        """D10 : « One pure function » : pas d'état entre les appels."""
        p, m = bande(0, 15), mesure(main=27, branche=36)
        self.assertEqual(outil().comparer(p, m), outil().comparer(p, m))


if __name__ == "__main__":
    unittest.main()
