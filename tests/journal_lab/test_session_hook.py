"""Hooks de session : .claude/settings.json déclare trois commandes SessionStart, dans cet ordre (rappel des revues dues, rappel de la
file GitHub de la spec github-roadmap, puis reprise du relais de session), un crochet UserPromptSubmit (à chaque message) et un crochet
PostToolUse (après chaque appel d'outil), les deux derniers exécutant tools/relais_session.py (change reduire-gestes-auteur, R2), et aucun
autre hook que, une fois posée, l'entrée des gardes (change deny-rules-review, D9 ; deux gardes depuis le retrait de la garde des tubes,
R-20261204-31).

    python3 -m unittest discover -s tests/journal_lab -v
"""
import json
import unittest
from pathlib import Path

REGLAGES = Path(__file__).resolve().parents[2] / ".claude" / "settings.json"
RAPPELS = [
    "uv run tools/journal_lab.py experiment due --session-hook",
    "uv run tools/roadmap.py reminder --session-hook",
]
SCRIPT_RELAIS = "tools/relais_session.py"


def commandes(hooks: dict, evenement: str) -> list:
    return [h.get("command") for g in hooks.get(evenement, []) for h in g.get("hooks", []) if h.get("type") == "command"]


class HookDeSession(unittest.TestCase):
    def setUp(self):
        self.hooks = json.loads(REGLAGES.read_text(encoding="utf-8")).get("hooks", {})

    def test_session_start_lance_les_deux_rappels_puis_le_relais_dans_l_ordre(self):
        """assertion modifiée : la liste exacte compte désormais un troisième crochet, la reprise du relais de session, après les deux
        rappels qui gardent leur ordre (R-20261206-08)."""
        lancees = commandes(self.hooks, "SessionStart")
        self.assertEqual(len(lancees), 3, lancees)
        self.assertEqual(lancees[:2], RAPPELS)
        self.assertIn(SCRIPT_RELAIS, lancees[2])
        self.assertIn(" reprendre --hook", lancees[2])

    def test_un_crochet_apres_chaque_appel_d_outil_execute_le_relais(self):
        """assertion modifiée : test ajouté, la forme PostToolUse n'est plus refusée mais attendue, avec une seule commande, le relais (R-20261206-08)."""
        lancees = commandes(self.hooks, "PostToolUse")
        self.assertEqual(len(lancees), 1, lancees)
        self.assertIn(SCRIPT_RELAIS, lancees[0])
        self.assertIn(" rappel --hook", lancees[0])

    def test_un_crochet_a_chaque_message_execute_le_relais(self):
        """assertion modifiée : test ajouté, le crochet UserPromptSubmit est attendu, avec une seule commande, le relais (R-20261206-08)."""
        lancees = commandes(self.hooks, "UserPromptSubmit")
        self.assertEqual(len(lancees), 1, lancees)
        self.assertIn(SCRIPT_RELAIS, lancees[0])
        self.assertIn(" rappel --hook", lancees[0])

    def test_aucun_autre_hook_n_est_declare(self):
        """La liste exacte des événements déclarés : SessionStart, les crochets du relais (UserPromptSubmit, PostToolUse) et l'entrée
        PreToolUse des gardes (change deny-rules-review, D9 ; deux gardes depuis R-20261204-31), dont le contenu est vérifié par tests/settings_deny.
        assertion modifiée : la liste compte les crochets du relais et EXIGE PreToolUse, posée depuis ; l'ancienne tolérance « avec ou sans
        PreToolUse » est retirée, tout autre événement reste refusé (R-20261206-08, R-20261206-09)."""
        self.assertEqual(sorted(self.hooks), ["PostToolUse", "PreToolUse", "SessionStart", "UserPromptSubmit"])


if __name__ == "__main__":
    unittest.main()
