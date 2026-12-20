"""Garde de lecture de demo.py (besoin 370, revue Argus P3) : demo.py est exécuté par le chargeur en profil de démo ; aucun test n'en contrôlait l'arbre.

Liste blanche d'imports fermée, mêmes appels de lecture interdits que pour le chargeur, une seule lecture admise : le chemin fixe DOSSIER / "demo_organisation.json".
Le contrôle est une fonction appliquée à un texte source : le vrai demo.py la passe, des mutants (open, import réseau, lecture d'un autre chemin) la font échouer.
"""
import ast
import unittest
from pathlib import Path

DOSSIER = Path(__file__).resolve().parent
DEMO = DOSSIER / "demo.py"
IMPORTS_AUTORISES = {"json", "sys", "datetime", "pathlib", "__future__", "referentiel_synthetique", "tranche1"}
LECTURES = {"open", "read_text", "read_bytes", "glob", "rglob", "listdir", "scandir", "iterdir", "walk", "load", "safe_load"}
DYNAMIQUES = {"__import__", "exec", "eval", "system", "popen"}
NOMS_FERMES = ("Flux-Lab", "equipes-lisibles", "equipes-jira", "flux.yaml", "noms-sensibles", "organisation.yaml", "exports", "tableaux")


def violations(source: str) -> list[str]:
    arbre = ast.parse(source)
    trouvees: list[str] = []
    for nom in NOMS_FERMES:
        if nom in source:
            trouvees.append(f"nom de fichier de flux : {nom}")
    for mot in ("subprocess", "importlib"):
        if mot in source:
            trouvees.append(f"module interdit : {mot}")
    # le seul chemin lisible : FICHIER_ORGANISATION = DOSSIER / "demo_organisation.json"
    chemin_fixe_ok = False
    for noeud in ast.walk(arbre):
        if isinstance(noeud, ast.Assign) and [getattr(t, "id", "") for t in noeud.targets] == ["FICHIER_ORGANISATION"]:
            v = noeud.value
            chemin_fixe_ok = (isinstance(v, ast.BinOp) and isinstance(v.op, ast.Div) and isinstance(v.left, ast.Name) and v.left.id == "DOSSIER"
                              and isinstance(v.right, ast.Constant) and v.right.value == "demo_organisation.json")
    for noeud in ast.walk(arbre):
        if isinstance(noeud, ast.Import):
            modules = [a.name for a in noeud.names]
        elif isinstance(noeud, ast.ImportFrom):
            modules = [noeud.module or ""]
        else:
            modules = []
        for module in modules:
            if module.split(".")[0] not in IMPORTS_AUTORISES:
                trouvees.append(f"ligne {noeud.lineno} : import hors liste blanche : {module}")
        if isinstance(noeud, ast.Call):
            f = noeud.func
            nom = f.id if isinstance(f, ast.Name) else f.attr if isinstance(f, ast.Attribute) else ""
            if nom in DYNAMIQUES:
                trouvees.append(f"ligne {noeud.lineno} : appel interdit : {nom}")
            if nom in LECTURES - {"load"}:
                admise = (nom == "read_text" and isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name)
                          and f.value.id == "FICHIER_ORGANISATION" and chemin_fixe_ok)
                if not admise:
                    trouvees.append(f"ligne {noeud.lineno} : lecture hors du chemin fixe : {nom}")
    return trouvees


class DemoNeLitRienHorsDeSaListe(unittest.TestCase):
    def test_le_vrai_demo_passe_la_garde(self):
        self.assertEqual(violations(DEMO.read_text(encoding="utf-8")), [])

    def test_mutant_open_est_vu(self):
        self.assertTrue(violations(DEMO.read_text(encoding="utf-8") + "\nopen('/x')\n"))

    def test_mutant_import_reseau_est_vu(self):
        self.assertTrue(violations("import socket\n" + DEMO.read_text(encoding="utf-8")))

    def test_mutant_lecture_d_un_autre_chemin_est_vu(self):
        self.assertTrue(violations(DEMO.read_text(encoding="utf-8") + "\nPath('autre.json').read_text()\n"))

    def test_mutant_chemin_fixe_deplace_est_vu(self):
        source = DEMO.read_text(encoding="utf-8").replace('DOSSIER / "demo_organisation.json"', 'DOSSIER / "ailleurs.json"')
        self.assertTrue(violations(source))

    def test_mutant_nom_du_dossier_de_flux_est_vu(self):
        self.assertTrue(violations(DEMO.read_text(encoding="utf-8") + "\nX = 'Flux-Lab/exports'\n"))


if __name__ == "__main__":
    unittest.main()
