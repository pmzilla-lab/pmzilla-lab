"""
test-strategy-push-inherited-red, tâche 1.1 et 1.2 (design D1 à D4 ; R-20261216-52 (1)) : le lancement `--avant-poussee` relance ses suites de produit rouges sur l'arbre de la base (le commit de main d'où part la plage),
classe un rouge « hérité » seulement pour le même test avec le même genre d'échec (`echec` ou `erreur`), jamais pour une erreur de collecte, un délai de suite ou une garde des données réelles, et écrit dans le relevé la clé
`heritees` et le verdict `herite` (code de sortie 0, la ligne nomme les rouges hérités).

    python3 -m unittest discover -s tests/run_all -v

Fausse racine jetable de aide_avant_poussee.py (dépôt Git, lanceur copié, aucune vraie suite, aucune vraie base, aucun conteneur). Chaque suite jetable nomme son lancement dans un journal propre à ce fichier :
`lancee <suite> <branche|base> <dossier>`, le lieu étant lu sur le dossier du fichier de test (sous la fausse racine : branche ; ailleurs : l'arbre de la base, un dépôt Git jetable cloné à objets partagés puis extrait sur le commit de la base).
Interfaces laissées à Amelia, dites ici : la clé `heritees` = [{"suite", "tests": [{"test", "genre"}]}] (le nom du test contient « test_a » ; genre echec|erreur) ; `format` du relevé herite = 2 ;
lignes `run_all : rouges vérifiés sur main (<base court>) : <h> hérités, <n> nouveaux`, `run_all : relance impossible, plafond atteint`, `run_all : relevé avant poussée écrit pour l'arbre <court> (hérité de main : <n> suites rouges)`.
Le dossier jetable de la relance est sous le dossier de données du compte (ou sous TMPDIR) : après le lancement, ni l'un ni l'autre n'en garde rien.

Amendement après la revue d'Argus (tâche 1.5, F1 et F2 ; design D1, D2, D8) : la base est un dépôt Git jetable (`git clone --shared --no-checkout`, puis `checkout --detach`), un rouge n'est hérité qu'à même test, même genre ET même message
(racine remplacée par `<racine>`), et `RUN_ALL_ECHECS_FICHIER` n'atteint jamais les suites ni les lanceurs qu'elles démarrent.
"""
import os
import re
import time
import unittest

from aide_avant_poussee import DepotFaux, PRODUIT, selecteur, suite_tracee

LIGNE_VERIFIES = r"run_all : rouges vérifiés sur main \(([0-9a-f]{7,40})\) : (\d+) hérités, (\d+) nouveaux"
LIGNE_IMPOSSIBLE = "run_all : relance impossible, plafond atteint"
LIGNE_HERITE = r"run_all : relevé avant poussée écrit pour l'arbre ([0-9a-f]{7,40}) \(hérité de main : (\d+) suites rouges\)"
LIGNE_ROUGE = r"run_all : relevé avant poussée écrit pour l'arbre ([0-9a-f]{7,40}) \(rouge\)"
CORPS = {"ok": "pass", "echec": "self.assertEqual(1, 2)", "erreur": "raise RuntimeError('boom')",
         "echec_1_0": "self.assertEqual(1, 0)", "echec_128_0": "self.assertEqual(128, 0)"}   # deux échecs de même genre, de messages différents


