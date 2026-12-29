"""Verrou du projet interdit sur les vues (change jira-flow-forbidden-project-lock, tâches 1.7 et 1.10 ; specs database-roles-views,
database-migrations, jira-flow-store). Partie avec base : sautée sans elle (bash tools/dbtest.sh db), écrite pour l'enveloppe gestes.sh dbtest.

Interfaces fixées ici pour Amelia (le change ne les nomme pas) :
  - la migration du verrou est le fichier db/migrations/NNNN_forbidden_project_lock.sql (suffixe cherché, un seul) ;
  - les tables des listes sont flow.forbidden_projects et quality.forbidden_projects, une colonne « project » ;
  - le lanceur de migrations (db.migrer et db.main migrate) lit les réglages de flux au chemin donné par la variable
    PMZILLA_LAB_FLOW_CONFIG (même variable que le contrôle de publication de l'édition) et remplit les deux listes dans la transaction de la
    migration du verrou ; liste absente, vide ou illisible : code 6 avec la phrase de D2, migration non appliquée.
Clé fictive SUPX seule, données inventées (tests/flow_store/jeu.py), jamais la vraie base.
"""
import contextlib
import datetime as dt
import importlib.util
import io
import json
import os
import re
import secrets
import tempfile
import unittest
import unittest.mock
from pathlib import Path

import test_db as base
from test_db import db

_spec = importlib.util.spec_from_file_location("aide_base_flow_store", Path(__file__).resolve().parents[1] / "flow_store" / "aide_base.py")
aide = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(aide)
_spec_jeu = importlib.util.spec_from_file_location("jeu_flow_store", Path(__file__).resolve().parents[1] / "flow_store" / "jeu.py")
jeu = importlib.util.module_from_spec(_spec_jeu)
_spec_jeu.loader.exec_module(jeu)

SUFFIXE = "_forbidden_project_lock.sql"
VARIABLE_REGLAGES = "PMZILLA_LAB_FLOW_CONFIG"
PHRASES = ("forbidden project list missing, empty or unreadable (forbidden_projects): nothing written",
           "liste des projets interdits absente, vide ou illisible (forbidden_projects) : rien n'est écrit")
ROLES_DE_VUES = (("flow", "pmzilla_flow_views"), ("quality", "pmzilla_quality_views"), ("flow_app", "pmzilla_mothra_views"))
ETIQUETTE = "out-of-scope"


def migration_du_verrou():
    candidates = [m for m in db.lister_migrations() if m.nom.endswith(SUFFIXE)]
    assert len(candidates) == 1, f"une migration *{SUFFIXE} est attendue"
    return candidates[0]


def sans_commentaires(texte):
    return re.sub(r"--[^\n]*", "", texte)


# Filtre COMPLET (revue 2fc4a6c97 F1) : liste non vide ET exclusion du projet interdit ; une seule moitié ne suffit pas.
FILTRE = (r"\s+(?:AS\s+)?z\s+WHERE\s+EXISTS\s*\(\s*SELECT\s+1\s+FROM\s+flow\.forbidden_projects\s*\)"
          r"\s+AND\s+NOT\s+EXISTS\s*\(\s*SELECT\s+1\s+FROM\s+flow\.forbidden_projects\s+(?:AS\s+)?\w+\s+WHERE\s+lower\(")


def tables_brutes_filtrees(texte):
    """Tables flow que le verrou filtre (lues sous la forme « FROM flow.T z WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects »)."""
    t = sans_commentaires(texte)
    return {m.group(1).lower() for m in re.finditer(r"(?i)\bflow\.(\w+)" + FILTRE, t)} - {"forbidden_projects"}


def lectures_nues(texte, brutes):
    """[(vue, table)] : lectures d'une table brute sans le filtre forbidden_projects dans une vue flow créée ou remplacée par le texte."""
    nues = []
    for bloc in re.split(r";", sans_commentaires(texte)):
        m = re.search(r"(?is)\bCREATE\s+(?:OR\s+REPLACE\s+)?VIEW\s+flow\.(\w+)", bloc)
        if not m:
            continue
        corps = bloc[m.end():]
        for lecture in re.finditer(r"(?i)\bflow\.(\w+)\b(?!\.)", corps):
            table = lecture.group(1).lower()
            if table in brutes and not re.match(FILTRE, corps[lecture.end():], re.I):
                nues.append((m.group(1), table))
    return nues


