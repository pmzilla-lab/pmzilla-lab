"""
Change test-strategy-escapes (design D1, D2 ; spec tooling-test-escapes, « An escape is learned after a red night », « The names of the night's reds come from the night job »).
Niveau suite (echappements). Scenarios : « Escape learned », « Range under code 3 learns nothing », « No push in the window », « Names of the reds unavailable ».
Doublures : un faux selecteur dans un depot jetable, un dossier de donnees jetable, un fichier de preuve lourde jetable ; jamais le vrai dossier de donnees. L'interface est decrite dans aide_echappements.py.

    bash tests/run_all.sh echappements
"""
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide_echappements import (APRES_LA_NUIT, AVANT_LA_FENETRE, Banc, DANS_LA_FENETRE, JOUR)  # noqa: E402


class AvecPoussee(unittest.TestCase):
    def setUp(self):
        self.b = Banc(self)
        self.avant = self.b.base
        self.apres = self.b.valider("tools/a.py")
        self.b.preuve_lourde()
        self.b.poussees([(DANS_LA_FENETRE, self.avant, self.apres, "poussee")])


class EchappementAppris(AvecPoussee):
    def test_scenario_echappement_appris(self):
        self.b.repondre(self.avant, self.apres, 0, ["outils_figes"])
        r = self.b.apprendre("manual,outils_figes")
        self.assertEqual(r.code, 0, r.texte)
        self.assertEqual([(p, s) for p, s, _ in self.b.liens()], [("tools/a.py", "manual")])
        for _, _, court in self.b.liens():
            self.assertGreaterEqual(len(court), 7)
            self.assertTrue(self.apres.startswith(court), "la troisieme colonne est le main apres, court")

    def test_le_selecteur_est_lance_sur_la_plage_de_la_poussee_avec_la_racine(self):
        self.b.repondre(self.avant, self.apres, 0, ["outils_figes"])
        self.b.apprendre()
        appels = self.b.appels_selecteur()
        self.assertEqual(len(appels), 1, appels)
        self.assertIn(f"--range {self.avant}...{self.apres}", appels[0])
        self.assertIn(f"--root {self.b.depot}", appels[0])

    def test_chaque_chemin_de_la_plage_donne_un_lien(self):
        apres = self.b.valider("tools/a.py", "tools/b.py")
        self.b.poussees([(DANS_LA_FENETRE, self.apres, apres, "poussee")])
        self.b.repondre(self.apres, apres, 0, [])
        r = self.b.apprendre("manual")
        self.assertEqual(r.code, 0, r.texte)
        self.assertEqual([(p, s) for p, s, _ in self.b.liens()], [("tools/a.py", "manual"), ("tools/b.py", "manual")])

    def test_chaque_suite_rouge_nouvelle_non_choisie_donne_ses_liens(self):
        self.b.repondre(self.avant, self.apres, 0, ["autre"])
        self.b.apprendre("manual,outils_figes")
        self.assertEqual([(p, s) for p, s, _ in self.b.liens()], [("tools/a.py", "manual"), ("tools/a.py", "outils_figes")])

    def test_une_suite_choisie_par_le_selecteur_n_est_pas_apprise(self):
        self.b.repondre(self.avant, self.apres, 0, ["manual", "outils_figes"])
        r = self.b.apprendre()
        self.assertEqual(r.code, 0, r.texte)
        self.assertEqual(self.b.liens(), [])

    def test_une_suite_rouge_deja_connue_n_est_pas_apprise(self):
        self.b.repondre(self.avant, self.apres, 0, [])
        self.b.apprendre("manual,outils_figes", "--connues", "manual")
        self.assertEqual([(p, s) for p, s, _ in self.b.liens()], [("tools/a.py", "outils_figes")])

    def test_une_suite_instable_n_est_pas_apprise(self):
        self.b.repondre(self.avant, self.apres, 0, [])
        self.b.apprendre("manual,outils_figes", "--instables", "outils_figes")
        self.assertEqual([(p, s) for p, s, _ in self.b.liens()], [("tools/a.py", "manual")])

    def test_seule_la_poussee_qui_laisse_echapper_donne_des_liens(self):
        suivant = self.b.valider("tools/c.py")
        self.b.poussees([(DANS_LA_FENETRE, self.avant, self.apres, "poussee"), (DANS_LA_FENETRE, self.apres, suivant, "poussee")])
        self.b.repondre(self.avant, self.apres, 0, ["manual"])
        self.b.repondre(self.apres, suivant, 0, [])
        self.b.apprendre("manual")
        self.assertEqual([(p, s) for p, s, _ in self.b.liens()], [("tools/c.py", "manual")])

    def test_apprendre_n_ecrit_rien_dans_git(self):
        self.b.repondre(self.avant, self.apres, 0, [])
        tete = self.b.git("rev-parse", "HEAD")
        self.b.apprendre("manual")
        self.assertEqual(self.b.git("rev-parse", "HEAD"), tete)
        self.assertEqual(self.b.git("status", "--porcelain", "--untracked-files=all"), "", "aucun fichier ecrit dans le depot")
        self.assertEqual(self.b.git("branch", "--list"), "* main")


