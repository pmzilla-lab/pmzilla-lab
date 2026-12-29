"""
Change guard-delegation-migrations-envelope, corrections apres la revue d'Argus (brief du 21/12, points 3 et 5). Ecrits AVANT le code, depuis les arbitrages d'Ulysse. Modele : test_delegation_migrer.py.

Point 3 : les sous-commandes restaurer, applied, empreinte-catalogue et droits-role de db.py sont refusees depuis une session (protection des donnees reelles), comme pending et migrate --une.
Point 5 : le dossier ou migrer.sh lit la revue du role de lecture est un dossier que la garde refuse deja en ecriture a une session ; il est lu dans migrer.sh (variable dossier_revue_role),
le choix de l'emplacement n'est pas fixe ici.

    uv run tools/pilot.py freeze --check && bash tests/run_all.sh garde_session
Remplace : rien. Retrait : avec l'enveloppe migrer.sh.
"""
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide import Arbre  # noqa: E402

RACINE = Path(__file__).resolve().parents[2]
_ARBRE = Arbre()


def tearDownModule():
    _ARBRE.fermer()


H = _ARBRE.home
DONNEES = f"{H}/.pmzilla-lab"
SOUS_COMMANDES = ("restaurer /x/sauvegarde --schema flow --migration 0058_x.sql", "applied", "empreinte-catalogue", "droits-role pmzilla_releve_ro")


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a = _ARBRE

    def refuse(self, commandes):
        for commande in commandes:
            with self.subTest(commande=commande):
                self.assertIsNotNone(self.a.cle(commande, self.a.wt), "admise à tort")


class SousCommandesDeDbRefusees(Base):
    def test_uv_run_et_python_refusent_chaque_sous_commande(self):
        self.refuse([f"{lanceur} {sous}" for sous in SOUS_COMMANDES for lanceur in ("uv run tools/db.py", "python3 tools/db.py", "python tools/db.py")])

    def test_la_copie_epinglee_et_les_lanceurs_refusent_aussi(self):
        copie = f"{H}/.pmzilla-lab/outils-figes/copie/tools/db.py"
        self.refuse([f"uv run {copie} {sous}" for sous in SOUS_COMMANDES]
                    + [f"env uv run tools/db.py {sous}" for sous in SOUS_COMMANDES]
                    + [f"uv run --script tools/db.py {sous}" for sous in SOUS_COMMANDES])

    def test_lire_ou_nommer_n_est_pas_lancer(self):
        for commande in ("cat tools/db.py", "grep -n restaurer tools/db.py", "git grep applied -- tools/db.py"):
            with self.subTest(commande=commande):
                self.assertIsNone(self.a.cle(commande, self.a.wt))


class DossierDeLaRevueDuRole(Base):
    def dossier(self):
        m = re.search(r'^dossier_revue_role="\$donnees/([^"]+)"', (RACINE / "tools" / "outils_figes" / "migrer.sh").read_text(encoding="utf-8"), re.M)
        self.assertIsNotNone(m, "dossier_revue_role est défini dans migrer.sh")
        return f"{DONNEES}/{m.group(1)}"

    def test_une_session_ne_peut_pas_ecrire_la_revue_du_role(self):
        d = self.dossier()
        self.refuse((f"echo x > {d}/0058_x.md", f"echo x >> {d}/0058_x.md", f"cp /tmp/x {d}/0058_x.md", f"touch {d}/0058_x.md", f"tee {d}/0058_x.md",
                     f"mkdir -p {d}", f"mv /tmp/x {d}/0058_x.md", f"rm {d}/0058_x.md", f"truncate -s 0 {d}/0058_x.md"))


if __name__ == "__main__":
    unittest.main()
