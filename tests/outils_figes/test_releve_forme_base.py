"""
Relevé de forme contre la base jetable (change guard-delegation-colima-pinned-shape, tâche 1.4 ; design D6 ; spec tooling-gesture-delegation, exigence « Shape readings are named,
filtered, masked and run under a role without write grant »). Écrits AVANT le code, depuis la spec seule. Niveau B : la base jetable du conteneur (bash tools/dbtest.sh par l'enveloppe
gestes.sh dbtest, ou la CI locale) ; sans base jetable chaque cas est sauté par la garde commune des tests avec base, jamais lancé sur la vraie base.

    bash tools/ci_local.sh run --index outils_figes        (la CI locale démarre sa propre base jetable)

Interface imposée (hypothèse H-8 du compte rendu) : tools/releve_forme.py expose
    relever(conn, nom, liste, interdits) -> list[str]     les lignes imprimables du relevé nommé ; conn est une connexion psycopg ; liste est le TEXTE de tools/releves_forme.txt
                                                          (format de test_releve_forme.py, H-6) ; interdits est le tuple des projets interdits, ou None quand la liste est illisible ;
    Refus(Exception) avec l'attribut borne : le mot de la borne de la table D2b (aucune ligne n'est rendue quand le relevé est refusé).
Données inventées : schéma essai_releve, projets AAA (permis) et ZZZ (interdit) ; aucune équipe, aucune valeur réelle.
Remplace : rien. Retrait : permanent tant que le relevé existe.
"""
import contextlib
import re
import secrets
import sys
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "tests" / "db"))
sys.path.insert(0, str(RACINE / "tools"))
import test_db as base  # noqa: E402
from test_db import db  # noqa: E402

VALEUR_SECRETE = "valeur-secrete-essai"


def charger():
    import releve_forme  # noqa: E402  (échoue tant que le module n'existe pas : rouge pour la bonne raison)
    return releve_forme


class AvecBaseJetable(unittest.TestCase):
    def setUp(self):
        if not base.BASE_DISPONIBLE:
            self.skipTest(base.MESSAGE_SAUT)
        self.nom_base = "pmzilla_test_" + secrets.token_hex(6)
        self.admin = db.connect(base.URL_BASE, password=base.MOT_DE_PASSE, autocommit=True)
        self.addCleanup(self._supprimer)
        self.admin.execute(f'CREATE DATABASE "{self.nom_base}"')
        self.url = base.url_vers(self.nom_base)
        self.ouvertes = []

    def _supprimer(self):
        for c in self.ouvertes:
            with contextlib.suppress(Exception):
                c.close()
        with contextlib.suppress(Exception):
            self.admin.execute(f'DROP DATABASE IF EXISTS "{self.nom_base}" WITH (FORCE)')
        self.admin.close()

    def conn(self):
        c = db.connect(self.url, password=base.MOT_DE_PASSE)
        self.ouvertes.append(c)
        return c

    def synthetique(self, c):
        c.execute("CREATE SCHEMA essai_releve")
        c.execute("CREATE TABLE essai_releve.table_a (id int PRIMARY KEY, projet text, val text)")
        c.execute("CREATE TABLE essai_releve.table_petite (id int PRIMARY KEY, projet text, val text)")
        c.execute("CREATE TABLE essai_releve.table_b (id int PRIMARY KEY, a_id int, val text)")
        c.execute("CREATE TABLE essai_releve.table_nue (id int PRIMARY KEY, val text)")
        c.execute("CREATE TABLE essai_releve.table_vue (id int PRIMARY KEY, projet text, val text)")
        c.execute("CREATE TABLE essai_releve.table_vue_indirecte (id int PRIMARY KEY, projet text, val text)")
        c.execute("CREATE TABLE essai_releve.table_hors_vue (id int PRIMARY KEY, projet text, val text)")
        for i in range(6):
            c.execute("INSERT INTO essai_releve.table_a VALUES (%s, 'AAA', %s)", (i, VALEUR_SECRETE))
        for i in range(6, 9):
            c.execute("INSERT INTO essai_releve.table_a VALUES (%s, 'ZZZ', %s)", (i, VALEUR_SECRETE))
        for i in range(2):
            c.execute("INSERT INTO essai_releve.table_petite VALUES (%s, 'AAA', %s)", (i, VALEUR_SECRETE))
        for i in range(7):      # sept lignes liées à un parent permis, quatre à un parent interdit : sans colonne de projet, le chemin de jointure filtre
            c.execute("INSERT INTO essai_releve.table_b VALUES (%s, %s, %s)", (i, i % 6, VALEUR_SECRETE))
        for i in range(7, 11):
            c.execute("INSERT INTO essai_releve.table_b VALUES (%s, %s, %s)", (i, 6 + (i % 3), VALEUR_SECRETE))
        for i in range(9):
            c.execute("INSERT INTO essai_releve.table_nue VALUES (%s, %s)", (i, VALEUR_SECRETE))
        for t in ("table_vue", "table_vue_indirecte", "table_hors_vue"):      # colonne de projet : le filtre "colonne:projet" de ces trois lignes de liste s'applique
            for i in range(9):
                c.execute(f"INSERT INTO essai_releve.{t} VALUES (%s, 'AAA', %s)", (i, VALEUR_SECRETE))
        c.execute("CREATE VIEW essai_releve.v_sur_table AS SELECT id FROM essai_releve.table_vue")
        c.execute("CREATE VIEW essai_releve.v_sur_vue AS SELECT id FROM essai_releve.table_vue_indirecte")
        c.execute("CREATE VIEW essai_releve.v_au_dessus AS SELECT id FROM essai_releve.v_sur_vue")
        c.commit()

    def liste(self, *lignes):
        return "".join("\t".join(("r", "cap", "essai_releve") + l) + "\n" for l in lignes)

    LIGNE_A = ("table_a", "colonne:projet")
    LIGNE_PETITE = ("table_petite", "colonne:projet")
    LIGNE_B = ("table_b", "jointure:a_id=table_a.id:projet")
    LIGNE_NUE = ("table_nue", "")
    LIGNE_VUE = ("table_vue", "colonne:projet")


