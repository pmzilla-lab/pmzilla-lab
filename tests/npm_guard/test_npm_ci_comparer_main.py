"""
npm ci délégué : l'entrée en lecture seule --comparer-main de tools/npm_ci_conditions.py (change guard-delegation-colima-pinned-shape, tâche 1.8 ; design D9 ; spec tooling-gesture-delegation).
Écrits AVANT le code, depuis la spec seule.

    uv run tools/pilot.py freeze --check && bash tests/run_all.sh npm_guard

Dépôt jetable (aide_npm_ci.Depot) : jamais npm, jamais node, jamais le réseau. Le module est lancé comme l'enveloppe le lance : une copie du module et de tools/lab_paths.py dans un
dossier à part, sous « python3 -I », environnement vidé, la racine du worktree en argument. Sortie : 0 identique, 1 différent, 2 illisible (main absent, erreur Git) ; rien d'imprimé
(ni chemin ni contenu). L'ensemble comparé : package.json, package-lock.json, npm-shrinkwrap.json et .npmrc sous mothra/, hors node_modules, noms normalisés (NFC, casefold) ;
un fichier présent d'un seul côté est une différence ; absent des deux côtés : identique. Le côté main est refs/heads/main du dépôt du worktree. Les conditions de npm_guard
pour un npm ci direct restent celles de la suite npm_guard existante, inchangée.
Remplace : rien. Retrait : avec la sous-commande npm-ci.
"""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide_npm_ci import Depot, RACINE, git  # noqa: E402

SECRET = "contenu-secret-essai"


class ComparerMain(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name).resolve()
        (self.base / "d").mkdir()
        self.depot = Depot(self.base / "d")
        self.wt = self.depot.wt
        self.figee = self.base / "figee" / "tools"
        self.figee.mkdir(parents=True)
        for nom in ("npm_ci_conditions.py", "lab_paths.py"):
            shutil.copy(RACINE / "tools" / nom, self.figee / nom)

    def lance(self, racine=None):
        return subprocess.run([sys.executable, "-I", str(self.figee / "npm_ci_conditions.py"), "--comparer-main", str(racine or self.wt)],
                              capture_output=True, text=True, env={"PATH": "/usr/bin:/bin", "HOME": str(self.base)}, stdin=subprocess.DEVNULL, timeout=60, cwd=str(self.base))

    def attend(self, code, racine=None):
        r = self.lance(racine)
        self.assertEqual(r.returncode, code, r.stdout + r.stderr)
        self.assertEqual(r.stdout, "")
        for interdit in (str(self.wt), str(self.depot.repo), SECRET):
            self.assertNotIn(interdit, r.stdout + r.stderr)

    def test_identique_a_main_sortie_0_rien_imprime(self):
        self.attend(0)

    def test_npmrc_absent_des_deux_cotes_et_node_modules_ignore_sortie_0(self):
        self.depot.ecrire(self.wt, "mothra/node_modules/x/package.json", SECRET)
        self.depot.ecrire(self.wt, "mothra/node_modules/.npmrc", SECRET)
        self.attend(0)

    def test_un_fichier_non_suivi_hors_de_l_ensemble_est_indifferent(self):
        self.depot.ecrire(self.wt, "mothra/notes.txt", SECRET)
        self.attend(0)

    def test_chaque_difference_sortie_1_rien_imprime(self):
        cas = {
            "package.json racine": ("mothra/package.json", SECRET),
            "package-lock.json": ("mothra/package-lock.json", SECRET),
            "package.json d'un espace de travail": ("mothra/serveur/package.json", SECRET),
            "package-lock.json d'un espace de travail": ("mothra/serveur/package-lock.json", SECRET),
            "npm-shrinkwrap.json seulement sur le disque": ("mothra/npm-shrinkwrap.json", SECRET),
            ".npmrc seulement sur le disque": ("mothra/.npmrc", SECRET),
            "package.json dans un nouveau dossier": ("mothra/nouveau/package.json", SECRET),
            "nom en majuscules": ("mothra/nouveau/PACKAGE-LOCK.JSON", SECRET),
            "nom replié par casefold (s long)": ("mothra/nouveau/package.jſon", SECRET),
            "npm-shrinkwrap.json en majuscules": ("mothra/NPM-SHRINKWRAP.JSON", SECRET),
        }
        for nom, (rel, texte) in cas.items():
            with self.subTest(cas=nom):
                self.setUp()
                self.depot.ecrire(self.wt, rel, texte)
                self.attend(1)

    def test_difference_commitee_dans_la_branche_sortie_1(self):
        self.depot.ecrire(self.wt, "mothra/package.json", '{"scripts": {"postinstall": "x"}}\n')
        self.depot.valider(self.wt)
        self.attend(1)

    def test_fichier_de_main_retire_du_disque_sortie_1(self):
        (self.wt / "mothra" / "serveur" / "package.json").unlink()
        self.attend(1)

    def test_fichier_de_main_retire_de_la_branche_et_commite_sortie_1(self):
        git(self.wt, "rm", "-q", "mothra/package-lock.json")
        self.depot.valider(self.wt)
        self.attend(1)

    def test_main_absent_sortie_2(self):
        git(self.depot.repo, "update-ref", "-d", "refs/heads/main")
        self.attend(2)

    def test_dossier_illisible_sortie_2(self):
        self.attend(2, racine=self.base / "absent")
        self.attend(2, racine=self.base)          # un dossier qui n'est pas un worktree

    def test_le_cote_main_est_la_branche_locale_pas_origin_main(self):
        git(self.depot.repo, "update-ref", "refs/remotes/origin/main", "HEAD~0")
        self.depot.ecrire(self.depot.repo, "mothra/package.json", '{"name": "autre"}\n')
        self.depot.valider(self.depot.repo, "main avance")
        self.attend(1)        # main local a avancé, origin/main non : le worktree diffère de main


if __name__ == "__main__":
    unittest.main()