class SansBase(unittest.TestCase):
    def test_la_migration_du_verrou_existe_et_ne_change_aucune_ligne(self):
        code = sans_commentaires(migration_du_verrou().chemin.read_text(encoding="utf-8"))
        self.assertNotRegex(code, r"(?im)^\s*(DELETE\b|UPDATE\b|TRUNCATE\b|INSERT\s+INTO\b|COPY\b)")
        self.assertNotRegex(code, r"(?i)\bSUPX\b")
        self.assertRegex(code, r"(?i)CREATE\s+TABLE\s+flow\.forbidden_projects")
        self.assertRegex(code, r"(?i)CREATE\s+TABLE\s+quality\.forbidden_projects")
        self.assertRegex(code, r"(?i)CREATE\s+(OR\s+REPLACE\s+)?VIEW")

    def test_toute_migration_apres_le_verrou_qui_redefinit_une_vue_flow_garde_forbidden_projects(self):
        """Remplace « la migration du verrou est la dernière » (décision de l'auteur Q9, 20/12 09:36) : une garde au moins aussi forte.
        Toute migration postérieure au verrou (0055) qui redéfinit une vue du schéma flow doit lire chaque table brute que 0055 filtre
        à travers le filtre forbidden_projects (flow.issues, flow.transitions, ...), jamais en lecture nue. Sans base."""
        brutes = tables_brutes_filtrees(migration_du_verrou().chemin.read_text(encoding="utf-8"))
        self.assertTrue({"issues", "transitions"} <= brutes, f"0055 doit filtrer au moins issues et transitions : {sorted(brutes)}")
        numero = int(migration_du_verrou().nom.split("_", 1)[0])
        posterieures = [m for m in db.lister_migrations() if int(m.nom.split("_", 1)[0]) > numero]
        for m in posterieures:
            with self.subTest(migration=m.nom):
                self.assertEqual(lectures_nues(m.chemin.read_text(encoding="utf-8"), brutes), [])

    def test_la_garde_refuse_une_maquette_de_migration_sans_filtre_et_accepte_la_version_filtree(self):
        brutes = {"issues", "transitions"}
        sans_filtre = ("CREATE OR REPLACE VIEW flow.v_maquette AS\nSELECT i.key FROM flow.issues i\n"
                       "JOIN flow.transitions t ON t.issue_key = i.key;\n")
        self.assertEqual(sorted(lectures_nues(sans_filtre, brutes)), [("v_maquette", "issues"), ("v_maquette", "transitions")])
        un_seul = ("CREATE VIEW flow.v_maquette AS SELECT i.key FROM (SELECT * FROM flow.issues z WHERE EXISTS (SELECT 1 FROM "
                   "flow.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM flow.forbidden_projects f WHERE lower(f.project) = "
                   "lower(z.project))) i JOIN flow.transitions t ON t.issue_key = i.key;")
        self.assertEqual(lectures_nues(un_seul, brutes), [("v_maquette", "transitions")])
        # Groupe 0, nomme pour Argus (revue 2fc4a6c97 F1) : l'ancien faux acceptait la demi-garde « EXISTS seul » ; il porte maintenant le filtre complet.
        filtre = un_seul.replace("JOIN flow.transitions t", "JOIN (SELECT * FROM flow.transitions z WHERE EXISTS (SELECT 1 FROM "
                                 "flow.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM flow.forbidden_projects f WHERE "
                                 "lower(f.project) IN (lower(regexp_replace(z.issue_key, '-[0-9]+$', '')))))) t")
        self.assertEqual(lectures_nues(filtre, brutes), [])
        moitie_exists = un_seul.replace("JOIN flow.transitions t", "JOIN (SELECT * FROM flow.transitions z WHERE EXISTS (SELECT 1 FROM "
                                        "flow.forbidden_projects)) t")
        self.assertEqual(lectures_nues(moitie_exists, brutes), [("v_maquette", "transitions")])
        moitie_not_exists = un_seul.replace("JOIN flow.transitions t", "JOIN (SELECT * FROM flow.transitions z WHERE NOT EXISTS (SELECT 1 "
                                            "FROM flow.forbidden_projects f WHERE lower(f.project) = lower(z.project))) t")
        self.assertEqual(lectures_nues(moitie_not_exists, brutes), [("v_maquette", "transitions")])
        hors_flow = "CREATE VIEW quality.v_q AS SELECT 1 FROM flow.issues; -- flow.issues en commentaire"
        self.assertEqual(lectures_nues(hors_flow, brutes), [])


