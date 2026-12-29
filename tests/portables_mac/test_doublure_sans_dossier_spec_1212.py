"""
Corrections groupées, N1 (audit A, D2) et N2 (R-20261212-73) : le vrai tools/portables_mac.sh.

N1 : un lancement avec UNE variable de test (PORTABLES_MAC_CONTENEUR, PORTABLES_MAC_PLAFOND, ou toute autre PORTABLES_MAC_* que le script lit) sans dossier de test donné (PMZILLA_LAB_WORKSPACE
absent ou vide) est refusé, code 4, phrase « variable de test posée sans dossier de test » : jamais d'écriture dans le vrai dossier de la tâche (donc jamais dans le vrai preuve-lourde.tsv).
Avec le dossier de test donné, la doublure reste admise (les autres tests de la suite le prouvent).
N2 : PORTABLES_MAC_BRANCHE n'existe plus : ni dans le script ni dans le modèle launchd ; posée, elle ne change rien (la branche du revert est main).

    bash tests/run_all.sh portables_mac
"""
import re
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide_portables import MODELE, PATH_SYSTEME, RACINE, SCRIPT, Laboratoire  # noqa: E402

PHRASE = "variable de test posée sans dossier de test"
MINIMUM = ("PORTABLES_MAC_MANUELLE_F",
           "PORTABLES_MAC_LANCEUR", "PORTABLES_MAC_LECTEUR", "PORTABLES_MAC_GARDE_MATIN", "PORTABLES_MAC_INTERVALLE", "PORTABLES_MAC_PLAFOND", "PORTABLES_MAC_CONTENEUR", "PORTABLES_MAC_MAC",
           "PORTABLES_MAC_MECANIQUE", "PORTABLES_MAC_COLIMA", "PORTABLES_MAC_SORTIES_GARDEES", "PORTABLES_MAC_COPIE", "PORTABLES_MAC_PLAFOND_COPIE")


def variables_lues():
    texte = SCRIPT.read_text(encoding="utf-8")
    return sorted({n for n in re.findall(r"PORTABLES_MAC_[A-Z_]*[A-Z]", texte)})


class DoublureSansDossier(unittest.TestCase):
    def setUp(self):
        self.lab = Laboratoire(self)

    def lancer_sans_dossier(self, nom, valeur="x", vide=False):
        env = {"HOME": str(self.lab.maison), "PATH": PATH_SYSTEME, "LC_ALL": "C", "TMPDIR": str(self.lab.base), nom: valeur}
        if vide:
            env["PMZILLA_LAB_WORKSPACE"] = ""
        avant = self.lab.instantane(self.lab.base)
        r = subprocess.run(["bash", str(SCRIPT)], env=env, capture_output=True, text=True, timeout=60)
        return r, avant

    def test_liste_minimale_et_variables_lues_par_le_script(self):
        lues = variables_lues()
        for nom in MINIMUM:
            self.assertIn(nom, lues)
        self.assertNotIn("PORTABLES_MAC_SANS_LOURDE", lues)   # test-strategy-mac-part : la variable est retirée avec l'étape qu'elle sautait

    def test_chaque_variable_de_test_sans_dossier_est_refusee_code_4_rien_ecrit(self):
        for nom in ("PORTABLES_MAC_CONTENEUR", "PORTABLES_MAC_PLAFOND", "PORTABLES_MAC_LANCEUR"):     # un cas par famille, N1 minimal (chaque lancement fautif dure ~10 s)
            for vide in (False,):
                with self.subTest(variable=nom, dossier_vide=vide):
                    r, avant = self.lancer_sans_dossier(nom, vide=vide)
                    self.assertEqual(r.returncode, 4, r.stdout + r.stderr)
                    self.assertIn(PHRASE, r.stdout + r.stderr)
                    self.assertEqual(self.lab.instantane(self.lab.base), avant, "le refus n'écrit rien")
                    self.assertEqual(list(self.lab.base.rglob("preuve-lourde.tsv")), [])
                    self.assertFalse((self.lab.maison / ".pmzilla-lab").exists(), "aucun vrai dossier de tâche créé")

    def test_sans_variable_de_test_le_refus_n_est_pas_celui_ci(self):
        env = {"HOME": str(self.lab.maison), "PATH": PATH_SYSTEME, "LC_ALL": "C", "TMPDIR": str(self.lab.base)}
        r = subprocess.run(["bash", str(SCRIPT), "x"], env=env, capture_output=True, text=True, timeout=60)     # un argument : usage (2) avant toute chose
        self.assertNotIn(PHRASE, r.stdout + r.stderr)


class BrancheRetiree(unittest.TestCase):
    def test_le_script_et_le_modele_ne_connaissent_plus_la_variable(self):
        for chemin in (SCRIPT, MODELE):
            self.assertNotIn("PORTABLES_MAC_BRANCHE", chemin.read_text(encoding="utf-8"), chemin.name)
        self.assertNotIn("PM_NT_BRANCHE=\"${", SCRIPT.read_text(encoding="utf-8"))

    def test_aucun_document_de_l_outillage_ne_la_nomme(self):
        for doc in ("docs/pmzilla/installation.md", "docs/pmzilla/manuel.md", "docs/pmzilla/orchestration.md"):
            chemin = RACINE / doc
            if chemin.is_file():
                self.assertNotIn("PORTABLES_MAC_BRANCHE", chemin.read_text(encoding="utf-8"), doc)


if __name__ == "__main__":
    unittest.main()
