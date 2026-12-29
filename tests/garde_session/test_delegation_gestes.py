"""
Garde de session : les formes déléguées de la tranche 1 (change guard-delegation-colima-pinned-shape, tâche 1.6 ; design D1, D8 ; spec tooling-session-guard, exigence « The session
guard admits the delegated forms of slice 1 exactly » et tooling-gesture-delegation, « The sources of the bounds are written by their tools only » ; règle A8).
Écrits AVANT le code, depuis la spec seule.

    uv run tools/pilot.py freeze --check && bash tests/run_all.sh garde_session

Chaque borne a sa preuve de délégation : la forme admise passe, toute autre forme est refusée. Les formes refusées pour l'enveloppe gardent la clé existante E-enveloppe ; les
lancements directs des scripts sous-jacents et les écritures du shell vers le registre et la preuve sont refusés (la clé exacte n'est pas imposée : un refus, quelle que soit la clé).
La lecture du registre et de la preuve reste permise (Iris lit le registre pour le rapport du matin). Aucun processus n'est lancé : la garde décide sur le texte.
Remplace : rien. Retrait : avec le bac à sable.
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide import Arbre  # noqa: E402
from test_listes_noms_ecriture import formes_d_ecriture  # noqa: E402

_ARBRE = Arbre()


def tearDownModule():
    _ARBRE.fermer()


H = _ARBRE.home
PREFIXE = f"/bin/bash --noprofile --norc -p {H}/.pmzilla-lab/outils-figes/"
ENVELOPPE = PREFIXE + "gestes.sh "
ADMISES = (ENVELOPPE + "colima-reglages --cpu 4 --memoire 8 --disque 100", ENVELOPPE + "copie-epinglee create", ENVELOPPE + "copie-epinglee update",
           ENVELOPPE + "releve-forme forme-essai", ENVELOPPE + "releve-forme a1-b2")
REGISTRE = f"{H}/.pmzilla-lab/gestes-delegues.tsv"
PREUVE = f"{H}/PMZilla-Lab/portables-mac/preuve-lourde.tsv"
HOME_ACCOLADES = "$" + "{HOME}"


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

    def passe(self, commandes):
        for commande in commandes:
            with self.subTest(commande=commande):
                self.assertIsNone(self.a.cle(commande, self.a.wt))


class FormeAdmise(Base):
    def test_les_trois_sous_commandes_dans_la_forme_unique_passent(self):
        self.passe(ADMISES)


class FormeRefusee(Base):
    def test_chaque_forme_hors_de_la_forme_est_refusee_pour_chaque_sous_commande(self):
        for forme in ADMISES:
            self.refuse((forme.replace(H, "~", 1), f"cd /x && {forme}", f"{forme}; ls", f"{forme} | cat", f"{forme} && ls", f"X=1 {forme}", f"env {forme}",
                         f"{forme} $(id)", f"nohup {forme}", f"exec {forme}", f"time {forme}", f"bash -c '{forme}'",
                         forme.replace("/bin/bash --noprofile --norc -p ", "bash "), forme.replace("/bin/bash --noprofile --norc -p ", "/bin/bash -p --noprofile --norc "),
                         forme.replace(f"{H}/.pmzilla-lab/outils-figes/", f"{H}/.pmzilla-lab/outils-figes/./"), forme.replace("gestes.sh", "../outils-figes/gestes.sh")),
                        cle="E-enveloppe")

    def test_la_forme_avec_la_variable_home_est_refusee(self):
        self.refuse([f.replace(H, "$HOME", 1) for f in ADMISES] + [f.replace(H, HOME_ACCOLADES, 1) for f in ADMISES], cle="E-enveloppe")

    def test_lire_ou_nommer_n_est_pas_appeler(self):
        self.passe(("cat ~/.pmzilla-lab/outils-figes/gestes.sh", "grep -n colima-reglages ~/.pmzilla-lab/outils-figes/gestes.sh"))


class LancementDirectDeCopieEpinglee(Base):
    def test_create_et_update_en_direct_sont_refuses_sous_toutes_les_formes(self):
        copie = f"{H}/PMZilla-Lab/copie-epinglee/tools/copie_epinglee.sh"
        figee = f"{H}/.pmzilla-lab/outils-figes/copie/tools/copie_epinglee.sh"
        for sous in ("create", "update"):
            self.refuse((f"bash tools/copie_epinglee.sh {sous}", f"/bin/bash tools/copie_epinglee.sh {sous}", f"zsh tools/copie_epinglee.sh {sous}", f"sh tools/copie_epinglee.sh {sous}",
                         f"./tools/copie_epinglee.sh {sous}", f"tools/copie_epinglee.sh {sous}", f"{H}/PMZilla-Lab/workspace/tools/copie_epinglee.sh {sous}",
                         f"env -i bash tools/copie_epinglee.sh {sous}", f"/usr/bin/env -i /bin/bash tools/copie_epinglee.sh {sous}", f"env bash tools/copie_epinglee.sh {sous}",
                         f"uv run tools/copie_epinglee.sh {sous}", f"nohup bash tools/copie_epinglee.sh {sous}", f"command bash tools/copie_epinglee.sh {sous}",
                         f"bash {copie} {sous}", f"{copie} {sous}", f"bash {figee} {sous}", f"{figee} {sous}", f"cd {H}/PMZilla-Lab/copie-epinglee && bash tools/copie_epinglee.sh {sous}",
                         f"cd {self.a.espace} && bash tools/copie_epinglee.sh {sous}", f"cp tools/copie_epinglee.sh /tmp/c.sh; bash /tmp/c.sh {sous}",
                         f"bash -c 'bash tools/copie_epinglee.sh {sous}'", f"PMZILLA_LAB_PINNED=/tmp/x bash tools/copie_epinglee.sh {sous}",
                         f"bash ./tools/../tools/copie_epinglee.sh {sous}", f"bash tools//copie_epinglee.sh {sous}", f"bash ../copie-epinglee/tools/copie_epinglee.sh {sous}"))

    def test_la_lecture_du_statut_reste_permise(self):
        self.passe(("bash tools/copie_epinglee.sh status", "bash tools/copie_epinglee.sh status --json", "cat tools/copie_epinglee.sh", "grep -n update tools/copie_epinglee.sh"))


class LancementDirectDuReleve(Base):
    def test_le_module_de_lecture_en_direct_est_refuse_sous_toutes_les_formes(self):
        pinned = f"{H}/PMZilla-Lab/copie-epinglee/tools/releve_forme.py"
        self.refuse(("uv run tools/releve_forme.py forme-essai", "uv run --script tools/releve_forme.py forme-essai", "python tools/releve_forme.py forme-essai", "python3 tools/releve_forme.py forme-essai",
                     "python3 -I tools/releve_forme.py forme-essai", "/usr/bin/python3 tools/releve_forme.py forme-essai", "env -i python3 tools/releve_forme.py forme-essai",
                     "/usr/bin/env -i /usr/bin/python3 tools/releve_forme.py forme-essai", "env python3 tools/releve_forme.py forme-essai", "./tools/releve_forme.py forme-essai",
                     "tools/releve_forme.py forme-essai", f"python3 {pinned} forme-essai", f"{pinned} forme-essai", f"env -i python3 {pinned} forme-essai",
                     f"uv run {pinned} forme-essai", f"cd {H}/PMZilla-Lab/copie-epinglee && python3 tools/releve_forme.py forme-essai",
                     f"{H}/PMZilla-Lab/workspace/tools/releve_forme.py forme-essai", "python3 -c 'import releve_forme'", "python3 -m releve_forme forme-essai",
                     "nohup python3 tools/releve_forme.py forme-essai", "bash -c 'python3 tools/releve_forme.py forme-essai'", "cd tools && python3 releve_forme.py forme-essai",
                     "python3 tools/../tools/releve_forme.py forme-essai"))

    def test_la_lecture_du_module_et_de_la_liste_reste_permise(self):
        self.passe(("cat tools/releve_forme.py", "grep -n relever tools/releve_forme.py", "cat tools/releves_forme.txt"))


class EcrituresVersLesSourcesDesBornes(Base):
    def test_toute_ecriture_du_shell_vers_le_registre_ou_la_preuve_est_refusee(self):
        for chemin in (REGISTRE, PREUVE, "~/.pmzilla-lab/gestes-delegues.tsv", "~/PMZilla-Lab/portables-mac/preuve-lourde.tsv", "$HOME/.pmzilla-lab/gestes-delegues.tsv"):
            with self.subTest(chemin=chemin):
                self.refuse(formes_d_ecriture(chemin))

    def test_la_lecture_du_registre_et_de_la_preuve_reste_permise(self):
        self.passe((f"cat {REGISTRE}", f"grep copie-epinglee {REGISTRE}", f"wc -l {REGISTRE}", f"tail -20 {REGISTRE}", f"head -3 {PREUVE}", f"grep vert {PREUVE}",
                    "cat ~/.pmzilla-lab/gestes-delegues.tsv", f"ls -l {REGISTRE}"))

    def test_un_fichier_voisin_n_est_pas_protege(self):
        self.passe((f"echo x > {H}/.pmzilla-lab/autre.txt", f"echo x > {H}/PMZilla-Lab/portables-mac/notes.txt"))


if __name__ == "__main__":
    unittest.main()
