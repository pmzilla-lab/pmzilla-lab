"""
Tests de l'outil d'amorçage du premier administrateur de Mothra (tâche 10.1, décisions L9 et K4) : usage, juge d'identifiant, refus de la session sans
base jetable, écriture en une transaction, second passage refusé, panne de base sans détail, aucun identifiant dans aucune sortie.
Aucun de ces tests ne demande une base : la connexion est une fausse connexion donnée à l'outil.

    bash tests/run_all.sh mothra_accounts

Noms, listes et identifiants inventés ; aucune liste réelle n'est lue (la liste fictive est posée par PMZILLA_LAB_SENSITIVE_NAMES).
"""
from __future__ import annotations

import contextlib
import io
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "tools"))
import mothra_accounts as outil  # noqa: E402
import sensitive_names  # noqa: E402

try:
    import psycopg
    from psycopg import errors
except ImportError:             # pragma: no cover : psycopg est toujours fourni par le lanceur
    psycopg = None

LISTE = "Bluthfield\nXQ\n"
EXTRAIT = "referential_teams:\n  - name: Quillonbrook\ncatalogue_teams:\n  - name: Marmotte Atelier\n"
GENERIQUES = "Marmotte Atelier\n"

PHRASE_AMORCE = "mothra_accounts : administrateur amorcé"
PHRASE_BASE = "mothra_accounts : base indisponible"
PHRASE_IDENTIFIANT = "mothra_accounts : identifiant refusé"
PHRASE_EXISTE = "mothra_accounts : un administrateur existe déjà"
PHRASE_SESSION = "mothra_accounts : session sans base jetable"
RAPPEL = "régler MOTHRA_ADMIN_USER au lancement de Mothra"


class Resultat:
    def __init__(self, ligne):
        self.ligne = ligne

    def fetchone(self):
        return self.ligne


class FausseConnexion:
    """Enregistre les instructions ; `admin_existe` fait répondre une ligne à la recherche d'un administrateur, `erreur_a` lève à l'instruction
    dont le texte contient la chaîne donnée."""

    def __init__(self, admin_existe=False, erreur_a=None, erreur=None):
        self.admin_existe = admin_existe
        self.erreur_a = erreur_a
        self.erreur = erreur
        self.instructions: list[str] = []
        self.parametres: list[tuple] = []
        self.fermee = False

    @contextlib.contextmanager
    def transaction(self):
        self.instructions.append("BEGIN")
        try:
            yield self
        except BaseException:
            self.instructions.append("ROLLBACK")
            raise
        self.instructions.append("COMMIT")

    def execute(self, sql, params=None):
        texte = " ".join(sql.split())
        self.instructions.append(texte)
        self.parametres.append((texte, params))
        if self.erreur_a and self.erreur_a in texte:
            raise self.erreur
        if texte.startswith("SELECT"):
            return Resultat((1,) if self.admin_existe else None)
        return Resultat(None)

    def close(self):
        self.fermee = True

    def ecritures(self):
        return [p for t, p in self.parametres if t.startswith("INSERT")]


class Lancement:
    """Un appel de main avec un dossier de listes fictives, des sorties capturées et une fausse connexion."""

    def __init__(self, test: unittest.TestCase, conn=None, connecteur_en_panne=None):
        self.test = test
        self.conn = conn if conn is not None else FausseConnexion()
        self.appels: list[dict] = []
        self.connecteur_en_panne = connecteur_en_panne
        self.marque = True   # la lecture de la marque (tools/db.py, marque_jetable_lue) rend vrai ; False : la base visée n'a pas la marque
        dossier = tempfile.TemporaryDirectory()
        test.addCleanup(dossier.cleanup)
        self.dossier = Path(dossier.name)
        (self.dossier / "liste.txt").write_text(LISTE, encoding="utf-8")
        (self.dossier / sensitive_names.NOM_EXTRAIT).write_text(EXTRAIT, encoding="utf-8")
        (self.dossier / sensitive_names.NOM_GENERIQUES).write_text(GENERIQUES, encoding="utf-8")

    def connecter(self, **options):
        self.appels.append(options)
        if self.connecteur_en_panne is not None:
            raise self.connecteur_en_panne
        return self.conn

    def lancer(self, *argv, env=None):
        sortie, erreur = io.StringIO(), io.StringIO()
        variables = {"PMZILLA_LAB_SENSITIVE_NAMES": str(self.dossier / "liste.txt")}
        with mock.patch.dict(os.environ, variables), mock.patch.object(outil.db, "marque_jetable_lue", create=True, return_value=self.marque), \
                contextlib.redirect_stdout(sortie), contextlib.redirect_stderr(erreur):
            try:
                code = outil.main(list(argv), env={} if env is None else env, connecter=self.connecter)
            except SystemExit as sortie_argparse:
                code = sortie_argparse.code
        self.stdout, self.stderr = sortie.getvalue(), erreur.getvalue()
        return code