def suite_libre(journal, racine, nom, tests):
    """Une suite Python jetable dont chaque test (nom -> code) est écrit tel quel. Dans le code : LIEU ('branche' | 'base'), ICI, RACINE_SUITE (la racine de l'arbre qui la lance), `noter(suffixe, texte)`
    (une ligne dans le journal `<journal>.<suffixe>`, hors du journal des lancements). Le lancement est noté comme dans suite_nommee."""
    texte = ("import os, subprocess, tempfile, time, unittest\n"
             f"JOURNAL = {str(journal)!r}\nRACINE = {os.path.realpath(racine)!r}\n"
             "ICI = os.path.dirname(os.path.realpath(__file__))\n"
             "RACINE_SUITE = os.path.dirname(os.path.dirname(ICI))\n"
             "LIEU = 'branche' if ICI.startswith(RACINE + os.sep) else 'base'\n"
             f"open(JOURNAL, 'a').write('lancee {nom} ' + LIEU + ' ' + ICI + '\\n')\n"
             "def noter(suffixe, texte):\n"
             "    open(JOURNAL + '.' + suffixe, 'a').write(texte + '\\n')\n"
             "class T(unittest.TestCase):\n")
    for test, code in tests.items():
        texte += f"    def {test}(self):\n" + "".join(f"        {ligne}\n" for ligne in code.splitlines())
    return texte


def suite_nommee(journal, racine, nom, tests, pause_branche=0.0, pause_base=0.0, erreur_import=False):
    """Une suite Python jetable : ses tests (nom -> ok|echec|erreur), le lieu du lancement noté dans le journal, une pause par lieu, ou une erreur d'import (erreur de collecte)."""
    texte = ("import os, time, unittest\n"
             f"JOURNAL = {str(journal)!r}\nRACINE = {os.path.realpath(racine)!r}\n"
             "ICI = os.path.dirname(os.path.realpath(__file__))\n"
             "LIEU = 'branche' if ICI.startswith(RACINE + os.sep) else 'base'\n"
             f"open(JOURNAL, 'a').write('lancee {nom} ' + LIEU + ' ' + ICI + '\\n')\n")
    if erreur_import:
        texte += "raise ImportError('module introuvable')\n"
    texte += ("class T(unittest.TestCase):\n"
              "    def setUp(self):\n"
              f"        time.sleep({pause_branche} if LIEU == 'branche' else {pause_base})\n"
              f"        open(JOURNAL, 'a').write('atteinte {nom} ' + LIEU + ' ' + ICI + '\\n')\n")
    for test, genre in tests.items():
        texte += f"    def {test}(self):\n        {CORPS[genre]}\n"
    return texte


class Herite(DepotFaux):
    def setUp(self):
        super().setUp()
        self.lancements = self.base / "lancements.log"
        self.tmp = self.base / "tmp"
        self.tmp.mkdir()

    def suite(self, nom, tests, **options):
        return suite_nommee(self.lancements, self.racine, nom, tests, **options)

    def suite_libre(self, nom, tests):
        return suite_libre(self.lancements, self.racine, nom, tests)

    def lignes(self, suffixe):
        fichier = self.lancements.with_name(self.lancements.name + "." + suffixe)
        return fichier.read_text().splitlines() if fichier.exists() else []

    def assert_nouveau(self, resultat):
        self.assertEqual(resultat.returncode, 1, resultat.stdout)
        self.assertEqual(self.verdict(), "rouge")
        self.assertEqual(self.releve()["heritees"], [])
        self.assertRegex(resultat.stdout, LIGNE_ROUGE)

    def monter(self, selection=("secret_scan", "identifiants_personnels", "alpha"), main=None, branche=None, extra=None, code_selecteur=0, extra_main=None):
        """main : {suite: texte} sur la base ; branche : {suite: texte} sur la branche ; extra : {chemin: texte} sur la branche. La branche repart de main (une seule base de comparaison)."""
        self.git("checkout", "-q", "main")
        for nom, texte in (main or {}).items():
            self.ecrire(f"tests/{nom}/test_{nom}.py", texte)
        for chemin, texte in (extra_main or {}).items():
            self.ecrire(chemin, texte)
        if main or extra_main:
            self.valider("la base de main change")
        self.git("update-ref", "refs/remotes/origin/main", "HEAD")
        self.git("checkout", "-q", "-B", "feat/x", "main")
        for nom, texte in (branche or {}).items():
            self.ecrire(f"tests/{nom}/test_{nom}.py", texte)
        for chemin, texte in (extra or {}).items():
            self.ecrire(chemin, texte)
        self.ecrire("tools/select_suites.py", selecteur(selection, code=code_selecteur))
        self.ecrire("notes.txt", "branche\n")
        self.valider("la branche")

    def lancer_herite(self, **variables):
        variables.setdefault("TMPDIR", str(self.tmp))
        return self.lancer("--avant-poussee", **variables)

    def lieux(self, nom, evenement="lancee"):
        if not self.lancements.exists():
            return []
        return [ligne.split()[2] for ligne in self.lancements.read_text().splitlines() if ligne.split()[:2] == [evenement, nom]]

    def dossiers_de_base(self):
        if not self.lancements.exists():
            return set()
        return {ligne.split(" ", 3)[3] for ligne in self.lancements.read_text().splitlines() if ligne.split()[2] == "base"}

    def restes_tmp(self):
        """TMPDIR hors les verrous que uv y pose lui-même (préparation des environnements, étrangère à la relance)."""
        return [e for e in os.listdir(self.tmp) if not (e.startswith("uv-") and e.endswith(".lock"))]

    def rien_ne_reste(self):
        self.assertEqual(self.restes_tmp(), [], "TMPDIR doit être vide")
        self.assertLessEqual({p.name for p in self.donnees.iterdir()}, {"ci"}, "le dossier de données ne garde que les relevés")
        for dossier in self.dossiers_de_base():
            self.assertFalse(os.path.exists(dossier), f"l'arbre extrait de la base reste : {dossier}")
        self.assertEqual(self.git("status", "--porcelain"), "", "le worktree de la branche est inchangé")

    def verdict(self):
        releve = self.releve()
        self.assertIsNotNone(releve)
        return releve["verdict"]


