"""Garde de session : l'enveloppe `pousser_main` (bascule, condition B ; R-20261210-84, rule TD7) rejoint la liste des enveloppes figées.

Elle ne s'appelle que dans la forme unique

    /bin/bash --noprofile --norc -p <dossier personnel>/.pmzilla-lab/outils-figes/<enveloppe>.sh …


    uv run tools/pilot.py freeze --check && bash tests/run_all.sh garde_session

Aucun processus. Le contrôle de la configuration effective de Git est coupé.
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide import Arbre, g  # noqa: E402

_ARBRE = Arbre()
H = _ARBRE.home
PREFIXE = f"/bin/bash --noprofile --norc -p {H}/.pmzilla-lab/outils-figes/"
NOUVELLES = ("pousser_main",)
ANCIENNES = ("ci_local", "gh_issue", "flow_views", "worktree", "gestes")


def tearDownModule():
    _ARBRE.fermer()


class Base(unittest.TestCase):
    def refuse(self, commandes, cle="E-enveloppe"):
        for commande in commandes:
            with self.subTest(commande=commande):
                self.assertEqual(_ARBRE.cle(commande, _ARBRE.wt), cle)

    def passe(self, commandes):
        for commande in commandes:
            with self.subTest(commande=commande):
                self.assertIsNone(_ARBRE.cle(commande, _ARBRE.wt))


class Admis(Base):
    def test_la_forme_exacte_passe_pour_chaque_nouvelle_enveloppe(self):
        for nom in NOUVELLES:
            self.passe((PREFIXE + f"{nom}.sh", PREFIXE + f"{nom}.sh feat/x-n2", PREFIXE + f"{nom}.sh atelier feat/x-n2",
                        PREFIXE + f"{nom}.sh --verifier feat/x-n2"))


class Refuse(Base):
    def formes(self, nom):
        chemin = f".pmzilla-lab/outils-figes/{nom}.sh"
        return (
            f"/bin/bash --noprofile --norc {H}/{chemin} feat/x",                          # sans -p
            f"/bin/bash --noprofile --norc -p ~/{chemin} feat/x",                         # avec ~
            f"/bin/bash --noprofile --norc -p {chemin} feat/x",                           # chemin relatif
            f"/bin/bash --noprofile --norc -p ./{chemin} feat/x",
            f"/bin/bash --noprofile --norc -p {PREFIXE}{nom}.sh feat/x && ls".replace(PREFIXE + PREFIXE, PREFIXE),
            f"{PREFIXE}{nom}.sh feat/x && true",                                          # chaînée par &&
            f"{PREFIXE}{nom}.sh feat/x; ls",                                              # chaînée par ;
            f"true && {PREFIXE}{nom}.sh feat/x",
            f"bash -p {H}/{chemin} feat/x",                                               # bash sans --noprofile
            f"/bin/bash --norc -p {H}/{chemin} feat/x",
            f"bash {H}/{chemin} feat/x",
            f"{H}/{chemin} feat/x",                                                       # appelée comme programme
        )

    def test_chaque_forme_hors_de_la_forme_est_refusee(self):
        for nom in NOUVELLES:
            self.refuse([f for f in self.formes(nom) if not f.startswith("/bin/bash --noprofile --norc -p /bin/bash")])

    def test_un_nom_voisin_est_refuse(self):
        for nom in NOUVELLES:
            self.refuse((PREFIXE + f"{nom}2.sh feat/x", PREFIXE + f"{nom}_.sh feat/x", PREFIXE + f"x{nom}.sh feat/x", PREFIXE + f"{nom}.sh2 feat/x",
                         PREFIXE + f"{nom}.SH feat/x", PREFIXE + f"{nom}.shx"))

    def test_la_copie_de_tools_du_depot_est_refusee(self):
        for nom in NOUVELLES:
            for commande in (f"/bin/bash --noprofile --norc -p {_ARBRE.wt}/tools/{nom}.sh feat/x", f"/bin/bash --noprofile --norc -p tools/{nom}.sh feat/x",
                              f"bash tools/{nom}.sh feat/x", f"/bin/bash --noprofile --norc -p {H}/.pmzilla-lab/tools/{nom}.sh feat/x"):
                with self.subTest(commande=commande):
                    self.assertFalse(g.forme_admise(commande, H))   # jamais admise comme forme de l'enveloppe (la garde ne refuse pas tout script)

    def test_les_chemins_qui_se_ressemblent_sont_refuses(self):
        for nom in NOUVELLES:
            self.refuse((f"/bin/bash --noprofile --norc -p {H}/.pmzilla-lab/outils-figes/../outils-figes/{nom}.sh x",
                         f"/bin/bash --noprofile --norc -p {H}/.pmzilla-lab/outils-figes/./{nom}.sh x",
                         f"/bin/bash --noprofile --norc -p {H}/.pmzilla-lab/outils-figes//{nom}.sh x",
                         PREFIXE + f"{nom}.sh $(id)", PREFIXE + f"{nom}.sh x > f"))


class Inchange(Base):
    def test_les_anciennes_enveloppes_restent_admises(self):
        self.passe([PREFIXE + f"{nom}.sh x" for nom in ANCIENNES])
        self.passe((PREFIXE + "gestes.sh dbtest --e2e",))


    def test_lire_les_nouvelles_enveloppes_n_est_pas_les_appeler(self):
        self.passe(("cat ~/.pmzilla-lab/outils-figes/pousser_main.sh", "grep -n x ~/.pmzilla-lab/outils-figes/pousser_main.sh"))


if __name__ == "__main__":
    unittest.main()
