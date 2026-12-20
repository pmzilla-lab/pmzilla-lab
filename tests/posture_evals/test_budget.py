"""
Option de budget du jeu d'essai (change posture-evals-night-job, exigence « Budget option » de posture-evals-replay) :

    bash tests/run_all.sh posture_evals

L'option --budget <usd> additionne au même total courant le coût estimé de chaque séance de cas, de chaque jugement et de chaque rejeu ; avant
chaque appel payant, quand le total a atteint le budget, le passage s'arrête : enregistrement resultats.json avec arret_plafond vrai, complet
faux, validant faux et le total (cout_total), ligne BILAN avec « arrêt plafond », code de sortie 4. Le coût du jugement (aujourd'hui
écarté) est gardé. Sans l'option, rien ne change.

Un dépôt Git temporaire, une fausse séance (run_session remplacé, coût 0,30 $) et un faux juge (CLAUDE remplacé par un script qui rend
0,10 $) : aucun appel au modèle, aucun coût, aucune base.
"""
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import posture_evals as essai  # noqa: E402

RACINE_DEPOT = Path(__file__).resolve().parents[2]
LISTE = Path("tests/postures/fichiers-evalues.txt")
VOCABULAIRE = (RACINE_DEPOT / "tests/postures/vocabulaire.yaml").read_text(encoding="utf-8")
COUT_SEANCE = 0.30
COUT_JUGE = 0.10
CAS = [{"id": f"c{i}", "question": f"Question {i} ?", "posture": "Delivery", "judgements": ["Le critère tient."]} for i in (1, 2, 3)]
CAS_ECHEC = [{"id": "c1", "question": "Question ?", "posture": "Discovery"}]     # la séance annonce Delivery : une vérification bloquante échoue
SEANCE = [
    {"type": "assistant", "parent_tool_use_id": None, "message": {"content": [{"type": "text", "text": "[Posture : Delivery] réponse"}]}},
    {"type": "result", "result": "[Posture : Delivery] réponse", "total_cost_usd": COUT_SEANCE, "num_turns": 1, "is_error": False,
     "permission_denials": []},
]
FAUX_JUGE = """#!{py}
import json, os, sys
open(os.environ["BANC_JOURNAL_JUGE"], "a").write("appel\\n")
print(json.dumps({{"result": json.dumps({{"jugements": [{{"ok": True, "justification": "ok"}}]}}), "total_cost_usd": {cout}}}))
"""


def git(cwd: Path, *args: str) -> str:
    sortie = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
    if sortie.returncode != 0:
        raise AssertionError(f"git {' '.join(args)} : {sortie.stderr}")
    return sortie.stdout.strip()


def ecrire(racine: Path, chemin: str, texte: str) -> None:
    (racine / chemin).parent.mkdir(parents=True, exist_ok=True)
    (racine / chemin).write_text(texte, encoding="utf-8")


class Budget(unittest.TestCase):
    cas = CAS

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.ws = self.tmp / "workspace"
        self.ws.mkdir()
        env = {k: v for k, v in os.environ.items()
               if not k.startswith(("GIT_CONFIG_KEY_", "GIT_CONFIG_VALUE_")) and k != "GIT_CONFIG_PARAMETERS"}
        env.update({"GIT_CONFIG_COUNT": "0", "GIT_CONFIG_GLOBAL": str(self.tmp / "gitconfig"), "GIT_CONFIG_SYSTEM": "/dev/null",
                    "BANC_JOURNAL_JUGE": str(self.tmp / "juge.log")})
        env.pop("CLAUDECODE", None)
        patch = mock.patch.dict(os.environ, env, clear=True)
        patch.start()
        self.addCleanup(patch.stop)
        git(self.ws, "init", "-q", "-b", "main")
        git(self.ws, "config", "user.email", "t@example.org")
        git(self.ws, "config", "user.name", "test")
        ecrire(self.ws, "CLAUDE.md", "instructions main")
        ecrire(self.ws, ".claude/skills/pmzilla-x/SKILL.md", "posture main")
        ecrire(self.ws, ".claude/agents/pmzilla-critic.md", "critic")
        ecrire(self.ws, "tests/postures/vocabulaire.yaml", VOCABULAIRE)
        ecrire(self.ws, "tests/postures/memoire/m.md", "m")
        if (RACINE_DEPOT / LISTE).exists():
            shutil.copy2(RACINE_DEPOT / LISTE, self.ws / LISTE)
        git(self.ws, "add", "-A")
        git(self.ws, "commit", "-q", "-m", "initial")
        self.cas_file = self.tmp / "cas.yaml"
        self.cas_file.write_text(yaml.safe_dump(self.cas, allow_unicode=True), encoding="utf-8")
        self.seances = []
        self.juge = self.tmp / "faux-juge"
        self.juge.write_text(FAUX_JUGE.format(py=sys.executable, cout=COUT_JUGE), encoding="utf-8")
        self.juge.chmod(0o755)

        def fausse_seance(question, copie, mcp, model, trace, *a, **k):
            self.seances.append(question)
            return SEANCE

        for patch in (mock.patch.object(essai, "WORKSPACE", self.ws),
                      mock.patch.object(essai, "DATA", self.tmp / "essais"),
                      mock.patch.object(essai, "REPORT_DIR", self.tmp / "rapports"),
                      mock.patch.object(essai, "CASES_FILE", self.cas_file),
                      mock.patch.object(essai, "CLAUDE", str(self.juge)),
                      mock.patch.object(essai, "create_cases_database", lambda: None),
                      mock.patch.object(essai, "prepare_memory", lambda *a, **k: {}),
                      mock.patch.object(essai, "run_session", fausse_seance)):
            patch.start()
            self.addCleanup(patch.stop)

    def lancer(self, *arguments, retries="0"):
        """(code de sortie, sortie) du jeu d'essai ; le code est 0 quand main rend sans SystemExit."""
        sortie = io.StringIO()
        code = 0
        with mock.patch.object(sys, "argv", ["posture_evals.py", "--retries", retries, "--committed-state", *arguments]), \
             contextlib.redirect_stdout(sortie), contextlib.redirect_stderr(sortie):
            try:
                essai.main()
            except SystemExit as arret:
                code = arret.code if isinstance(arret.code, int) else 1
        return code, sortie.getvalue()

    def appels_juge(self) -> int:
        chemin = self.tmp / "juge.log"
        return len(chemin.read_text().splitlines()) if chemin.exists() else 0

    def enregistrement(self) -> dict:
        return json.loads(max((self.tmp / "essais").glob("*/resultats.json")).read_text(encoding="utf-8"))


