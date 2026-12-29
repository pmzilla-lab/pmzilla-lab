"""Verrou du projet interdit sur l'import (change jira-flow-forbidden-project-lock, tâche 1.5 ; specs jira-flow-import, jira-flow-raw-layer,
jira-flow-config). Partie avec base : sautée sans elle (bash tools/dbtest.sh flow_import), écrite pour l'enveloppe gestes.sh dbtest.

L'import (dérivation, --rebuild avec ou sans --apply, --seed) tourne par flow_import.main sur la base jetable ; les réglages de flux sont
un fichier fictif donné à la fois par la variable PMZILLA_LAB_FLOW_CONFIG et par flow_import.CONFIG_FILE (le lecteur partagé d'Amelia
prend l'un ou l'autre). Clé fictive SUPX seule, données inventées.
"""
import contextlib
import datetime as dt
import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from test_derivation_base import aide, db, flow_raw, instantane
import flow_import

CONNECT_REEL = db.connect
PHRASE_EN = "forbidden project list missing, empty or unreadable (forbidden_projects): nothing written"


class ImportAvecListe(aide.AvecBase):
    CONTENU = "forbidden_projects: [SUPX]\n"

    def setUp(self):
        reglages_dir = tempfile.TemporaryDirectory()
        self.addCleanup(reglages_dir.cleanup)
        self.reglages = Path(reglages_dir.name) / "flux.yaml"
        self.reglages.write_text("forbidden_projects: [SUPX]\n", encoding="utf-8")          # liste valide le temps de la migration (le verrou l'exige)
        env = mock.patch.dict(os.environ, {"PMZILLA_LAB_FLOW_CONFIG": str(self.reglages)})
        env.start()
        self.addCleanup(env.stop)
        aide.AvecBase.setUp(self)             # migre : le lanceur lit la variable ci-dessus
        if self.CONTENU is None:              # puis le réglage testé : liste absente, vide ou présente, avant l'import
            self.reglages.unlink()
        else:
            self.reglages.write_text(self.CONTENU, encoding="utf-8")
        cfg = mock.patch.object(flow_import, "CONFIG_FILE", self.reglages)
        cfg.start()
        self.addCleanup(cfg.stop)
        self.role = CONNECT_REEL(self.url, password=aide.MOT_DE_PASSE)
        self.role.execute("SET ROLE pmzilla_flow")
        self.addCleanup(self.role.close)
        self.connexions = 0

    # --- aides -----------------------------------------------------------------------------------------------------------
    def exporter(self, instantanes):
        flow_raw.MagasinBase(self.role).enregistrer(genre="export", nb_requetes=1, toutes=True, vus=list(instantanes),
                                                    instantanes=dict(instantanes))

    def lancer(self, *options, langue="en"):
        sortie, erreur = io.StringIO(), io.StringIO()
        code = 0

        def connexion(*args, **kw):
            self.connexions += 1
            c = CONNECT_REEL(self.url, password=aide.MOT_DE_PASSE)
            c.execute("SET ROLE pmzilla_flow")
            return c
        with contextlib.redirect_stdout(sortie), contextlib.redirect_stderr(erreur), mock.patch.object(db, "connect", side_effect=connexion):
            try:
                flow_import.main([*options, "--language", langue])
            except SystemExit as arret:
                code = arret.code if isinstance(arret.code, int) else (0 if arret.code is None else 1)
        return code, sortie.getvalue() + erreur.getvalue()

    def un(self, sql, params=None):
        self.conn.rollback()
        return self.conn.execute(sql, params).fetchone()

    def tout(self, sql, params=None):
        self.conn.rollback()
        return self.conn.execute(sql, params).fetchall()

    def etat_brut(self):
        return {t: self.tout(f"SELECT * FROM flow.{t} ORDER BY 1, 2") for t in ("raw_runs", "raw_run_sightings", "raw_issue_snapshots")}

    def alterer(self, *requetes):
        self.conn.rollback()
        self.conn.execute("SET ROLE pmzilla_flow")
        for sql in requetes:
            self.conn.execute(sql)
        self.conn.execute("RESET ROLE")
        self.conn.commit()

    def sans_supx(self):
        for table, colonnes in (("issues", ("key", "project", "parent_key")), ("links", ("source_key", "target_key")),
                                ("issue_teams", ("issue_key",)), ("transitions", ("issue_key",))):
            for colonne in colonnes:
                self.assertEqual(self.un(f"SELECT count(*) FROM flow.{table} WHERE upper({colonne}) LIKE '%%SUPX%%'")[0], 0, f"{table}.{colonne}")