class Fenetre(AvecPoussee):
    def test_une_poussee_avant_le_debut_de_la_ligne_precedente_n_est_pas_dans_la_fenetre(self):
        self.b.poussees([(AVANT_LA_FENETRE, self.avant, self.apres, "poussee")])
        self.b.repondre(self.avant, self.apres, 0, [])
        r = self.b.apprendre("manual")
        self.assertEqual(r.code, 0, r.texte)
        self.assertEqual(self.b.liens(), [])

    def test_une_poussee_apres_le_debut_de_la_ligne_de_la_nuit_n_est_pas_dans_la_fenetre(self):
        self.b.poussees([(APRES_LA_NUIT, self.avant, self.apres, "poussee")])
        self.b.repondre(self.avant, self.apres, 0, [])
        self.b.apprendre("manual")
        self.assertEqual(self.b.liens(), [])

    def test_une_ligne_d_une_autre_cause_n_est_pas_une_poussee(self):
        self.b.poussees([(DANS_LA_FENETRE, self.avant, self.apres, "pas-d-avance-rapide")])
        self.b.repondre(self.avant, self.apres, 0, [])
        self.b.apprendre("manual")
        self.assertEqual(self.b.liens(), [])

    def test_scenario_aucune_poussee_dans_la_fenetre_le_dit_au_matin(self):
        self.b.poussees([(DANS_LA_FENETRE, self.avant, self.apres, "route-r2")])
        r = self.b.apprendre("manual")
        self.assertEqual(r.code, 0, r.texte)
        self.assertEqual(self.b.liens(), [])
        lignes = self.b.ligne_matin().sortie.splitlines()
        self.assertIn("échappements : aucune poussée dans la fenêtre, rien appris", lignes)

    def test_sans_fichier_de_poussees_aucune_poussee_dans_la_fenetre(self):
        (self.b.donnees / "trunk" / "poussees.tsv").unlink()
        r = self.b.apprendre("manual")
        self.assertEqual(r.code, 0, r.texte)
        self.assertEqual(self.b.liens(), [])
        self.assertIn("échappements : aucune poussée dans la fenêtre, rien appris", self.b.ligne_matin().sortie.splitlines())