class Relevé(AvecBaseJetable):
    def test_le_releve_nomme_donne_noms_champs_types_et_comptes_jamais_une_valeur(self):
        c = self.conn()
        self.synthetique(c)
        lignes = charger().relever(c, "r", self.liste(self.LIGNE_A), ("ZZZ",))
        texte = "\n".join(lignes)
        for attendu in ("table_a", "projet", "text", "val", "id", "integer"):
            self.assertIn(attendu, texte)
        self.assertNotIn(VALEUR_SECRETE, texte)
        self.assertNotIn("AAA", texte)
        self.assertNotIn("ZZZ", texte)

    def test_le_projet_interdit_est_exclu_du_compte_par_colonne_et_par_jointure(self):
        c = self.conn()
        self.synthetique(c)
        lignes = charger().relever(c, "r", self.liste(self.LIGNE_A, self.LIGNE_B), ("ZZZ",))
        par_table = {t: next(l for l in lignes if re.search(rf"\b{t}\b", l)) for t in ("table_a", "table_b")}
        self.assertRegex(par_table["table_a"], r"\b6\b")
        self.assertNotRegex(par_table["table_a"], r"\b9\b")         # le compte brut ne sort pas
        self.assertRegex(par_table["table_b"], r"\b7\b")
        self.assertNotRegex(par_table["table_b"], r"\b11\b")

    def test_un_compte_sous_5_est_masque_jamais_estime(self):
        c = self.conn()
        self.synthetique(c)
        ligne = next(l for l in charger().relever(c, "r", self.liste(self.LIGNE_PETITE), ("ZZZ",)) if re.search(r"\btable_petite\b", l))
        self.assertIn("masqué", ligne)
        self.assertNotRegex(ligne, r"\b[0-4]\b(?!\s*:)")
        self.assertNotIn("2", [m for m in ligne.split() if m.isdigit()])

    def test_une_table_sans_chemin_de_filtre_est_refusee_et_rien_n_est_rendu(self):
        c = self.conn()
        self.synthetique(c)
        with self.assertRaises(charger().Refus) as ctx:
            charger().relever(c, "r", self.liste(self.LIGNE_A, self.LIGNE_NUE), ("ZZZ",))
        self.assertEqual(ctx.exception.borne, "table sans filtre du projet interdit")

    def test_la_liste_des_projets_interdits_absente_vide_ou_illisible_est_refusee(self):
        c = self.conn()
        self.synthetique(c)
        for interdits in (None, (), ("",)):
            with self.subTest(interdits=interdits):
                with self.assertRaises(charger().Refus) as ctx:
                    charger().relever(c, "r", self.liste(self.LIGNE_A), interdits)
                self.assertEqual(ctx.exception.borne, "liste des projets interdits illisible")

    def test_une_table_lue_par_une_vue_n_a_aucun_compte_directe_ou_indirecte(self):
        c = self.conn()
        self.synthetique(c)
        lignes = charger().relever(c, "r", self.liste(
            self.LIGNE_VUE, ("table_vue_indirecte", "colonne:projet"), ("table_hors_vue", "colonne:projet")), ("ZZZ",))
        for table in ("table_vue", "table_vue_indirecte"):
            ligne = next(l for l in lignes if re.search(rf"\b{table}\b", l))
            self.assertIn("compte non publié : table lue par une vue", ligne)
            self.assertNotRegex(ligne, r"\b9\b")
        hors = next(l for l in lignes if re.search(r"\btable_hors_vue\b", l))
        self.assertRegex(hors, r"\b9\b")
        self.assertNotIn("compte non publié", hors)


