"""
Seconde passe de bout en bout (change mothra-conviction-page-published-sheet-fingerprint-e2e, exigence « The end-to-end chain also runs the fingerprint pass » de
mothra-tooling, scénarios « Project chosen », « Project refused » et « Fingerprint specs kept out of the main pass ») : le choix du projet Playwright par
MOTHRA_E2E_PROJET dans tests/run_e2e.sh, et la configuration de tests/e2e/playwright.config.ts lue comme du texte.

    bash tests/run_all.sh e2e_steps

Aucune base, aucun Docker, aucun serveur, aucun navigateur : run_e2e.sh est copié dans un arbre temporaire avec un faux lanceur et un faux cli.js qui n'écrivent que
leurs arguments et leur environnement.
"""
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
URL = "http://127.0.0.1:3299"


def lancer(arbre, env):
    cadre = {k: v for k, v in os.environ.items() if not k.startswith(("MOTHRA_", "PMZILLA_LAB_DB_", "RUN_E2E_"))}
    cadre.update({"DBTEST_PORT": "55432", "MOTHRA_E2E_URL": URL})
    cadre.update(env)
    return subprocess.run(["bash", str(arbre / "tests" / "run_e2e.sh")], cwd=arbre, env=cadre, capture_output=True, text=True, timeout=60)


class Arbre:
    def __enter__(self):
        self.dossier = tempfile.TemporaryDirectory()
        arbre = Path(self.dossier.name)
        (arbre / "tests").mkdir()
        shutil.copy(RACINE / "tests" / "run_e2e.sh", arbre / "tests" / "run_e2e.sh")
        cli = arbre / "mothra" / "node_modules" / "@playwright" / "test" / "cli.js"
        cli.parent.mkdir(parents=True)
        cli.write_text('console.log("CLI " + process.argv.slice(2).join(" "));\n', encoding="utf-8")
        lanceur = arbre / "lanceur.sh"
        lanceur.write_text('#!/bin/bash\necho "LANCEUR projet=${MOTHRA_E2E_PROJET-absent}"\n'.replace("§", "$"), encoding="utf-8")
        lanceur.chmod(0o755)
        return arbre

    def __exit__(self, *args):
        self.dossier.cleanup()


class ProjetChoisi(unittest.TestCase):
    def test_le_lanceur_recoit_le_projet_empreinte(self):
        with Arbre() as arbre:
            fini = lancer(arbre, {"RUN_E2E_LANCEUR": str(arbre / "lanceur.sh"), "MOTHRA_E2E_PROJET": "empreinte"})
            self.assertEqual(fini.returncode, 0, fini.stdout + fini.stderr)
            self.assertIn("LANCEUR projet=empreinte", fini.stdout)

    def test_la_ligne_de_commande_de_playwright_porte_le_projet_empreinte(self):
        with Arbre() as arbre:
            fini = lancer(arbre, {"MOTHRA_E2E_PROJET": "empreinte"})
            self.assertEqual(fini.returncode, 0, fini.stdout + fini.stderr)
            self.assertRegex(fini.stdout, r"CLI test .*--project empreinte")

    def test_sans_variable_ou_vide_le_projet_est_chromium(self):
        for env in ({}, {"MOTHRA_E2E_PROJET": ""}, {"MOTHRA_E2E_PROJET": "chromium"}):
            with self.subTest(env=env), Arbre() as arbre:
                fini = lancer(arbre, env)
                self.assertEqual(fini.returncode, 0, fini.stdout + fini.stderr)
                self.assertRegex(fini.stdout, r"CLI test .*--project chromium")
                self.assertNotIn("empreinte", fini.stdout)


class ProjetRefuse(unittest.TestCase):
    def test_un_autre_projet_est_refuse_avant_tout_lancement(self):
        for valeur in ("firefox", "Empreinte", "chromium empreinte", "empreinte;ls"):
            with self.subTest(projet=valeur), Arbre() as arbre:
                fini = lancer(arbre, {"MOTHRA_E2E_PROJET": valeur, "RUN_E2E_LANCEUR": str(arbre / "lanceur.sh")})
                self.assertEqual(fini.returncode, 2, fini.stdout + fini.stderr)
                self.assertIn("run_e2e : projet refusé (chromium ou empreinte)", fini.stdout + fini.stderr)
                self.assertNotIn("LANCEUR", fini.stdout)
                self.assertNotIn("CLI ", fini.stdout)

    def test_le_refus_ne_lance_ni_le_lanceur_ni_playwright(self):
        with Arbre() as arbre:
            fini = lancer(arbre, {"MOTHRA_E2E_PROJET": "firefox"})
            self.assertEqual(fini.returncode, 2, fini.stdout + fini.stderr)
            self.assertNotIn("CLI ", fini.stdout)


class ConfigurationPlaywright(unittest.TestCase):
    def setUp(self):
        self.texte = (RACINE / "tests" / "e2e" / "playwright.config.ts").read_text(encoding="utf-8")

    def projet(self, nom):
        trouve = re.search(r"\{[^{}]*name:\s*\"%s\"[^{}]*(?:\{[^{}]*\}[^{}]*)*\}" % re.escape(nom), self.texte)
        self.assertIsNotNone(trouve, "projet %s absent de la configuration" % nom)
        return trouve.group(0)

    def test_le_projet_chromium_ignore_les_specs_empreinte(self):
        self.assertRegex(self.projet("chromium"), r"testIgnore:\s*\"\*\.empreinte\.spec\.ts\"")

    def test_le_projet_empreinte_ne_prend_que_les_specs_empreinte(self):
        projet = self.projet("empreinte")
        self.assertRegex(projet, r"testMatch:\s*\"\*\.empreinte\.spec\.ts\"")
        self.assertNotIn("testIgnore", projet)

    def test_les_deux_projets_ont_le_meme_navigateur(self):
        self.assertEqual(len(re.findall(r"browserName:\s*\"chromium\"", self.texte)), 2)


if __name__ == "__main__":
    unittest.main()
