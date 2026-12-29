"""Verrou du projet interdit et photos de version (change jira-flow-forbidden-project-lock, tâche 1.7, spec database-roles-views « Views over
stored aggregates stay outside the view lock » : scénario « Stored photos unchanged »). Sauté sans base (bash tools/dbtest.sh db).

Un ticket SUPX porteur d'une version qu'aucun ticket déclaré ne porte est planté avant une nouvelle photo (take) : la photo, calculée par les
lecteurs verrouillés, ne compte aucun ticket SUPX ni sa version, et une ligne de photo déjà stockée n'est ni changée ni filtrée.
Clé fictive SUPX seule ; liste donnée dans le fichier de réglages de l'outil (VERSION_PHOTO_SETTINGS).
"""
import unittest

import test_flow_version_photo_outil as outil
from test_flow_version_photo_outil import MARQUE


class PhotoSansProjetInterdit(outil.AvecBase):
    def setUp(self):
        super().setUp()
        # Le fichier lu par l'outil est celui de VERSION_PHOTO_SETTINGS (self.environ), pas PMZILLA_LAB_FLOW_CONFIG : la liste y est posée explicitement.
        self.reglages.write_text(outil.REGLAGES.split("forbidden_projects")[0] + "forbidden_projects: [SUPX]\n", encoding="utf-8")

    def planter_supx(self):
        c = self.donnees
        c.execute("SET ROLE pmzilla_flow")
        c.execute("INSERT INTO flow.issues (key, project, type, status, status_category, created_at, resolved_at, updated_at, team_id) "
                  "VALUES ('SUPX-1', 'SUPX', 'Bug', 'Closed', 'Done', '2026-01-05T12:00:00+00', '2026-10-20T12:00:00+00', now(), 1)")
        c.execute("INSERT INTO flow.issue_current_versions (issue_key, kind, name) VALUES ('SUPX-1', 'fix', %s)", (f"{MARQUE}-seule",))
        c.execute("RESET ROLE")
        c.commit()

    def photo(self):
        return repr(self.requete("SELECT * FROM flow.version_photo_versions")) + repr(self.requete("SELECT * FROM flow.version_photo_rows"))

    def test_une_nouvelle_photo_ne_compte_aucun_ticket_ni_aucune_version_interdits(self):
        self.equipes()
        v = f"{MARQUE}-a"
        self.ticket("PROJ-1", resolu="2026-10-20", fix=[v], affects=[v])
        self.planter_supx()
        code, sortie, erreur = self.lancer("take", "--language", "en")
        self.assertEqual(code, 0, erreur)
        self.assertNotIn(f"{MARQUE}-seule", self.photo())
        self.assertIn(v, self.photo())
        self.assertNotIn("SUPX", (sortie + erreur).upper())

    def test_une_ligne_de_photo_deja_stockee_n_est_ni_changee_ni_filtree(self):
        self.equipes()
        v = f"{MARQUE}-a"
        self.ticket("PROJ-1", resolu="2026-10-20", fix=[v], affects=[v])
        self.assertEqual(self.lancer("take", "--language", "en")[0], 0)
        avant = self.photo()
        self.planter_supx()
        self.assertEqual(self.lancer("take", "--replace", "--language", "en")[0], 0)
        self.assertIn(avant.split("),")[0], self.photo(), "la première ligne stockée est restée telle quelle")


if __name__ == "__main__":
    unittest.main()
