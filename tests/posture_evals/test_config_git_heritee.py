"""
Régression : les dépôts Git temporaires des suites posture_evals ne subissent pas une configuration git héritée de l'environnement
(compteur, clés et valeurs de configuration, forme paramètres), par exemple un core.hooksPath vers des crochets qui refusent le commit.

    bash tests/run_all.sh posture_evals

Environnement simulé par mock.patch.dict : aucun appel au modèle, aucune base.
"""
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_branche  # noqa: E402
import test_copies_orphelines  # noqa: E402
import test_fichiers_ecrits  # noqa: E402


class ConfigGitHeritee(unittest.TestCase):
    def setUp(self):
        self.crochets = Path(tempfile.mkdtemp(prefix="crochets."))
        self.addCleanup(shutil.rmtree, self.crochets, True)
        crochet = self.crochets / "pre-commit"
        crochet.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
        crochet.chmod(0o755)

    def environnement(self, forme_parametres: bool):
        env = {"GIT_CONFIG_COUNT": "2",
               "GIT_CONFIG_KEY_0": "core.hooksPath", "GIT_CONFIG_VALUE_0": str(self.crochets),
               "GIT_CONFIG_KEY_1": "core.fsmonitor", "GIT_CONFIG_VALUE_1": "false"}
        if forme_parametres:
            env = {"GIT_CONFIG_PARAMETERS": f"'core.hooksPath={self.crochets}'"}
        return mock.patch.dict(os.environ, env)

    def verifie(self, classe):
        for forme_parametres in (False, True):
            with self.subTest(classe=classe.__name__, forme_parametres=forme_parametres), self.environnement(forme_parametres):
                cas = classe("setUp")
                try:
                    cas.setUp()
                finally:
                    cas.doCleanups()

    def verifie_config_globale(self, classe):
        globale = self.crochets / "gitconfig-global"
        globale.write_text(f"[core]\n\thooksPath = {self.crochets}\n", encoding="utf-8")
        with self.subTest(classe=classe.__name__, globale=True), mock.patch.dict(os.environ, {"GIT_CONFIG_GLOBAL": str(globale)}):
            cas = classe("setUp")
            try:
                cas.setUp()
            finally:
                cas.doCleanups()

    def test_config_globale_simulee_depot_de_test_branche(self):
        self.verifie_config_globale(test_branche.Depot)

    def test_config_globale_simulee_depot_de_test_copies_orphelines(self):
        self.verifie_config_globale(test_copies_orphelines.SignauxEtCopies)

    def test_config_globale_simulee_depot_de_test_fichiers_ecrits(self):
        self.verifie_config_globale(test_fichiers_ecrits.FichiersEcritsIgnores)

    def test_depot_de_test_branche(self):
        self.verifie(test_branche.Depot)

    def test_depot_de_test_copies_orphelines(self):
        self.verifie(test_copies_orphelines.SignauxEtCopies)

    def test_depot_de_test_fichiers_ecrits(self):
        self.verifie(test_fichiers_ecrits.FichiersEcritsIgnores)


if __name__ == "__main__":
    unittest.main()