class Base(unittest.TestCase):
    def lancement(self, **options) -> Lancement:
        return Lancement(self, **options)

    def assertSansIdentifiant(self, lancement: Lancement, identifiant: str):
        self.assertNotIn(identifiant, lancement.stdout)
        self.assertNotIn(identifiant, lancement.stderr)

    def assertRienEcrit(self, lancement: Lancement):
        self.assertEqual(lancement.conn.ecritures(), [])
        self.assertNotIn("COMMIT", lancement.conn.instructions)


class Usage(Base):
    def test_sans_argument_usage_et_code_2_avant_toute_connexion(self):
        lancement = self.lancement()
        self.assertEqual(lancement.lancer(), 2)
        self.assertIn("usage", lancement.stderr.lower())
        self.assertEqual(lancement.appels, [])

    def test_aucune_autre_sous_commande_que_bootstrap_admin(self):
        for sous_commande in ("create-user", "grant", "lead-a", "list", "delete"):
            with self.subTest(sous_commande):
                lancement = self.lancement()
                self.assertEqual(lancement.lancer(sous_commande, "lead-a"), 2)
                self.assertIn("usage", lancement.stderr.lower())
                self.assertEqual(lancement.appels, [])
                self.assertNotIn(sous_commande, lancement.stderr.replace("bootstrap-admin", ""))

    def test_identifiant_manquant_option_inconnue_et_role_inconnu(self):
        for argv in (("bootstrap-admin",), ("bootstrap-admin", "admin-a", "--bogus"), ("bootstrap-admin", "admin-a", "--role", "root"),
                     ("bootstrap-admin", "admin-a", "extra-b")):
            with self.subTest(argv):
                lancement = self.lancement()
                self.assertEqual(lancement.lancer(*argv), 2)
                self.assertIn("usage", lancement.stderr.lower())
                self.assertEqual(lancement.appels, [])
                self.assertNotIn("admin-a", lancement.stderr)
                self.assertNotIn("extra-b", lancement.stderr)

    def test_le_script_lance_directement_rend_2_sans_argument(self):
        resultat = subprocess.run([sys.executable, "-I", str(RACINE / "tools" / "mothra_accounts.py")], capture_output=True, text=True,
                                  env={"PATH": os.environ.get("PATH", "")})
        self.assertEqual(resultat.returncode, 2)
        self.assertIn("usage", resultat.stderr.lower())


