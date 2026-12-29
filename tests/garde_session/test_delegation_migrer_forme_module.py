"""
Change migrer-enveloppe, corrections du tour 2 d'Argus, point N2. Ecrits AVANT le code. Modele : test_delegation_migrer_corrections.py.

La garde reconnait aussi la FORME MODULE de db.py (python, python3, uv run ... -m tools.db, chemins relatifs ou absolus vers db.py) pour restaurer, applied, pending, migrate --une,
empreinte-catalogue, droits-role, role-existe et dependances-externes : ces sous-commandes sont reservees a l'enveloppe migrer.sh (protection des donnees reelles).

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


SOUS_COMMANDES = ("restaurer /x/sauvegarde --schema flow --migration 0058_x.sql", "applied", "pending", "migrate --une 0058_x.sql", "empreinte-catalogue",
                  "droits-role pmzilla_releve_ro", "role-existe pmzilla_releve_ro", "dependances-externes --schema flow")


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a = _ARBRE

    def refuse(self, commandes):
        for commande in commandes:
            with self.subTest(commande=commande):
                self.assertIsNotNone(self.a.cle(commande, self.a.wt), "admise à tort")


class FormeModuleRefusee(Base):
    def test_python_m_tools_db(self):
        self.refuse([f"{lanceur} -m tools.db {sous}" for sous in SOUS_COMMANDES for lanceur in ("python", "python3", "python3.14", "python3 -I", "uv run python", "uv run python3", "uv run")])

    def test_forme_module_nue_db(self):
        self.refuse([f"python3 -m db {sous}" for sous in SOUS_COMMANDES])


class CheminsVersDbRefuses(Base):
    def test_chemins_relatifs_et_absolus(self):
        absolu = f"{self.a.wt}/tools/db.py"
        copie = f"{self.a.home}/.pmzilla-lab/outils-figes/copie/tools/db.py"
        self.refuse([f"{lanceur} {chemin} {sous}" for sous in SOUS_COMMANDES for lanceur in ("python3", "uv run") for chemin in ("./tools/db.py", "tools/../tools/db.py", absolu, copie)])

    def test_execution_directe_du_fichier(self):
        self.refuse([f"./tools/db.py {sous}" for sous in SOUS_COMMANDES] + [f"{self.a.wt}/tools/db.py {sous}" for sous in SOUS_COMMANDES])


class LireNestPasLancer(Base):
    def test_commandes_de_lecture_inchangees(self):
        for commande in ("cat tools/db.py", "grep -n restaurer tools/db.py", "git grep applied -- tools/db.py"):
            with self.subTest(commande=commande):
                self.assertIsNone(self.a.cle(commande, self.a.wt))


if __name__ == "__main__":
    unittest.main()
