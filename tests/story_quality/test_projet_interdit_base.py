"""Verrou du projet interdit sur review et la détection de données de patient, avec le vrai magasin sur la base jetable (change
jira-flow-forbidden-project-lock, tâche 1.3, design D9 ; spec story-quality-analysis). Sauté sans base (bash tools/dbtest.sh story_quality),
écrit pour l'enveloppe gestes.sh dbtest.

Un élément SUPX et cinq éléments déclarés sont stockés par le magasin lui-même (l'état d'une base remplie avant le verrou), puis review
et patient-scan lisent le texte stocké : aucun texte ni clé SUPX, le compte de lecture reste celui des déclarés, la ligne de décompte donne 1 ticket.
Les réglages de flux sont ceux de l'espace temporaire (variable PMZILLA_LAB_FLOW_CONFIG et flux.yaml), clé fictive SUPX seule.
"""
from __future__ import annotations

import contextlib
import datetime as dt
import os
import secrets
import sys
import unittest
from pathlib import Path
from unittest import mock

from aide_story_quality import EQUIPE_A, EspaceCollecte, store

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "tests" / "db"))
import db  # noqa: E402
import test_db  # noqa: E402

INSTANT = dt.datetime(2026, 9, 1, 10, 0, tzinfo=dt.timezone.utc)


def element(cle, titre, equipes=(EQUIPE_A,)):
    return store.Element(key=cle, kind="story", parent_key=None, status_category="new", created_at=INSTANT, updated_at=INSTANT,
                         resolved_at=None, teams=list(equipes), title=titre, description="description de " + titre,
                         acceptance_criteria="", content_hash="h-" + cle, replacements=0)


class LecturesSurBase(EspaceCollecte):
    def setUp(self):
        if not test_db.BASE_DISPONIBLE:
            self.skipTest(test_db.MESSAGE_SAUT)
        super().setUp()
        env = mock.patch.dict(os.environ, {"PMZILLA_LAB_FLOW_CONFIG": str(self.flux / "flux.yaml")})
        env.start()
        self.addCleanup(env.stop)
        self.nom_base = "pmzilla_test_" + secrets.token_hex(6)
        self.admin = db.connect(test_db.URL_BASE, password=test_db.MOT_DE_PASSE, autocommit=True)
        self.addCleanup(self._supprimer)
        self.admin.execute(f'CREATE DATABASE "{self.nom_base}"')
        url = test_db.url_vers(self.nom_base)
        migration = db.connect(url, password=test_db.MOT_DE_PASSE)
        db.migrer(migration, db.lister_migrations(db.DOSSIER_MIGRATIONS))
        migration.commit()
        migration.close()
        self.conn = db.connect(url, password=test_db.MOT_DE_PASSE)
        self.conn.execute(f"SET ROLE {store.ROLE}")
        self.conn.commit()
        self.vrai = store.MagasinQualite(self.conn)
        self.vrai.enregistrer_collecte([element(f"ZZA-{i}", f"declare {i}") for i in range(1, 6)] + [element("SUPX-1", "zzinterdit")],
                                       {EQUIPE_A: True}, complet=True)
        p = mock.patch.object(store, "ouvrir", lambda: self.vrai)
        p.start()
        self.addCleanup(p.stop)

    def _supprimer(self):
        with contextlib.suppress(Exception):
            self.conn.close()
        with contextlib.suppress(Exception):
            self.admin.execute(f'DROP DATABASE IF EXISTS "{self.nom_base}" WITH (FORCE)')
        self.admin.close()

    def test_review_ne_montre_ni_texte_ni_cle_interdits_et_compte(self):
        code, sortie, erreur = self.lancer("review", "--team", EQUIPE_A, "--sample", "50", "--language", "en", reponse="no")
        self.assertEqual(code, 0, erreur)
        self.assertNotIn("zzinterdit", (sortie + erreur).lower())
        self.assertNotIn("SUPX", (sortie + erreur).upper())
        self.assertEqual(sortie.count("Title: declare"), 5)
        self.assertIn("forbidden project: tickets or references set aside", sortie + erreur)

    def test_review_en_francais_donne_la_ligne_francaise(self):
        _, sortie, erreur = self.lancer("review", "--team", EQUIPE_A, "--sample", "50", "--language", "fr", reponse="non")
        self.assertIn("projet interdit : tickets ou références écartés", sortie + erreur)

    def test_la_detection_de_donnees_de_patient_ne_lit_pas_l_element_interdit(self):
        code, sortie, erreur = self.lancer("patient-scan", "--language", "en")
        texte = sortie + erreur
        self.assertNotIn("SUPX", texte.upper())
        self.assertNotIn("zzinterdit", texte.lower())
        self.assertIn("5 items read", sortie.splitlines()[0] if sortie else texte)
        self.assertIn("forbidden project: tickets or references set aside", texte)


if __name__ == "__main__":
    unittest.main()