class RelanceSurLaBase(Herite):
    def test_relance_de_la_seule_suite_rouge(self):
        self.monter(selection=("secret_scan", "identifiants_personnels", "alpha", "beta"),
                    main={"alpha": self.suite("alpha", {"test_a": "echec"}), "beta": self.suite("beta", {"test_b": "ok"})},
                    branche={"alpha": self.suite("alpha", {"test_a": "echec"}), "beta": self.suite("beta", {"test_b": "ok"})})
        resultat = self.lancer_herite()
        self.assertEqual(self.lieux("alpha"), ["branche", "base"], resultat.stdout)
        self.assertEqual(self.lieux("beta"), ["branche"], "la suite verte n'est pas relancée sur la base")

    def test_aucune_relance_quand_tout_est_vert(self):
        self.monter(branche={"alpha": self.suite("alpha", {"test_a": "ok"})})
        resultat = self.lancer_herite()
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        self.assertEqual(self.lieux("alpha"), ["branche"])
        self.assertEqual(self.dossiers_de_base(), set())
        self.rien_ne_reste()
        self.assertNotRegex(resultat.stdout, LIGNE_VERIFIES)

    def test_aucune_relance_apres_une_garde_rouge(self):
        garde = self.suite("secret_scan", {"test_g": "echec"})
        self.monter(main={"secret_scan": garde, "alpha": self.suite("alpha", {"test_a": "echec"})},
                    branche={"secret_scan": garde, "alpha": self.suite("alpha", {"test_a": "echec"})})
        resultat = self.lancer_herite()
        self.assertEqual(resultat.returncode, 1, resultat.stdout)
        self.assertEqual(self.dossiers_de_base(), set(), "aucune suite sur l'arbre de la base")
        self.assertEqual(self.verdict(), "rouge")
        self.assertEqual(self.releve()["heritees"], [])

    def test_base_de_donnees_reelle_visee_refus_avant_toute_suite_et_aucun_dossier(self):
        self.monter(main={"alpha": self.suite("alpha", {"test_a": "echec"})}, branche={"alpha": self.suite("alpha", {"test_a": "echec"})})
        resultat = self.lancer_herite(DBTEST_PORT="5432", PMZILLA_LAB_DB_PORT="5432")
        self.assertEqual(resultat.returncode, 3, resultat.stdout)
        self.assertFalse(self.lancements.exists(), "aucune suite lancée")
        self.assertEqual(self.restes_tmp(), [])
        self.assertTrue(not self.donnees.exists() or list(self.donnees.iterdir()) == [])

    def test_dossier_jetable_retire_apres_une_relance_verte_ou_rouge(self):
        for genre_base in ("ok", "echec"):
            with self.subTest(base=genre_base):
                self.lancements.unlink(missing_ok=True)
                self.monter(main={"alpha": self.suite("alpha", {"test_a": genre_base})}, branche={"alpha": self.suite("alpha", {"test_a": "echec"})})
                resultat = self.lancer_herite()
                self.assertIn("base", self.lieux("alpha"), resultat.stdout)
                self.rien_ne_reste()


