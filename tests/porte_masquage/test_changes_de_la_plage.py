"""
masking-gate-simple-flow, taches 1.1 et 1.2 (spec tooling-masking-gate ; design D1, D2 ; R-20261216-45) : la porte trouve les changes d'une branche par le contenu de sa plage, jamais par le nom de
la branche, et n'applique une prediction qu'au change propre de la branche.

    bash tests/run_all.sh porte_masquage

Ecrit depuis la specification seule, avant le code. Depot jetable avec un distant (aide_porte.py, aide_plage.py), mesure remplacee en memoire quand le scenario porte sur le mode, jamais de base reelle.
Les noms des fonctions de lecture ne sont pas supposes (H-6) : on lit le resultat de porte(...).
"""
import unittest
from unittest import mock

from aide_plage import AvecPlage, FICHIER, LIBRE, PERMISES, PRED0, REF, ar, ch
from aide_porte import entree, mesure, outil


class ChangesDeLaPlage(AvecPlage):
    """D1 : les changes lus des chemins de git diff --name-status -M <base> <tip> sous openspec/changes/, archive comprise, les deux chemins d'un renommage compris."""

    def test_nom_de_branche_sans_rapport_avec_le_change(self):
        """Scenario « Branch name unrelated to the change »."""
        r = self.lire(self.branche({ch("masking-example"): "spec\n"}, "feat/correctif-nuit"))
        self.assertEqual(r.get("changes"), ["masking-example"])

    def test_change_archive_dans_la_branche(self):
        """Scenario « Change archived in the branch » : le dossier du change passe sous l'archive datee."""
        self.poser({ch("masking-example"): "spec\n"})
        r = self.lire(self.branche({ch("masking-example"): None, ar("masking-example", "2026-12-20"): "spec\n"}))
        self.assertEqual(r.get("changes"), ["masking-example"])

    def test_aucun_change_dans_la_plage(self):
        """Scenario « No change in the range » : changes vide, aucune prediction appliquee, l'invariant par defaut."""
        r = self.lire_avec_mesure(self.branche({"tools/x.txt": "x\n"}))
        self.assertEqual((r.get("changes"), r.get("prediction_appliquee", "absent")), ([], None))
        self.assertEqual(r["comparaison"]["mode"], "invariant")

    def test_le_nom_de_la_branche_n_est_jamais_lu(self):
        """Scenario « Branch name never read » : une branche nommee comme le change de main (avec la fin -t2) qui ne touche aucun change : aucun change lu, invariant (l'ancien code lisait le nom)."""
        r = self.lire_avec_mesure(self.branche({"tools/x.txt": "x\n"}, "feat/demo-change-t2"), "feat/demo-change-t2")
        self.assertEqual(r.get("changes"), [])
        self.assertEqual(r["comparaison"]["mode"], "invariant")

    def test_deux_branches_au_meme_sommet_donnent_le_meme_resultat(self):
        """Scenario « Branch name never read » : feat/a et fix/b-t2 au meme sommet : memes changes, meme resultat (hors le nom de la branche)."""
        sommet = self.branche({ch("masking-example"): "spec\n"}, "feat/a")
        self.depot.git("branch", "fix/b-t2", sommet)
        a, b = self.lire(sommet, "feat/a"), self.lire(sommet, "fix/b-t2")
        self.assertIn("changes", a)
        self.assertEqual({k: v for k, v in a.items() if k != "branche"}, {k: v for k, v in b.items() if k != "branche"})

    def test_un_renommage_compte_ses_deux_chemins(self):
        """D1 : « both paths of a rename » : l'ancien et le nouveau nom du change sont lus."""
        corps = "une spec assez longue pour que le renommage soit detecte par Git\n" * 5
        self.poser({ch("masking-a"): corps})
        r = self.lire(self.branche({ch("masking-a"): None, ch("masking-b"): corps}))
        self.assertEqual(r.get("changes"), ["masking-a", "masking-b"])


