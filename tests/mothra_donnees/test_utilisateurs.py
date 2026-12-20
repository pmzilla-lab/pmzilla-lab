"""
Tests des utilisateurs synthétiques de l'e2e (change mothra-slices, tâche 20.1, R-20261102-65 (1) et -66 (1)) : le chargeur écrit sept
utilisateurs de mothra.users et leurs rôles de mothra.user_roles (tâche 3.2), sous le rôle de stockage de Mothra, dans une transaction à part, sans DDL.
Aucun de ces tests ne demande une base.

    bash tests/run_all.sh mothra_donnees
"""
from __future__ import annotations

import contextlib
import io
import re
import sys
import unittest
from pathlib import Path

DOSSIER = Path(__file__).resolve().parent
sys.path.insert(0, str(DOSSIER))
import jeu_synthetique as jeu  # noqa: E402
from test_chargeur import FausseConnexion, connecteur_avec_sonde  # noqa: E402

MOTIF_IDENTIFIANT = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")   # mothra.users.id (migration 0024)


class ConnexionAvecParametres(FausseConnexion):
    """Garde aussi les paramètres de chaque instruction."""

    def __init__(self, **options):
        super().__init__(**options)
        self.parametres: list[tuple[str, object]] = []

    def execute(self, sql, params=None):
        self.parametres.append((" ".join(sql.split()), params))
        return super().execute(sql, params)


