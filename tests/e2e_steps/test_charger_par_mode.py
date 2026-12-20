"""
Test d'acceptation de l'étape de chargement partagée, par mode (besoin 370, change mothra-public-demo-complete-dataset, tranche 1, tâche 1.1, design DD3 ;
lignes G « Demo loads the demo profile » et « End-to-end loads both »). Écrit avant le code, sans lire le code à écrire.

e2e_charger de tools/e2e_steps.sh lance, en mode démo, le chargeur avec le profil de démo seul (jeu_synthetique.py --profil demo, sans la tranche 1),
et, en mode de bout en bout, le chargeur de la tranche 1 avec le jeu de démo en supplément.
Hypothèses de la testeuse, à confirmer et jamais à affaiblir : le mode démo est signalé à l'étape par la variable DEMO=1 (celle de tools/dbtest.sh --demo, qui
source l'étape) ; sans elle, ou avec DEMO=0, c'est le mode de bout en bout (tests/db_scripts/test_charger_tranche1.sh, inchangé, le prouve) ; en mode de bout en bout
le chargement reste un seul appel de tranche1.py, dont les arguments nomment le jeu de démo.
Faux uv en tête du PATH : il note ses arguments ; aucune base, aucun Docker, aucune donnée réelle. Placé dans la suite e2e_steps (Python) et non dans une nouvelle suite shell :
une entrée de plus dans tests/suites_shell.txt rend rouge test_meme_liste_qu_avant (tests/run_all/test_run_all.py), que la testeuse ne change pas.

    bash tests/run_all.sh e2e_steps
"""
from __future__ import annotations

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
VARIABLES_RETIREES = ("E2E_CMD_CHARGEUR", "DBTEST_E2E_CHARGEUR", "DBTEST_PORT", "PMZILLA_LAB_DB_PORT", "PMZILLA_LAB_DB_URL", "DEMO")


class ChargementParMode(unittest.TestCase):
    def charge(self, demo: str | None) -> tuple[int, list[str]]:
        """Étape partagée dans un processus neuf, comme la démo et le mode de bout en bout la sourcent ; rend (code, lignes notées par le faux uv)."""
        with tempfile.TemporaryDirectory() as tmp:
            journal = Path(tmp) / "uv.log"
            journal.write_text("")
            bin_ = Path(tmp) / "bin"
            bin_.mkdir()
            faux = bin_ / "uv"
            faux.write_text('#!/bin/bash\necho "uv $*" >> "$FAUX_LOG"\nexit 0\n')
            faux.chmod(0o755)
            env = {k: v for k, v in os.environ.items() if k not in VARIABLES_RETIREES}
            env["FAUX_LOG"] = str(journal)
            env["PATH"] = f"{bin_}:{env['PATH']}"
            if demo is not None:
                env["DEMO"] = demo
            fini = subprocess.run(
                ["bash", "-c", ". tools/e2e_steps.sh; e2e_retraits; E2E_VARIABLES_BASE=(); E2E_PORT_BASE=55432; e2e_charger"],
                cwd=RACINE, env=env, capture_output=True, text=True, timeout=60)
            return fini.returncode, [ligne for ligne in journal.read_text().splitlines() if ligne.strip()]

    def test_le_mode_demo_lance_le_profil_de_demo_seul(self):
        code, lignes = self.charge("1")
        self.assertEqual(code, 0)
        self.assertEqual(len(lignes), 1, lignes)
        self.assertIn("jeu_synthetique.py", lignes[0])
        self.assertIn("--profil demo", lignes[0])

    def test_le_mode_demo_ne_charge_pas_le_jeu_temoin(self):
        _, lignes = self.charge("1")
        self.assertFalse(any("tranche1.py" in ligne for ligne in lignes), lignes)

    def test_le_mode_de_bout_en_bout_charge_le_jeu_temoin_et_le_jeu_de_demo(self):
        code, lignes = self.charge(None)
        self.assertEqual(code, 0)
        self.assertEqual(len(lignes), 1, lignes)
        self.assertIn("tests/mothra_donnees/tranche1.py", lignes[0])
        self.assertIn("demo", lignes[0].lower(), "l'appel doit nommer le jeu de démo en supplément")

    def test_le_mode_de_bout_en_bout_n_est_pas_le_profil_de_demo_seul(self):
        _, lignes = self.charge(None)
        self.assertFalse(any("--profil demo" in ligne for ligne in lignes), lignes)

    def test_demo_a_zero_est_le_mode_de_bout_en_bout(self):
        _, lignes = self.charge("0")
        self.assertTrue(any("tranche1.py" in ligne for ligne in lignes), lignes)
        self.assertFalse(any("--profil demo" in ligne for ligne in lignes), lignes)


if __name__ == "__main__":
    unittest.main()