class JugeDIdentifiant(Base):
    def noms(self):
        return sensitive_names.load_judged_names(self.lancement_noms)

    def setUp(self):
        self.lancement_noms = self.lancement().dossier / "liste.txt"

    def verdict(self, identifiant):
        return outil.identifiant_refuse(identifiant, self.noms())

    def test_pseudonymes_acceptes(self):
        for identifiant in ("admin-a", "a", "lead_1", "0-zero", "a" * 64, "xq", "bluthfieldx", "xbluthfield", "bluthfield2", "marmotte-atelier"):
            with self.subTest(identifiant):
                self.assertFalse(self.verdict(identifiant))

    def test_hors_du_motif_de_l_identifiant(self):
        for identifiant in ("", "Admin-a", "-admin", "_admin", "a.b", "a b", "a" * 65, "é-a", "admin\n", "a/b"):
            with self.subTest(identifiant):
                self.assertTrue(self.verdict(identifiant))

    def test_forme_de_courriel_et_de_cle_de_ticket(self):
        for identifiant in ("a@b.fr", "lead@x", "proj-123", "abc_d-4", "PROJ-1", "x1-22", "team-proj-12", "proj-1a"):
            with self.subTest(identifiant):
                self.assertTrue(self.verdict(identifiant))
        for identifiant in ("lead-a1", "a-b", "admin-a", "12-34"):
            with self.subTest(identifiant):
                self.assertFalse(self.verdict(identifiant))

    def test_nom_de_la_liste_mot_entier(self):
        for identifiant in ("bluthfield", "bluthfield-admin", "admin-bluthfield", "a-bluthfield-b"):
            with self.subTest(identifiant):
                self.assertTrue(self.verdict(identifiant))

    def test_nom_distinctif_de_l_extrait_voisin(self):
        for identifiant in ("quillonbrook", "quillonbrook-lead"):
            with self.subTest(identifiant):
                self.assertTrue(self.verdict(identifiant))
        self.assertFalse(self.verdict("quillonbrook9"))

    def test_nom_generique_de_l_extrait_non_juge(self):
        self.assertFalse(self.verdict("marmotte-atelier"))
        self.assertEqual(sensitive_names.extract_names(self.lancement_noms.parent / sensitive_names.NOM_EXTRAIT), ["Quillonbrook"])

    def test_la_regle_est_celle_de_line_matches_et_patterns(self):
        noms = self.noms()
        for identifiant in ("bluthfield", "xq", "quillonbrook-a", "plain-pseudonym"):
            self.assertEqual(self.verdict(identifiant), sensitive_names.line_matches(sensitive_names.patterns(noms), identifiant)
                             or outil.identifiant_hors_forme(identifiant))


class IdentifiantRefuse(Base):
    def verifier(self, identifiant, *plus):
        lancement = self.lancement()
        self.assertEqual(lancement.lancer("bootstrap-admin", identifiant, *plus), 2)
        self.assertEqual(lancement.stderr.strip(), PHRASE_IDENTIFIANT)
        self.assertEqual(lancement.stdout, "")
        self.assertEqual(lancement.appels, [])            # avant toute connexion
        self.assertSansIdentifiant(lancement, identifiant)

    def test_par_le_motif(self):
        self.verifier("Admin-A")

    def test_par_la_forme_de_courriel_ou_de_cle(self):
        self.verifier("a@b.fr")
        self.verifier("proj-123")

    def test_par_la_liste_des_noms_et_son_extrait(self):
        self.verifier("bluthfield-admin")
        self.verifier("quillonbrook-admin")

    def test_la_session_sans_base_ne_masque_pas_le_refus_d_identifiant(self):
        lancement = self.lancement()
        self.assertEqual(lancement.lancer("bootstrap-admin", "bluthfield", env={"CLAUDECODE": "1"}), 2)

    def test_liste_des_noms_indisponible_refus_ferme(self):
        lancement = self.lancement()
        (lancement.dossier / "liste.txt").unlink()
        self.assertEqual(lancement.lancer("bootstrap-admin", "admin-a"), 2)
        self.assertEqual(lancement.stderr.strip(), PHRASE_IDENTIFIANT)
        self.assertEqual(lancement.appels, [])
        self.assertNotIn(str(lancement.dossier), lancement.stderr)


