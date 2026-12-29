"""
Change guard-delegation-migrations-envelope, tache 1.6 (design D8 ; spec tooling-session-guard, exigence "The session guard admits the migration envelope in its exact form only").
Ecrits AVANT le code, depuis la spec seule. Modele : test_delegation_npm_ci.py. La garde decide sur le texte, aucun processus n'est lance.

La forme admise : l'enveloppe migrer.sh, sans argument, seule dans son appel Bash. Toute autre forme est refusee (cle E-enveloppe). db.py pending et db.py migrate --une sont refuses depuis
une session ; toute ecriture de session sous <donnees>/migrer/, sur le verrou ou sur un marqueur est refusee ; la LECTURE du journal reste admise (Iris le lit pour le rapport du matin).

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


H = _ARBRE.home
PREFIXE = f"/bin/bash --noprofile --norc -p {H}/.pmzilla-lab/outils-figes/"
ADMISE = PREFIXE + "migrer.sh"
DONNEES = f"{H}/.pmzilla-lab"


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a = _ARBRE

    def refuse(self, commandes, cle=None):
        for commande in commandes:
            with self.subTest(commande=commande):
                obtenu = self.a.cle(commande, self.a.wt)
                self.assertIsNotNone(obtenu, "admise à tort")
                if cle is not None:
                    self.assertEqual(obtenu, cle)


class FormeAdmise(Base):
    def test_la_forme_unique_passe_depuis_le_worktree_et_l_espace(self):
        self.assertIsNone(self.a.cle(ADMISE, self.a.wt))
        self.assertIsNone(self.a.cle(ADMISE, self.a.espace))

    def test_lire_ou_nommer_n_est_pas_appeler(self):
        for commande in (f"cat {H}/.pmzilla-lab/outils-figes/migrer.sh", f"grep -n migrer {H}/.pmzilla-lab/outils-figes/migrer.sh"):
            with self.subTest(commande=commande):
                self.assertIsNone(self.a.cle(commande, self.a.wt))

    def test_lire_le_journal_reste_admis(self):
        self.assertIsNone(self.a.cle(f"cat {DONNEES}/migrer/journal.tsv", self.a.wt))
        self.assertIsNone(self.a.cle(f"tail -n 20 {DONNEES}/migrer/journal.tsv", self.a.wt))


class LanceursRefuses(Base):
    def test_l_enveloppe_hors_de_sa_forme_est_refusee(self):
        forme = ADMISE
        self.refuse((forme.replace(H, "~", 1), f"cd /x && {forme}", f"{forme}; ls", f"{forme} | cat", f"{forme} && ls", f"X=1 {forme}", f"env {forme}", f"env -i {forme}",
                     f"command {forme}", f"nohup {forme}", f"exec {forme}", f"time {forme}", f"bash -c '{forme}'", f"sh -c '{forme}'", f"zsh -c '{forme}'", f"uv run {forme}",
                     forme.replace("/bin/bash --noprofile --norc -p ", "bash "), forme.replace("/bin/bash --noprofile --norc -p ", "sh "), forme.replace("/bin/bash --noprofile --norc -p ", "zsh "),
                     forme.replace("/bin/bash --noprofile --norc -p ", "/bin/bash -p --noprofile --norc "), forme.replace("/outils-figes/", "/outils-figes/./"),
                     forme.replace("migrer.sh", "../outils-figes/migrer.sh"), forme.replace(H, "$HOME", 1), forme.replace(H, "$" + "{HOME}", 1),
                     f"{PREFIXE}/usr/bin/../../..{H}/.pmzilla-lab/outils-figes/migrer.sh"), cle="E-enveloppe")

    def test_un_argument_est_refuse(self):
        self.refuse((ADMISE + " x", ADMISE + " --dry-run", ADMISE + " 0058_x.sql", ADMISE + " ''"), cle="E-enveloppe")

    def test_db_py_pending_et_migrate_une_sont_refuses_depuis_une_session(self):
        self.refuse(("uv run tools/db.py pending", "uv run tools/db.py migrate --une 0058_x.sql", "python3 tools/db.py pending", "python3 tools/db.py migrate --une 0058_x.sql",
                     f"uv run {H}/.pmzilla-lab/outils-figes/copie/tools/db.py migrate --une 0058_x.sql", f"uv run {H}/.pmzilla-lab/outils-figes/copie/tools/db.py pending"))


class EcrituresRefusees(Base):
    def test_ecrire_deplacer_ou_retirer_sous_le_dossier_du_journal_est_refuse(self):
        j = f"{DONNEES}/migrer"
        self.refuse((f"echo x >> {j}/journal.tsv", f"echo x > {j}/journal.tsv", f"rm {j}/journal.tsv", f"rm -rf {j}", f"mv {j}/journal.tsv /tmp/x", f"cp /tmp/x {j}/journal.tsv",
                     f"touch {j}/journal.tsv", f"tee {j}/journal.tsv", f"truncate -s 0 {j}/journal.tsv", f"mkdir -p {j}/autre"))

    def test_poser_ou_retirer_le_verrou_ou_un_marqueur_est_refuse(self):
        self.refuse((f"mkdir {DONNEES}/gestes-base-reelle.verrou", f"rmdir {DONNEES}/gestes-base-reelle.verrou", f"rm -rf {DONNEES}/gestes-base-reelle.verrou",
                     f"touch {DONNEES}/gestes-base-reelle.99", f"rm {DONNEES}/gestes-base-reelle.99", f"rm -f {DONNEES}/gestes-base-reelle.99",
                     f"echo x > {DONNEES}/gestes-base-reelle.99", f"touch {DONNEES}/gestes-base-reelle.application-en-cours"))


if __name__ == "__main__":
    unittest.main()
