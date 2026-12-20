"""
Variables de remplacement des étapes de bout en bout jamais héritées de l'environnement (fiche du 2026-11-22, défaut (a) du rejeu P1 ; décision
R-20261122-39, option A1) : au chargement, tools/e2e_steps.sh retire E2E_CMD_MIGRER, E2E_CMD_CHARGEUR, E2E_CMD_BUILD, E2E_CMD_SERVEUR, E2E_CMD_PASSE
et E2E_SORTIE_PASSE, pour qu'aucun environnement hérité ne rende la phase de bout en bout verte sans vraie passe. E2E_CMD_SONDE reste héritable : la
sonde ne fait qu'attendre, le serveur réel (kill -0) et la passe réelle restent exigés, elle ne peut donc pas donner un vert. Les appelants posent les
variables après le chargement.

    bash tests/run_all.sh e2e_steps

Remplace : rien. Retrait : permanent, tant que les étapes sourcées ne doivent rien hériter de l'environnement de l'appelant.

Aucune base, aucun Docker, aucun serveur réel : les étapes sont sourcées dans un processus bash neuf.
"""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]

RETIREES = ("E2E_CMD_MIGRER", "E2E_CMD_CHARGEUR", "E2E_CMD_BUILD", "E2E_CMD_SERVEUR", "E2E_CMD_PASSE", "E2E_SORTIE_PASSE")


def bash(script, env=None):
    """Lance un petit script bash dans un processus neuf ; rend (code, stdout, stderr)."""
    cadre = dict(os.environ)
    cadre.update(env or {})
    fini = subprocess.run(["bash", "-c", script], cwd=RACINE, env=cadre, capture_output=True, text=True, timeout=60)
    return fini.returncode, fini.stdout, fini.stderr


class ChargementRetire(unittest.TestCase):
    def test_chaque_variable_heritee_est_retiree_au_chargement(self):
        for nom in RETIREES:
            with self.subTest(variable=nom):
                code, sortie, erreur = bash('. tools/e2e_steps.sh; echo "valeur=${%s-absente}"' % nom, env={nom: "heritee"})
                self.assertEqual((code, erreur), (0, ""))
                self.assertEqual(sortie.strip(), "valeur=absente")

    def test_la_sonde_heritee_est_gardee(self):
        code, sortie, erreur = bash('. tools/e2e_steps.sh; echo "valeur=${E2E_CMD_SONDE-absente}"', env={"E2E_CMD_SONDE": "sonde-heritee"})
        self.assertEqual((code, erreur), (0, ""))
        self.assertEqual(sortie.strip(), "valeur=sonde-heritee")

    def test_une_variable_posee_apres_le_chargement_est_prise(self):
        with tempfile.TemporaryDirectory() as dossier:
            faux = Path(dossier) / "passe.sh"
            faux.write_text('#!/bin/bash\necho "passe-posee-apres"\n', encoding="utf-8")
            faux.chmod(0o755)
            code, sortie, erreur = bash(
                '. tools/e2e_steps.sh; e2e_retraits; E2E_PORT_BASE=1; E2E_PORT_SERVEUR=2; E2E_CMD_PASSE="%s"; e2e_passe' % faux
            )
            self.assertEqual((code, erreur), (0, ""))
            self.assertIn("passe-posee-apres", sortie)


class PasseHeritee(unittest.TestCase):
    def test_une_passe_heritee_n_est_pas_lancee_et_la_vraie_passe_l_est(self):
        with tempfile.TemporaryDirectory() as dossier:
            dossier = Path(dossier)
            faux = dossier / "passe-heritee.sh"
            faux.write_text('#!/bin/bash\necho "FAUSSE-PASSE"\necho "  1 passed (1s)"\n', encoding="utf-8")
            faux.chmod(0o755)
            arbre = dossier / "arbre"
            (arbre / "tests").mkdir(parents=True)
            (arbre / "tests" / "run_e2e.sh").write_text('#!/bin/bash\necho "VRAIE-PASSE"\nexit 1\n', encoding="utf-8")
            sortie_passe = dossier / "sortie-passe"
            code, sortie, erreur = bash(
                'cd "%s"; . "%s/tools/e2e_steps.sh"; e2e_retraits; E2E_PORT_BASE=1; E2E_PORT_SERVEUR=2; e2e_passe; echo "rc=$?"'
                % (arbre, RACINE),
                env={"E2E_CMD_PASSE": str(faux), "E2E_SORTIE_PASSE": str(sortie_passe)},
            )
            self.assertEqual(code, 0)
            self.assertIn("VRAIE-PASSE", sortie)
            self.assertNotIn("FAUSSE-PASSE", sortie)
            self.assertIn("rc=1", sortie)
            self.assertFalse(sortie_passe.exists(), "la sortie de la passe ne doit pas aller dans un fichier choisi par l'environnement")


if __name__ == "__main__":
    unittest.main()