class AvecReglages(unittest.TestCase):
    """Base jetable NON migrée, réglages de flux fictifs donnés par la variable ; sous-classes : migrent à leur façon."""
    CONTENU = "forbidden_projects: [SUPX]\n"

    def setUp(self):
        if not aide.BASE_DISPONIBLE:
            self.skipTest(aide.MESSAGE_SAUT)
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.reglages = Path(self.tmp.name) / "flux.yaml"
        if self.CONTENU is not None:
            self.reglages.write_text(self.CONTENU, encoding="utf-8")
        self.nom_base = "pmzilla_test_" + secrets.token_hex(6)
        self.admin = db.connect(aide.URL_BASE, password=aide.MOT_DE_PASSE, autocommit=True)
        self.addCleanup(self._supprimer)
        self.admin.execute(f'CREATE DATABASE "{self.nom_base}"')
        self.url = aide.url_vers(self.nom_base)
        self.env = {db.VARIABLE_URL: self.url, db.VARIABLE_MOT_DE_PASSE: aide.MOT_DE_PASSE, db.VARIABLE_SECURITY: str(aide.FAUX_SECURITY),
                    VARIABLE_REGLAGES: str(self.reglages)}
        patch = unittest.mock.patch.dict(os.environ, self.env)
        patch.start()
        self.addCleanup(patch.stop)
        self.conn = db.connect(self.url, password=aide.MOT_DE_PASSE)
        self.addCleanup(lambda: self.conn.closed or self.conn.close())

    def _supprimer(self):
        with contextlib.suppress(Exception):
            self.conn.close()
        with contextlib.suppress(Exception):
            self.admin.execute(f'DROP DATABASE IF EXISTS "{self.nom_base}" WITH (FORCE)')
        self.admin.close()

    def migrations(self):
        return db.lister_migrations(db.DOSSIER_MIGRATIONS)

    def un(self, sql, params=None):
        self.conn.rollback()
        return self.conn.execute(sql, params).fetchone()

    def tout(self, sql, params=None):
        self.conn.rollback()
        return self.conn.execute(sql, params).fetchall()

    # --- jeu inventé : les 48 tickets de flow_store/jeu.py, avec ou sans SUPX ------------------------------------------------
    def poser_le_jeu(self, avec_supx: bool):
        c = self.conn
        c.execute("SET ROLE pmzilla_flow")
        ids = {}
        liste = jeu.tickets()
        for t in liste:
            for nom in t["equipes"]:
                if nom not in ids:
                    ids[nom] = c.execute("INSERT INTO flow.teams (name) VALUES (%s) RETURNING id", (nom,)).fetchone()[0]
        lignes = list(liste)
        if avec_supx:         # douze tickets SUPX répartis comme les déclarés : une fuite changerait les comptes et leur masquage
            lignes += [{**t, "cle": t["cle"].replace("PROJ-", "SUPX-"), "parent": "SUPX-2" if t["parent"] else ""} for t in liste[3:15]]
        for t in lignes:
            cle = t["cle"]
            parent = t["parent"] or None
            if avec_supx and cle == "PROJ-30":
                parent = "SUPX-2"                    # ticket déclaré dont le parent est interdit
            c.execute("INSERT INTO flow.issues (key, project, type, status, status_category, created_at, resolved_at, resolution, "
                      "status_category_changed_at, story_points, updated_at, team_id, parent_key) "
                      "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, now(), %s, %s)",
                      (cle, cle.rsplit("-", 1)[0], t["type"], t["etat"], t["categorie"], t["cree"].astimezone(), t["resolu"],
                       t["motif"] or None, t["debut"], t["points"], ids[t["equipes"][0]] if t["equipes"] else None, parent))
            for position, nom in enumerate(dict.fromkeys(t["equipes"]), start=1):
                c.execute("INSERT INTO flow.issue_teams (issue_key, team_id, position) VALUES (%s, %s, %s)", (cle, ids[nom], position))
        liens = [(s, d, ty, di) for s, d, ty, di in jeu.liens()]
        if avec_supx:
            liens += [("SUPX-10", "SUPX-20", "Blocks", "outward"), ("PROJ-12", "SUPX-4", "Blocks", "outward"),
                      ("SUPX-9", "PROJ-5", "Blocks", "inward")]
        for source, cible, typ, direction in liens:
            c.execute("INSERT INTO flow.links (source_key, target_key, link_type, direction) VALUES (%s, %s, %s, %s)",
                      (source, cible, typ, direction))
        cles = [t["cle"] for t in lignes]
        for cle, instant, depart, arrivee in jeu.transitions():
            c.execute("INSERT INTO flow.transitions (issue_key, transitioned_at, from_status, to_status) VALUES (%s, %s, %s, %s)",
                      (cle, instant, depart, arrivee))
            if avec_supx and cle.replace("PROJ-", "SUPX-") in cles:
                c.execute("INSERT INTO flow.transitions (issue_key, transitioned_at, from_status, to_status) VALUES (%s, %s, %s, %s)",
                          (cle.replace("PROJ-", "SUPX-"), instant, depart, arrivee))
        c.execute("UPDATE flow.issues SET has_history = true")
        c.execute("RESET ROLE")
        c.commit()
        c.execute("SET ROLE pmzilla_quality")
        for i in range(1, 13):
            for cle in ([f"PRJA-{i}"] + ([f"SUPX-{i}"] if avec_supx else [])):
                c.execute("INSERT INTO quality.items (key, kind, parent_key, status_category, created_at, updated_at) "
                          "VALUES (%s, 'story', %s, 'To Do', now(), now())", (cle, "SUPX-9" if cle.startswith("PRJA") and i == 3 else None))
                c.execute("INSERT INTO quality.item_teams (item_key, team, position) VALUES (%s, 'Alpha', 1)", (cle,))
        c.execute("RESET ROLE")
        c.commit()

    def lignes_de_base(self):
        """Effectif de chaque table de base de flow et de quality, hors listes du verrou."""
        tables = self.tout("SELECT n.nspname, c.relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
                           "WHERE n.nspname IN ('flow', 'quality') AND c.relkind = 'r' AND c.relname <> 'forbidden_projects' "
                           "ORDER BY 1, 2")
        return {f"{s}.{t}": self.un(f"SELECT count(*) FROM {s}.{t}")[0] for s, t in tables}

    def vues_gardees(self):
        """(schéma, vue, rôle) de chaque vue accordée à un rôle de vues, hors vues sur des agrégats stockés (Non-Goals)."""
        trouvees = []
        for schema, role in ROLES_DE_VUES:
            for (nom, definition) in self.tout(
                    "SELECT c.relname, pg_get_viewdef(c.oid) FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
                    "WHERE n.nspname = %s AND c.relkind = 'v' AND has_table_privilege(%s, c.oid, 'SELECT') ORDER BY 1", (schema, role)):
                if "version_photo_rows" in definition or nom == "v_version_quality_photo":
                    continue
                trouvees.append((schema, nom, role))
        return trouvees

    def lire_les_vues(self):
        """{schéma.vue@rôle: lignes triées en texte JSON}."""
        sortie = {}
        for schema, nom, role in self.vues_gardees():
            self.conn.rollback()
            self.conn.execute(f"SET ROLE {role}")
            try:
                lignes = self.conn.execute(f"SELECT row_to_json(t)::text FROM {schema}.{nom} t").fetchall()
            finally:
                self.conn.rollback()
            sortie[f"{schema}.{nom}@{role}"] = sorted(ligne[0] for ligne in lignes)
        return sortie


