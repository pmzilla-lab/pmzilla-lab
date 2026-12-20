"""
Langue de l'outil d'amorçage du premier administrateur de Mothra (tâche 10.3, décisions L9 et K3 de R-20261115-78, comptes locaux de Mothra,
tranche 1) : les phrases de l'outil viennent d'un catalogue `{langue: {clé: texte}}` lu par `tools/messages.py`, l'option `--language fr|en`
(français par défaut) change les phrases seulement, jamais un code de sortie ni ce qui est écrit.

    bash tests/run_all.sh mothra_accounts

Les textes sont ceux du tableau « Codes and messages » de la conception, mot pour mot. Identifiants et listes inventés.
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import messages  # noqa: E402
import mothra_accounts_messages as catalogue  # noqa: E402
from test_bootstrap_admin import Base, FausseConnexion  # noqa: E402

FRANCAIS = {
    "bootstrapped": "mothra_accounts : administrateur amorcé",
    "reminder": "régler MOTHRA_ADMIN_USER au lancement de Mothra",
    "database_unavailable": "mothra_accounts : base indisponible",
    "identifier_refused": "mothra_accounts : identifiant refusé",
    "administrator_exists": "mothra_accounts : un administrateur existe déjà",
    "session_without_throwaway_database": "mothra_accounts : session sans base jetable",
    "role_refused_in_hydra": "mothra_accounts : Le rôle Direction ne peut pas encore être attribué : il arrivera avec les écrans de direction.",
}
ANGLAIS = {
    "bootstrapped": "mothra_accounts: administrator bootstrapped",
    "reminder": "set MOTHRA_ADMIN_USER when launching Mothra",
    "database_unavailable": "mothra_accounts: database unavailable",
    "identifier_refused": "mothra_accounts: identifier refused",
    "administrator_exists": "mothra_accounts: an administrator already exists",
    "session_without_throwaway_database": "mothra_accounts: session without throwaway database",
    "role_refused_in_hydra": "mothra_accounts: The Management role cannot be granted yet: it will come with the management screens.",
}


class Catalogue(unittest.TestCase):
    def test_check_catalogs_ne_trouve_aucun_ecart(self):
        self.assertEqual(messages.check_catalogs(catalogue.CATALOGS), [])

    def test_le_catalogue_a_les_deux_langues_et_les_sept_cles(self):
        self.assertEqual(sorted(catalogue.CATALOGS), ["en", "fr"])
        self.assertEqual(set(catalogue.CATALOGS["fr"]), set(FRANCAIS))
        self.assertEqual(set(catalogue.CATALOGS["en"]), set(ANGLAIS))

    def test_les_textes_sont_ceux_de_la_conception(self):
        self.assertEqual(catalogue.CATALOGS["fr"], FRANCAIS)
        self.assertEqual(catalogue.CATALOGS["en"], ANGLAIS)

    def test_aucune_cle_n_est_dans_une_seule_langue(self):
        self.assertEqual(set(catalogue.CATALOGS["fr"]), set(catalogue.CATALOGS["en"]))


class ParLangue(Base):
    """Chaque phrase de l'outil dans sa version anglaise avec `--language en`, avec le même code de sortie que le français."""

    def cas(self):
        """(nom, arguments, code, phrase sur la sortie d'erreur (clé) ou sur la sortie standard (clés), conn, panne, env)."""
        return [
            ("amorçage", ("bootstrap-admin", "admin-a"), 0, ["bootstrapped", "reminder"], None, None, None, True),
            ("base indisponible", ("bootstrap-admin", "admin-a"), 1, ["database_unavailable"], None, RuntimeError("detail"), None, False),
            ("identifiant refusé", ("bootstrap-admin", "bluthfield-a"), 2, ["identifier_refused"], None, None, None, False),
            ("second administrateur", ("bootstrap-admin", "admin-b"), 3, ["administrator_exists"], FausseConnexion(admin_existe=True), None, None, False),
            ("session sans base jetable", ("bootstrap-admin", "admin-a"), 4, ["session_without_throwaway_database"], None, None, {"CLAUDECODE": "1"}, False),
            ("rôle Direction", ("bootstrap-admin", "admin-a", "--role", "management"), 5, ["role_refused_in_hydra"], None, None, None, False),
        ]

    def test_chaque_phrase_en_anglais_avec_le_meme_code(self):
        for nom, argv, code, cles, conn, panne, env, sur_stdout in self.cas():
            with self.subTest(nom):
                conn = FausseConnexion(admin_existe=conn.admin_existe) if conn is not None else None
                lancement = self.lancement(conn=conn, connecteur_en_panne=panne)
                self.assertEqual(lancement.lancer(*argv, "--language", "en", env=env), code)
                sortie = lancement.stdout if sur_stdout else lancement.stderr
                self.assertEqual(sortie.splitlines(), [ANGLAIS[cle] for cle in cles])
                self.assertEqual(lancement.stderr if sur_stdout else lancement.stdout, "")

    def test_le_francais_sans_l_option_et_avec_fr_est_inchange(self):
        for option in ((), ("--language", "fr")):
            for nom, argv, code, cles, conn, panne, env, sur_stdout in self.cas():
                with self.subTest(nom=nom, option=option):
                    conn = FausseConnexion(admin_existe=conn.admin_existe) if conn is not None else None
                    lancement = self.lancement(conn=conn, connecteur_en_panne=panne)
                    self.assertEqual(lancement.lancer(*argv, *option, env=env), code)
                    sortie = lancement.stdout if sur_stdout else lancement.stderr
                    self.assertEqual(sortie.splitlines(), [FRANCAIS[cle] for cle in cles])

    def test_l_option_se_place_avant_ou_apres_la_sous_commande(self):
        avant = self.lancement()
        self.assertEqual(avant.lancer("--language", "en", "bootstrap-admin", "admin-a"), 0)
        apres = self.lancement()
        self.assertEqual(apres.lancer("bootstrap-admin", "admin-a", "--language", "en"), 0)
        self.assertEqual(avant.stdout, apres.stdout)
        self.assertEqual(avant.stdout.splitlines(), [ANGLAIS["bootstrapped"], ANGLAIS["reminder"]])

    def test_l_option_ne_change_ni_les_ecritures_ni_l_absence_d_identifiant(self):
        francais, anglais = self.lancement(), self.lancement()
        self.assertEqual(francais.lancer("bootstrap-admin", "unique-pseudo-x", "--role", "author"), 0)
        self.assertEqual(anglais.lancer("bootstrap-admin", "unique-pseudo-x", "--role", "author", "--language", "en"), 0)
        self.assertEqual(francais.conn.ecritures(), anglais.conn.ecritures())
        self.assertEqual(francais.conn.instructions, anglais.conn.instructions)
        self.assertSansIdentifiant(anglais, "unique-pseudo-x")

    def test_une_langue_inconnue_est_une_erreur_d_usage_sans_connexion(self):
        lancement = self.lancement()
        self.assertEqual(lancement.lancer("bootstrap-admin", "admin-a", "--language", "de"), 2)
        self.assertIn("usage", lancement.stderr.lower())
        self.assertEqual(lancement.appels, [])
        self.assertNotIn("admin-a", lancement.stderr)


if __name__ == "__main__":
    unittest.main()
