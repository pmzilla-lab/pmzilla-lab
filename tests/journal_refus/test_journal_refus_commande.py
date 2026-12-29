"""Journal des refus : la commande refusée en cinquième champ, masquée (change guard-r2-postures-out, design D10 ; décision de l'auteur du 21/12 08:09 ; capacité tooling-delivery-measures).

    bash tests/run_all.sh journal_refus

Format 2 : `<heure UTC>\t<garde>\t<décision>\t<cause>\t<commande>`. Sans commande donnée, la ligne reste de format 1 (quatre champs : les tests de journal_refus déjà là ne changent pas).
Le lecteur compte les deux formats et n'imprime jamais le cinquième champ. Tout se passe dans un dossier jetable : aucun test n'écrit dans le vrai dossier de données.
"""
import json
import os
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_journal_refus import Base as BaseEcrivain  # noqa: E402
from test_refus_gardes import Base as BaseLecteur  # noqa: E402
import journal_refus  # noqa: E402
import refus_gardes  # noqa: E402

T0 = datetime(2026, 11, 27, 10, 5, 3, tzinfo=timezone.utc)


class Avec(BaseEcrivain):
    def cinquieme(self, commande, garde="session"):
        self.consigner(garde, "refus", "A1", commande=commande, maintenant=T0)
        lignes = self.fichier().read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(lignes), 1, lignes)
        champs = lignes[0].split("\t")
        self.assertEqual(len(champs), 5, lignes[0])
        self.assertEqual(champs[:4], ["2026-11-27T10:05:03Z", garde, "refus", "A1"])
        return champs[4]


class Commande(Avec):
    def test_commande_bash_refusee(self):
        self.assertEqual(self.cinquieme("git push origin main"), "git push origin main")

    def test_la_garde_de_role_retiree_n_ecrit_rien(self):
        # R-20261221-20 : "role" n'est plus une garde connue, la ligne n'est pas écrite.
        self.consigner("role", "refus", "A1", commande="Write .claude/settings.json", maintenant=T0)
        self.assertFalse(self.fichier().exists())

    def test_tabulations_et_sauts_de_ligne(self):
        champ = self.cinquieme("a\tb\nc\rd")
        self.assertEqual(champ, "a b c d")

    def test_commande_longue_coupee_a_300_caracteres(self):
        commande = ("abcdefghij " * 46)[:500]
        self.assertEqual(len(commande), 500)
        champ = self.cinquieme(commande)
        self.assertEqual(len(champ), 300)
        self.assertTrue(champ.endswith("…"), champ[-5:])

    def test_une_commande_de_300_caracteres_exactement_n_est_pas_coupee(self):
        commande = ("abcdefghij " * 28)[:300]
        self.assertEqual(self.cinquieme(commande), commande)

    def test_sans_commande_la_ligne_reste_de_format_1(self):
        self.consigner("session", "refus", "A1", maintenant=T0)
        self.assertEqual(self.fichier().read_text(encoding="utf-8"), "2026-11-27T10:05:03Z\tsession\trefus\tA1\n")