class LeLanceurChargeLaListe(AvecReglages):
    def test_la_liste_est_chargee_avec_la_migration_du_verrou_et_rien_d_autre_n_est_imprime(self):
        sortie = io.StringIO()
        with contextlib.redirect_stdout(sortie), contextlib.redirect_stderr(sortie):
            db.migrer(self.conn, self.migrations(), sortie=sortie)
        self.conn.commit()
        self.assertEqual([r[0] for r in self.tout("SELECT project FROM flow.forbidden_projects")], ["SUPX"])
        self.assertEqual([r[0] for r in self.tout("SELECT project FROM quality.forbidden_projects")], ["SUPX"])
        self.assertNotIn("SUPX", sortie.getvalue())

    def test_les_vues_gardees_ignorent_deja_les_lignes_interdites_au_sortir_de_la_migration(self):
        """Décision de l'auteur Q9 (R-20261220-58) : « antérieures » = les migrations dont le numéro précède celui du verrou, et non
        « toutes sauf le verrou » (qui supposait le verrou dernier : la 0056 lit flow.forbidden_projects et échoue sans lui).
        Même intention, aucune assertion changée : le jeu est posé avant le verrou, puis le verrou et les suivantes."""
        numero = int(migration_du_verrou().nom.split("_", 1)[0])
        anterieures = [m for m in self.migrations() if int(m.nom.split("_", 1)[0]) < numero]
        db.migrer(self.conn, anterieures)
        self.conn.commit()
        self.poser_le_jeu(avec_supx=True)
        avant = self.lignes_de_base()
        db.migrer(self.conn, self.migrations())
        self.conn.commit()
        self.assertEqual(self.lignes_de_base(), avant, "la migration du verrou ne change aucune ligne")
        self.assertGreater(self.un("SELECT count(*) FROM flow.issues WHERE project = 'SUPX'")[0], 0)     # rien n'a été supprimé
        ensemble = json.dumps(self.lire_les_vues())
        self.assertNotIn("SUPX", ensemble)


