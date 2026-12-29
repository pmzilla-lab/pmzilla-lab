"""Verrou du projet interdit sur la collecte de la qualité (change jira-flow-forbidden-project-lock, tâche 1.3 ; spec story-quality-collect
« The collection sets aside forbidden items before storage »). Faux serveur Jira, faux magasin du schéma quality, clé fictive SUPX seule.

Le client double laisse passer une story SUPX-3 et une story déclarée dont le parent est SUPX-9 (filtre de réponse du client remplacé par
une réponse non filtrée) : le verrou de la collecte, indépendant du client, doit les écarter avant l'écriture.
"""
from __future__ import annotations

import unittest
from unittest import mock

from aide_story_quality import REQUETE_A, EspaceCollecte, ticket, hj


def laisser_tout_passer(self, r, nature="search", versions=False):
    return hj.ReponseFiltree(r, {} if r.status_code >= 400 else r.json())


class CollecteSansProjetInterdit(EspaceCollecte):
    def setUp(self):
        super().setUp()
        p = mock.patch.object(hj.Client, "_filtrer", laisser_tout_passer)
        p.start()
        self.addCleanup(p.stop)
        self.faux.ajouter(REQUETE_A, ticket("SUPX-3", titre="Titre zzinterdit", criteres="Critère zzinterdit"),
                          ticket("ZZA-1", parent="SUPX-9"))

    def test_seule_la_story_declaree_est_stockee_sans_son_parent_interdit(self):
        code, sortie, erreur = self.lancer("collect", "--language", "en")
        self.assertEqual(code, 0, erreur)
        self.assertEqual(sorted(self.magasin.elements), ["ZZA-1"])
        self.assertIsNone(self.magasin.elements["ZZA-1"]["parent_key"])

    def test_ni_cle_ni_texte_interdits_dans_le_magasin_ni_dans_la_sortie(self):
        code, sortie, erreur = self.lancer("collect", "--language", "en")
        texte = repr(self.magasin.elements) + repr(self.magasin.contenus) + repr(self.magasin.equipes) + sortie + erreur
        self.assertNotIn("SUPX", texte.upper())
        self.assertNotIn("zzinterdit", texte.lower())

    def test_la_ligne_de_decompte_donne_un_ticket_et_une_reference(self):
        _, sortie, erreur = self.lancer("collect", "--language", "en")
        self.assertIn("forbidden project: tickets or references set aside", sortie + erreur)

    def test_la_ligne_de_decompte_en_francais(self):
        _, sortie, erreur = self.lancer("collect", "--language", "fr")
        self.assertIn("projet interdit : tickets ou références écartés", sortie + erreur)

    def test_aucun_fichier_ne_porte_la_cle_ou_le_texte_interdits(self):
        self.lancer("collect")
        for chemin in self.fichiers_ecrits():
            texte = chemin.read_text(encoding="utf-8", errors="ignore").upper()
            self.assertNotIn("SUPX", texte)
            self.assertNotIn("ZZINTERDIT", texte)


class SansElementInterdit(EspaceCollecte):
    def test_aucune_ligne_de_decompte_quand_rien_n_est_ecarte(self):
        self.faux.ajouter(REQUETE_A, ticket("ZZA-1"))
        code, sortie, erreur = self.lancer("collect", "--language", "en")
        self.assertEqual(code, 0, erreur)
        self.assertNotIn("forbidden project", sortie + erreur)


if __name__ == "__main__":
    unittest.main()