class PlafondDeLaRelance(Herite):
    def test_aucun_temps_restant_apres_la_phase_produit(self):
        self.monter(main={"alpha": self.suite("alpha", {"test_a": "echec"})}, branche={"alpha": self.suite("alpha", {"test_a": "echec"}, pause_branche=2.5)})
        resultat = self.lancer_herite(RUN_ALL_PLAFOND_S="1")
        self.assertEqual(resultat.returncode, 1, resultat.stdout)
        self.assertIn(LIGNE_IMPOSSIBLE, resultat.stdout)
        self.assertEqual(self.lieux("alpha"), ["branche"], "aucune suite sur l'arbre de la base")
        self.assertEqual(self.verdict(), "rouge")
        self.assertEqual(self.releve()["heritees"], [])

    def _plafond_atteint_pendant_la_relance(self, code_selecteur):
        pause = {"pause_branche": 0.1, "pause_base": 60.0}
        self.monter(selection=("secret_scan", "identifiants_personnels", "alpha", "beta"), code_selecteur=code_selecteur,
                    main={"alpha": self.suite("alpha", {"test_a": "echec"}, **pause), "beta": self.suite("beta", {"test_b": "echec"}, **pause)},
                    branche={"alpha": self.suite("alpha", {"test_a": "echec"}, **pause), "beta": self.suite("beta", {"test_b": "echec"}, **pause)})
        debut = time.monotonic()
        resultat = self.lancer_herite(RUN_ALL_PLAFOND_S="15")
        duree = time.monotonic() - debut
        self.assertLess(duree, 50, "la relance est arrêtée au plafond, jamais menée à son terme (60 s par suite)")
        self.assertEqual(resultat.returncode, 1, resultat.stdout)
        self.assertEqual(self.verdict(), "rouge")
        self.assertEqual(self.releve()["heritees"], [], "aucune suite n'a fini sa relance : toutes sont nouvelles")
        lancees_base = [nom for nom in ("alpha", "beta") if "base" in self.lieux(nom)]
        self.assertEqual(len(lancees_base), 1, "une seule relance démarrée, arrêtée au plafond ; l'autre n'est pas lancée")
        self.assertEqual(self.lieux(lancees_base[0], "atteinte"), ["branche"], "la relance arrêtée n'est pas allée à son terme")
        self.rien_ne_reste()

    def test_plafond_atteint_pendant_la_relance(self):
        self._plafond_atteint_pendant_la_relance(0)

    def test_l_execution_complete_garde_le_plafond(self):
        self._plafond_atteint_pendant_la_relance(3)


