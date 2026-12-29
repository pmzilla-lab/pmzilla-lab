"""Verrou du projet interdit (change jira-flow-forbidden-project-lock, tâche 1.4, jira-flow-history « Selection leaves out the tickets of
forbidden projects ») : un ticket interdit stocké n'est pas interrogé, il est compté, et le code n'est pas 6.

    bash tests/run_all.sh history_jira

Faux serveur Jira, faux magasin, clé fictive SUPX seule. Les tests du refus du client restent inchangés (test_lecture_seule).
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import aide_historique as aide  # noqa: E402


class SelectionSansProjetInterdit(aide.Base):
    def preparer(self):
        lignes = self.inventer(2)                                    # ABC-1, ABC-2 déclarés
        self.faux.ajouter("SUPX-1")
        lignes += [("SUPX-1", "Story", "Equipe Test", False)]
        self.ecrire_export(lignes)

    def test_un_ticket_interdit_stocke_n_est_pas_interroge(self):
        self.preparer()
        code, sortie = self.lancer("collect", "--language", "en")
        self.assertNotEqual(code, 6, sortie)
        self.assertEqual(code, 0, sortie)
        self.assertFalse([a for a in self.faux.appels if "SUPX" in str(a).upper()], self.faux.appels)
        self.assertFalse([b for b in self.faux.brut if "SUPX" in b[1].upper()], self.faux.brut)
        self.assertTrue([c for c in self.faux.corps if "ABC-" in str(c)], "le ticket déclaré doit être interrogé")
        self.assertFalse([c for c in self.faux.corps if "SUPX" in str(c).upper()], self.faux.corps)

    def test_le_ticket_interdit_est_compte_sans_cle(self):
        self.preparer()
        _, sortie = self.lancer("collect", "--language", "en")
        self.assertIn("forbidden project: tickets or references set aside", sortie)
        self.assertNotIn("SUPX", sortie)

    def test_la_ligne_de_decompte_en_francais(self):
        self.preparer()
        _, sortie = self.lancer("collect", "--language", "fr")
        self.assertIn("projet interdit : tickets ou références écartés", sortie)
        self.assertNotIn("SUPX", sortie)

    def test_sans_ticket_interdit_aucune_ligne_de_decompte(self):
        self.ecrire_export(self.inventer(2))
        code, sortie = self.lancer("collect", "--language", "en")
        self.assertEqual(code, 0, sortie)
        self.assertNotIn("forbidden project", sortie)

    def test_le_ticket_interdit_stocke_n_est_pas_ecrit_ni_modifie(self):
        self.preparer()
        avant = dict(self.magasin.stock["SUPX-1"])
        self.lancer("collect")
        self.assertEqual(self.magasin.stock["SUPX-1"], avant)
        self.assertNotIn("SUPX-1", self.cache().get("transitions", {}) if isinstance(self.cache(), dict) else {})


if __name__ == "__main__":
    unittest.main()
