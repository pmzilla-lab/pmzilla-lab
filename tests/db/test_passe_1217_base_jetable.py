"""
Passe du 17/12, constats S5 et S6 d'Argus (brouillons/revues/passe-1217/argus-securite.md) sur la règle unique tools/db.py (base_jetable_refusee).

  S5 : la règle refuse aussi `host` et `hostaddr` dans la requête de l'adresse (le lanceur les refusait déjà ; la règle unique doit être la plus stricte).
  S6 : la base de test est reconnue par une marque lue DANS la base jetable, pas par le seul port : une base sur le bon port sans la marque
       (la copie de répétition, sur un port de la boucle locale, jamais 5432) est refusée ; une base illisible est refusée.

    python3 -m unittest discover -s tests/db -v

Aucune connexion réelle : `db.connect` est remplacé par une doublure (la base réelle et la copie de répétition ne sont jamais jointes).

Change test-strategy-test-database-mark (design D1, D2 ; hypothèse H-P1 fermée) : la marque est le réglage de base `pmzilla_lab.base_jetable = 'oui'`, lu dans le catalogue par une
transaction en lecture seule, avec le rôle de l'appelant et le mot de passe de ce rôle pris dans l'environnement seul (jamais le Trousseau). Cas ajoutés : marque présente (acceptée),
marque d'une autre valeur, échec de connexion, aucun mot de passe, port refusé avant toute connexion, lecture seule, rôle de l'appelant. La doublure de la base juge la requête
envoyée : elle ne rend la ligne que si la requête cherche exactement `pmzilla_lab.base_jetable=oui` dans pg_db_role_setting. Rouges avant le code : tout cas qui attend une connexion
(la règle actuelle juge le port seul).
"""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "tools"))
import db  # noqa: E402

PORT = "55432"
BON = {"DBTEST_PORT": PORT, "PMZILLA_LAB_DB_PORT": PORT}
FAUX_MOT_DE_PASSE = "faux-mot-" + "de-passe"   # fabriqué à l'exécution : aucun littéral pour la garde des secrets


def url(requete=""):
    return f"postgresql://postgres@127.0.0.1:{PORT}/pmzilla" + (f"?{requete}" if requete else "")


class DoubleurBaseSansMarque:
    """Double de db.connect : une base joignable sur le bon port qui ne contient aucune marque (toute lecture rend rien)."""

    def __init__(self, leve=None):
        self.appels = []
        self.leve = leve

    def __call__(self, *args, **kwargs):
        self.appels.append((args, kwargs))
        if self.leve:
            raise self.leve
        connexion = mock.MagicMock()
        curseur = connexion.execute.return_value
        curseur.fetchone.return_value = None
        curseur.fetchall.return_value = []
        curseur.__iter__.return_value = iter(())
        connexion.cursor.return_value.__enter__.return_value.fetchone.return_value = None
        connexion.cursor.return_value.__enter__.return_value.fetchall.return_value = []
        connexion.__enter__.return_value = connexion
        return connexion


class DoubleurBaseAvecCatalogue:
    """Double de db.connect : une base dont le catalogue porte `reglage` (liste de réglages de base, forme `nom=valeur`) ; la requête de la marque ne rend une ligne que si elle
    cherche exactement le réglage `pmzilla_lab.base_jetable=oui` et que le catalogue le porte. Note chaque connexion (arguments), chaque instruction et la lecture seule."""

    def __init__(self, reglage=("pmzilla_lab.base_jetable=oui",), leve=None):
        self.reglage = tuple(reglage)
        self.leve = leve
        self.appels = []
        self.instructions = []
        self.lecture_seule = False

    def __call__(self, *args, **kwargs):
        self.appels.append((args, kwargs))
        if self.leve:
            raise self.leve
        double = self

        class Curseur:
            def __init__(self, ligne):
                self.ligne = ligne

            def fetchone(self):
                return self.ligne

            def fetchall(self):
                return [self.ligne] if self.ligne else []

            def __iter__(self):
                return iter(self.fetchall())

        class Connexion:
            def __getattr__(self, nom):
                raise AttributeError(nom)

            @property
            def read_only(self):
                return double.lecture_seule

            @read_only.setter
            def read_only(self, valeur):
                double.lecture_seule = bool(valeur)

            def execute(self, sql, params=None):
                texte = " ".join(str(sql).split())
                double.instructions.append(texte)
                if "READ ONLY" in texte.upper():
                    double.lecture_seule = True
                    return Curseur(None)
                cherche = "pmzilla_lab.base_jetable=oui" in texte and "pg_db_role_setting" in texte
                return Curseur((1,) if cherche and "pmzilla_lab.base_jetable=oui" in double.reglage else None)

            def cursor(self):
                connexion = self

                class Gestionnaire:
                    def __enter__(self):
                        return connexion

                    def __exit__(self, *exc):
                        return False

                return Gestionnaire()

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

            def close(self):
                pass

            def commit(self):
                pass

            def rollback(self):
                pass

        return Connexion()

    def requetes_du_catalogue(self):
        return [i for i in self.instructions if "READ ONLY" not in i.upper() and i.upper() not in ("BEGIN", "COMMIT", "ROLLBACK")]