class Derivation(ImportAvecListe):
    def test_un_instantane_interdit_et_un_parent_interdit_ne_sont_pas_derives(self):
        self.exporter({"SUPX-1": instantane("SUPX-1", project="SUPX"),
                       "PROJ-1": instantane("PROJ-1", parent_key="SUPX-2")})
        code, sortie = self.lancer()
        self.assertEqual(code, 0, sortie)
        self.sans_supx()
        self.assertEqual(self.un("SELECT count(*) FROM flow.issues WHERE key = 'PROJ-1'")[0], 1)
        self.assertIsNone(self.un("SELECT parent_key FROM flow.issues WHERE key = 'PROJ-1'")[0])
        self.assertIn("forbidden project: tickets or references set aside", sortie)
        self.assertNotIn("SUPX", sortie)

    def test_la_reconstruction_avec_apply_ne_ramene_rien_d_interdit(self):
        self.exporter({"SUPX-1": instantane("SUPX-1", project="SUPX"), "PROJ-1": instantane("PROJ-1", parent_key="SUPX-2")})
        self.lancer()
        avant = self.etat_brut()
        code, sortie = self.lancer("--rebuild", "--apply")
        self.assertEqual(code, 0, sortie)
        self.sans_supx()
        self.assertEqual(self.etat_brut(), avant)
        self.assertNotIn("SUPX", sortie)

    def test_la_reconstruction_a_blanc_compte_sans_ecrire(self):
        self.exporter({"SUPX-1": instantane("SUPX-1", project="SUPX"), "PROJ-1": instantane("PROJ-1", parent_key="SUPX-2")})
        self.lancer()
        code, sortie = self.lancer("--rebuild")
        self.assertEqual(code, 0, sortie)
        self.assertIn("forbidden project: tickets or references set aside", sortie)
        self.sans_supx()

    def test_des_bouts_de_lien_interdits_d_un_instantane_anterieur_au_verrou_ne_sont_pas_derives(self):
        self.exporter({
            "PROJ-1": instantane("PROJ-1", links=[{"target": "SUPX-4", "type": "Blocks", "direction": "outward"}]),
            "PROJ-2": instantane("PROJ-2", links=[{"target": "SUPX-5", "type": "Blocks", "direction": "inward"}])})
        avant = self.etat_brut()
        code, sortie = self.lancer()
        self.assertEqual(code, 0, sortie)
        self.assertEqual(self.un("SELECT count(*) FROM flow.links")[0], 0)
        self.sans_supx()
        self.assertEqual(self.etat_brut(), avant, "les instantanés bruts ne sont ni supprimés ni modifiés")
        self.assertIn("forbidden project: tickets or references set aside", sortie)
        self.assertNotIn("SUPX", sortie)

    def test_la_ligne_de_decompte_en_francais(self):
        self.exporter({"SUPX-1": instantane("SUPX-1", project="SUPX"), "PROJ-1": instantane("PROJ-1", parent_key="SUPX-2")})
        _, sortie = self.lancer(langue="fr")
        self.assertIn("projet interdit : tickets ou références écartés", sortie)

    def test_sans_rien_d_interdit_aucune_ligne_de_decompte(self):
        self.exporter({"PROJ-1": instantane("PROJ-1")})
        code, sortie = self.lancer()
        self.assertEqual(code, 0, sortie)
        self.assertNotIn("forbidden project", sortie)

    def test_une_ligne_interdite_deja_stockee_n_est_ni_supprimee_ni_modifiee(self):
        self.alterer("INSERT INTO flow.issues (key, project, type, status, created_at, updated_at) "
                     "VALUES ('SUPX-9', 'SUPX', 'Story', 'Open', now(), now())")
        avant = self.un("SELECT key, project, type, status, created_at, updated_at, parent_key FROM flow.issues WHERE key = 'SUPX-9'")
        self.exporter({"PROJ-1": instantane("PROJ-1")})
        for options in ((), ("--rebuild", "--apply")):
            code, sortie = self.lancer(*options)
            self.assertEqual(code, 0, sortie)
        self.assertEqual(self.un("SELECT key, project, type, status, created_at, updated_at, parent_key FROM flow.issues "
                                 "WHERE key = 'SUPX-9'"), avant)


class Amorcage(ImportAvecListe):
    def test_seuls_les_tickets_declares_sont_amorces_sans_leur_lien_interdit(self):
        self.alterer(
            "INSERT INTO flow.issues (key, project, type, status, created_at, updated_at) VALUES "
            "('SUPX-7', 'SUPX', 'Story', 'Open', now(), now()), ('PROJ-8', 'PROJ', 'Story', 'Open', now(), now())",
            "INSERT INTO flow.links (source_key, target_key, link_type, direction) VALUES ('PROJ-8', 'SUPX-4', 'Blocks', 'outward')")
        code, sortie = self.lancer("--rebuild", "--seed")
        self.assertEqual(code, 0, sortie)
        cles = [r[0] for r in self.tout("SELECT issue_key FROM flow.raw_issue_snapshots")]
        self.assertEqual(cles, ["PROJ-8"])
        liens = self.un("SELECT links FROM flow.raw_issue_snapshots WHERE issue_key = 'PROJ-8'")[0]
        self.assertNotIn("SUPX", str(liens))
        self.assertIn("forbidden project: tickets or references set aside", sortie)
        self.assertNotIn("SUPX", sortie)


class ListeAbsente(ImportAvecListe):
    CONTENU = "jira_site: https://exemple.invalid\n"

    def verifier(self, *options):
        avant = self.etat_brut()
        code, sortie = self.lancer(*options)
        self.assertEqual(code, 6, sortie)
        self.assertIn(PHRASE_EN, sortie)
        self.assertEqual(self.connexions, 0, "aucune connexion avant le refus")
        self.assertEqual(self.etat_brut(), avant)
        self.assertNotIn("SUPX", sortie)

    def test_import_normal(self):
        self.verifier()

    def test_reconstruction(self):
        self.verifier("--rebuild", "--apply")

    def test_amorcage(self):
        self.verifier("--rebuild", "--seed")


class ListeVide(ListeAbsente):
    CONTENU = "forbidden_projects: []\n"


if __name__ == "__main__":
    unittest.main()