class LeLanceurRefuseUneListeAbsente(AvecReglages):
    CONTENU = "jira_site: https://exemple.invalid\n"

    def migrer_par_la_ligne_de_commande(self):
        sortie, erreurs = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(sortie), contextlib.redirect_stderr(erreurs):
            code = db.main(["migrate"], db.DOSSIER_MIGRATIONS)
        return code, sortie.getvalue() + erreurs.getvalue()

    def verifier_refus(self):
        code, texte = self.migrer_par_la_ligne_de_commande()
        self.assertEqual(code, 6, texte)
        self.assertTrue(any(p in texte for p in PHRASES), texte)
        self.assertNotIn("SUPX", texte)
        self.conn.rollback()
        appliquees = [r[0] for r in self.conn.execute("SELECT nom FROM public.schema_migrations").fetchall()]
        self.assertNotIn(migration_du_verrou().nom, appliquees)
        self.assertIsNone(self.un("SELECT to_regclass('flow.forbidden_projects')")[0])
        self.assertIsNone(self.un("SELECT to_regclass('quality.forbidden_projects')")[0])

    def test_une_liste_absente_est_refusee_avec_le_code_6_et_le_verrou_n_est_pas_applique(self):
        self.verifier_refus()

    def test_une_liste_vide_est_refusee_de_la_meme_facon(self):
        self.reglages.write_text("forbidden_projects: []\n", encoding="utf-8")
        self.verifier_refus()

    def test_des_reglages_illisibles_sont_refuses_de_la_meme_facon(self):
        self.reglages.write_text("forbidden_projects: [SUPX\n  : : :", encoding="utf-8")
        self.verifier_refus()

    def test_un_fichier_absent_est_refuse_de_la_meme_facon(self):
        self.reglages.unlink()
        self.verifier_refus()


