"""Tâche 1.2 : lecture statique du script : aucune liste de suites, jamais le nom du dossier du verrou, aucune commande du trousseau, et les
deux constantes jumelles (dix secondes, six heures) égales à leur source, tools/finish_lock.py."""
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide_portables import RACINE, SCRIPT  # noqa: E402

sys.path.insert(0, str(RACINE / "tools"))
import finish_lock  # noqa: E402


class LectureDuScript(unittest.TestCase):
    def setUp(self):
        self.texte = SCRIPT.read_text(encoding="utf-8")

    def test_aucune_liste_de_suites(self):
        # la liste unique est tests/suites_mac.txt, lue par le lanceur : aucune entrée « nom:genre » n'est recopiée dans le script
        entrees = [ligne.split("#")[0].strip() for ligne in (RACINE / "tests" / "suites_mac.txt").read_text(encoding="utf-8").splitlines()]
        entrees = [e for e in entrees if re.fullmatch(r"[a-z0-9_-]+:(python|shell)", e)]
        self.assertGreater(len(entrees), 5, "la liste des suites propres au Mac n'a pas pu être lue")
        for entree in entrees:
            self.assertNotIn(entree, self.texte, f"le script recopie l'entrée {entree} de tests/suites_mac.txt")
        self.assertIsNone(re.search(r"(?m)^\s*[a-z0-9_-]+:(python|shell)\b", self.texte), "une ligne du script ressemble à une entrée de liste de suites")

    def test_aucune_entree_de_la_seconde_liste_recopiee(self):                  # test-strategy-mac-part
        chemin = RACINE / "tests" / "suites_both.txt"
        self.assertTrue(chemin.is_file(), "tests/suites_both.txt absent")
        entrees = [ligne.split("#")[0].strip() for ligne in chemin.read_text(encoding="utf-8").splitlines()]
        entrees = [e for e in entrees if re.fullmatch(r"[a-z0-9_-]+:(python|shell)", e)]
        self.assertTrue(entrees, "la seconde liste n'a pas pu être lue")
        for entree in entrees:
            self.assertNotIn(entree, self.texte, f"le script recopie l'entrée {entree} de tests/suites_both.txt")

    def test_ne_nomme_jamais_le_dossier_du_verrou(self):
        self.assertNotIn(finish_lock.LOCK_NAME, self.texte)
        self.assertNotIn("pmzilla-fin-en-cours", self.texte)

    def test_ne_lit_le_verrou_que_par_le_lecteur(self):
        self.assertIn("finish_lock.py", self.texte)
        self.assertIn("--protected", self.texte)
        for fichier_du_verrou in ("/gel", "/jeton", "/branche"):
            self.assertNotIn(fichier_du_verrou, self.texte, "le script lit un fichier du verrou lui-même")

    def test_aucune_commande_du_trousseau(self):
        bas = self.texte.lower()
        for mot in ("keychain", "trousseau", "find-generic-password", "add-generic-password", "pmzilla-jira"):
            self.assertNotIn(mot, bas)
        self.assertIsNone(re.search(r"\bsecurity\s+(?:-|find|add|delete|unlock|list|dump)", bas))

    def test_constante_de_dix_secondes_egale_a_sa_source(self):
        m = re.search(r"(?m)^PM_FRAIS_SECONDES=(\d+)\s*(?:#.*)?$", self.texte)
        self.assertIsNotNone(m, "PM_FRAIS_SECONDES=<n> introuvable en tête de ligne")
        self.assertEqual(int(m.group(1)), finish_lock.FRESH_SECONDS)

    def test_plafond_de_six_heures_egal_a_sa_source(self):
        m = re.search(r"(?m)^PM_PLAFOND_SECONDES=(\d+)\s*(?:#.*)?$", self.texte)
        self.assertIsNotNone(m, "PM_PLAFOND_SECONDES=<n> introuvable en tête de ligne")
        self.assertEqual(int(m.group(1)), finish_lock.DEFAULT_MAX_AGE)

    def test_intervalle_de_cinq_minutes(self):
        m = re.search(r"(?m)^PM_INTERVALLE_SECONDES=(\d+)\s*(?:#.*)?$", self.texte)
        self.assertIsNotNone(m)
        self.assertEqual(int(m.group(1)), 300)

    def test_delai_du_lanceur_et_seuil_des_suites_lentes(self):
        self.assertRegex(self.texte, r"(?m)^PM_DELAI_SUITE=3600\b")
        self.assertRegex(self.texte, r"(?m)^PM_SEUIL_LENTE=900\b")

    def test_aucune_variable_de_base_ni_de_session_dans_l_environnement_du_lanceur(self):
        for nom in ("DBTEST_PORT", "PMZILLA_DB", "PGPASSWORD", "DATABASE_URL"):
            self.assertNotIn(nom, self.texte)

    def test_syntaxe_bash(self):
        import subprocess
        fait = subprocess.run(["bash", "-n", str(SCRIPT)], capture_output=True, text=True)
        self.assertEqual(fait.returncode, 0, fait.stderr)

    def test_ne_s_execute_pas_quand_il_est_source(self):
        from aide_portables import appeler
        fait = appeler("type pm_principal >/dev/null && echo defini")
        self.assertEqual((fait.returncode, fait.stdout.strip()), (0, "defini"))


if __name__ == "__main__":
    unittest.main()
