"""
« Sans code » (change test-strategy-merge-judge, design D8 ; décision déléguée Q-N6 : une liste fermée de chemins, un chemin inconnu est du code). `sans_code(repo, base, tip)` rend
`(vrai|faux, chemins de code, None)` ou `(None, None, raison)` ; la liste (tools/sans_code_liste.txt, un préfixe par ligne) est lue au sommet de main local, jamais au sommet de la branche.
Ligne de commande : `python3 -I tools/sans_code.py <base>...<sommet> --json [--repo D]` : 0 sans code, 1 avec code, 2 usage, 4 liste illisible.

    bash tests/run_all.sh sans_code
"""
import ast
import importlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
OUTIL = RACINE / "tools" / "sans_code.py"
LISTE = "tools/sans_code_liste.txt"
sys.path.insert(0, str(RACINE / "tools"))


def module():
    try:
        return importlib.import_module("sans_code")
    except ImportError as erreur:
        raise AssertionError(f"tools/sans_code.py absent ou illisible : {erreur}")


class AvecDepot(unittest.TestCase):
    def setUp(self):
        self.racine = Path(os.path.realpath(tempfile.mkdtemp(prefix="pmz-sanscode-")))
        self.addCleanup(shutil.rmtree, self.racine, True)
        self.depot = self.racine / "depot"
        self.depot.mkdir()
        self.git("init", "-q", "-b", "main")
        self.ecrire(LISTE, "# la liste fermée\ndocs/\nopenspec/\n_bmad-output/initiative-pmzilla-lab/\n")
        self.ecrire("docs/a.md", "un\n")
        self.ecrire("tools/x.py", "x\n")
        self.valider("base")
        self.base = self.git("rev-parse", "HEAD")
        self.git("checkout", "-q", "-b", "br")

    def git(self, *arguments):
        return subprocess.run(["git", "-c", "user.email=t@example.org", "-c", "user.name=test", "-c", "commit.gpgsign=false", *arguments], cwd=self.depot,
                              capture_output=True, text=True, check=True).stdout.strip()

    def ecrire(self, chemin, texte):
        f = self.depot / chemin
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(texte)

    def valider(self, message):
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message)

    def branche(self, fichiers):
        for nom, texte in fichiers.items():
            self.ecrire(nom, texte)
        self.valider("br")
        return self.git("rev-parse", "HEAD")

    def classer(self, sommet):
        return module().sans_code(str(self.depot), self.base, sommet)


class Famille(AvecDepot):
    def test_un_chemin_de_chaque_famille_est_sans_code(self):
        for chemin in ("docs/b.md", "openspec/changes/a/tasks.md", "_bmad-output/initiative-pmzilla-lab/tickets/n.md"):
            with self.subTest(chemin):
                self.git("checkout", "-q", "-B", "br", self.base)
                self.assertEqual(self.classer(self.branche({chemin: "z\n"})), (True, [], None))

    def test_un_chemin_de_test_est_du_code(self):
        sommet = self.branche({"docs/b.md": "z\n", "tests/alpha/test_a.py": "x\n"})
        self.assertEqual(self.classer(sommet), (False, ["tests/alpha/test_a.py"], None))

    def test_un_chemin_inconnu_est_du_code(self):
        sommet = self.branche({"inconnu/f.txt": "z\n"})
        self.assertEqual(self.classer(sommet), (False, ["inconnu/f.txt"], None))

    def test_faux_amis_du_prefixe(self):
        for chemin in ("docsx/a.md", "openspec-notes/a.md", "tools/docs/a.md", "_bmad-output/autre/a.md"):
            with self.subTest(chemin):
                self.git("checkout", "-q", "-B", "br", self.base)
                self.assertFalse(self.classer(self.branche({chemin: "z\n"}))[0])

    def test_une_plage_vide_n_est_pas_sans_code_par_defaut_de_preuve(self):
        # aucune modification : le classement ne s'invente pas ; fermé, c'est « sans code » qui exige au moins un chemin
        resultat = module().sans_code(str(self.depot), self.base, self.base)
        self.assertIn(resultat[0], (False, None))

    def test_un_renommage_vers_le_code_est_vu_comme_deux_chemins(self):
        self.git("mv", "docs/a.md", "tools/a.md")
        self.valider("renommage")
        resultat = self.classer(self.git("rev-parse", "HEAD"))
        self.assertFalse(resultat[0])
        self.assertIn("tools/a.md", resultat[1])


class ListeLueAMainLocal(AvecDepot):
    def test_la_branche_ne_peut_pas_elargir_la_liste(self):
        sommet = self.branche({LISTE: "docs/\nopenspec/\ntools/\n", "tools/y.py": "y\n"})
        self.assertEqual(self.classer(sommet), (False, ["tools/sans_code_liste.txt", "tools/y.py"], None))

    def test_la_liste_de_main_local_est_celle_qui_compte(self):
        self.git("checkout", "-q", "main")
        self.ecrire(LISTE, "docs/\n")
        self.valider("liste de main reduite")
        self.git("checkout", "-q", "-B", "br", self.base)
        sommet = self.branche({"openspec/changes/a/tasks.md": "z\n"})
        self.assertEqual(self.classer(sommet), (False, ["openspec/changes/a/tasks.md"], None))

    def test_liste_illisible_tout_chemin_est_du_code(self):
        self.git("checkout", "-q", "main")
        self.git("rm", "-q", LISTE)
        self.valider("liste retiree")
        self.git("checkout", "-q", "-B", "br", self.base)
        sommet = self.branche({"docs/b.md": "z\n"})
        resultat = self.classer(sommet)
        self.assertEqual(resultat[:2], (None, None))
        self.assertTrue(resultat[2])


