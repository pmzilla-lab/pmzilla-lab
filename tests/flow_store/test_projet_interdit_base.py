"""Verrou du projet interdit sur les lecteurs et les rapports de dépendances, avec base (change jira-flow-forbidden-project-lock, tâches 1.6 et
1.10 ; specs jira-flow-store, jira-flow-dependencies). Sautés sans base (bash tools/dbtest.sh flow_store), écrits pour l'enveloppe
gestes.sh dbtest.

Le jeu inventé (jeu.py) est lu une première fois, puis des lignes SUPX sont plantées dans chaque table de base (tickets, équipes,
transitions, liens vers SUPX-4, parent SUPX-2 d'un ticket déclaré) et tout est relu : les lecteurs et les rapports sont identiques et ne
portent aucune chaîne SUPX. Les réglages de flux sont un fichier fictif (variable PMZILLA_LAB_FLOW_CONFIG et Flux-Lab/flux.yaml du dossier).
"""
from __future__ import annotations

import os
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))
import aide_base as base          # noqa: E402
import jeu                        # noqa: E402
from aide_scripts import DEPENDANCES, lancer, rapports  # noqa: E402

sys.path.append(str(ICI.parents[1] / "tests" / "flux_jira"))
import flux_jira as fj            # noqa: E402

LECTEURS = ("lire_tickets_flux", "lire_dependances", "lire_maj_tickets", "lire_historique")


class AvecListe(base.AvecBase):
    def setUp(self):
        self.dossier = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: __import__("shutil").rmtree(self.dossier, ignore_errors=True))
        (self.dossier / "Flux-Lab").mkdir()
        self.reglages_fichier = self.dossier / "Flux-Lab" / "flux.yaml"
        self.reglages_fichier.write_text("forbidden_projects: [SUPX]\n", encoding="utf-8")
        env = unittest.mock.patch.dict(os.environ, {"PMZILLA_LAB_FLOW_CONFIG": str(self.reglages_fichier)})
        env.start()
        self.addCleanup(env.stop)
        super().setUp()
        import flow_store
        self.store = flow_store
        self.reglages = {**fj.DEFAULT_CONFIG, "forbidden_projects": ["SUPX"]}
        self.inserer(jeu.tickets(), jeu.liens(), jeu.transitions())

    def lire(self):
        return {nom: getattr(self.store, nom)(self.reglages) for nom in LECTEURS}

    def planter_supx(self):
        c = self.conn
        c.execute("SET ROLE pmzilla_flow")
        equipe = c.execute("SELECT id FROM flow.teams ORDER BY id LIMIT 1").fetchone()[0]
        for i in range(4, 16):
            cle = f"SUPX-{i}"
            c.execute("INSERT INTO flow.issues (key, project, type, status, status_category, created_at, updated_at, team_id, parent_key, has_history) "
                      "VALUES (%s, 'SUPX', 'Story', 'In Progress', 'In Progress', now() - interval '20 days', now(), %s, 'SUPX-2', true)",
                      (cle, equipe))
            c.execute("INSERT INTO flow.issue_teams (issue_key, team_id, position) VALUES (%s, %s, 1)", (cle, equipe))
            c.execute("INSERT INTO flow.transitions (issue_key, transitioned_at, from_status, to_status) VALUES (%s, now() - interval '10 days', 'Open', 'In Progress')", (cle,))
        for source, cible in (("PROJ-12", "SUPX-4"), ("SUPX-5", "PROJ-5"), ("SUPX-6", "SUPX-7")):
            c.execute("INSERT INTO flow.links (source_key, target_key, link_type, direction) VALUES (%s, %s, 'Blocks', 'outward')", (source, cible))
        c.execute("RESET ROLE")
        c.commit()

    def planter_parent_interdit(self):
        c = self.conn
        c.execute("SET ROLE pmzilla_flow")
        c.execute("UPDATE flow.issues SET parent_key = 'SUPX-2' WHERE key = 'PROJ-30'")
        c.execute("RESET ROLE")
        c.commit()


class Lecteurs(AvecListe):
    def test_les_lecteurs_rendent_les_memes_structures_avec_et_sans_lignes_interdites(self):
        avant = self.lire()
        self.planter_supx()
        apres = self.lire()
        for nom in LECTEURS:
            with self.subTest(lecteur=nom):
                self.assertEqual(repr(apres[nom]), repr(avant[nom]))
                self.assertNotIn("SUPX", repr(apres[nom]))

    def test_les_donnees_de_cycles_et_les_epics_ne_portent_aucune_chaine_interdite(self):
        self.planter_supx()
        self.assertNotIn("SUPX", repr(self.store.lire_epics(self.reglages, [])))

    def test_un_parent_interdit_est_lu_vide_et_le_reste_du_ticket_ne_change_pas(self):
        avant = self.store.lire_dependances(self.reglages)["tickets"]["PROJ-30"]
        self.planter_parent_interdit()
        apres = self.store.lire_dependances(self.reglages)["tickets"]["PROJ-30"]
        self.assertEqual(apres["parent"], "")
        self.assertEqual({k: v for k, v in apres.items() if k != "parent"}, {k: v for k, v in avant.items() if k != "parent"})
        self.assertNotIn("SUPX", repr(apres))

    def test_un_lien_dont_un_bout_est_interdit_n_est_pas_lu_et_n_est_pas_etiquete(self):
        self.planter_supx()
        donnees = self.store.lire_dependances(self.reglages)
        texte = repr(donnees)
        self.assertNotIn("SUPX", texte)
        self.assertNotIn("out-of-scope", texte)
        self.assertNotIn("hors périmètre", texte)


class RapportsDeDependances(AvecListe):
    def lancer_tous(self):
        sorties = {}
        for nom, args in (("equipe", ("compute", "--language", "en")),
                          ("projet", ("compute", "--by", "project", "--keys", "--language", "en")),
                          ("diagnostic", ("diagnose", "--language", "en"))):
            dossier_rapports = self.dossier / "Flux-Lab" / "rapports"
            if dossier_rapports.exists():
                for ancien in dossier_rapports.iterdir():      # chaque passage voit les seuls rapports qu'il écrit
                    ancien.unlink()
            r = lancer(DEPENDANCES, self.dossier, *args)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            sorties[nom] = r.stdout
            sorties["rapports-" + nom] = "\n".join(f"{k}:{v}" for k, v in rapports(self.dossier).items()) if (self.dossier / "Flux-Lab" / "rapports").exists() else ""
        return sorties

    def test_les_rapports_et_le_terminal_ne_portent_aucune_cle_ni_prefixe_interdit_et_les_comptes_restent_ceux_de_la_base_sans_ce_lien(self):
        avant = self.lancer_tous()
        self.planter_supx()
        apres = self.lancer_tous()
        for nom, texte in apres.items():
            with self.subTest(sortie=nom):
                self.assertNotIn("SUPX", texte.upper())
                self.assertEqual(texte, avant[nom])


if __name__ == "__main__":
    unittest.main()
