"""Verrou du projet interdit sur l'export (change jira-flow-forbidden-project-lock, tâche 1.2 ; spec jira-flow-export « The export sets aside
forbidden tickets before the raw layer »).

Le client double laisse passer un ticket SUPX-1, un parent SUPX-2 et un lien vers SUPX-4 : le filtre de réponse du client réel
(history_jira.Client._filtrer) est remplacé par une réponse non filtrée. Le verrou de l'export, indépendant du client, doit écarter ces
éléments avant la couche brute. Faux serveur Jira, magasin en mémoire, clé fictive SUPX seule.
"""
import copy
import unittest
from unittest import mock

from test_couche_brute import AvecCouche, modifie
from test_export_jira_api import TICKETS, champs, ex, hj, lien


def laisser_tout_passer(self, r, nature="search", versions=False):
    corps = {} if r.status_code >= 400 else r.json()
    return hj.ReponseFiltree(r, corps)


class ClientQuiLaisseTout(AvecCouche):
    def setUp(self):
        super().setUp()
        p = mock.patch.object(hj.Client, "_filtrer", laisser_tout_passer)
        p.start()
        self.addCleanup(p.stop)
        self.faux.tickets = {
            "ABC-1": modifie(champs_avec(parent="SUPX-2", liens=[lien("Blocks", "Outward", "SUPX-4"), lien("Blocks", "Outward", "ABC-2")])),
            "ABC-2": modifie(copy.deepcopy(TICKETS["ABC-2"])),
            "SUPX-1": modifie(champs_avec(parent=None, liens=[])),
        }

    def toutes_les_chaines(self):
        return repr(self.magasin.instantanes) + repr(self.magasin.visites) + repr(self.magasin.instantanes_de_version)

    def test_aucune_cle_interdite_n_atteint_la_couche_brute(self):
        code, sortie = self.lancer("export", "--language", "en")
        self.assertEqual(code, 0, sortie)
        self.assertNotIn("SUPX", self.toutes_les_chaines().upper())
        self.assertEqual(sorted(i["issue_key"] for i in self.magasin.instantanes), ["ABC-1", "ABC-2"])

    def test_le_ticket_declare_perd_son_parent_et_son_lien_interdits_et_garde_les_autres(self):
        self.lancer("export", "--language", "en")
        instantane = self.magasin.dernier("ABC-1")
        self.assertIsNone(instantane["parent_key"])
        self.assertEqual([l["target"] for l in instantane["links"]], ["ABC-2"])

    def test_la_ligne_de_decompte_donne_un_ticket_et_deux_references_sans_cle(self):
        _, sortie = self.lancer("export", "--language", "en")
        self.assertIn("forbidden project: tickets or references set aside", sortie)
        self.assertNotIn("SUPX", sortie)

    def test_la_ligne_de_decompte_en_francais(self):
        _, sortie = self.lancer("export", "--language", "fr")
        self.assertIn("projet interdit : tickets ou références écartés", sortie)
        self.assertNotIn("SUPX", sortie)

    def test_sans_element_interdit_aucune_ligne_de_decompte_et_code_inchange(self):
        self.faux.tickets = {k: v for k, v in self.faux.tickets.items() if k == "ABC-2"}
        code, sortie = self.lancer("export", "--language", "en")
        self.assertEqual(code, 0, sortie)
        self.assertNotIn("forbidden project", sortie)

    def test_aucun_fichier_de_l_espace_de_travail_ne_porte_la_cle_interdite(self):
        self.lancer("export", "--language", "en")
        for chemin in self.ws.rglob("*"):
            if chemin.is_file() and chemin.name != "flux.yaml":
                self.assertNotIn("SUPX", chemin.read_text(encoding="utf-8", errors="ignore"), chemin.name)


def champs_avec(parent, liens):
    return champs("Story", "Open", "To Do", "2026-09-01T16:45:00.000+0200", parent=parent, equipes=["Equipe A"], liens=liens)


if __name__ == "__main__":
    unittest.main()
