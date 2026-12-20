"""
Configuration du grand plan de la démo et du bout en bout (besoin 370, change mothra-public-demo-complete-dataset, tranche 2, tâche 5.2, design DD9 ;
ligne G « Inherited big room configuration »). Écrit avant le code, sans lire le code à écrire.

e2e_demarrer_serveur de tools/e2e_steps.sh (étape partagée par la démo et le bout en bout) donne au serveur le modèle de grand plan synthétique et le fichier de
jours fériés synthétique de l'arbre (le modèle de la démo, big-room-modele-demo.json, pour les deux modes : démo et bout en bout, Q6 tranchée par Ulysse, DD9 amendé) (mothra/server/exemples/), sous les variables MOTHRA_BIG_ROOM_MODEL_FILE et MOTHRA_HOLIDAY_CALENDARS_FILE (event-plan, sur main),
et jamais une valeur héritée de l'environnement de l'appelant (e2e_retraits retire déjà toute variable MOTHRA_*).
Hypothèses de la testeuse, à confirmer et jamais à affaiblir : le chemin posé est <E2E_RACINE>/mothra/server/exemples/<fichier> ; le serveur double (E2E_CMD_SERVEUR)
écrit les deux variables qu'il reçoit ; l'étape est placée dans la suite e2e_steps (Python) et non dans db_scripts : une entrée de plus dans tests/suites_shell.txt rend rouge
test_meme_liste_qu_avant (même raison que test_charger_par_mode.py, DD1 note). Aucune base, aucun Docker, aucune donnée réelle.

    bash tests/run_all.sh e2e_steps
"""
from __future__ import annotations

import os
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
MODELE = "MOTHRA_BIG_ROOM_MODEL_FILE"
FERIES = "MOTHRA_HOLIDAY_CALENDARS_FILE"


class ConfigurationDuGrandPlan(unittest.TestCase):
    def demarre(self, heritage: dict[str, str]) -> dict[str, str]:
        """Démarre le serveur double par l'étape partagée ; rend les deux variables qu'il a reçues ('absente' si non posée)."""
        with tempfile.TemporaryDirectory() as tmp:
            faux = Path(tmp) / "serveur.sh"
            sortie = Path(tmp) / "env"
            faux.write_text(
                '#!/bin/bash\necho "modele=${%s-absente}" > "$FAUX_ENV.tmp"\necho "feries=${%s-absente}" >> "$FAUX_ENV.tmp"\nmv "$FAUX_ENV.tmp" "$FAUX_ENV"\n' % (MODELE, FERIES)
            )
            faux.chmod(0o755)
            env = {k: v for k, v in os.environ.items() if not k.startswith("MOTHRA_") and not k.startswith("E2E_")}
            env.update(heritage)
            env["FAUX_ENV"] = str(sortie)
            script = (
                ". tools/e2e_steps.sh; e2e_retraits; E2E_CMD_SERVEUR=%s; E2E_RACINE=%s; E2E_PORT_BASE=55432; E2E_PORT_SERVEUR=3299; "
                "E2E_MOTHRA_PYTHON=/usr/bin/python3; E2E_SECRET_VUES=a; E2E_SECRET_STOCKAGE=b; e2e_demarrer_serveur; wait $E2E_SERVEUR_PID" % (faux, RACINE)
            )
            fini = subprocess.run(["bash", "-c", script], cwd=RACINE, env=env, capture_output=True, text=True, timeout=60)
            self.assertEqual(fini.returncode, 0, fini.stdout + fini.stderr)
            for _ in range(100):
                if sortie.exists():
                    break
                time.sleep(0.05)
            self.assertTrue(sortie.exists(), "le serveur double n'a rien écrit")
            lu = dict(ligne.split("=", 1) for ligne in sortie.read_text().splitlines())
            return {MODELE: lu["modele"], FERIES: lu["feries"]}

    def test_le_serveur_recoit_les_fichiers_synthetiques_de_l_arbre(self):
        recu = self.demarre({})
        self.assertEqual(recu[MODELE], str(RACINE / "mothra/server/exemples/big-room-modele-demo.json"))
        self.assertEqual(recu[FERIES], str(RACINE / "mothra/server/exemples/big-room-feries-exemple.json"))

    def test_les_fichiers_de_l_arbre_existent(self):
        self.assertTrue((RACINE / "mothra/server/exemples/big-room-modele-demo.json").is_file())
        self.assertTrue((RACINE / "mothra/server/exemples/big-room-feries-exemple.json").is_file())

    def test_une_valeur_heritee_n_est_jamais_passee(self):
        recu = self.demarre({MODELE: "/autre/modele-reel.json", FERIES: "/autre/feries-reels.json"})
        self.assertEqual(recu[MODELE], str(RACINE / "mothra/server/exemples/big-room-modele-demo.json"))
        self.assertEqual(recu[FERIES], str(RACINE / "mothra/server/exemples/big-room-feries-exemple.json"))
        self.assertNotIn("autre", recu[MODELE] + recu[FERIES])


if __name__ == "__main__":
    unittest.main()
