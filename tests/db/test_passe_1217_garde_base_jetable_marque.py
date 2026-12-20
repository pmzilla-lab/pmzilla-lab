"""
Passe du 17/12, decision Q10 (R-20261217-77) : la garde des tests avec base, tests/db/garde_base_jetable.py (base_jetable_disponible), reconnait la base de test
par la marque lue dans la base jetable (pmzilla_lab.base_jetable = 'oui'), comme la regle unique de tools/db.py (S6 : marque_jetable_lue, base_jetable_refusee), et plus
par ses ports seuls.

    python3 -m unittest discover -s tests/db -v

Aucune connexion reelle : la connexion est une doublure (db.connect et le parametre connecter de la garde recoivent la meme), le Trousseau est interdit
(db.mot_de_passe_trousseau, db.lire_mot_de_passe et subprocess.run font echouer le test s'ils sont appeles). La copie de repetition (bash tools/db_rehearsal.sh up) publie son port sur
127.0.0.1, choisi par Docker (plage ephemere) ou donne par --port : le meme port est pose dans DBTEST_PORT et PMZILLA_LAB_DB_PORT ci-dessous, sans marque. Elle n'est jamais lancee ni jointe.
"""
import sys
import unittest
from pathlib import Path
from unittest import mock

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import db  # noqa: E402
import garde_base_jetable as garde  # noqa: E402
from test_passe_1217_base_jetable import DoubleurBaseAvecCatalogue, DoubleurBaseSansMarque  # noqa: E402

FAUX_MOT_DE_PASSE = "faux-mot-" + "de-passe"   # fabrique a l'execution : aucun litteral pour la garde des secrets
PORT_REPETITION = "49153"                        # port de la copie de repetition (publication Docker ephemere, boucle locale)
PORT_TEST = "55432"                              # port d'une base de test


def environnement(port, **en_plus):
    return dict({"DBTEST_PORT": port, "PMZILLA_LAB_DB_PORT": port, "PMZILLA_LAB_DB_PASSWORD": FAUX_MOT_DE_PASSE}, **en_plus)


def interdit(*args, **kwargs):
    raise AssertionError("le Trousseau (ou une commande externe) a ete interroge : la marque se lit avec le mot de passe de l'environnement seul")


class GardeMarqueLue(unittest.TestCase):
    def setUp(self):
        for nom, remplace in (("psycopg", object()), ("mot_de_passe_trousseau", interdit), ("lire_mot_de_passe", interdit)):
            patch = mock.patch.object(db, nom, remplace)
            patch.start()
            self.addCleanup(patch.stop)
        patch = mock.patch("subprocess.run", interdit)
        patch.start()
        self.addCleanup(patch.stop)

    def juge(self, env, double):
        with mock.patch.object(db, "connect", double):
            return garde.base_jetable_disponible(env, double)

    def test_les_ports_de_la_copie_de_repetition_sans_marque_sont_refuses(self):
        double = DoubleurBaseSansMarque()
        self.assertFalse(self.juge(environnement(PORT_REPETITION), double), "Q10 : le bon port ne suffit plus, la copie de repetition y serait acceptee")

    def test_les_ports_de_la_copie_de_repetition_avec_adresse_sans_marque_sont_refuses(self):
        double = DoubleurBaseSansMarque()
        env = environnement(PORT_REPETITION, PMZILLA_LAB_DB_URL=f"postgresql://postgres@127.0.0.1:{PORT_REPETITION}/pmzilla")
        self.assertFalse(self.juge(env, double))

    def test_un_port_de_test_sans_marque_est_refuse(self):
        self.assertFalse(self.juge(environnement(PORT_TEST), DoubleurBaseSansMarque()))

    def test_une_marque_d_une_autre_valeur_est_refusee(self):
        self.assertFalse(self.juge(environnement(PORT_TEST), DoubleurBaseAvecCatalogue(reglage=("pmzilla_lab.base_jetable=non",))))

    def test_une_base_sans_aucun_reglage_est_refusee(self):
        self.assertFalse(self.juge(environnement(PORT_TEST), DoubleurBaseAvecCatalogue(reglage=())))

    def test_la_marque_presente_est_acceptee(self):
        self.assertTrue(self.juge(environnement(PORT_TEST), DoubleurBaseAvecCatalogue()))

    def test_la_marque_presente_est_lue_dans_la_base_donc_la_garde_cherche_la_marque(self):
        double = DoubleurBaseAvecCatalogue()
        self.juge(environnement(PORT_TEST), double)
        self.assertTrue(any("pg_db_role_setting" in i for i in double.instructions), "Q10 : la garde lit la marque dans le catalogue de la base")

    def test_la_lecture_de_la_marque_est_en_lecture_seule(self):
        double = DoubleurBaseAvecCatalogue()
        self.juge(environnement(PORT_TEST), double)
        self.assertTrue(double.lecture_seule, "la marque se lit dans une transaction en lecture seule")

    def test_une_base_illisible_est_refusee(self):
        self.assertFalse(self.juge(environnement(PORT_TEST), DoubleurBaseAvecCatalogue(leve=db.ErreurBase("injoignable"))))

    def test_une_base_illisible_a_la_lecture_de_la_marque_est_refusee(self):
        class IllisibleALaLecture(DoubleurBaseAvecCatalogue):
            def __call__(self, *a, **k):
                connexion = super().__call__(*a, **k)
                connexion.execute = mock.Mock(side_effect=db.ErreurBase("lecture impossible"))
                return connexion
        self.assertFalse(self.juge(environnement(PORT_TEST), IllisibleALaLecture()))

    def test_sans_mot_de_passe_aucune_lecture_et_refus(self):
        double = DoubleurBaseAvecCatalogue()
        env = {"DBTEST_PORT": PORT_TEST, "PMZILLA_LAB_DB_PORT": PORT_TEST}
        self.assertFalse(self.juge(env, double))
        self.assertEqual(double.appels, [], "aucun mot de passe : aucune connexion")

    def test_aucune_lecture_du_trousseau_marque_presente(self):
        self.assertTrue(self.juge(environnement(PORT_TEST), DoubleurBaseAvecCatalogue()))   # interdit() leve si le Trousseau est touche

    def test_aucune_connexion_quand_le_port_est_deja_refuse(self):
        for env in (environnement("5432"), dict(environnement(PORT_TEST), PMZILLA_LAB_DB_PORT="55433"), {}):
            double = DoubleurBaseAvecCatalogue()
            with self.subTest(env=env):
                self.assertFalse(self.juge(env, double))
                self.assertEqual(double.appels, [])


if __name__ == "__main__":
    unittest.main()