class Masquage(Avec):
    def test_affectation(self):
        self.assertEqual(self.cinquieme("JIRA_TOKEN=abc123 uv run x.py"), "JIRA_TOKEN=*** uv run x.py")

    def test_option(self):
        self.assertEqual(self.cinquieme("tool --password hunter2 --verbose"), "tool --password *** --verbose")

    def test_option_avec_egal(self):
        champ = self.cinquieme("tool --api-key=zzz9 --verbose")
        self.assertNotIn("zzz9", champ)
        self.assertIn("--verbose", champ)

    def test_en_tete_bearer(self):
        champ = self.cinquieme('curl -H "Authorization: Bearer abc.def" https://example.org')
        self.assertNotIn("abc.def", champ)
        self.assertNotIn("Bearer abc.def", champ)
        self.assertIn("***", champ)
        self.assertIn("https://example.org", champ)

    def test_mot_basic(self):
        self.assertNotIn("dXNlcjpwdw", self.cinquieme("curl -H 'X: Basic dXNlcjpwdw' https://example.org"))

    def test_prefixe_connu(self):
        for mot in ("ghp_0a1b2c3d", "gho_0a1b2c3d", "ghs_0a1b2c3d", "ghu_0a1b2c3d", "github_pat_0a1b2c3d", "sk-0a1b2c3d", "xoxb-0a1b2c3d", "xoxp-0a1b2c3d", "AKIA0A1B2C3D", "ATATT0a1b2c3d"):
            with self.subTest(mot=mot):
                self.fichier().unlink() if self.fichier().exists() else None
                champ = self.cinquieme(f"echo {mot} fin")
                self.assertEqual(champ, "echo *** fin")

    def test_longue_suite_de_lettres_et_de_chiffres(self):
        suite = "a1" * 20
        self.assertEqual(len(suite), 40)
        self.assertEqual(self.cinquieme(f"echo {suite} fin"), "echo *** fin")

    def test_une_longue_suite_sans_chiffre_ou_sans_lettre_reste(self):
        for suite in ("a" * 40, "7" * 40):
            with self.subTest(suite=suite[:3]):
                self.fichier().unlink() if self.fichier().exists() else None
                self.assertEqual(self.cinquieme(f"echo {suite} fin"), f"echo {suite} fin")

    def test_une_commande_ordinaire_est_intacte(self):
        self.assertEqual(self.cinquieme("git status --short"), "git status --short")

    def test_echec_du_masquage_ecrit_trois_etoiles_et_ne_change_pas_le_verdict(self):
        # une commande dont toute lecture lève : le masquage lève, le cinquième champ vaut « *** » seul, la fonction ne lève ni n'imprime (le verdict de la garde ne change pas)
        class Explosif:
            def __str__(self):
                raise RuntimeError("boum")

            def __getattr__(self, nom):
                raise RuntimeError("boum")

            def __len__(self):
                raise RuntimeError("boum")

            def __iter__(self):
                raise RuntimeError("boum")

        self.assertEqual(self.cinquieme(Explosif()), "***")