class S5HostEtHostaddrRefuses(unittest.TestCase):
    def test_host_et_hostaddr_dans_la_requete_sont_refuses(self):
        for requete in ("host=/chemin/socket", "host=127.0.0.1", "hostaddr=127.0.0.1", "HOST=/chemin/socket", "sslmode=disable&hostaddr=127.0.0.1"):
            with self.subTest(requete=requete), mock.patch.object(db, "connect", DoubleurBaseSansMarque()):
                self.assertTrue(db.base_jetable_refusee(dict(BON, PMZILLA_LAB_DB_URL=url(requete))), "S5 : host et hostaddr refusés par la règle unique")

    def test_la_regle_et_le_lanceur_disent_la_meme_chose_pour_l_adresse_du_constat(self):
        # le scénario du constat : refusée par le lanceur, acceptée par masked-cell-keys avant correction
        env = dict(BON, PMZILLA_LAB_DB_URL=url("host=/chemin/socket"))
        with mock.patch.object(db, "connect", DoubleurBaseSansMarque()):
            self.assertTrue(db.base_jetable_refusee(env))


class S6MarqueLueDansLaBase(unittest.TestCase):
    def setUp(self):
        self.env = dict(BON, PMZILLA_LAB_DB_PASSWORD=FAUX_MOT_DE_PASSE, PMZILLA_LAB_DB_URL=url())

    def test_une_base_sur_le_bon_port_sans_la_marque_est_refusee(self):
        faux = DoubleurBaseSansMarque()
        with mock.patch.object(db, "connect", faux):
            self.assertTrue(db.base_jetable_refusee(self.env), "S6 : le bon port ne suffit plus, la copie de répétition y serait acceptée")

    def test_sans_adresse_posee_la_base_sans_marque_est_refusee(self):
        env = {k: v for k, v in self.env.items() if k != "PMZILLA_LAB_DB_URL"}
        with mock.patch.object(db, "connect", DoubleurBaseSansMarque()):
            self.assertTrue(db.base_jetable_refusee(env))

    def test_la_marque_est_lue_dans_la_base_donc_une_connexion_est_tentee(self):
        faux = DoubleurBaseSansMarque()
        with mock.patch.object(db, "connect", faux):
            db.base_jetable_refusee(self.env)
        self.assertGreaterEqual(len(faux.appels), 1, "S6 : la marque se lit dans la base jetable, au moins une connexion")

    def test_une_base_illisible_est_refusee(self):
        with mock.patch.object(db, "connect", DoubleurBaseSansMarque(leve=db.ErreurBase("injoignable"))):
            self.assertTrue(db.base_jetable_refusee(self.env), "toute erreur ferme")

    def test_aucune_connexion_quand_le_repere_ou_le_port_sont_deja_refuses(self):
        for env in ({"DBTEST_PORT": "5432", "PMZILLA_LAB_DB_PORT": "5432"}, {"DBTEST_PORT": PORT, "PMZILLA_LAB_DB_PORT": "55433"}, {}):
            faux = DoubleurBaseSansMarque()
            with self.subTest(env=env), mock.patch.object(db, "connect", faux):
                self.assertTrue(db.base_jetable_refusee(env))
                self.assertEqual(faux.appels, [], "un refus par le port se fait avant toute connexion")