class SessionSansBaseJetable(Base):
    def test_session_sans_dbtest_port_refusee_avant_toute_connexion(self):
        lancement = self.lancement()
        self.assertEqual(lancement.lancer("bootstrap-admin", "admin-a", env={"CLAUDECODE": "1"}), 4)
        self.assertEqual(lancement.stderr.strip(), PHRASE_SESSION)
        self.assertEqual(lancement.stdout, "")
        self.assertEqual(lancement.appels, [])
        self.assertSansIdentifiant(lancement, "admin-a")

    def refuse(self, env):
        lancement = self.lancement()
        self.assertEqual(lancement.lancer("bootstrap-admin", "admin-a", env=env), 4)
        self.assertEqual(lancement.stderr.strip(), PHRASE_SESSION)
        self.assertEqual(lancement.stdout, "")
        self.assertEqual(lancement.appels, [])            # aucune connexion
        self.assertSansIdentifiant(lancement, "admin-a")

    def test_session_avec_dbtest_port_sans_port_de_connexion_refusee(self):
        self.refuse({"CLAUDECODE": "1", "DBTEST_PORT": "55432"})

    def test_session_avec_des_ports_differents_refusee(self):
        self.refuse({"CLAUDECODE": "1", "DBTEST_PORT": "55432", "PMZILLA_LAB_DB_PORT": "55433"})

    def test_session_avec_une_adresse_sur_un_autre_port_refusee(self):
        self.refuse({"CLAUDECODE": "1", "DBTEST_PORT": "55432", "PMZILLA_LAB_DB_PORT": "55432",
                     "PMZILLA_LAB_DB_URL": "postgresql://postgres@127.0.0.1:5432/pmzilla"})

    def test_session_avec_une_adresse_sans_port_refusee(self):
        self.refuse({"CLAUDECODE": "1", "DBTEST_PORT": "55432", "PMZILLA_LAB_DB_PORT": "55432",
                     "PMZILLA_LAB_DB_URL": "postgresql://postgres@127.0.0.1/pmzilla"})

    def test_session_avec_un_port_d_adresse_non_numerique_refusee(self):
        # la branche `except ValueError` de la garde (R3 de la revue) : sans elle l'outil irait jusqu'à db.connect
        self.refuse({"CLAUDECODE": "1", "DBTEST_PORT": "55432", "PMZILLA_LAB_DB_PORT": "55432",
                     "PMZILLA_LAB_DB_URL": "postgresql://postgres@127.0.0.1:abc/pmzilla"})

    def test_session_avec_le_port_standard_refusee(self):
        self.refuse({"CLAUDECODE": "1", "DBTEST_PORT": "5432", "PMZILLA_LAB_DB_PORT": "5432"})

    def test_session_avec_un_repere_mal_forme_refusee(self):
        for repere in ("1x", "055432", "+55432", " 55432", "70000"):
            self.refuse({"CLAUDECODE": "1", "DBTEST_PORT": repere, "PMZILLA_LAB_DB_PORT": repere})

    def test_session_avec_tout_concordant_poursuit(self):
        lancement = self.lancement()
        env = {"CLAUDECODE": "1", "DBTEST_PORT": "55432", "PMZILLA_LAB_DB_PORT": "55432"}
        self.assertEqual(lancement.lancer("bootstrap-admin", "admin-a", env=env), 0)
        self.assertEqual(len(lancement.appels), 1)

    def test_session_avec_une_adresse_sur_le_meme_port_poursuit(self):
        lancement = self.lancement()
        env = {"CLAUDECODE": "1", "DBTEST_PORT": "55432", "PMZILLA_LAB_DB_PORT": "55432",
               "PMZILLA_LAB_DB_URL": "postgresql://postgres@127.0.0.1:55432/pmzilla"}
        self.assertEqual(lancement.lancer("bootstrap-admin", "admin-a", env=env), 0)
        self.assertEqual(len(lancement.appels), 1)

    def test_session_sur_le_bon_port_sans_la_marque_refusee_avant_toute_ecriture(self):
        # change test-strategy-test-database-mark, scénario « Bootstrap without the mark » : code 4, rien écrit, aucune connexion de l'outil
        lancement = self.lancement()
        lancement.marque = False
        env = {"CLAUDECODE": "1", "DBTEST_PORT": "55432", "PMZILLA_LAB_DB_PORT": "55432"}
        self.assertEqual(lancement.lancer("bootstrap-admin", "admin-a", env=env), 4)
        self.assertEqual(lancement.stderr.strip(), PHRASE_SESSION)
        self.assertEqual(lancement.appels, [])
        self.assertRienEcrit(lancement)

    def test_hors_session_poursuit_sans_dbtest_port(self):
        lancement = self.lancement()
        self.assertEqual(lancement.lancer("bootstrap-admin", "admin-a", env={}), 0)