class BudgetAtteint(Budget):
    def test_budget_atteint_apres_un_cas_aucune_seance_ni_jugement_de_plus(self):
        code, sortie = self.lancer("--budget", "0.40")        # cas 1 : séance 0,30 + jugement 0,10 = 0,40, le budget est atteint
        self.assertEqual(code, 4, sortie)
        self.assertEqual(len(self.seances), 1)
        self.assertEqual(self.appels_juge(), 1)
        donnees = self.enregistrement()
        self.assertIs(donnees["arret_plafond"], True)
        self.assertAlmostEqual(donnees["cout_total"], 0.40)
        self.assertEqual([c["id"] for c in donnees["cas"]], ["c1"])

    def test_arret_avant_le_jugement_quand_la_seance_atteint_le_budget(self):
        code, sortie = self.lancer("--budget", "0.30")        # la séance du cas 1 atteint 0,30 : le jugement n'est pas payé
        self.assertEqual(code, 4, sortie)
        self.assertEqual(len(self.seances), 1)
        self.assertEqual(self.appels_juge(), 0, "arrêt avant le prochain appel payant")
        self.assertAlmostEqual(self.enregistrement()["cout_total"], 0.30)

    def test_l_enregistrement_arrete_n_est_ni_complet_ni_validant(self):
        self.lancer("--budget", "0.40")
        donnees = self.enregistrement()
        self.assertIs(donnees["complet"], False)
        self.assertIs(donnees["validant"], False)
        self.assertIs(donnees["arret_plafond"], True)

    def test_le_bilan_dit_arret_plafond(self):
        code, sortie = self.lancer("--budget", "0.40")
        ligne = next(l for l in sortie.splitlines() if l.startswith("BILAN"))
        self.assertIn("arrêt plafond", ligne)

    def test_code_de_sortie_dedie_distinct_des_autres_codes_du_jeu(self):
        code, _ = self.lancer("--budget", "0.40")
        self.assertEqual(code, 4)
        self.assertNotIn(code, (0, 1, 2, 3, 6))

    def test_le_cout_total_estime_ne_depasse_pas_d_un_appel_de_plus_que_le_budget(self):
        self.lancer("--budget", "0.50")     # cas 1 : 0,40 < 0,50 ; cas 2 : séance 0,30 -> 0,70 : arrêt avant son jugement
        self.assertEqual(len(self.seances), 2)
        self.assertEqual(self.appels_juge(), 1)
        self.assertAlmostEqual(self.enregistrement()["cout_total"], 0.70)


class CoutsCompte(Budget):
    def test_cout_du_jugement_garde_dans_le_total_et_l_enregistrement(self):
        code, sortie = self.lancer("--budget", "100")
        self.assertEqual(code, 0, sortie)
        self.assertEqual(self.appels_juge(), 3)
        donnees = self.enregistrement()
        self.assertAlmostEqual(donnees["cout_total"], 3 * (COUT_SEANCE + COUT_JUGE))
        self.assertIsNot(donnees.get("arret_plafond"), True)
        self.assertIs(donnees["complet"], True)

    def test_passage_complet_sous_budget_reste_validant_et_garde_son_empreinte(self):
        self.lancer("--budget", "100")
        donnees = self.enregistrement()
        self.assertIs(donnees["validant"], True)
        self.assertTrue(donnees["evaluated_fingerprint"].startswith("v1:"))

    def test_sans_l_option_aucun_arret_et_comportement_inchange(self):
        code, sortie = self.lancer()
        self.assertEqual(code, 0, sortie)
        self.assertEqual(len(self.seances), 3)
        self.assertIsNot(self.enregistrement().get("arret_plafond"), True)
        self.assertNotIn("arrêt plafond", sortie)


class RejeuxCompte(Budget):
    cas = CAS_ECHEC

    def test_le_cout_des_rejeux_entre_dans_le_total(self):
        code, sortie = self.lancer("--budget", "100", retries="1")
        self.assertEqual(len(self.seances), 2, "séance et un rejeu")
        self.assertAlmostEqual(self.enregistrement()["cout_total"], 2 * COUT_SEANCE)

    def test_aucun_rejeu_ne_part_quand_le_budget_est_atteint(self):
        code, sortie = self.lancer("--budget", "0.30", retries="1")
        self.assertEqual(code, 4, sortie)
        self.assertEqual(len(self.seances), 1, "le rejeu est un appel payant : il ne part pas")
        self.assertIs(self.enregistrement()["arret_plafond"], True)


if __name__ == "__main__":
    unittest.main()