class MasquageEtendu(Avec):
    """Revue d'Argus, B3, D-1 et D-2 : en-tête de tout schéma, clé entre guillemets, curl -u, affectation PASS, chemin personnel, noms sensibles."""

    def test_en_tete_authorization_de_tout_schema(self):
        for valeur in ("Token abc123", "Digest xyz789", "Bot t0k3n", "ApiKey k3y"):
            with self.subTest(valeur=valeur):
                self.fichier().unlink() if self.fichier().exists() else None
                champ = self.cinquieme(f'curl -H "Authorization: {valeur}" https://example.org')
                self.assertNotIn(valeur.split()[1], champ)
                self.assertIn("https://example.org", champ)

    def test_cle_json_entre_guillemets(self):
        for commande, secret in (("curl -d '{\"password\":\"hunter2\"}' https://example.org", "hunter2"),
                                 ("curl -d '{\"token\": \"zz9\"}' x", "zz9"),
                                 ("python -c \"d={'api_key': 'qq7'}\"", "qq7"),
                                 ('curl -d "{\\"password\\":\\"hunter2\\"}" x', "hunter2")):
            with self.subTest(commande=commande):
                self.fichier().unlink() if self.fichier().exists() else None
                champ = self.cinquieme(commande)
                self.assertNotIn(secret, champ)
                self.assertIn("***", champ)

    def test_curl_utilisateur_et_mot_de_passe(self):
        for commande in ("curl -u alice:s3cr3t https://example.org", "curl --user alice:s3cr3t https://example.org", "curl --user=alice:s3cr3t https://example.org", "curl -u 'alice:s3cr3t' https://example.org"):
            with self.subTest(commande=commande):
                self.fichier().unlink() if self.fichier().exists() else None
                champ = self.cinquieme(commande)
                self.assertNotIn("s3cr3t", champ)
                self.assertIn("https://example.org", champ)

    def test_une_option_u_sans_deux_points_reste(self):
        self.assertEqual(self.cinquieme("git push -u origin main"), "git push -u origin main")

    def test_toute_affectation_qui_contient_pass(self):
        for nom in ("PASS", "DB_PASS", "MYPASSPHRASE", "pass", "PW"):
            with self.subTest(nom=nom):
                self.fichier().unlink() if self.fichier().exists() else None
                self.assertEqual(self.cinquieme(f"{nom}=hunter2 run"), f"{nom}=*** run")

    def test_le_chemin_personnel_devient_tilde(self):
        champ = self.cinquieme("cat /Users/quelquun/PMZilla-Lab/x.txt")
        self.assertEqual(champ, "cat ~/PMZilla-Lab/x.txt")
        self.fichier().unlink()
        self.assertEqual(self.cinquieme("ls /home/quelquun/y"), "ls ~/y")

    def test_le_dossier_personnel_courant_devient_tilde(self):
        maison = os.path.expanduser("~")
        if len(maison) > 1:
            self.assertEqual(self.cinquieme(f"ls {maison}/z"), "ls ~/z")

    def test_un_nom_de_la_liste_des_noms_sensibles_est_masque_sans_etre_affiche(self):
        liste = self.donnees / "noms-sensibles.txt"
        liste.write_text("# essai\nZorglubTeam\n", encoding="utf-8")
        ancien = os.environ.get("PMZILLA_LAB_SENSITIVE_NAMES")
        os.environ["PMZILLA_LAB_SENSITIVE_NAMES"] = str(liste)
        self.addCleanup(lambda: os.environ.pop("PMZILLA_LAB_SENSITIVE_NAMES", None) if ancien is None else os.environ.__setitem__("PMZILLA_LAB_SENSITIVE_NAMES", ancien))
        champ = self.cinquieme("grep zorglubteam dossier")
        self.assertNotIn("orglub", champ)
        self.assertEqual(champ, "grep *** dossier")

    def _liste_des_noms(self, contenu):
        liste = self.donnees / "noms-sensibles.txt"
        if isinstance(contenu, bytes):
            liste.write_bytes(contenu)
        else:
            liste.write_text(contenu, encoding="utf-8")
        ancien = os.environ.get("PMZILLA_LAB_SENSITIVE_NAMES")
        os.environ["PMZILLA_LAB_SENSITIVE_NAMES"] = str(liste)
        self.addCleanup(lambda: os.environ.pop("PMZILLA_LAB_SENSITIVE_NAMES", None) if ancien is None else os.environ.__setitem__("PMZILLA_LAB_SENSITIVE_NAMES", ancien))

    def test_liste_des_noms_illisible_le_champ_est_trois_etoiles_seul(self):
        # revue d'Argus, N2 : D10 étape 3 ; une liste illisible n'écrit jamais la commande
        self._liste_des_noms(b"\xff\xfe\x00bad\x80")
        self.assertEqual(self.cinquieme("grep ZorglubTeam dossier"), "***")

    def test_liste_des_noms_vide_le_champ_est_trois_etoiles_seul(self):
        # revue d'Argus, N3 : une liste vide est traitée comme illisible
        self._liste_des_noms("# rien\n\n")
        self.assertEqual(self.cinquieme("grep ZorglubTeam dossier"), "***")

    def test_affectation_avec_espaces_autour_du_egal(self):
        # revue d'Argus, N1 : D10 étape 2, « NAME = value »
        for commande, secret in (("PASSWORD = hunter2 run", "hunter2"), ("export API_KEY =hunter2", "hunter2"), ("TOKEN= hunter2 run", "hunter2"), ("DB_PASS  =  'hunter2' run", "hunter2")):
            with self.subTest(commande=commande):
                self.fichier().unlink() if self.fichier().exists() else None
                champ = self.cinquieme(commande)
                self.assertNotIn(secret, champ)
                self.assertIn("***", champ)

    def test_liste_des_noms_absente_la_commande_reste_ecrite(self):
        ancien = os.environ.get("PMZILLA_LAB_SENSITIVE_NAMES")
        os.environ["PMZILLA_LAB_SENSITIVE_NAMES"] = str(self.donnees / "absente.txt")
        self.addCleanup(lambda: os.environ.pop("PMZILLA_LAB_SENSITIVE_NAMES", None) if ancien is None else os.environ.__setitem__("PMZILLA_LAB_SENSITIVE_NAMES", ancien))
        self.assertEqual(self.cinquieme("grep ZorglubTeam dossier"), "grep ZorglubTeam dossier")