class ChangePropre(AvecPlage):
    """D2 : un change est propre quand le contenu le dit sans ambiguite ; l'appartenance se lit par l'etape prediction impossible a cote du change propre de reference (H-6)."""

    def test_change_ajoute_est_propre(self):
        self.assertTrue(self.est_propre({ch("masking-c"): "spec\n"}))

    def test_change_archive_est_propre(self):
        self.poser({ch("masking-c"): "spec\n"})
        self.assertTrue(self.est_propre({ch("masking-c"): None, ar("masking-c", "2026-12-20"): "spec\n"}))

    def test_change_ajoute_et_archive_dans_la_meme_plage_est_propre(self):
        """Invariant du cas ajoute puis archive (F5) : l'archive seule au sommet, rien au merge-base."""
        self.assertTrue(self.est_propre({ar("masking-c", "2026-12-20"): "spec\n"}))

    def test_autre_change_seulement_touche_n_est_pas_propre(self):
        self.poser({ch("masking-c"): "spec\n"})
        self.assertFalse(self.est_propre({ch("masking-c", "tasks.md"): "taches\n"}))

    def test_change_deja_archive_sur_main_puis_touche_n_est_pas_propre(self):
        """Scenario « Archived change touched again » cote lecteur : le dossier d'archive de main est seulement touche."""
        self.poser({ar("masking-c", "2026-11-30"): "spec\n"})
        self.assertFalse(self.est_propre({ar("masking-c", "2026-11-30"): "spec corrigee\n"}))

    def test_nouveau_dossier_d_archive_d_une_autre_date_n_est_pas_propre(self):
        """H-4 : un change archive sur main dont la branche ajoute un second dossier d'archive d'une autre date est seulement touche (aucune sortie 4 comptee)."""
        self.poser({ar("masking-c", "2026-11-30"): "spec\n"})
        self.assertFalse(self.est_propre({ar("masking-c", "2026-12-20"): "spec\n"}))

    def test_premier_chemin_recree_pour_un_change_archive_sur_main_n_est_pas_propre(self):
        """F10 : le premier chemin recree pour un change archive sur main : seulement touche, et a cote d'un autre change propre, aucune sortie 4."""
        self.poser({ar("masking-c", "2026-11-30"): "spec\n"})
        self.assertFalse(self.est_propre({ch("masking-c"): "spec\n"}))

    def test_deux_changes_propres_rendent_l_etape_prediction_impossible(self):
        """Scenario « Two own changes » : un change ajoute et un change archive (avec prediction a origin/main) : impossible nomme prediction, aucune prediction choisie."""
        self.poser({ch("masking-b"): "spec\n", ch("masking-b", FICHIER): PRED0})
        sommet = self.branche({ch("masking-a"): "spec\n", ch("masking-b"): None, ch("masking-b", FICHIER): None,
                               ar("masking-b", "2026-12-20"): "spec\n", ar("masking-b", "2026-12-20", FICHIER): PRED0})
        r = self.lire(sommet)
        self.assertEqual((r.get("changes"), r["impossible"], r["etat"], r.get("prediction_appliquee", "absent")), (["masking-a", "masking-b"], "prediction", "impossible", None))

    def test_ajoute_et_archive_a_cote_d_un_autre_change_propre_rend_l_etape_impossible(self):
        """Scenario « Added-and-archived change beside another own change »."""
        self.poser({ch("masking-b"): "spec\n", ch("masking-b", FICHIER): PRED0})
        sommet = self.branche({ar("masking-a", "2026-12-20"): "spec\n", ch("masking-b"): None, ch("masking-b", FICHIER): None,
                               ar("masking-b", "2026-12-20"): "spec\n", ar("masking-b", "2026-12-20", FICHIER): PRED0})
        self.assertEqual(self.lire(sommet)["impossible"], "prediction")


class PredictionAppliquee(AvecPlage):
    """D2 : la prediction lue a origin/main du change propre seul est comparee a la mesure ; sinon l'invariant par defaut."""

    def test_change_propre_archive_la_prediction_lue_a_origin_main_est_appliquee(self):
        """Scenario « Own change archived by the branch » : la prediction est deplacee sous l'archive, memes octets : elle est comparee a la mesure."""
        self.poser({ch("masking-example"): "spec\n", ch("masking-example", FICHIER): PRED0})
        sommet = self.branche({ch("masking-example"): None, ch("masking-example", FICHIER): None,
                               ar("masking-example", "2026-12-20"): "spec\n", ar("masking-example", "2026-12-20", FICHIER): PRED0})
        r = self.lire_avec_mesure(sommet)
        self.assertEqual((r.get("prediction_appliquee"), r["comparaison"]["mode"], r["raisons"]), ("masking-example", "prediction", []))

    def test_change_propre_ajoute_et_archive_sans_prediction_l_invariant_s_applique(self):
        """Scenario « Own change added and archived by the branch »."""
        r = self.lire_avec_mesure(self.branche({ar("masking-new", "2026-12-20"): "spec\n"}))
        self.assertEqual((r.get("changes"), r.get("prediction_appliquee", "absent"), r["comparaison"]["mode"]), (["masking-new"], None, "invariant"))

    def test_autre_change_seulement_touche_sa_prediction_permises_n_est_pas_lue_pour_la_mesure(self):
        """Scenario « Other change only touched » : permises a origin/main, la branche ne change que tasks.md et publie une cellule masquee sur main : invariant, demasquees-interdites."""
        self.poser({ch("masking-other"): "spec\n", ch("masking-other", FICHIER): PERMISES})
        sommet = self.branche({ch("masking-other", "tasks.md"): "taches\n"})
        with mock.patch.object(outil(), "mesurer", return_value=mesure(vues=[entree(main=27, branche=30, demasquees=1)])):
            r = self.porte(sommet, branche=LIBRE, dossier_revues=self.depot.revue(sommet))
        self.assertEqual((r["comparaison"]["mode"], r.get("prediction_appliquee", "absent")), ("invariant", None))
        self.assertEqual([v["cause"] for v in r["comparaison"]["vues"]], ["demasquees-interdites"])
        self.assertIn("masquage-mesure-ecart", r["raisons"])

    def test_change_deja_archive_sur_main_touche_a_nouveau_aucun_refus_et_invariant(self):
        """Scenario « Archived change touched again » : ni masquage-prediction-absente ni masquage-prediction-modifiee, l'invariant par defaut."""
        self.poser({ar("masking-old", "2026-11-30"): "spec\n", ar("masking-old", "2026-11-30", FICHIER): PRED0})
        r = self.lire_avec_mesure(self.branche({ar("masking-old", "2026-11-30"): "spec corrigee\n"}))
        self.assertEqual((r["raisons"], r["comparaison"]["mode"], r.get("prediction_appliquee", "absent")), ([], "invariant", None))


if __name__ == "__main__":
    unittest.main()
