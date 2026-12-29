"""Tâche 1.6 : les refus et le verrou de la tâche. Un lancement refusé en 2, 3, 5 ou 6 n'écrit aucune ligne ; le verrou d'un processus mort est retiré
avec sa ligne ; le fichier de résultat non inscriptible donne 4."""
import os
import subprocess
import sys
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide_portables import ETIQUETTE, PREFIXE, REJEU, VARIABLES_DE_DOUBLURE, sans_horodatage, Laboratoire  # noqa: E402

VARIABLES_DE_TEST = ("PORTABLES_MAC_LANCEUR", "PORTABLES_MAC_LECTEUR", "PORTABLES_MAC_GARDE_MATIN", "PORTABLES_MAC_INTERVALLE", "PORTABLES_MAC_PLAFOND")
USAGE = PREFIXE + "usage : bash tools/portables_mac.sh [--release-replay]"


class Refus(unittest.TestCase):
    def setUp(self):
        self.lab = Laboratoire(self)
        self.avant = self.lab.instantane(self.lab.lab)

    def rien_ecrit(self):
        self.assertFalse(self.lab.job.exists(), "le dossier de la tâche a été créé")
        self.assertEqual(self.lab.instantane(self.lab.lab), self.avant)
        self.assertEqual(self.lab.appels("lanceur"), 0)

    def test_marqueur_de_session_donne_3_et_n_ecrit_rien(self):
        code, sortie, _ = self.lab.rejouer(CLAUDECODE="1")
        self.assertEqual(code, 3)
        self.assertIn(PREFIXE + "session Claude Code, lancement refusé", sans_horodatage(sortie).splitlines())
        self.rien_ecrit()

    def test_marqueur_de_session_vide_refuse_aussi(self):
        code, _, _ = self.lab.rejouer(CLAUDECODE="")
        self.assertEqual(code, 3)
        self.rien_ecrit()

    def test_un_argument_donne_l_usage_en_2_et_n_ecrit_rien(self):
        code, sortie, _ = self.lab.lancer(arguments=("--portable",))
        self.assertEqual(code, 2)
        self.assertIn(USAGE, sans_horodatage(sortie).splitlines())
        self.rien_ecrit()

    def test_tout_argument_autre_que_l_option_seule_donne_l_usage_en_2_et_n_ecrit_rien(self):   # « Unknown or extra argument »
        for arguments in (("--release",), ("",), REJEU + REJEU, REJEU + ("--portable",), ("--release-replay=1",), ("--Release-Replay",), ("-release-replay",)):
            with self.subTest(arguments=arguments):
                lab = Laboratoire(self)
                avant = lab.instantane(lab.lab)
                code, sortie, _ = lab.lancer(arguments=arguments)
                self.assertEqual(code, 2, sortie)
                self.assertIn(USAGE, sans_horodatage(sortie).splitlines())
                self.assertFalse(lab.job.exists())
                self.assertEqual(lab.instantane(lab.lab), avant)
                self.assertEqual(lab.appels("lanceur"), 0)

    def test_le_lancement_programme_en_session_est_refuse_aussi(self):
        code, sortie, _ = self.lab.lancer(CLAUDECODE="1")
        self.assertEqual(code, 3, sortie)
        self.assertEqual(self.lab.appels("conteneur"), 0)
        self.rien_ecrit()

    def test_variable_de_test_sous_launchd_donne_6_et_n_ecrit_rien(self):
        for variable in VARIABLES_DE_TEST:
            with self.subTest(variable=variable):
                lab = Laboratoire(self)
                avant = lab.instantane(lab.lab)
                reste = {autre: None for autre in VARIABLES_DE_DOUBLURE if autre != variable}
                code, sortie, _ = lab.rejouer(XPC_SERVICE_NAME=ETIQUETTE, **reste)
                self.assertEqual(code, 6, sortie)
                self.assertIn(PREFIXE + "variable de test posée sous launchd, lancement refusé", sans_horodatage(sortie).splitlines())
                self.assertFalse(lab.job.exists())
                self.assertEqual(lab.instantane(lab.lab), avant)
                self.assertEqual(lab.appels("lanceur"), 0)

    def test_variable_de_test_hors_launchd_est_permise(self):
        code, sortie, _ = self.lab.rejouer(XPC_SERVICE_NAME="com.exemple.autre")
        self.assertEqual(code, 0, sortie)
        self.assertEqual(self.lab.lignes_resultats()[-1][4], "vert")

    def test_verrou_tenu_par_un_processus_vivant_donne_5(self):
        lab = self.lab
        titulaire = subprocess.Popen(["sleep", "30"])
        self.addCleanup(titulaire.kill)
        verrou = lab.job / "verrou"
        verrou.mkdir(parents=True)
        (verrou / "pid").write_text(str(titulaire.pid), encoding="utf-8")
        (verrou / "debut").write_text(str(int(time.time())), encoding="utf-8")
        code, sortie, _ = lab.rejouer()
        self.assertEqual(code, 5, sortie)
        self.assertIn(PREFIXE + "une autre passe est en cours", sans_horodatage(sortie).splitlines())
        self.assertFalse(lab.resultats.exists())
        self.assertEqual(lab.appels("lanceur"), 0)
        self.assertTrue(verrou.is_dir())   # le verrou d'un autre n'est pas touché

    def test_verrou_sans_pid_lisible_depuis_moins_de_dix_secondes_est_tenu(self):
        lab = self.lab
        (lab.job / "verrou").mkdir(parents=True)
        code, sortie, _ = lab.rejouer()
        self.assertEqual(code, 5, sortie)
        self.assertFalse(lab.resultats.exists())

    def test_verrou_sans_pid_lisible_depuis_plus_de_dix_secondes_est_perime(self):
        lab = self.lab
        verrou = lab.job / "verrou"
        verrou.mkdir(parents=True)
        ancien = time.time() - 60
        os.utime(verrou, (ancien, ancien))
        code, sortie, _ = lab.rejouer()
        self.assertEqual(code, 0, sortie)
        self.assertIn(PREFIXE + "verrou de la passe périmé, retiré", sans_horodatage(sortie).splitlines())
        self.assertEqual(lab.lignes_resultats()[-1][4], "vert")

    def test_verrou_d_un_processus_mort_est_retire_avec_sa_ligne_et_la_passe_continue(self):
        lab = self.lab
        mort = subprocess.Popen(["true"])
        mort.wait()
        verrou = lab.job / "verrou"
        verrou.mkdir(parents=True)
        (verrou / "pid").write_text(str(mort.pid), encoding="utf-8")
        (verrou / "debut").write_text(str(int(time.time())), encoding="utf-8")
        code, sortie, _ = lab.rejouer()
        self.assertEqual(code, 0, sortie)
        lignes = sans_horodatage(sortie).splitlines()
        self.assertEqual(lignes.count(PREFIXE + "verrou de la passe périmé, retiré"), 1)
        self.assertEqual(lab.lignes_resultats()[-1][4], "vert")
        self.assertEqual(lab.appels("lanceur"), 1)

    def test_le_verrou_est_retire_a_la_fin_de_la_passe(self):
        lab = self.lab
        code, sortie, _ = lab.rejouer()
        self.assertEqual(code, 0, sortie)
        self.assertFalse((lab.job / "verrou").exists())

    def test_fichier_de_resultat_non_inscriptible_donne_4_sans_lancer_la_passe(self):
        lab = self.lab
        lab.resultats.mkdir(parents=True)   # un dossier à la place du fichier : aucune écriture n'est possible, quel que soit l'utilisateur
        code, sortie, _ = lab.rejouer()
        self.assertEqual(code, 4, sortie)
        self.assertIn(PREFIXE + "dossiers du lab inutilisables ou ligne de résultat non inscriptible", sans_horodatage(sortie).splitlines())
        self.assertEqual(lab.appels("lanceur"), 0)
        self.assertFalse((lab.job / "verrou").exists())

    def test_dossiers_du_lab_inutilisables_donnent_4(self):
        lab = self.lab
        code, sortie, _ = lab.rejouer(PMZILLA_LAB_WORKSPACE=str(lab.base / "absent"))
        self.assertEqual(code, 4, sortie)
        self.assertIn(PREFIXE + "dossiers du lab inutilisables ou ligne de résultat non inscriptible", sans_horodatage(sortie).splitlines())
        self.assertEqual(lab.appels("lanceur"), 0)

    def test_chaque_message_commence_par_le_prefixe_et_ne_contient_aucun_chemin(self):
        code, sortie, _ = self.lab.rejouer()
        self.assertEqual(code, 0, sortie)
        for ligne in sans_horodatage(sortie).splitlines():
            self.assertTrue(ligne.startswith(PREFIXE), ligne)
            self.assertNotIn(str(self.lab.base), ligne)


if __name__ == "__main__":
    unittest.main()