class Amorcage(Base):
    def test_connexion_sous_le_role_de_stockage_une_seule_fois(self):
        lancement = self.lancement()
        self.assertEqual(lancement.lancer("bootstrap-admin", "admin-a"), 0)
        self.assertEqual(lancement.appels, [{"role": "pmzilla_mothra"}])
        self.assertTrue(lancement.conn.fermee)

    def test_utilisateur_et_ligne_admin_en_une_transaction(self):
        lancement = self.lancement()
        self.assertEqual(lancement.lancer("bootstrap-admin", "admin-a"), 0)
        instructions = lancement.conn.instructions
        self.assertEqual(instructions[0], "BEGIN")
        self.assertEqual(instructions[-1], "COMMIT")
        self.assertEqual(instructions.count("BEGIN"), 1)
        self.assertEqual(lancement.conn.ecritures(), [("admin-a",), ("admin-a", "admin")])
        # la recherche d'un administrateur existant précède toute écriture
        self.assertTrue(instructions[1].startswith("SELECT"))
        self.assertIn("mothra.user_roles", instructions[1])
        self.assertIn("'admin'", instructions[1])

    def test_sortie_de_succes_sans_identifiant(self):
        lancement = self.lancement()
        self.assertEqual(lancement.lancer("bootstrap-admin", "admin-a"), 0)
        self.assertEqual(lancement.stdout.splitlines(), [PHRASE_AMORCE, RAPPEL])
        self.assertEqual(lancement.stderr, "")
        self.assertSansIdentifiant(lancement, "admin-a")

    def test_les_roles_donnes_s_ajoutent_une_fois_chacun(self):
        lancement = self.lancement()
        code = lancement.lancer("bootstrap-admin", "admin-a", "--role", "author", "--role", "reviewer", "--role", "author", "--role", "admin")
        self.assertEqual(code, 0)
        self.assertEqual(lancement.conn.ecritures(),
                         [("admin-a",), ("admin-a", "admin"), ("admin-a", "author"), ("admin-a", "reviewer")])

    def test_second_passage_refuse_sans_rien_changer(self):
        lancement = self.lancement(conn=FausseConnexion(admin_existe=True))
        self.assertEqual(lancement.lancer("bootstrap-admin", "admin-b"), 3)
        self.assertEqual(lancement.stderr.strip(), PHRASE_EXISTE)
        self.assertEqual(lancement.stdout, "")
        self.assertRienEcrit(lancement)
        self.assertSansIdentifiant(lancement, "admin-b")

    @unittest.skipIf(psycopg is None, "psycopg absent")
    def test_course_perdue_sur_l_index_de_l_administrateur_unique_refusee_comme_un_second_passage(self):
        conn = FausseConnexion(erreur_a="INSERT INTO mothra.user_roles", erreur=errors.UniqueViolation("duplicate key"))
        lancement = self.lancement(conn=conn)
        self.assertEqual(lancement.lancer("bootstrap-admin", "admin-b"), 3)
        self.assertEqual(lancement.stderr.strip(), PHRASE_EXISTE)
        self.assertIn("ROLLBACK", conn.instructions)
        self.assertNotIn("COMMIT", conn.instructions)

    def test_panne_de_connexion_code_1_sans_detail(self):
        panne = outil.db.ErreurBase("Connexion à la base impossible : admin-a, mot de passe secret-7")
        lancement = self.lancement(connecteur_en_panne=panne)
        self.assertEqual(lancement.lancer("bootstrap-admin", "admin-a"), 1)
        self.assertEqual(lancement.stderr.strip(), PHRASE_BASE)
        self.assertEqual(lancement.stdout, "")
        self.assertNotIn("secret-7", lancement.stderr)
        self.assertSansIdentifiant(lancement, "admin-a")

    def test_panne_en_cours_d_ecriture_code_1_sans_detail_et_rien_valide(self):
        conn = FausseConnexion(erreur_a="INSERT INTO mothra.user_roles", erreur=RuntimeError("detail admin-a secret-9"))
        lancement = self.lancement(conn=conn)
        self.assertEqual(lancement.lancer("bootstrap-admin", "admin-a"), 1)
        self.assertEqual(lancement.stderr.strip(), PHRASE_BASE)
        self.assertNotIn("COMMIT", conn.instructions)
        self.assertIn("ROLLBACK", conn.instructions)
        self.assertNotIn("secret-9", lancement.stderr + lancement.stdout)
        self.assertSansIdentifiant(lancement, "admin-a")
        self.assertTrue(conn.fermee)

    def test_aucune_sortie_ne_contient_l_identifiant(self):
        for conn in (FausseConnexion(), FausseConnexion(admin_existe=True)):
            lancement = self.lancement(conn=conn)
            lancement.lancer("bootstrap-admin", "unique-pseudo-x", "--role", "author")
            self.assertSansIdentifiant(lancement, "unique-pseudo-x")