class SansApprentissage(AvecPoussee):
    def test_scenario_plage_sous_le_code_3_apprend_la_suite_ni_choisie_ni_lancee(self):
        self.b.repondre(self.avant, self.apres, 3)
        r = self.b.apprendre("manual")
        self.assertEqual(r.code, 0, r.texte)
        self.assertEqual([(p, s) for p, s, _ in self.b.liens()], [("tools/a.py", "manual")])

    def test_un_autre_code_du_selecteur_n_apprend_rien_et_le_dit(self):
        for code in (1, 2):
            with self.subTest(code=code):
                self.b.repondre(self.avant, self.apres, code)
                r = self.b.apprendre("manual")
                self.assertEqual(r.code, 0, r.texte)
                self.assertEqual(self.b.liens(), [])
                self.assertIn("échappements : sélection illisible, rien appris", self.b.ligne_matin().sortie.splitlines())

    def test_un_code_illisible_pour_une_poussee_n_efface_pas_l_apprentissage_d_une_autre(self):
        suivant = self.b.valider("tools/c.py")
        self.b.poussees([(DANS_LA_FENETRE, self.avant, self.apres, "poussee"), (DANS_LA_FENETRE, self.apres, suivant, "poussee")])
        self.b.repondre(self.avant, self.apres, 2)
        self.b.repondre(self.apres, suivant, 0, [])
        self.b.apprendre("manual")
        self.assertEqual([(p, s) for p, s, _ in self.b.liens()], [("tools/c.py", "manual")])

    def test_aucune_suite_nouvelle_aucun_lien(self):
        self.b.repondre(self.avant, self.apres, 0, [])
        r = self.b.apprendre("manual", "--connues", "manual")
        self.assertEqual(r.code, 0, r.texte)
        self.assertEqual(self.b.liens(), [])


class NomsIndisponibles(AvecPoussee):
    def setUp(self):
        super().setUp()
        self.b.repondre(self.avant, self.apres, 0, [])

    def verifie_rien_ecrit(self, r):
        self.assertEqual(r.code, 4, r.texte)
        dossier = self.b.donnees / "echappements"
        self.assertEqual(sorted(dossier.iterdir()) if dossier.exists() else [], [], "aucun fichier sous <donnees>/echappements/")

    def test_scenario_suites_vides_code_4_rien_ecrit(self):
        self.verifie_rien_ecrit(self.b.apprendre(""))

    def test_sans_option_suites_code_4_rien_ecrit(self):
        r = self.b.outil("apprendre", "--donnees", self.b.donnees, "--jour", JOUR, "--root", self.b.depot, "--lourde", self.b.preuve)
        self.verifie_rien_ecrit(r)

    def test_fichier_de_preuve_lourde_absent_code_4_rien_ecrit(self):
        self.b.preuve.unlink()
        self.verifie_rien_ecrit(self.b.apprendre("manual"))

    def test_fichier_de_preuve_lourde_illisible_code_4_rien_ecrit(self):
        self.b.preuve.unlink()
        self.b.preuve.mkdir()   # un dossier : la lecture echoue
        self.verifie_rien_ecrit(self.b.apprendre("manual"))

    def test_le_selecteur_n_est_pas_lance_quand_les_noms_manquent(self):
        self.b.apprendre("")
        self.assertEqual(self.b.appels_selecteur(), [])


class SourceIllisible(AvecPoussee):
    def test_journal_des_poussees_illisible_code_4_rien_ecrit(self):
        (self.b.donnees / "trunk" / "poussees.tsv").unlink()
        (self.b.donnees / "trunk" / "poussees.tsv").mkdir()
        r = self.b.apprendre("manual")
        self.assertEqual(r.code, 4, r.texte)
        self.assertEqual(self.b.liens(), [])

    def test_usage_faux_code_2(self):
        r = self.b.outil("apprendre", "--donnees", self.b.donnees)
        self.assertEqual(r.code, 2, r.texte)

    def test_aucun_fichier_hors_du_dossier_de_donnees_injecte(self):
        self.b.repondre(self.avant, self.apres, 0, [])
        avant = sorted(p.name for p in self.b.tmp.iterdir())
        self.b.apprendre("manual")
        self.assertEqual(sorted(p.name for p in self.b.tmp.iterdir()), avant, "rien ecrit dans HOME ni a cote du depot")
        self.assertEqual(subprocess.run(["git", "-C", str(self.b.depot), "status", "--porcelain"], capture_output=True, text=True).stdout, "")


if __name__ == "__main__":
    unittest.main()