class Role(AvecBaseJetable):
    """Le rôle de lecture pmzilla_releve_ro (D6, H-3, H-20) : créé par une migration de l'auteur ; ses privilèges lus dans le catalogue de la base jetable migrée."""

    def setUp(self):
        super().setUp()
        c = self.conn()
        db.migrer(c, db.lister_migrations(db.DOSSIER_MIGRATIONS))
        c.commit()

    def test_le_role_existe_ne_peut_rien_ecrire_et_ne_voit_pas_le_schema_quality(self):
        c = self.conn()
        ligne = c.execute("SELECT rolsuper, rolcreatedb, rolcreaterole, rolreplication FROM pg_roles WHERE rolname = 'pmzilla_releve_ro'").fetchone()
        self.assertIsNotNone(ligne, "le rôle pmzilla_releve_ro n'existe pas (migration de l'auteur, H-3)")
        self.assertEqual(tuple(ligne), (False, False, False, False))
        ecritures = c.execute("SELECT table_schema, table_name, privilege_type FROM information_schema.role_table_grants WHERE grantee = 'pmzilla_releve_ro' "
                              "AND privilege_type IN ('INSERT','UPDATE','DELETE','TRUNCATE','REFERENCES','TRIGGER')").fetchall()
        self.assertEqual(ecritures, [])
        self.assertFalse(c.execute("SELECT has_schema_privilege('pmzilla_releve_ro', 'quality', 'USAGE')").fetchone()[0])
        self.assertFalse(c.execute("SELECT has_schema_privilege('pmzilla_releve_ro', 'quality', 'CREATE')").fetchone()[0])

    def test_une_ecriture_sous_le_role_est_refusee_par_une_erreur_de_droit(self):
        c = self.conn()
        self.assertIsNotNone(c.execute("SELECT 1 FROM pg_roles WHERE rolname = 'pmzilla_releve_ro'").fetchone(), "rôle absent (migration de l'auteur, H-3)")
        c.execute("SET ROLE pmzilla_releve_ro")
        for sql in ("INSERT INTO flow.teams (name) VALUES ('x')", "UPDATE flow.teams SET name = 'y'", "DELETE FROM flow.teams", "TRUNCATE flow.teams"):
            with self.subTest(sql=sql):
                with self.assertRaises(Exception) as ctx:
                    c.execute(sql)
                self.assertIn("permission", str(ctx.exception).lower())
                c.rollback()
                c.execute("SET ROLE pmzilla_releve_ro")


if __name__ == "__main__":
    unittest.main()
