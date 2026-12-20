"""
Aide des tests de la famille de l'outillage dans l'ensemble court (change train-proof-time-tooling-family, design D3, D5 à D7) : un dépôt jetable (celui de test_courte.py) qui porte la liste de famille, trois
suites de famille (une dont l'aide copie un module de tools/, une dont la lecture est indéterminée, une de la liste du Mac), les deux listes d'outillage protégé, et un dossier de lab jetable
(dossier de données, dossier du lab, fichier de preuve lourde : fournis par AvecDepot de test_legere.py). Les variables du lab sont posées pour le processus : aucune lecture du vrai dossier du lab.
"""
import os
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_courte import GARDES, AvecDepotCourt  # noqa: E402,F401
from test_legere import ENTETE_LOURDE, OUTIL, ligne_lourde  # noqa: E402,F401

RAISON_MENTION = "tools/produit.py (nommé par un fichier de test)"
GARDE_RAISON = "garde toujours sélectionnée"
LISTE_FAMILLE = "# famille de l'outillage\nfamille_a # aide copie un module\nfamille_b # lectures indéterminées\nfamille_m # suite du Mac\nalpha # suite du masquage\nsecret_scan # garde\n"


def sortie_raisons(raisons, gardes=True):
    """Sortie du faux sélecteur : `select_suites : <suite> : <raison>` ; les gardes y sont toujours (avec une raison de simple mention)."""
    toutes = dict(raisons)
    if gardes:
        for garde in GARDES:
            toutes.setdefault(garde, GARDE_RAISON)
    return "".join(f"select_suites : {s} : {r}\n" for s, r in sorted(toutes.items()))


class AvecFamille(AvecDepotCourt):
    def setUp(self):
        super().setUp()   # le dossier du lab jetable, la marque de nuit et le fichier de preuve lourde viennent de AvecDepot
        # la famille, au-dessus de la base de la plage
        self.git("checkout", "-q", "main")
        self.ecrire("tests/suites_outillage.txt", LISTE_FAMILLE)
        self.ecrire("tests/suites_mac.txt", "# liste\nhooks:shell # raison\nfamille_m:python # suite de la famille\n")
        self.ecrire("tools/produit.py", "x = 1\n")
        self.ecrire("tools/copie.py", "x = 1\n")
        self.ecrire("tools/finish_protected.txt", "# outillage protégé\ntools/garde_y.py #[juge] garde de la famille\n")
        self.ecrire("tests/famille_a/aide_a.py", "import shutil\nfrom pathlib import Path\nRACINE = Path(__file__).resolve().parents[2]\nOUTILS = RACINE / 'tools'\n"
                    "COPIES = ('copie.py',)\n\n\ndef poser(d):\n    for nom in COPIES:\n        shutil.copy(OUTILS / nom, d / nom)\n")
        self.ecrire("tests/famille_a/test_a.py", '"""Cite produit sans le lire."""\nfrom aide_a import poser\n')
        self.ecrire("tests/famille_b/test_a.py", "import os\nimport shutil\nfrom pathlib import Path\nRACINE = Path(__file__).resolve().parents[2]\n\n\n"
                    "def poser(d):\n    shutil.copy(RACINE / 'tools' / os.environ['X'], d)\n")
        self.ecrire("tests/famille_m/test_a.py", '"""Cite produit sans le lire."""\nx = 1\n')
        self.valider("famille")
        self.base = self.git("rev-parse", "HEAD")
        self.git("checkout", "-q", "-B", "br")
        self.ecrire_lourde([ligne_lourde(self.base)])

    def ajouter_suite_de_famille(self, nom, fichiers, commentaire="suite ajoutée par le test"):
        """Ajoute au-dessus de la base une suite de famille (ses fichiers et sa ligne de la liste), la nouvelle base de la plage ; la branche br repart de là."""
        self.git("checkout", "-q", "main")
        for chemin, texte in fichiers.items():
            self.ecrire(chemin, texte)
        liste = (self.depot / "tests" / "suites_outillage.txt").read_text(encoding="utf-8")
        self.ecrire("tests/suites_outillage.txt", liste + f"{nom} # {commentaire}\n")
        self.valider("suite " + nom)
        self.base = self.git("rev-parse", "HEAD")
        self.git("checkout", "-q", "-B", "br")

    def avancer_main(self, n):
        """Ajoute n commits vides à main au-dessus de la base courante (qui devient le dernier), rend le sommet d'avant ; la branche br repart de la nouvelle base."""
        self.git("checkout", "-q", "main")
        avant = self.git("rev-parse", "HEAD")
        for i in range(n):
            self.git("commit", "-q", "--allow-empty", "-m", f"m{i}")
        self.base = self.git("rev-parse", "HEAD")
        self.git("checkout", "-q", "-B", "br")
        return avant

    def cli_lab(self, *arguments):
        env = {k: v for k, v in os.environ.items() if not k.startswith("PMZILLA_LAB_") and k != "CI_LOCAL_PREUVES_INDEX"}
        env["PMZILLA_LAB_DATA"] = str(self.donnees)
        env["PMZILLA_LAB_WORKSPACE"] = str(self.lab / "workspace")
        return subprocess.run([sys.executable, "-I", str(OUTIL), *arguments], cwd=self.depot, env=env, capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)


if __name__ == "__main__":
    unittest.main()
