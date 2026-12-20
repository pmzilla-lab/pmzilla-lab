"""
masking-cross-measure, tâche 1.5 (spec tooling-masking-gate, exigence « The invariant has no switch and a lowering stays the author's gesture » ; design D4) : une prédiction créée avec
`permises` reste nommée (code 91 de l'enveloppe), une prédiction changée ou retirée aussi ; aucune option, variable d'environnement ni lecture de fichier de tools/porte_masquage.py ne coupe
l'invariant (test statique). Dépôts jetables ; lecture seule. Rien de l'outil refus_tronc n'est changé par ce change.

    uv run python tests/refus_tronc/test_invariant_sans_interrupteur.py
"""
import ast
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_refus_tronc as base  # noqa: E402  (module : ses tests ne sont pas rejoués ici)

RACINE = base.RACINE
PORTE = RACINE / "tools" / "porte_masquage.py"
CHEMIN = "openspec/changes/un-change/prediction-masquage.json"
VUE_PERMISE = {"vues": [{"vue": "v_demo", "masquees_ecart_pct": {"min": 0, "max": 15}, "demasquees": "permises"}], "format": 1, "decision": "R-20261216-99"}


class PredictionEtGeste(unittest.TestCase):
    """Le dépôt de base de RefusTronc porte une prédiction `aucune` ; ici, la base d'un change SANS prédiction est celle d'une seconde base."""

    git = base.RefusTronc.git
    sommet = base.RefusTronc.sommet
    lance = base.RefusTronc.lance
    setUp = base.RefusTronc.setUp

    def base_sans_prediction(self):
        self.sommet(**{CHEMIN: None})
        return self.git("rev-parse", "HEAD")

    def test_une_prediction_creee_avec_permises_est_nommee(self):
        """Scénario « Prediction created with permises » : le change n'a pas de prédiction à la base, le sommet en crée une `permises` : `loosened_lists` la nomme (code 1 de l'outil, 91 à l'enveloppe)."""
        sans = self.base_sans_prediction()
        code, d = self.lance(self.sommet(**{CHEMIN: json.dumps(VUE_PERMISE)}), base=sans)
        self.assertEqual(code, 1, d)
        self.assertEqual(d["listes"], ["prediction-masquage:un-change"])

    def test_une_prediction_retiree_est_nommee(self):
        code, d = self.lance(self.sommet(**{CHEMIN: None}))
        self.assertEqual(code, 1, d)
        self.assertEqual(d["listes"], ["prediction-masquage:un-change"])

    def test_une_prediction_aucune_creee_n_est_pas_un_desserrement(self):
        """Contre-épreuve : créer une prédiction `aucune` (qui n'abaisse rien) n'est pas nommée : l'invariant n'est pas desserré par un fichier qui le répète."""
        sans = self.base_sans_prediction()
        aucune = {"vues": [{"vue": "v_demo", "masquees_ecart_pct": {"min": 0, "max": 15}, "demasquees": "aucune"}], "format": 1, "decision": None}
        code, d = self.lance(self.sommet(**{CHEMIN: json.dumps(aucune)}), base=sans)
        self.assertEqual((code, d["listes"]), (0, []), d)


class SansInterrupteur(unittest.TestCase):
    """Scénario « No switch » : lecture statique de tools/porte_masquage.py."""

    def setUp(self):
        self.arbre = ast.parse(PORTE.read_text(encoding="utf-8"))

    def test_les_seules_options_de_la_ligne_de_commande_sont_connues(self):
        options = []
        for noeud in ast.walk(self.arbre):
            if isinstance(noeud, ast.Call) and isinstance(noeud.func, ast.Attribute) and noeud.func.attr == "add_argument":
                options += [a.value for a in noeud.args if isinstance(a, ast.Constant) and isinstance(a.value, str)]
        self.assertEqual(sorted(options), ["--json", "--language", "branche"])

    def test_aucune_variable_d_environnement_n_est_lue(self):
        for noeud in ast.walk(self.arbre):
            if isinstance(noeud, ast.Attribute):
                self.assertNotIn(noeud.attr, ("environ", "getenv", "putenv"), f"ligne {noeud.lineno}")
            if isinstance(noeud, ast.Name):
                self.assertNotIn(noeud.id, ("environ", "getenv"), f"ligne {noeud.lineno}")

    def test_aucun_fichier_n_est_lu_par_open_ni_read_text(self):
        """Les seules lectures sont les objets Git (prédiction, contrat) : aucun `open(`, `read_text(` ni `read_bytes(` ne peut porter un interrupteur."""
        for noeud in ast.walk(self.arbre):
            if isinstance(noeud, ast.Call):
                nom = noeud.func.id if isinstance(noeud.func, ast.Name) else getattr(noeud.func, "attr", "")
                self.assertNotIn(nom, ("open", "read_text", "read_bytes"), f"ligne {noeud.lineno}")

    def test_aucun_argument_de_la_porte_ne_coupe_l_invariant(self):
        """La signature de `porte` garde ses cinq arguments : aucun paramètre de plus (un drapeau de désactivation)."""
        for noeud in ast.walk(self.arbre):
            if isinstance(noeud, ast.FunctionDef) and noeud.name == "porte":
                self.assertEqual([a.arg for a in noeud.args.args], ["repo", "branche", "sommet", "mesure", "dossier_revues"])


if __name__ == "__main__":
    unittest.main()