class MemeTestMemeEchec(Herite):
    def cas(self, sur_main, sur_branche, **variables):
        self.monter(main={"alpha": sur_main}, branche={"alpha": sur_branche})
        return self.lancer_herite(**variables)

    def assert_herite(self, resultat, tests):
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        self.assertEqual(self.verdict(), "herite")
        m = re.search(LIGNE_VERIFIES, resultat.stdout)
        self.assertIsNotNone(m, resultat.stdout)
        self.assertEqual((m.group(2), m.group(3)), ("1", "0"))
        heritees = self.releve()["heritees"]
        self.assertEqual([h["suite"] for h in heritees], ["alpha"])
        self.assertEqual(sorted((t["genre"], t["test"].rsplit(".", 1)[-1]) for t in heritees[0]["tests"]), sorted((g, n) for n, g in tests.items()))

    def test_meme_test_meme_echec(self):
        s = self.suite("alpha", {"test_a": "echec"})
        self.assert_herite(self.cas(s, s), {"test_a": "echec"})

    def test_meme_test_meme_erreur(self):
        s = self.suite("alpha", {"test_a": "erreur"})
        self.assert_herite(self.cas(s, s), {"test_a": "erreur"})

    def test_un_test_de_plus_en_echec(self):
        self.assert_nouveau(self.cas(self.suite("alpha", {"test_a": "echec", "test_b": "ok"}), self.suite("alpha", {"test_a": "echec", "test_b": "echec"})))

    def test_un_autre_genre_d_echec(self):
        self.assert_nouveau(self.cas(self.suite("alpha", {"test_a": "echec"}), self.suite("alpha", {"test_a": "erreur"})))

    def test_vert_sur_main(self):
        self.assert_nouveau(self.cas(self.suite("alpha", {"test_a": "ok"}), self.suite("alpha", {"test_a": "echec"})))

    def test_moins_d_echecs_que_main(self):
        self.assert_herite(self.cas(self.suite("alpha", {"test_a": "echec", "test_b": "echec"}), self.suite("alpha", {"test_a": "echec", "test_b": "ok"})), {"test_a": "echec"})

    def test_aucun_test_nomme_sur_la_branche_nouveau_et_non_lance_sur_la_base(self):
        resultat = self.cas(self.suite("alpha", {"test_a": "echec"}), self.suite("alpha", {"test_a": "ok"}, erreur_import=True))
        self.assert_nouveau(resultat)
        self.assertEqual(self.lieux("alpha"), ["branche"], "une suite sans test nommé n'est pas relancée")

    def test_erreur_de_collecte_des_deux_cotes(self):
        s = self.suite("alpha", {"test_a": "ok"}, erreur_import=True)
        self.assert_nouveau(self.cas(s, s))

    def test_delai_de_la_suite_des_deux_cotes(self):
        s = self.suite("alpha", {"test_a": "ok"}, pause_branche=30.0, pause_base=30.0)
        self.assert_nouveau(self.cas(s, s, RUN_ALL_SUITE_TIMEOUT="2"))

    def test_meme_genre_autre_message(self):
        """Même test, même genre (echec), message différent (1 != 0 contre 128 != 0) : nouveau (finding F1)."""
        resultat = self.cas(self.suite("alpha", {"test_a": "echec_128_0"}), self.suite("alpha", {"test_a": "echec_1_0"}))
        self.assertEqual(self.lieux("alpha"), ["branche", "base"], resultat.stdout)
        self.assert_nouveau(resultat)

    def test_echec_d_environnement_sur_main_git_check_ignore(self):
        """test_a lance git check-ignore à sa racine et exige 0 ; la branche retire l'entrée du .gitignore (rouge de la branche) ; sur la base, dépôt Git, il réussit : nouveau, jamais hérité."""
        corps = {"test_a": ("code = subprocess.run(['git', 'check-ignore', '-q', 'prive.txt'], cwd=RACINE_SUITE, capture_output=True).returncode\\n"
                            "noter('ignore', LIEU + ' ' + str(code))\\n"
                            "self.assertEqual(code, 0)").replace("\\n", "\n")}
        texte = self.suite_libre("alpha", corps)
        self.monter(main={"alpha": texte}, branche={"alpha": texte}, extra_main={".gitignore": "__pycache__/\n/prive.txt\n"}, extra={".gitignore": "__pycache__/\n"})
        resultat = self.lancer_herite()
        self.assertEqual(self.lignes("ignore"), ["branche 1", "base 0"], "sur la base, un dépôt Git, test_a réussit")
        self.assert_nouveau(resultat)

    def test_la_suite_ne_demarre_pas_sur_main(self):
        self.assert_nouveau(self.cas(self.suite("alpha", {"test_a": "ok"}, erreur_import=True), self.suite("alpha", {"test_a": "echec"})))


