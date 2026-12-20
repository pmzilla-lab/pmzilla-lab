"""
Non-régression (reserve#199) : le bilan de la suite npm de tests/run_all.sh ne dépend pas de la locale quand la sortie de npm contient un octet
UTF-8 coupé (rapport de couverture tronqué) : LC_ALL=C, LANG UTF-8 sans LC_ALL, et sortie d'échec avec octet coupé.

    python3 -m unittest discover -s tests/run_all -p 'test_npm_locale.py' -v
"""
import os
import unittest
from unittest import mock
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_awk_multioctet as ref  # noqa: E402

COUPE = ref.COUPE


class BilanNpmSelonLocale(unittest.TestCase):
    setUp = ref.BilanNpmCaractereCoupe.setUp
    espace = ref.BilanNpmCaractereCoupe.espace
    _lancer_ref = ref.BilanNpmCaractereCoupe.lancer

    def lancer(self, *arguments, **variables):
        # Environnement hérité purgé de toute variable de locale : seul ce que le test pose compte (rien ne prime sur LC_CTYPE/LANG).
        with mock.patch.dict(os.environ):
            for nom in [k for k in os.environ if k in ("LANG", "LANGUAGE") or k.startswith("LC_")]:
                del os.environ[nom]
            return self._lancer_ref(*arguments, **variables)

    def _ok(self, **variables):
        self.sortie_npm.write_bytes(COUPE)
        resultat = self.lancer("-v", "mothra", **variables)
        self.assertEqual(resultat.returncode, 0, resultat.stdout + resultat.stderr)
        self.assertNotIn("multibyte", resultat.stdout + resultat.stderr)
        self.assertNotIn("sans bilan lisible", resultat.stdout)
        self.assertNotIn("aucun test", resultat.stdout)
        self.assertIn("2 réussis, 0 échec(s)", resultat.stdout.splitlines())
        self.assertIn("saut : beta", resultat.stdout.splitlines())

    def test_locale_c(self):
        self._ok(LC_ALL="C")

    def test_lang_utf8_sans_lc_all(self):
        self._ok(LANG="en_US.UTF-8", LC_CTYPE="en_US.UTF-8")

    def test_lang_francais_utf8(self):
        self._ok(LANG="fr_FR.UTF-8", LC_CTYPE="fr_FR.UTF-8")

    def test_echec_avec_octet_coupe_reste_un_echec_lisible(self):
        sortie = COUPE.replace(b"\xe2\x84\n", b"\xe2\x84\n\xe2\n").replace("ℹ fail 0".encode(), "ℹ fail 1".encode())
        self.assertNotEqual(sortie, COUPE)
        self.assertIn(b"\xe2\x84\n\xe2\n", sortie)
        self.assertIn("ℹ fail 1".encode(), sortie)
        self.sortie_npm.write_bytes(sortie)
        resultat = self.lancer("-v", "mothra", LC_ALL="C")
        self.assertNotEqual(resultat.returncode, 0, resultat.stdout)
        self.assertNotIn("multibyte", resultat.stdout + resultat.stderr)
        self.assertNotIn("sans bilan lisible", resultat.stdout)
        self.assertIn("1 échec(s)", resultat.stdout)



if __name__ == "__main__":
    unittest.main()