PHRASE_DIRECTION = "mothra_accounts : Le rôle Direction ne peut pas encore être attribué : il arrivera avec les écrans de direction."


class RoleDirectionRefuse(Base):
    """Tâche 10.2 (L9, L13, R-20261115-78 K1, R-20261115-86 (c)) : `management` est le seul rôle refusé dans Hydra, avant toute connexion."""

    def test_management_refuse_code_5_avec_la_phrase_avant_toute_connexion(self):
        lancement = self.lancement()
        self.assertEqual(lancement.lancer("bootstrap-admin", "admin-a", "--role", "management"), 5)
        self.assertEqual(lancement.stderr.strip(), PHRASE_DIRECTION)
        self.assertEqual(lancement.stdout, "")
        self.assertEqual(lancement.appels, [])
        self.assertEqual(lancement.conn.instructions, [])
        self.assertSansIdentifiant(lancement, "admin-a")

    def test_management_parmi_d_autres_roles_refuse_et_rien_n_est_ecrit(self):
        lancement = self.lancement()
        self.assertEqual(lancement.lancer("bootstrap-admin", "admin-a", "--role", "author", "--role", "management", "--role", "reviewer"), 5)
        self.assertEqual(lancement.stderr.strip(), PHRASE_DIRECTION)
        self.assertEqual(lancement.appels, [])
        self.assertEqual(lancement.conn.ecritures(), [])

    def test_management_refuse_aussi_hors_session_et_en_session_sans_base_jetable(self):
        for env in ({}, {"CLAUDECODE": "1"}):
            with self.subTest(env):
                lancement = self.lancement()
                self.assertEqual(lancement.lancer("bootstrap-admin", "admin-a", "--role", "management", env=env), 5)
                self.assertEqual(lancement.stderr.strip(), PHRASE_DIRECTION)
                self.assertEqual(lancement.appels, [])

    def test_management_refuse_avant_le_juge_d_identifiant_comme_les_routes(self):
        lancement = self.lancement()
        self.assertEqual(lancement.lancer("bootstrap-admin", "bluthfield-a", "--role", "management"), 5)
        self.assertEqual(lancement.stderr.strip(), PHRASE_DIRECTION)
        self.assertSansIdentifiant(lancement, "bluthfield-a")

    def test_les_autres_roles_sont_acceptes_et_admin_n_est_tenu_qu_une_fois(self):
        for role in ("agile_lead", "author", "reviewer", "admin"):
            with self.subTest(role):
                lancement = self.lancement()
                self.assertEqual(lancement.lancer("bootstrap-admin", "admin-a", "--role", role), 0)
                self.assertEqual(lancement.stdout.splitlines(), [PHRASE_AMORCE, RAPPEL])
                roles = [p[1] for p in lancement.conn.ecritures() if len(p) == 2]
                self.assertEqual(sorted(roles), sorted({"admin", role}))
                self.assertEqual(roles.count("admin"), 1)

    def test_tous_les_roles_acceptes_ensemble(self):
        lancement = self.lancement()
        code = lancement.lancer("bootstrap-admin", "admin-a", "--role", "agile_lead", "--role", "author", "--role", "reviewer",
                                "--role", "admin")
        self.assertEqual(code, 0)
        roles = [p[1] for p in lancement.conn.ecritures() if len(p) == 2]
        self.assertEqual(roles, ["admin", "agile_lead", "author", "reviewer"])


if __name__ == "__main__":
    unittest.main()
