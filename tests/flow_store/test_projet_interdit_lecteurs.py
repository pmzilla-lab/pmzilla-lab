"""Verrou du projet interdit sur les lecteurs de rapports (change jira-flow-forbidden-project-lock, tâche 1.6 ; specs jira-flow-store
« Missing list » et jira-flow-config). Sans base : tourne partout.

Interface fixée ici pour Amelia : chaque lecteur de flow_store lit forbidden_projects dans les réglages qu'on lui donne ; liste absente,
vide ou illisible : SystemExit(6) avec la phrase de D2 (aucune valeur), AVANT toute connexion (flow_store.ouvrir n'est pas appelé).
"""
import contextlib
import io
import sys
import unittest
import unittest.mock
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parents[1] / "tools"))
import flow_store  # noqa: E402

PHRASES = ("forbidden project list missing, empty or unreadable (forbidden_projects): nothing written",
           "liste des projets interdits absente, vide ou illisible (forbidden_projects) : rien n'est écrit")
LECTEURS = {
    "lire_tickets_flux": lambda s: flow_store.lire_tickets_flux(s),
    "lire_dependances": lambda s: flow_store.lire_dependances(s),
    "lire_maj_tickets": lambda s: flow_store.lire_maj_tickets(s),
    "lire_historique": lambda s: flow_store.lire_historique(s),
    "lire_epics": lambda s: flow_store.lire_epics(s, []),
}


class FausseConnexion:
    def execute(self, requete, params=None):
        return []

    def close(self):
        pass


class ListeIllisible(unittest.TestCase):
    def refus(self, lecteur, reglages):
        erreur = io.StringIO()
        with unittest.mock.patch.object(flow_store, "ouvrir", side_effect=AssertionError("connexion ouverte avant le refus")) as ouvrir, \
                contextlib.redirect_stderr(erreur), contextlib.redirect_stdout(erreur):
            with self.assertRaises(SystemExit) as arret:
                LECTEURS[lecteur](reglages)
        self.assertEqual(arret.exception.code, 6)
        self.assertTrue(any(p in erreur.getvalue() for p in PHRASES), erreur.getvalue())
        ouvrir.assert_not_called()

    def test_une_liste_absente_est_refusee_par_chaque_lecteur_avant_toute_connexion(self):
        for lecteur in LECTEURS:
            with self.subTest(lecteur=lecteur):
                self.refus(lecteur, {})

    def test_une_liste_vide_est_refusee_par_chaque_lecteur(self):
        for lecteur in LECTEURS:
            with self.subTest(lecteur=lecteur):
                self.refus(lecteur, {"forbidden_projects": []})

    def test_une_liste_mal_formee_est_refusee_par_chaque_lecteur(self):
        for valeur in ("SUPX", [3], [""], None):
            for lecteur in LECTEURS:
                with self.subTest(lecteur=lecteur, valeur=valeur):
                    self.refus(lecteur, {"forbidden_projects": valeur})

    def test_une_liste_lisible_ouvre_la_connexion(self):
        with unittest.mock.patch.object(flow_store, "ouvrir", return_value=FausseConnexion()) as ouvrir:
            flow_store.lire_dependances({"forbidden_projects": ["SUPX"]})
        ouvrir.assert_called()


if __name__ == "__main__":
    unittest.main()
