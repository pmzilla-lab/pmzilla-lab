"""openspec/config.yaml : chaque règle est lue comme du texte. Une règle qui contient un « : » non protégé est lue par YAML comme un
dictionnaire, et openspec l'ignore sans rien dire ; les règles à deux-points sont donc entre guillemets. Le test charge le fichier,
vérifie que `rules` est un dictionnaire de listes dont chaque élément est une chaîne non vide, et que les listes proposal et design
portent la règle « What Mothra will consume », et que les listes proposal et tasks portent la règle des tranches de Mothra
(« product:mothra » et « mothra-tranches.md », décision du 2026-10-18). La liste proposal porte aussi, au texte exact, la règle
de la section « What this replaces », et le cycle de vie son déclencheur change.archive.before (décision du 2026-12-22).
Aucun accès extérieur.

    python3 -m unittest discover -s tests/workflow_commands -v
"""
import unittest
from pathlib import Path

import yaml

CONFIG = Path(__file__).resolve().parents[2] / "openspec" / "config.yaml"
MOTIF_MOTHRA = "What Mothra will consume"
MOTIFS_TRANCHES = ("product:mothra", "mothra-tranches.md")
REGLE_REMPLACEMENT = ('Include a section "What this replaces": the search command that finds every use of the old element, '
                      'and its result, each use marked removed, kept (with its reason) or later part (with its backlog entry). '
                      'A change that replaces nothing says so in one line.')


def charger_regles() -> dict:
    return yaml.safe_load(CONFIG.read_text(encoding="utf-8"))["rules"]


def charger_cycle_de_vie() -> dict:
    return yaml.safe_load(CONFIG.read_text(encoding="utf-8"))["lifecycle"]


class CycleDeVieOpenspecConfig(unittest.TestCase):
    """Le bloc `lifecycle` (OpenSpec 2.3.0) : `validate --all` ne tourne pas en CI, ce test tient lieu de garde de forme."""

    def test_trois_declencheurs_aux_bons_evenements_et_modes(self):
        cycle = charger_cycle_de_vie()
        # PyYAML (YAML 1.1) lit la clé `on` comme le booléen True ; OpenSpec lit la chaîne.
        declencheurs = {(d.get("on", d.get(True)), d["action"], d["mode"]) for d in cycle["triggers"]}
        self.assertEqual(declencheurs, {("change.create.before", "report-overlaps", "auto"),
                                        ("change.archive.before", "check-replaced-uses", "auto"),
                                        ("change.archive.completed", "mark-entry-done", "auto")})
        self.assertEqual(len(cycle["triggers"]), 3)

    def test_chaque_declencheur_nomme_une_action_aux_instructions_non_vides(self):
        cycle = charger_cycle_de_vie()
        self.assertEqual(set(cycle), {"actions", "triggers"})
        for d in cycle["triggers"]:
            self.assertIn(d["action"], cycle["actions"])
        for nom, action in cycle["actions"].items():
            self.assertTrue(str(action.get("instructions", "")).strip(), f"lifecycle.actions.{nom} : instructions vides")


class ReglesOpenspecConfig(unittest.TestCase):
    def test_rules_est_un_dictionnaire_de_listes(self):
        regles = charger_regles()
        self.assertIsInstance(regles, dict)
        self.assertTrue(regles, "rules est vide")
        for nom, liste in regles.items():
            self.assertIsInstance(liste, list, f"rules.{nom} n'est pas une liste")

    def test_chaque_regle_est_une_chaine_non_vide(self):
        for nom, liste in charger_regles().items():
            for rang, regle in enumerate(liste, 1):
                self.assertIsInstance(regle, str, f"rules.{nom}, règle {rang} : lue comme {type(regle).__name__}, "
                                                  "probable « : » non protégé (mettre la règle entre guillemets)")
                self.assertTrue(regle.strip(), f"rules.{nom}, règle {rang} : vide")

    def test_proposal_et_design_demandent_ce_que_mothra_consommera(self):
        regles = charger_regles()
        for nom in ("proposal", "design"):
            self.assertTrue(any(isinstance(r, str) and MOTIF_MOTHRA in r for r in regles.get(nom, [])),
                            f"rules.{nom} ne contient aucune règle qui mentionne « {MOTIF_MOTHRA} »")

    def test_proposal_demande_ce_que_le_change_remplace(self):
        self.assertIn(REGLE_REMPLACEMENT, charger_regles().get("proposal", []))

    def test_proposal_et_tasks_portent_la_regle_des_tranches(self):
        regles = charger_regles()
        for nom in ("proposal", "tasks"):
            self.assertTrue(any(isinstance(r, str) and all(m in r for m in MOTIFS_TRANCHES) for r in regles.get(nom, [])),
                            f"rules.{nom} ne contient aucune règle qui mentionne « product:mothra » et « mothra-tranches.md »")


if __name__ == "__main__":
    unittest.main()
