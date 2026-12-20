"""
Chemin fixe du Trousseau (R-20261122-39, repli B1 de R-20261122-42) : l'écriture du mot de passe et sa relecture de vérification
ne lisent jamais PMZILLA_LAB_DB_SECURITY_BIN ; le défaut de la lecture est le chemin absolu /usr/bin/security. Aucun appel réel :
subprocess.run est remplacé, le vrai Trousseau n'est jamais interrogé.

    uv run --with "psycopg[binary]" python -m unittest discover -s tests/db -p "test_trousseau_chemin_fixe.py" -v
"""
import os
import subprocess
import sys
import unittest
import unittest.mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import db  # noqa: E402

FAUX = "/faux/security-par-variable"
ROLE = "pmzilla_flow"
SECRET = "SecretInvente-ABCdef_12345"


class Enregistreur:
    """Remplace subprocess.run : garde la commande lancée, rend un succès qui porte le secret attendu."""

    def __init__(self):
        self.commandes = []

    def __call__(self, commande, **options):
        self.commandes.append(list(commande))
        return subprocess.CompletedProcess(commande, 0, stdout=SECRET + "\n", stderr="")


class TrousseauCheminFixe(unittest.TestCase):
    def test_le_chemin_par_defaut_est_absolu(self):
        self.assertTrue(os.path.isabs(db.SECURITY_FIXE))
        self.assertEqual(db.SECURITY_FIXE, "/usr/bin/security")

    def test_la_lecture_par_defaut_lance_le_chemin_absolu(self):
        faux = Enregistreur()
        with unittest.mock.patch.dict(os.environ, {}, clear=False), unittest.mock.patch.object(db.subprocess, "run", faux):
            os.environ.pop(db.VARIABLE_SECURITY, None)
            db.mot_de_passe_trousseau(role=ROLE)
        self.assertEqual(faux.commandes[0][0], "/usr/bin/security")

    def test_la_lecture_garde_la_variable(self):
        faux = Enregistreur()
        with unittest.mock.patch.dict(os.environ, {db.VARIABLE_SECURITY: FAUX}), unittest.mock.patch.object(db.subprocess, "run", faux):
            db.mot_de_passe_trousseau(role=ROLE)
        self.assertEqual(faux.commandes[0][0], FAUX)

    def test_l_ecriture_ignore_la_variable(self):
        faux = Enregistreur()
        with unittest.mock.patch.dict(os.environ, {db.VARIABLE_SECURITY: FAUX}), unittest.mock.patch.object(db.subprocess, "run", faux):
            db.ranger_dans_trousseau(ROLE, SECRET)
        self.assertEqual(faux.commandes[0], ["/usr/bin/security", "-i"])

    def test_la_verification_ignore_la_variable(self):
        faux = Enregistreur()
        with unittest.mock.patch.dict(os.environ, {db.VARIABLE_SECURITY: FAUX}), unittest.mock.patch.object(db.subprocess, "run", faux):
            db.verifier_entree_du_trousseau(ROLE, SECRET)
        self.assertEqual(faux.commandes[0][0], "/usr/bin/security")

    def test_le_parametre_de_test_reste_honore_en_ecriture_et_verification(self):
        faux = Enregistreur()
        with unittest.mock.patch.dict(os.environ, {db.VARIABLE_SECURITY: "/autre"}), unittest.mock.patch.object(db.subprocess, "run", faux):
            db.ranger_dans_trousseau(ROLE, SECRET, security=FAUX)
            db.verifier_entree_du_trousseau(ROLE, SECRET, security=FAUX)
        self.assertEqual([c[0] for c in faux.commandes], [FAUX, FAUX])


if __name__ == "__main__":
    unittest.main()