class ReleveHerite(Herite):
    def test_un_herite_un_nouveau_le_releve_est_rouge_et_ne_nomme_que_l_herite(self):
        self.monter(selection=("secret_scan", "identifiants_personnels", "alpha", "beta"),
                    main={"alpha": self.suite("alpha", {"test_a": "echec"}), "beta": self.suite("beta", {"test_b": "ok"})},
                    branche={"alpha": self.suite("alpha", {"test_a": "echec"}), "beta": self.suite("beta", {"test_b": "echec"})})
        resultat = self.lancer_herite()
        self.assertEqual(resultat.returncode, 1, resultat.stdout)
        self.assertEqual(self.verdict(), "rouge")
        self.assertEqual([h["suite"] for h in self.releve()["heritees"]], ["alpha"])
        m = re.search(LIGNE_VERIFIES, resultat.stdout)
        self.assertIsNotNone(m, resultat.stdout)
        self.assertEqual((m.group(2), m.group(3)), ("1", "1"))

    def test_releve_herite_format_ligne_et_code_0(self):
        s = self.suite("alpha", {"test_a": "echec"})
        self.monter(main={"alpha": s}, branche={"alpha": s})
        resultat = self.lancer_herite()
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        m = re.search(LIGNE_HERITE, resultat.stdout)
        self.assertIsNotNone(m, resultat.stdout)
        self.assertEqual(m.group(2), "1")
        releve = self.releve()
        self.assertTrue(self.arbre().startswith(m.group(1)))
        self.assertEqual((releve["verdict"], releve["format"]), ("herite", 2))
        self.assertEqual(releve["base"], self.git("rev-parse", "main"))
        self.assertIn("heritees", releve)

    def test_releve_vert_garde_une_liste_vide(self):
        self.monter(branche={"alpha": self.suite("alpha", {"test_a": "ok"})})
        resultat = self.lancer_herite()
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        releve = self.releve()
        self.assertEqual((releve["verdict"], releve["heritees"]), ("vert", []))