class LigneDeCommande(AvecDepot):
    def cli(self, *arguments):
        self.assertTrue(OUTIL.exists(), "tools/sans_code.py absent")   # sinon un code 2 d'interpréteur passerait pour un code d'usage
        env = {k: v for k, v in os.environ.items() if not k.startswith("PMZILLA_LAB_")}
        return subprocess.run([sys.executable, "-I", str(OUTIL), *arguments], cwd=self.depot, env=env, capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)

    def plage(self, sommet):
        return f"{self.base}...{sommet}"

    def test_sans_code_code_0_json(self):
        sommet = self.branche({"docs/b.md": "z\n"})
        r = self.cli(self.plage(sommet), "--json", "--repo", str(self.depot))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout), {"format": 1, "sans_code": True, "chemins_code": [], "raison": None})

    def test_avec_code_code_1_les_chemins_de_code(self):
        sommet = self.branche({"docs/b.md": "z\n", "tools/y.py": "y\n"})
        r = self.cli(self.plage(sommet), "--json", "--repo", str(self.depot))
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertEqual(json.loads(r.stdout), {"format": 1, "sans_code": False, "chemins_code": ["tools/y.py"], "raison": None})

    def test_usage_code_2(self):
        for arguments in ([], ["pas-une-plage", "--json"], [f"{self.base}...", "--json"]):
            with self.subTest(arguments):
                self.assertEqual(self.cli(*arguments).returncode, 2)

    def test_liste_illisible_code_4_et_raison(self):
        self.git("checkout", "-q", "main")
        self.git("rm", "-q", LISTE)
        self.valider("liste retiree")
        self.git("checkout", "-q", "-B", "br", self.base)
        sommet = self.branche({"docs/b.md": "z\n"})
        r = self.cli(self.plage(sommet), "--json", "--repo", str(self.depot))
        self.assertEqual(r.returncode, 4)
        lu = json.loads(r.stdout)
        self.assertEqual((lu["format"], lu["sans_code"], lu["chemins_code"]), (1, None, None))
        self.assertTrue(lu["raison"])


class ListeDuDepot(unittest.TestCase):
    """La liste réelle (configuration) : les familles de la décision Q-N6 y sont, et rien de ce qui est du code."""

    def test_les_familles_nommees_y_sont_et_le_code_n_y_est_pas(self):
        chemin = RACINE / LISTE
        self.assertTrue(chemin.is_file(), f"{LISTE} absente")
        lignes = [l.partition("#")[0].strip() for l in chemin.read_text(encoding="utf-8").splitlines()]
        lignes = [l for l in lignes if l]
        for prefixe in ("docs/", "openspec/", "_bmad-output/initiative-pmzilla-lab/"):
            self.assertIn(prefixe, lignes)
        for interdit in ("tests/", "tools/", "mothra/", ".claude/", "CLAUDE.md", ""):
            self.assertNotIn(interdit, lignes)
        self.assertTrue(all(l.endswith("/") or "." in l for l in lignes), "un préfixe de dossier finit par /")


IMPORTS_ADMIS = {"json", "os", "re", "subprocess", "sys", "pathlib"}
MOTIFS_INTERDITS = (r"ANTHROPIC_API_KEY", r"api\.anthropic\.com", r"x-api-key", r"sk-ant")


def ecarts_sans_api_facturee(source):
    """Ce que la source d'un outil mécanique ne doit pas porter : un import hors de la liste fermée (donc ni SDK ni réseau) ou une clé ou une adresse de service payant."""
    ecarts = []
    for noeud in ast.walk(ast.parse(source)):
        noms = [a.name for a in noeud.names] if isinstance(noeud, ast.Import) else [noeud.module or ""] if isinstance(noeud, ast.ImportFrom) else []
        ecarts += [f"import {n}" for n in noms if n.split(".")[0] not in IMPORTS_ADMIS]
    ecarts += [m for m in MOTIFS_INTERDITS if re.search(m, source, re.I)]
    return ecarts


class SansApiFacturee(unittest.TestCase):
    """R-20261210-91, D11 : la fonction « sans code » est mécanique ; elle n'appelle aucun service payant (ni clé, ni SDK, ni réseau)."""

    def test_la_source_de_sans_code_n_a_ni_cle_ni_sdk_ni_reseau(self):
        self.assertTrue(OUTIL.is_file(), "tools/sans_code.py absent")
        self.assertEqual(ecarts_sans_api_facturee(OUTIL.read_text(encoding="utf-8")), [])

    def test_le_controle_voit_un_import_reseau_ou_une_cle_ajoutes(self):
        source = OUTIL.read_text(encoding="utf-8")
        for ajout in ("import urllib.request", "from urllib import request", "import anthropic", "import socket", "import requests", "K = 'ANTHROPIC_API_KEY'", "U = 'https://api.anthropic.com'"):
            with self.subTest(ajout=ajout):
                self.assertTrue(ecarts_sans_api_facturee(ajout + "\n" + source), ajout)

    def test_le_controle_ne_signale_pas_un_import_admis(self):
        self.assertEqual(ecarts_sans_api_facturee("import json\nimport os.path\nfrom pathlib import Path\n"), [])


if __name__ == "__main__":
    unittest.main()