class AvecVerrou(AvecReglages):
    def setUp(self):
        AvecReglages.setUp(self)
        db.migrer(self.conn, self.migrations())
        self.conn.commit()

    def test_les_vues_rendent_les_memes_lignes_avec_et_sans_lignes_interdites(self):
        self.poser_le_jeu(avec_supx=False)
        sans = self.lire_les_vues()
        self.assertTrue(any(lignes for lignes in sans.values()), "le jeu doit remplir au moins une vue")
        self.admin.execute(f'DROP DATABASE IF EXISTS "{self.nom_base}_b" WITH (FORCE)')
        self.admin.execute(f'CREATE DATABASE "{self.nom_base}_b"')
        self.addCleanup(lambda: self.admin.execute(f'DROP DATABASE IF EXISTS "{self.nom_base}_b" WITH (FORCE)'))
        self.conn.close()
        self.conn = db.connect(aide.url_vers(self.nom_base + "_b"), password=aide.MOT_DE_PASSE)
        db.migrer(self.conn, self.migrations())
        self.conn.commit()
        self.poser_le_jeu(avec_supx=True)
        avec = self.lire_les_vues()
        self.assertEqual(sorted(avec), sorted(sans))
        for vue in sans:
            with self.subTest(vue=vue):
                self.assertEqual(avec[vue], sans[vue])

    def test_aucune_cellule_d_une_vue_ne_porte_une_cle_interdite(self):
        self.poser_le_jeu(avec_supx=True)
        for vue, lignes in self.lire_les_vues().items():
            for ligne in lignes:
                with self.subTest(vue=vue):
                    self.assertNotIn("SUPX", ligne.upper())

    def test_aucune_vue_n_a_de_colonne_parent_et_aucune_cellule_ne_porte_l_etiquette_neutre(self):
        # R-20261209-47 : le parent interdit est laissé vide dans les lecteurs ; les vues n'ont aucune colonne où écrire une étiquette.
        # La boucle « parent » du test précédent ne tourne jamais : ce test dit pourquoi, et échoue si une vue gagne une colonne parent ou l'étiquette.
        self.poser_le_jeu(avec_supx=True)
        vues = self.lire_les_vues()
        self.assertTrue(any(vues.values()), "le jeu doit remplir au moins une vue")
        for vue, lignes in vues.items():
            for ligne in lignes:
                with self.subTest(vue=vue):
                    cellules = json.loads(ligne)
                    self.assertEqual([c for c in cellules if "parent" in c], [], "une vue porte une colonne parent : décider de son contenu")
                    self.assertNotIn(ETIQUETTE, [str(v) for v in cellules.values()])

    def test_un_lien_dont_un_bout_est_interdit_n_est_ni_compte_ni_etiquete(self):
        self.poser_le_jeu(avec_supx=True)
        self.assertGreater(self.un("SELECT count(*) FROM flow.links WHERE target_key = 'SUPX-4'")[0], 0)
        for vue, lignes in self.lire_les_vues().items():
            for ligne in lignes:
                with self.subTest(vue=vue):
                    for colonne, valeur in json.loads(ligne).items():
                        if re.search(r"link|source|target|blocker|dependenc", colonne):
                            self.assertNotEqual(valeur, ETIQUETTE)

    def test_les_roles_de_vues_et_de_lecture_ne_lisent_pas_les_listes(self):
        for schema, roles in (("flow", ("pmzilla_flow_views", "pmzilla_flow_ro", "pmzilla_mothra_views")),
                              ("quality", ("pmzilla_quality_views", "pmzilla_quality_ro"))):
            for role in roles:
                with self.subTest(role=role):
                    self.conn.rollback()
                    self.conn.execute(f"SET ROLE {role}")
                    with self.assertRaises(db.psycopg.errors.InsufficientPrivilege):
                        self.conn.execute(f"SELECT * FROM {schema}.forbidden_projects")
                    self.conn.rollback()

    def test_seul_le_role_d_ecriture_du_schema_ecrit_sa_liste(self):
        for schema, ecrivain, autre in (("flow", "pmzilla_flow", "pmzilla_flow_ro"), ("quality", "pmzilla_quality", "pmzilla_quality_ro")):
            with self.subTest(schema=schema):
                self.conn.rollback()
                self.conn.execute(f"SET ROLE {autre}")
                with self.assertRaises(db.psycopg.errors.InsufficientPrivilege):
                    self.conn.execute(f"INSERT INTO {schema}.forbidden_projects (project) VALUES ('ZZZ')")
                self.conn.rollback()
                self.conn.execute(f"SET ROLE {ecrivain}")
                self.conn.execute(f"SELECT project FROM {schema}.forbidden_projects")
                self.conn.execute(f"DELETE FROM {schema}.forbidden_projects WHERE project = 'ZZZ'")
                self.conn.rollback()

    def test_liste_vide_aucune_ligne_dans_les_vues_gardees(self):
        self.poser_le_jeu(avec_supx=False)
        self.assertTrue(any(self.lire_les_vues().values()))
        self.conn.rollback()
        self.conn.execute("SET ROLE pmzilla_flow")
        self.conn.execute("DELETE FROM flow.forbidden_projects")
        self.conn.execute("RESET ROLE")
        self.conn.execute("SET ROLE pmzilla_quality")
        self.conn.execute("DELETE FROM quality.forbidden_projects")
        self.conn.execute("RESET ROLE")
        self.conn.commit()
        for vue, lignes in self.lire_les_vues().items():
            with self.subTest(vue=vue):
                self.assertEqual(lignes, [], "liste vide : la vue doit rendre zéro ligne (fermée par défaut)")


if __name__ == "__main__":
    unittest.main()