class UtilisateursSynthetiques(unittest.TestCase):
    def poser(self) -> ConnexionAvecParametres:
        conn = ConnexionAvecParametres()
        jeu.poser_utilisateurs(conn)
        return conn

    def test_sept_utilisateurs_aux_identifiants_et_aux_roles_du_jeu(self):
        # Jeu à sept utilisateurs (3.2, L2, D3 R-20261116-23) : author-synth et reviewer-synth tiennent chacun auteur et relecteur (D-W2-3) ; cinq s'y ajoutent.
        roles = {i: sorted(r) for i, r in jeu.UTILISATEURS_SYNTHETIQUES}
        self.assertEqual(roles["author-synth"], ["author", "reviewer"])
        self.assertEqual(roles["reviewer-synth"], ["author", "reviewer"])
        for identifiant, _ in jeu.UTILISATEURS_SYNTHETIQUES:
            self.assertRegex(identifiant, MOTIF_IDENTIFIANT)
        self.assertEqual([i for i, _ in jeu.UTILISATEURS_SYNTHETIQUES],
                         ["author-synth", "reviewer-synth", "lead-a", "lead-b", "lead-c", "guest-a", "admin-a"])
        self.assertEqual(roles["lead-a"], ["agile_lead", "author"])
        self.assertEqual(roles["lead-b"], ["agile_lead", "reviewer"])
        self.assertEqual(roles["lead-c"], ["agile_lead", "author"])
        self.assertEqual(roles["guest-a"], [])
        self.assertEqual(roles["admin-a"], ["admin"])

    def test_la_specification_e2e_des_roles_nomme_des_utilisateurs_du_jeu_aux_roles_que_son_parcours_demande(self):
        # tests/e2e/fiche-roles.spec.ts (mothra-local-accounts, tâche 6.2) : lead-a rédige, complète et publie (rôle author), lead-b relit (rôle
        # reviewer), guest-a n'a aucun rôle. Un identifiant de la spécification absent du jeu serait refusé 403 UNKNOWN_USER à l'e2e : détecté ici.
        texte = (DOSSIER.parents[1] / "tests" / "e2e" / "fiche-roles.spec.ts").read_text(encoding="utf-8")
        roles = {i: set(r) for i, r in jeu.UTILISATEURS_SYNTHETIQUES}
        utilises = dict(re.findall(r'const (REDACTEUR|RELECTEUR|INVITE) = "([a-z0-9-]+)";', texte))
        self.assertEqual(sorted(utilises), ["INVITE", "REDACTEUR", "RELECTEUR"])
        self.assertIn("author", roles[utilises["REDACTEUR"]])
        self.assertNotIn("reviewer", roles[utilises["REDACTEUR"]])
        self.assertIn("reviewer", roles[utilises["RELECTEUR"]])
        self.assertNotIn("author", roles[utilises["RELECTEUR"]])
        self.assertEqual(roles[utilises["INVITE"]], set())

    def test_une_transaction_a_part_sous_le_role_de_stockage_puis_les_insertions_des_utilisateurs_et_de_leurs_roles(self):
        conn = self.poser()
        self.assertEqual(conn.instructions[:2], ["BEGIN", "SET LOCAL ROLE pmzilla_mothra"])
        self.assertEqual(conn.instructions[-1], "COMMIT")
        insertions = [sql for sql in conn.instructions if sql.startswith("INSERT")]
        utilisateurs = [sql for sql in insertions if sql.startswith("INSERT INTO mothra.users")]
        roles = [sql for sql in insertions if sql.startswith("INSERT INTO mothra.user_roles")]
        self.assertEqual(len(utilisateurs), len(jeu.UTILISATEURS_SYNTHETIQUES))
        self.assertEqual(len(roles), sum(len(r) for _, r in jeu.UTILISATEURS_SYNTHETIQUES))
        self.assertEqual(len(insertions), len(utilisateurs) + len(roles))
        for sql in utilisateurs:
            self.assertRegex(sql, r"^INSERT INTO mothra\.users \(id\) VALUES \(%s\) ON CONFLICT \(id\) DO NOTHING$")
        for sql in roles:
            self.assertRegex(sql, r"^INSERT INTO mothra\.user_roles \(user_id, role\) VALUES \(%s, %s\) ON CONFLICT \(user_id, role\) DO NOTHING$")
        ecrits_utilisateurs = [params for sql, params in conn.parametres if sql.startswith("INSERT INTO mothra.users")]
        self.assertEqual(ecrits_utilisateurs, [(i,) for i, _ in jeu.UTILISATEURS_SYNTHETIQUES])
        ecrits_roles = [params for sql, params in conn.parametres if sql.startswith("INSERT INTO mothra.user_roles")]
        self.assertEqual(ecrits_roles, [(i, r) for i, rs in jeu.UTILISATEURS_SYNTHETIQUES for r in rs])
        # Un utilisateur est écrit avant ses rôles (clé étrangère) : sa ligne users précède toutes ses lignes user_roles.
        ecritures = [params for sql, params in conn.parametres if sql.startswith("INSERT")]
        for identifiant, _ in jeu.UTILISATEURS_SYNTHETIQUES:
            rangs = [k for k, p in enumerate(ecritures) if p[0] == identifiant]
            self.assertEqual(len(ecritures[rangs[0]]), 1, identifiant)   # la première écriture de l'utilisateur est sa ligne users

    def test_un_autre_administrateur_deja_present_fait_echouer_le_chargement_au_lieu_de_laisser_admin_a_sans_role(self):
        # Revue de 3.2 : l'index partiel user_roles_un_seul_admin ne doit pas être absorbé par le conflit. Base simulée : un autre utilisateur
        # détient déjà admin ; une insertion qui n'absorbe que la clé primaire (user_id, role) lève, une qui absorbe tout est ignorée en silence.
        conn = ConnexionAvecParametres()
        base = conn.execute

        def avec_un_admin_existant(sql, params=None):
            forme = " ".join(sql.split())
            if forme.startswith("INSERT INTO mothra.user_roles") and params == ("admin-a", "admin"):
                if "ON CONFLICT (user_id, role) DO NOTHING" not in forme:
                    return base(sql, params)   # absorbé en silence : admin-a reste sans rôle
                raise RuntimeError("UniqueViolation user_roles_un_seul_admin")
            return base(sql, params)

        conn.execute = avec_un_admin_existant
        with self.assertRaises(RuntimeError):
            jeu.poser_utilisateurs(conn)
        self.assertEqual(conn.instructions[-1], "ROLLBACK")

    def test_aucun_autre_role_aucun_ddl_aucun_autre_schema(self):
        for sql in self.poser().instructions:
            if "ROLE" in sql:
                self.assertEqual(sql, "SET LOCAL ROLE pmzilla_mothra")
            self.assertNotRegex(sql, r"^(CREATE|ALTER|DROP|GRANT|REVOKE|DELETE|UPDATE)\b")
            self.assertNotRegex(sql, r"\b(flow|quality|cases|knowledge|public)\.")

    def test_connexion_en_autocommit_ou_en_transaction_refusee_avant_toute_instruction(self):
        conn = ConnexionAvecParametres(autocommit=True)
        with self.assertRaises(jeu.RefusJeu):
            jeu.poser_utilisateurs(conn)
        self.assertEqual(conn.instructions, [])
        conn = ConnexionAvecParametres()
        conn.info = type("Info", (), {"transaction_status": 2})()
        with self.assertRaises(jeu.RefusJeu):
            jeu.poser_utilisateurs(conn)
        self.assertEqual(conn.instructions, [])

    def test_un_role_non_pris_annule_la_transaction_sans_insertion(self):
        conn = ConnexionAvecParametres()
        base = conn.execute

        def refuse(sql, params=None):
            if sql.startswith("SET LOCAL ROLE"):
                base(sql, params)
                raise RuntimeError("role refusé")
            return base(sql, params)

        conn.execute = refuse
        with self.assertRaises(RuntimeError):
            jeu.poser_utilisateurs(conn)
        self.assertEqual([s for s in conn.instructions if s.startswith("INSERT")], [])
        self.assertEqual(conn.instructions[-1], "ROLLBACK")