class S6MarquePresenteAcceptee(unittest.TestCase):
    """Scénarios « Mark present », « Mark of another value », « Connection failure », « No password in the environment », « Port refused first », « Read only » (spec
    test-strategy-test-database-mark) ; la marque est un réglage de base lu dans le catalogue (design D1, D2)."""

    def setUp(self):
        self.env = dict(BON, PMZILLA_LAB_DB_PASSWORD=FAUX_MOT_DE_PASSE)

    def test_marque_presente_la_base_est_acceptee_avec_une_seule_connexion(self):
        faux = DoubleurBaseAvecCatalogue()
        with mock.patch.object(db, "connect", faux):
            self.assertFalse(db.base_jetable_refusee(self.env), "H-P1 : la marque présente, le port bon : la base est acceptée")
        self.assertEqual(len(faux.appels), 1, "exactement une connexion")

    def test_marque_presente_avec_une_adresse_propre_est_acceptee(self):
        faux = DoubleurBaseAvecCatalogue()
        with mock.patch.object(db, "connect", faux):
            self.assertFalse(db.base_jetable_refusee(dict(self.env, PMZILLA_LAB_DB_URL=url())))

    def test_marque_d_une_autre_valeur_est_refusee(self):
        faux = DoubleurBaseAvecCatalogue(reglage=("pmzilla_lab.base_jetable=non",))
        with mock.patch.object(db, "connect", faux):
            self.assertTrue(db.base_jetable_refusee(self.env))
        self.assertEqual(len(faux.appels), 1, "la lecture a eu lieu : le refus vient de la valeur, pas d'un défaut de lecture")

    def test_base_sans_aucun_reglage_est_refusee_apres_lecture(self):
        faux = DoubleurBaseAvecCatalogue(reglage=())
        with mock.patch.object(db, "connect", faux):
            self.assertTrue(db.base_jetable_refusee(self.env))
        self.assertEqual(len(faux.appels), 1)

    def test_echec_de_connexion_est_refuse_apres_une_tentative(self):
        faux = DoubleurBaseAvecCatalogue(leve=db.ErreurBase("injoignable"))
        with mock.patch.object(db, "connect", faux):
            self.assertTrue(db.base_jetable_refusee(self.env))
        self.assertEqual(len(faux.appels), 1)

    def test_aucun_mot_de_passe_dans_l_environnement_refuse_sans_connexion_ni_trousseau(self):
        with tempfile.TemporaryDirectory() as dossier:
            trace = Path(dossier) / "appels"
            faux_securite = Path(dossier) / "security"
            faux_securite.write_text(f"#!/bin/sh\necho appele >> '{trace}'\nexit 0\n", encoding="utf-8")
            faux_securite.chmod(0o755)
            env = dict(BON, PMZILLA_LAB_DB_SECURITY_BIN=str(faux_securite))
            faux = DoubleurBaseAvecCatalogue()
            with mock.patch.object(db, "connect", faux):
                self.assertTrue(db.base_jetable_refusee(env))
            self.assertEqual(faux.appels, [], "aucune connexion sans mot de passe")
            self.assertFalse(trace.exists(), "le Trousseau n'est jamais lu par la règle")

    def test_port_refuse_d_abord_aucune_connexion_meme_avec_la_marque(self):
        for env in (dict(self.env, DBTEST_PORT="5432", PMZILLA_LAB_DB_PORT="5432"), dict(self.env, PMZILLA_LAB_DB_PORT="55433"), {"PMZILLA_LAB_DB_PASSWORD": FAUX_MOT_DE_PASSE}):
            faux = DoubleurBaseAvecCatalogue()
            with self.subTest(env=sorted(env)), mock.patch.object(db, "connect", faux):
                self.assertTrue(db.base_jetable_refusee(env))
                self.assertEqual(faux.appels, [])

    def test_adresse_refusee_d_abord_aucune_connexion(self):
        for requete in ("host=127.0.0.1", "hostaddr=127.0.0.1", "port=5432"):
            faux = DoubleurBaseAvecCatalogue()
            with self.subTest(requete=requete), mock.patch.object(db, "connect", faux):
                self.assertTrue(db.base_jetable_refusee(dict(self.env, PMZILLA_LAB_DB_URL=url(requete))))
                self.assertEqual(faux.appels, [], "S5 puis S6 : un refus par l'adresse se fait avant toute connexion")

    def test_lecture_seule_et_une_seule_requete_du_catalogue(self):
        faux = DoubleurBaseAvecCatalogue()
        with mock.patch.object(db, "connect", faux):
            db.base_jetable_refusee(self.env)
        self.assertTrue(faux.lecture_seule, "transaction en lecture seule")
        self.assertEqual(len(faux.requetes_du_catalogue()), 1, faux.instructions)
        requete = faux.requetes_du_catalogue()[0]
        self.assertIn("pg_db_role_setting", requete)
        self.assertIn("pmzilla_lab.base_jetable=oui", requete)
        self.assertNotRegex(requete.upper(), r"\b(INSERT|UPDATE|DELETE|ALTER|CREATE|DROP|SET\s+pmzilla)\b")

    def test_le_role_de_l_appelant_donne_le_mot_de_passe_et_le_role_de_connexion(self):
        faux = DoubleurBaseAvecCatalogue()
        env = dict(BON, PMZILLA_LAB_DB_PASSWORD_VIEWS=FAUX_MOT_DE_PASSE)    # le mot de passe du rôle seul : pas celui du superutilisateur
        with mock.patch.object(db, "connect", faux):
            self.assertFalse(db.base_jetable_refusee(env, role="views"))
        (args, kwargs), = faux.appels
        self.assertEqual(kwargs.get("role"), "views")
        self.assertEqual(kwargs.get("password"), FAUX_MOT_DE_PASSE)

    def test_le_mot_de_passe_du_superutilisateur_ne_sert_pas_a_un_autre_role(self):
        faux = DoubleurBaseAvecCatalogue()
        with mock.patch.object(db, "connect", faux):
            self.assertTrue(db.base_jetable_refusee(self.env, role="views"), "seul le mot de passe du rôle de l'appelant compte")
        self.assertEqual(faux.appels, [])


if __name__ == "__main__":
    unittest.main()