class GardesJamaisHeritees(Herite):
    def test_garde_rouge_aussi_sur_main_aucune_relance_ni_heritage(self):
        s = self.suite("secret_scan", {"test_g": "echec"})
        self.monter(main={"secret_scan": s}, branche={"secret_scan": s})
        resultat = self.lancer_herite()
        self.assertEqual(resultat.returncode, 1, resultat.stdout)
        self.assertEqual(self.dossiers_de_base(), set())
        self.assertEqual((self.verdict(), self.releve()["heritees"]), ("rouge", []))

    def test_garde_nommee_par_le_selecteur_rouge_des_deux_cotes_jamais_heritee(self):
        s = self.suite("migrations_groupees", {"test_g": "echec"})
        self.monter(selection=("secret_scan", "identifiants_personnels", "migrations_groupees", "alpha"),
                    main={"migrations_groupees": s, "alpha": self.suite("alpha", {"test_a": "echec"})},
                    branche={"migrations_groupees": s, "alpha": self.suite("alpha", {"test_a": "echec"})})
        resultat = self.lancer_herite()
        self.assertEqual(resultat.returncode, 1, resultat.stdout)
        self.assertNotIn("migrations_groupees", [h["suite"] for h in (self.releve() or {}).get("heritees", [])])
        self.assertEqual(self.verdict(), "rouge")
        self.assertEqual(self.dossiers_de_base(), set(), "la garde est rouge : aucune relance")

    def test_mesure_du_masquage_refusee_et_seul_rouge_herite_donne_rouge(self):
        from aide_avant_poussee import doublure_porte_masquage
        s = self.suite("alpha", {"test_a": "echec"})
        self.monter(main={"alpha": s}, branche={"alpha": s},
                    extra={"mothra/masquage/regle.py": "x = 1\n", "tools/porte_masquage.py": doublure_porte_masquage(self.appels_porte, etat="refuse")})
        resultat = self.lancer_herite()
        self.assertEqual(resultat.returncode, 1, resultat.stdout)
        self.assertEqual(self.verdict(), "rouge")
        self.assertEqual(self.releve()["masquage"]["etat"], "refuse")

    # Revue d'Argus B1 : une garde rouge ou un masquage non conforme donne toujours rouge, sortie non nulle, jamais « herite », quels que soient le code du sélecteur et le budget.
    def _rouge_dur(self, resultat):
        self.assertNotEqual(resultat.returncode, 0, resultat.stdout)
        self.assertEqual(self.verdict(), "rouge")
        self.assertEqual(self.releve()["heritees"], [])
        self.assertNotRegex(resultat.stdout, LIGNE_HERITE)
        self.assertEqual(self.dossiers_de_base(), set(), "aucune relance sur la base")

    def test_garde_rouge_code_selecteur_3_jamais_herite(self):
        g = self.suite("secret_scan", {"test_g": "echec"})
        a = self.suite("alpha", {"test_a": "echec"})
        self.monter(code_selecteur=3, main={"secret_scan": g, "alpha": a}, branche={"secret_scan": g, "alpha": a})
        self._rouge_dur(self.lancer_herite())

    def test_masquage_non_conforme_code_selecteur_3_jamais_herite(self):
        from aide_avant_poussee import doublure_porte_masquage
        a = self.suite("alpha", {"test_a": "echec"})
        self.monter(code_selecteur=3, main={"alpha": a}, branche={"alpha": a},
                    extra={"mothra/masquage/regle.py": "x = 1\n", "tools/porte_masquage.py": doublure_porte_masquage(self.appels_porte, etat="refuse")})
        resultat = self.lancer_herite()
        self._rouge_dur(resultat)
        self.assertEqual(self.releve()["masquage"]["etat"], "refuse")

    def test_garde_rouge_budget_negatif_jamais_herite(self):
        g = self.suite("secret_scan", {"test_g": "echec"})
        a = self.suite("alpha", {"test_a": "echec"})
        self.monter(main={"secret_scan": g, "alpha": a, "beta": self.suite("beta", {"test_b": "ok"})},
                    branche={"secret_scan": g, "alpha": a, "beta": self.suite("beta", {"test_b": "ok"})})
        self.ecrire_durees({"secret_scan": 5, "identifiants_personnels": 5, "alpha": 100, "beta": 50})
        self._rouge_dur(self.lancer_herite(RUN_ALL_PLAFOND_S="20"))

    def test_masquage_non_conforme_budget_negatif_jamais_herite(self):
        from aide_avant_poussee import doublure_porte_masquage
        a = self.suite("alpha", {"test_a": "echec"})
        self.monter(main={"alpha": a, "beta": self.suite("beta", {"test_b": "ok"})}, branche={"alpha": a, "beta": self.suite("beta", {"test_b": "ok"})},
                    extra={"mothra/masquage/regle.py": "x = 1\n", "tools/porte_masquage.py": doublure_porte_masquage(self.appels_porte, etat="refuse")})
        self.ecrire_durees({"secret_scan": 5, "identifiants_personnels": 5, "alpha": 100, "beta": 50})
        self._rouge_dur(self.lancer_herite(RUN_ALL_PLAFOND_S="20"))


if __name__ == "__main__":
    unittest.main()