class UtilisateursDansLeChargement(unittest.TestCase):
    ENV = {"DBTEST_PORT": "55432", "PMZILLA_LAB_DB_PORT": "55432", "PMZILLA_LAB_DB_PASSWORD": "x"}

    def test_main_les_pose_apres_le_marqueur_sur_la_meme_connexion(self):
        conn = ConnexionAvecParametres()
        with contextlib.redirect_stdout(io.StringIO()):
            code = jeu.main([], env=self.ENV, connecter=connecteur_avec_sonde(conn, []))
        self.assertEqual(code, 0)
        instructions = conn.instructions
        marqueur = next(i for i, s in enumerate(instructions) if s.startswith("CREATE OR REPLACE FUNCTION"))
        utilisateurs = [i for i, s in enumerate(instructions) if s.startswith("INSERT INTO mothra.users")]
        self.assertEqual(len(utilisateurs), len(jeu.UTILISATEURS_SYNTHETIQUES))
        self.assertGreater(min(utilisateurs), marqueur)
        # entre le marqueur et la première insertion : la validation du marqueur, puis la transaction à part des utilisateurs
        premiere = min(utilisateurs)
        self.assertEqual(instructions[premiere - 3:premiere], ["COMMIT", "BEGIN", "SET LOCAL ROLE pmzilla_mothra"])

    def test_un_chargement_refuse_ne_pose_aucun_utilisateur(self):
        conn = ConnexionAvecParametres(cles_reelles=3)
        ouvertures = []
        with contextlib.redirect_stderr(io.StringIO()):
            code = jeu.main([], env=self.ENV, connecter=connecteur_avec_sonde(conn, ouvertures))
        self.assertEqual(code, 2)
        self.assertEqual(len(ouvertures), 2)                       # la sonde de la garde est passee, le refus vient du chargement
        self.assertTrue(any("count(*)" in s for s in conn.instructions))  # la requete des cles reelles a ete posee
        self.assertEqual([s for s in conn.instructions if "mothra.users" in s], [])


if __name__ == "__main__":
    unittest.main()
