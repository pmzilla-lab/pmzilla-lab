"""
Change passe-1217-gardes (B1 d'Argus) : aucun test de tests/db n'appelle db.connect sans mot de passe explicite, sauf s'il neutralise le Trousseau.

Sous dbtest, PMZILLA_LAB_DB_SECURITY_BIN n'est pas posé : un db.connect sans `password=` lirait le Trousseau, donc le mot de passe du superutilisateur de la base réelle.
Un appel db.connect(...) d'un fichier de tests/db doit donc passer `password=` ou `security=`, ou le fichier doit neutraliser le Trousseau (PMZILLA_LAB_DB_SECURITY_BIN / VARIABLE_SECURITY).
Analyse statique (ast) ; aucune base ni Trousseau touchés.
"""
import ast
import unittest
from pathlib import Path

DOSSIER = Path(__file__).resolve().parent
NEUTRALISATION = ("PMZILLA_LAB_DB_SECURITY_BIN", "VARIABLE_SECURITY")


def appels_sans_mot_de_passe(source: str, nom: str = "<source>") -> list[str]:
    arbre = ast.parse(source)
    neutralise = any(m in source for m in NEUTRALISATION)
    fautifs = []
    for noeud in ast.walk(arbre):
        if (isinstance(noeud, ast.Call) and isinstance(noeud.func, ast.Attribute) and noeud.func.attr == "connect"
                and isinstance(noeud.func.value, ast.Name) and noeud.func.value.id == "db"):
            mots = {k.arg for k in noeud.keywords}
            if not (mots & {"password", "security"}) and not neutralise:
                fautifs.append(f"{nom}:{noeud.lineno}")
    return fautifs


class AucuneConnexionLisantLeTrousseau(unittest.TestCase):
    def test_les_tests_de_la_base_passent_un_mot_de_passe_ou_neutralisent_le_trousseau(self):
        fautifs = []
        for chemin in sorted(DOSSIER.glob("test_*.py")):
            fautifs += appels_sans_mot_de_passe(chemin.read_text(encoding="utf-8"), chemin.name)
        self.assertEqual(fautifs, [], "db.connect sans mot de passe explicite ni Trousseau neutralisé (lirait le Trousseau sous dbtest)")

    def test_la_garde_detecte_un_appel_sans_mot_de_passe(self):
        self.assertEqual(appels_sans_mot_de_passe("import db\ndb.connect(dbname='postgres')\n"), ["<source>:2"])
        self.assertEqual(appels_sans_mot_de_passe("import db\ndb.connect(dbname='x', password=p)\n"), [])
        self.assertEqual(appels_sans_mot_de_passe("import db\nos.environ[db.VARIABLE_SECURITY]=1\ndb.connect(u)\n"), [])


if __name__ == "__main__":
    unittest.main()