class MasquageTroisiemeTour(Avec):
    """Revue d'Argus, troisième tour : N8 (option et en-tête « pass »), N5 (guillemets gardés), N11 (extrait voisin illisible)."""

    def _noms(self, contenu, extrait=None):
        liste = self.donnees / "noms-sensibles.txt"
        liste.write_text(contenu, encoding="utf-8")
        if extrait is not None:
            (self.donnees / "equipes-lisibles.yaml").write_bytes(extrait)
        ancien = os.environ.get("PMZILLA_LAB_SENSITIVE_NAMES")
        os.environ["PMZILLA_LAB_SENSITIVE_NAMES"] = str(liste)
        self.addCleanup(lambda: os.environ.pop("PMZILLA_LAB_SENSITIVE_NAMES", None) if ancien is None else os.environ.__setitem__("PMZILLA_LAB_SENSITIVE_NAMES", ancien))

    def test_n8_option_dont_le_nom_contient_pass(self):
        for commande, attendu in (("tool --pass hunter2 --verbose", "tool --pass *** --verbose"),
                                  ("tool --db-pass hunter2 --verbose", "tool --db-pass *** --verbose"),
                                  ("mysql --passphrase hunter2 x", "mysql --passphrase *** x")):
            with self.subTest(commande=commande):
                self.fichier().unlink() if self.fichier().exists() else None
                self.assertEqual(self.cinquieme(commande), attendu)

    def test_n8_en_tete_dont_le_nom_contient_pass(self):
        for commande in ('curl -H "X-Pass: hunter2" https://example.org', "curl -H 'X-Db-Pass: hunter2' https://example.org", "curl -H 'Pass: hunter2' https://example.org"):
            with self.subTest(commande=commande):
                self.fichier().unlink() if self.fichier().exists() else None
                champ = self.cinquieme(commande)
                self.assertNotIn("hunter2", champ)
                self.assertIn("***", champ)
                self.assertIn("https://example.org", champ)

    def test_n5_la_cle_citee_garde_ses_guillemets(self):
        for commande, attendu in (("curl -d '{\"password\":\"hunter2\"}' x", "curl -d '{\"password\":\"***\"}' x"),
                                  ("curl -d '{\"token\": \"zz9\"}' x", "curl -d '{\"token\": \"***\"}' x"),
                                  ("python -c \"d={'api_key': 'qq7'}\"", "python -c \"d={'api_key': '***'}\""),
                                  ('curl -d "{\\"password\\":\\"hunter2\\"}" x', 'curl -d "{\\"password\\":\\"***\\"}" x')):
            with self.subTest(commande=commande):
                self.fichier().unlink() if self.fichier().exists() else None
                self.assertEqual(self.cinquieme(commande), attendu)

    def test_n5_l_affectation_a_valeur_citee_garde_ses_guillemets(self):
        for commande, attendu in (("pw = 'hunter2' run", "pw = '***' run"), ('PASSWORD="hunter2" run', 'PASSWORD="***" run'), ("TOKEN=abc run", "TOKEN=*** run")):
            with self.subTest(commande=commande):
                self.fichier().unlink() if self.fichier().exists() else None
                self.assertEqual(self.cinquieme(commande), attendu)

    def test_n11_extrait_voisin_illisible_le_champ_est_trois_etoiles_seul(self):
        self._noms("# essai\nZorglubTeam\n", extrait=b"\xff\xfe\x00bad\x80")
        self.assertEqual(self.cinquieme("grep ZorglubTeam dossier"), "***")

    def test_n11_extrait_voisin_lisible_ne_change_rien(self):
        self._noms("# essai\nZorglubTeam\n", extrait=b"referential_teams: []\n")
        self.assertEqual(self.cinquieme("grep zorglubteam dossier"), "grep *** dossier")


class Lecteur(BaseLecteur):
    def test_les_deux_formats_sont_comptes_et_le_cinquieme_champ_n_est_jamais_imprime(self):
        self.ecrire("2026-11", ["2026-11-27T01:00:00Z\tsession\trefus\tA6-saute",
                                "2026-11-27T02:00:00Z\tsession\trefus\tA6-saute\tmotsecretdecommande suite"])
        r = refus_gardes.compter_refus(self.donnees, None)
        self.assertEqual(r["total"], 2)
        self.assertFalse(r.get("illisibles"), r)
        code, sortie, erreur = self.lancer("--json")
        self.assertEqual(code, 0, erreur)
        self.assertEqual(json.loads(sortie)["total"], 2)
        code, texte, erreur = self.lancer()
        self.assertEqual(code, 0, erreur)
        for fragment in ("motsecretdecommande", "suite"):
            self.assertNotIn(fragment, sortie + texte + erreur)

    def test_une_ligne_de_six_champs_casse_le_format(self):
        self.ecrire("2026-11", ["2026-11-27T01:00:00Z\tsession\trefus\tA6-saute\tx\ty"])
        r = refus_gardes.compter_refus(self.donnees, None)
        self.assertNotEqual(r["total"], 1)


if __name__ == "__main__":
    unittest.main()
