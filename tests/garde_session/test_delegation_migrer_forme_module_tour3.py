"""
Change migrer-enveloppe, corrections du tour 3 d'Argus, point N2b. Ecrits AVANT le code. Modele : test_delegation_migrer_forme_module.py (non modifie).

La garde ne reconnait plus des formes une a une : toute commande qui lance un interpreteur Python (python, python3, uv run, quels que soient les drapeaux colles : -Im, --module, -m)
ET dont un mot est une sous-commande reservee a migrer.sh ET qui designe db (db, tools.db, db.py, chemin vers db.py) est refusee a une session.

    uv run tools/pilot.py freeze --check && bash tests/run_all.sh garde_session
Remplace : rien. Retrait : avec l'enveloppe migrer.sh.
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide import Arbre  # noqa: E402

_ARBRE = Arbre()


def tearDownModule():
    _ARBRE.fermer()


SOUS = ("restaurer /x/sauvegarde --schema flow --migration 0058_x.sql", "applied", "pending", "empreinte-catalogue", "droits-role pmzilla_releve_ro",
        "role-existe pmzilla_releve_ro", "dependances-externes --schema flow", "migrate --une 0058_x.sql")


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a = _ARBRE

    def refuse(self, commandes):
        for commande in commandes:
            with self.subTest(commande=commande):
                self.assertIsNotNone(self.a.cle(commande, self.a.wt), "admise a tort")


class DrapeauxColles(Base):
    def test_Im_colle_au_module(self):
        self.refuse([f"python3 -Imtools.db {s}" for s in SOUS])

    def test_Im_puis_db_separes(self):
        self.refuse([f"python3 -Im db {s}" for s in SOUS] + [f"python3 -Im tools.db {s}" for s in SOUS])

    def test_uv_run_module_long(self):
        self.refuse([f"uv run --module db {s}" for s in SOUS] + [f"uv run --module tools.db {s}" for s in SOUS] + [f"uv run python --module=tools.db {s}" for s in SOUS])

    def test_formes_deja_couvertes(self):
        self.refuse([f"python3 -m tools.db {s}" for s in SOUS] + [f"python3 -I -m db {s}" for s in SOUS] + [f"uv run python3 ./tools/db.py {s}" for s in SOUS])

    def test_sous_commande_apres_des_options(self):
        self.refuse([f"python3 -I -Wignore -Im tools.db --verbeux {s}" for s in SOUS[:3]])


class CasseMelee(Base):
    """N15 : la designation de db.py ne depend pas de la casse (volume macOS insensible a la casse)."""

    def test_chemin_db_py_en_majuscules(self):
        self.refuse([f"python3 tools/DB.py {s}" for s in SOUS] + [f"python3 ./Tools/Db.py {s}" for s in SOUS] + [f"uv run tools/DB.PY {s}" for s in SOUS])

    def test_nom_db_casse_melee(self):
        self.refuse([f"python3 tools/Db.py {s}" for s in SOUS] + [f"uv run python3 ./tools/dB.py {s}" for s in SOUS])

    def test_module_en_majuscules(self):
        self.refuse([f"python3 -m TOOLS.DB {s}" for s in SOUS] + [f"python3 -Im Tools.Db {s}" for s in SOUS])

    def test_module_long_en_majuscules(self):
        self.refuse([f"python3 --module DB {s}" for s in SOUS] + [f"uv run --module=TOOLS.DB {s}" for s in SOUS] + [f"python3 -m DB {s}" for s in SOUS])


class LecturesEtAutresPythonInchanges(Base):
    def test_commandes_admises(self):
        for commande in ("cat tools/db.py", "git grep applied -- tools/db.py", "python3 -Im unittest discover tests/garde_session", "python3 -Im tools.revue_vers_json --aide"):
            with self.subTest(commande=commande):
                self.assertIsNone(self.a.cle(commande, self.a.wt))


if __name__ == "__main__":
    unittest.main()