class BaseDepotGit(Herite):
    def etat_du_depot(self):
        """Tout ce que le dépôt de la branche garde : chemins sous .git, références, worktrees enregistrés."""
        chemins = sorted(os.path.relpath(os.path.join(d, f), self.racine / ".git") for d, _, fichiers in os.walk(self.racine / ".git") for f in fichiers)
        return chemins, self.git("for-each-ref"), self.git("worktree", "list", "--porcelain")

    def test_l_arbre_de_la_base_est_un_depot_git_sans_ecriture_dans_le_git_principal(self):
        corps = {"test_a": ("r = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=RACINE_SUITE, capture_output=True, text=True)\n"
                            "noter('git', LIEU + ' ' + str(r.returncode) + ' ' + r.stdout.strip())\n"
                            "self.assertEqual(1, 2)")}
        texte = self.suite_libre("alpha", corps)
        self.monter(main={"alpha": texte}, branche={"alpha": texte})
        avant = self.etat_du_depot()
        sommet_base = self.git("rev-parse", "main")
        resultat = self.lancer_herite()
        self.assertEqual(self.lieux("alpha"), ["branche", "base"], resultat.stdout)
        self.assertIn(f"base 0 {sommet_base}", self.lignes("git"), "git rev-parse HEAD à la racine de l'arbre de la base : code 0 et le commit de la base")
        apres = self.etat_du_depot()
        self.assertEqual(avant[0], apres[0], "aucun fichier ni entrée de plus dans le .git du dépôt (pas de .git/worktrees)")
        self.assertEqual(avant[1:], apres[1:], "aucune référence ni worktree de plus")
        self.rien_ne_reste()


class VariableDesEchecsIsolee(Herite):
    def test_variable_absente_dans_une_suite(self):
        corps = {"test_a": ("noter('env', LIEU + ' ' + ('posee' if 'RUN_ALL_ECHECS_FICHIER' in os.environ else 'absente'))\n"
                            "self.assertEqual(1, 2)")}
        texte = self.suite_libre("alpha", corps)
        self.monter(main={"alpha": texte}, branche={"alpha": texte})
        resultat = self.lancer_herite()
        self.assertEqual(self.lieux("alpha"), ["branche", "base"], resultat.stdout)
        self.assertEqual(self.lignes("env"), ["branche absente", "base absente"], "la suite n'a jamais la variable, ni sur la branche ni sur la base")

    def test_lanceur_imbrique_rouge_n_ecrit_pas_dans_les_fichiers_de_comparaison(self):
        """La suite lance le lanceur sur une fausse racine dont la fausse suite fausse échoue test_z (même nom, même message que le rouge de la suite extérieure, rouge seulement sur la branche) : sans fuite, rien n'est hérité."""
        corps = {"test_z": ("fausse = tempfile.mkdtemp()\n"
                            "os.makedirs(fausse + '/tests/fausse')\n"
                            "open(fausse + '/tests/fausse/test_fausse.py', 'w').write('import unittest\\nclass T(unittest.TestCase):\\n    def test_z(self): self.assertEqual(1, 2)\\n')\n"
                            "env = dict(os.environ, RUN_ALL_ROOT=fausse, RUN_ALL_DEPS='')\n"
                            "env.pop('CLAUDECODE', None)\n"
                            "r = subprocess.run(['bash', RACINE_SUITE + '/tests/run_all.sh', 'fausse'], env=env, cwd=fausse, capture_output=True, text=True)\n"
                            "noter('imbrique', LIEU + ' ' + str(r.returncode) + ' ' + str('test_z' in r.stdout))\n"
                            "if LIEU == 'branche':\n"
                            "    self.assertEqual(1, 2)")}
        texte = self.suite_libre("fausse", corps)
        self.monter(selection=("secret_scan", "identifiants_personnels", "fausse"), main={"fausse": texte}, branche={"fausse": texte})
        resultat = self.lancer_herite()
        self.assertEqual(self.lignes("imbrique"), ["branche 1 True", "base 1 True"], "le lanceur imbriqué a tourné et a vu son rouge des deux côtés")
        self.assertEqual(self.verdict(), "rouge", resultat.stdout)
        self.assertEqual(self.releve()["heritees"], [], "le rouge de la fausse suite imbriquée ne s'ajoute pas aux fichiers de comparaison de la base")
        self.assertEqual(resultat.returncode, 1, resultat.stdout)
