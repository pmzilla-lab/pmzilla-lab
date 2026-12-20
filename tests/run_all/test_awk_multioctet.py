"""
Le bilan de la suite npm de tests/run_all.sh (les deux awk de corps_suite_npm) lit une sortie dont un caractère multioctet peut être coupé
(sortie tronquée de npm) : sous une locale UTF-8, awk échoue (« multibyte conversion failure ») et la suite passe au rouge à tort.

    python3 -m unittest discover -s tests/run_all -v
"""
import os
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_run_all as base  # noqa: E402   (le module, non la classe : sinon unittest la collecterait ici)

COUPE = "▶ groupe\n  ✔ alpha (0.5ms)\n  ﹣ beta (0.1ms) # SKIP\n".encode() + b"  \xe2\x84\n" + "ℹ tests 2\nℹ suites 1\nℹ pass 1\nℹ fail 0\nℹ cancelled 0\nℹ skipped 1\nℹ todo 0\n".encode()


class BilanNpmCaractereCoupe(unittest.TestCase):
    setUp = base.SuiteNpm.setUp
    espace = base.SuiteNpm.espace

    def lancer(self, *arguments, **variables):
        env = {k: v for k, v in os.environ.items() if k not in ("PMZILLA_ENTREES_JUGE_CHANGEES", "PMZILLA_NO_EVALS", "DBTEST_PORT")
               and not k.startswith(("PMZILLA_LAB_DB_", "MOTHRA_DB_"))}
        env.update({"RUN_ALL_ROOT": str(self.racine), "RUN_ALL_DEPS": "", "RUN_ALL_SUITES_NPM": base.SUITES_NPM,
                    "PATH": f"{self.bin}{os.pathsep}{env['PATH']}", "FAUX_NPM_JOURNAL": str(self.journal), "FAUX_NPM_SORTIE": str(self.sortie_npm)}, **variables)
        # La sortie contient l'octet coupé : décodée avec remplacement.
        return subprocess.run(["bash", str(base.RUN_ALL), *arguments], env=env, capture_output=True, text=True, errors="replace", timeout=120,
                              stdin=subprocess.DEVNULL, cwd=self.racine)

    def test_caractere_multioctet_coupe_sous_locale_utf8_ne_casse_pas_le_bilan(self):
        self.sortie_npm.write_bytes(COUPE)
        resultat = self.lancer("-v", "mothra", LC_ALL="en_US.UTF-8")
        self.assertEqual(resultat.returncode, 0, resultat.stdout + resultat.stderr)
        self.assertNotIn("multibyte", resultat.stdout + resultat.stderr)
        self.assertIn("2 réussis, 0 échec(s)", resultat.stdout.splitlines())
        self.assertIn("saut : beta", resultat.stdout.splitlines())


if __name__ == "__main__":
    unittest.main()
