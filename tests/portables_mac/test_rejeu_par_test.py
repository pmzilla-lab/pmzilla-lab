"""
test-runner-rerun-failed-only, tâches 1.4 à 1.6 (design D3, D4, D5 ; spec tooling-macos-portable-pass) et question 1 du design (Q29 o : repli, suite entière une fois) :
écrits d'abord par la testeuse, vus rouges avant le code. Le vrai script, des doublures posées dans un dossier temporaire (voir aide_portables.py).

    python3 -m unittest discover -s tests/portables_mac -v

Hors du design, à confirmer : le faux lanceur imprime, pour le premier lancement, les lignes `run_all : tests en échec : <suite> : <id> …` (fichier lanceur.sortie.<n>) ; la sortie du
premier lancement est lue dans sortie-1.txt du dossier de données, celle de la phase conteneur dans sortie-conteneur.txt et celle de la phase Mac dans sortie-mac.txt (D3).
"""
import re
import sys
import unittest
from datetime import datetime
from zoneinfo import ZoneInfo
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide_portables import PREFIXE, Laboratoire, appeler, ligne_durees, sans_horodatage  # noqa: E402

DEUX = "run_all : tests en échec : alpha : test_m.C.t2 test_m.C.t3"
UN = "run_all : tests en échec : alpha : test_m.C.t2"
HORODATAGE = r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}"


class Laboratoire2(Laboratoire):
    """Le laboratoire factice, avec un faux lanceur qui imprime aussi des lignes de sortie au premier lancement."""

    def lanceur(self, invocations=None, dormir=None):
        super().lanceur(invocations, dormir)
        for n, invocation in enumerate(invocations or [], 1):
            (self.faux / f"lanceur.sortie.{n}").write_text("".join(ligne + "\n" for ligne in invocation.get("sortie", [])), encoding="utf-8")
        script = self.faux / "lanceur"
        texte = script.read_text(encoding="utf-8")
        script.write_text(texte.replace('exit "$(cat "$d/lanceur.code.$n"', '[ ! -f "$d/lanceur.sortie.$n" ] || cat "$d/lanceur.sortie.$n"\nexit "$(cat "$d/lanceur.code.$n"', 1), encoding="utf-8")

    def arguments(self, n):
        return (self.faux / f"lanceur.args.{n}").read_text(encoding="utf-8").split()


def rouge_1(sortie, suites=(("alpha", "python"), ("beta", "shell"))):
    lignes = [ligne_durees("ESSAI-1", nom, genre, "2.0", "échec") for nom, genre in suites] + [ligne_durees("ESSAI-1", "gamma", "python", "4.0", "ok")]
    return {"code": 1, "lignes": lignes, "sortie": sortie}


def seules(verdict_alpha="ok", verdict_beta="ok"):
    """Le rejeu de release (test-strategy-mac-part, D7) : un lancement par suite rouge, alpha puis beta."""
    return [{"code": 0 if verdict == "ok" else 1, "lignes": [ligne_durees(f"ESSAI-{n}", nom, genre, "2.0", verdict)]}
            for n, nom, genre, verdict in ((2, "alpha", "python", verdict_alpha), (3, "beta", "shell", verdict_beta))]


ANNONCE_SEULE = re.compile(re.escape(PREFIXE) + r"rejeu de release : (\S+) : (\S+) : rouge, suite rejouée seule à \d\d:\d\d:\d\d : (verte|rouge)")


def rouges_annonces(sortie):
    return [m.groups() for m in (ANNONCE_SEULE.fullmatch(ligne) for ligne in sans_horodatage(sortie).splitlines()) if m]


def rouges_inscrits(lab):
    """(suite, test, résultat seule) de chaque ligne de release-reds.tsv, sans l'en-tête."""
    lignes = (lab.job / "release-reds.tsv").read_text(encoding="utf-8").splitlines()[1:]
    return [tuple(ligne.split("\t")[3:]) for ligne in lignes]


class PasseRelanceeParTest(unittest.TestCase):
    def setUp(self):
        self.lab = Laboratoire2(self)

    def test_chaque_suite_rouge_est_rejouee_entiere_et_seule(self):                     # test-strategy-mac-part, D7 : un lancement par suite rouge, jamais par test
        lab = self.lab
        lab.lanceur([rouge_1([UN]), *seules()])
        code, sortie, _ = lab.rejouer()
        self.assertEqual(code, 0, sortie)
        self.assertEqual(lab.appels("lanceur"), 3)
        self.assertEqual([lab.arguments(2), lab.arguments(3)], [["alpha"], ["beta"]])

    def test_tous_les_tests_nommes_d_une_suite_sont_inscrits_dans_l_ordre(self):
        lab = self.lab
        lab.lanceur([rouge_1([DEUX]), *seules()])
        code, sortie, _ = lab.rejouer()
        self.assertEqual(code, 0, sortie)
        self.assertEqual([lab.arguments(2), lab.arguments(3)], [["alpha"], ["beta"]])
        self.assertEqual(rouges_inscrits(lab), [("alpha", "test_m.C.t2", "verte"), ("alpha", "test_m.C.t3", "verte"), ("beta", "beta", "verte")])

    def test_sans_ligne_de_tests_en_echec_la_suite_python_est_relancee_entiere(self):     # repli du design (Q29 o) : suite sans test à nommer, relancée entière une fois
        lab = self.lab
        lab.lanceur([rouge_1(["autre ligne de la sortie"]), *seules()])
        code, sortie, _ = lab.rejouer()
        self.assertEqual(code, 0, sortie)
        self.assertEqual([lab.arguments(2), lab.arguments(3)], [["alpha"], ["beta"]])
        self.assertEqual(lab.appels("lanceur"), 3)                                          # une fois chacune, jamais deux

    def test_un_succes_inattendu_dans_la_sortie_fait_relancer_la_suite_entiere(self):     # revue d'Argus, tour 1, P1
        succes = "UNEXPECTED SUCCESS: test_t3 (test_m.C.test_t3)"
        for sortie in ([succes], [UN, succes]):                                            # sans ligne (run_all corrigé), puis avec la ligne du seul FAIL
            with self.subTest(sortie=sortie):
                lab = Laboratoire2(self)
                lab.lanceur([rouge_1(["FAIL: test_t2 (test_m.C.test_t2)", *sortie]), *seules()])
                code, texte, _ = lab.rejouer()
                self.assertEqual(code, 0, texte)
                self.assertEqual([lab.arguments(2), lab.arguments(3)], [["alpha"], ["beta"]])
                self.assertIn("alpha", [suite for suite, _, _ in rouges_annonces(texte)])

    def test_la_ligne_d_une_autre_suite_ne_nomme_pas_les_tests_de_celle_ci(self):
        lab = self.lab
        lab.lanceur([rouge_1(["run_all : tests en échec : gamma : test_m.C.t9"]), *seules()])
        code, sortie, _ = lab.rejouer()
        self.assertEqual(code, 0, sortie)
        self.assertEqual([lab.arguments(2), lab.arguments(3)], [["alpha"], ["beta"]])
        self.assertEqual(rouges_inscrits(lab), [("alpha", "alpha", "verte"), ("beta", "beta", "verte")])

    def test_rouge_non_reproduit_quand_le_test_relance_passe(self):                       # « Red not reproduced »
        lab = self.lab
        lab.lanceur([rouge_1([UN]), *seules()])
        code, sortie, _ = lab.rejouer()
        self.assertEqual(code, 0, sortie)
        (ligne,) = lab.lignes_resultats()
        self.assertEqual((ligne[4], ligne[7], ligne[8]), ("rouge non reproduit", "", "alpha,beta"))

    def test_un_lanceur_qui_refuse_le_relancement_code_5_confirme_le_rouge(self):         # « Launch alone refused » : jamais « non reproduit »
        verte = seules()[1]
        for invocations, confirmees, non_reproduites in (([{"code": 5}, verte], "alpha", "beta"), ([{"code": 5}, {"code": 5}], "alpha,beta", "")):
            with self.subTest(confirmees=confirmees):
                lab = Laboratoire2(self)
                lab.lanceur([rouge_1([UN]), *invocations])
                code, sortie, _ = lab.rejouer()
                self.assertEqual(code, 0, sortie)
                self.assertEqual(lab.appels("lanceur"), 3)
                (ligne,) = lab.lignes_resultats()
                self.assertEqual((ligne[4], ligne[7], ligne[8]), ("rouge confirmé", confirmees, non_reproduites), ligne)

    def test_rouge_confirme_quand_le_test_relance_echoue_encore(self):                    # « Red confirmed » : le verdict se lit par suite
        lab = self.lab
        lab.lanceur([rouge_1([UN]), *seules(verdict_alpha="échec")])
        code, sortie, _ = lab.rejouer()
        self.assertEqual(code, 0, sortie)
        (ligne,) = lab.lignes_resultats()
        self.assertEqual((ligne[4], ligne[7], ligne[8]), ("rouge confirmé", "alpha", "beta"))
        self.assertEqual(lab.appels("lanceur"), 3)

    def test_la_suite_shell_rouge_encore_est_confirmee_alors_que_la_python_ne_l_est_pas(self):
        lab = self.lab
        lab.lanceur([rouge_1([UN]), *seules(verdict_beta="échec")])
        code, sortie, _ = lab.rejouer()
        self.assertEqual(code, 0, sortie)
        (ligne,) = lab.lignes_resultats()
        self.assertEqual((ligne[4], ligne[7], ligne[8]), ("rouge confirmé", "beta", "alpha"))

    def test_chaque_test_rouge_est_annonce_avec_sa_suite_et_son_resultat(self):          # « Each red of the release replay is kept with its time »
        lab = self.lab
        lab.lanceur([rouge_1([DEUX]), *seules(verdict_beta="échec")])
        code, sortie, _ = lab.rejouer()
        self.assertEqual(code, 0, sortie)
        self.assertEqual(rouges_annonces(sortie), [("alpha", "test_m.C.t2", "verte"), ("alpha", "test_m.C.t3", "verte"), ("beta", "beta", "rouge")])
        self.assertNotIn("rejeu par test", sortie)
        for ligne in sans_horodatage(sortie).splitlines():
            self.assertNotIn("--", ligne)

    def test_la_phrase_de_repli_pour_une_suite_python_sans_test_nomme(self):
        lab = self.lab
        lab.lanceur([rouge_1([]), *seules()])
        code, sortie, _ = lab.rejouer()
        self.assertEqual(code, 0, sortie)
        self.assertEqual(rouges_annonces(sortie), [("alpha", "alpha", "verte"), ("beta", "beta", "verte")])
        self.assertNotIn("rejeu par test", sortie)

    def test_aucune_annonce_quand_la_passe_est_verte_du_premier_coup(self):
        lab = self.lab
        code, sortie, _ = lab.rejouer()
        self.assertEqual(code, 0, sortie)
        self.assertNotIn("rejeu", sortie)

    def test_la_suite_portables_mac_est_rejouee_entiere_comme_les_autres(self):
        lab = self.lab
        ligne = "run_all : tests en échec : portables_mac : test_train.TestTrain.test_term"
        lab.lanceur([{"code": 1, "lignes": [ligne_durees("ESSAI-1", "portables_mac", "python", "9.0", "échec"), ligne_durees("ESSAI-1", "gamma", "python", "4.0", "ok")], "sortie": [ligne]},
                     {"code": 0, "lignes": [ligne_durees("ESSAI-2", "portables_mac", "python", "2.0", "ok")]}])
        code, sortie, _ = lab.rejouer()
        self.assertEqual(code, 0, sortie)
        self.assertEqual(lab.appels("lanceur"), 2)
        self.assertEqual(lab.arguments(2), ["portables_mac"])
        self.assertEqual(rouges_annonces(sortie), [("portables_mac", "test_train.TestTrain.test_term", "verte")])
        self.assertNotIn("rejeu par test", sortie)


VERT = ["ci_passage : phase portable : verte · 5 s", "ci_passage : phase base : verte · 5 s", "ci_passage : phase e2e : verte · 5 s · 3 tests"]
MAC_VERT = ["TOTAL : 3 tests dans 1 suites · tous réussis · durée totale 1,0 s"]
ID = "run_all : tests en échec : a : test_m.C.t2"


class PreuveLourdeRejoueeParTest(unittest.TestCase):
    def setUp(self):
        self.lab = Laboratoire2(self)
        lab = self.lab
        lab.doublure("conteneur", [{"code": 0, "lignes": VERT}])
        lab.doublure("mac", [{"code": 0, "lignes": MAC_VERT}])
        lab.doublure("mecanique", [{"code": 0}, {"code": 0}])
        lab.doublure("colima", [{"code": 0}])

    def lancer(self):
        lab = self.lab
        return lab.lancer(PORTABLES_MAC_CONTENEUR=str(lab.faux / "conteneur"), PORTABLES_MAC_MAC=str(lab.faux / "mac"),
                          PORTABLES_MAC_MECANIQUE=str(lab.faux / "mecanique"), PORTABLES_MAC_COLIMA=str(lab.faux / "colima"))

    def arguments(self, nom, n):
        return (self.lab.faux / f"{nom}.args.{n}").read_text(encoding="utf-8").split()

    def conteneur_rouge(self, lignes_rejeu, code_rejeu, ligne_id=ID, suites="a"):
        self.lab.doublure("conteneur", [{"code": 1, "lignes": [f"ci_passage : phase portable : rouge · 12 s : {suites}", *([ligne_id] if ligne_id else [])]},
                                        {"code": code_rejeu, "lignes": lignes_rejeu}])

    def test_le_rejeu_du_conteneur_recoit_le_nom_du_test(self):                           # « Container replay by test »
        lab = self.lab
        self.conteneur_rouge(["ci_passage : phase portable : verte · 3 s"], 0)
        code, sortie, _ = self.lancer()
        self.assertEqual(code, 0, sortie)
        self.assertEqual(self.arguments("conteneur", 2), ["run", "--travail", "a--test_m--C--t2"])
        self.assertEqual(lab.appels("conteneur"), 2)                                       # un seul rejeu

    def test_encore_rouge_apres_le_rejeu_la_suite_reste_dans_suites_rouges(self):         # « Still red after the replay »
        lab = self.lab
        self.conteneur_rouge(["ci_passage : phase portable : rouge · 3 s : a"], 1)
        code, sortie, _ = self.lancer()
        self.assertEqual(code, 0, sortie)
        ligne = lab.lignes_lourde()[-1]
        self.assertEqual((ligne[5], ligne[6], ligne[7], ligne[8]), ("rouge", "conteneur", "a", ""))
        for colonne in ligne:
            self.assertNotIn("test_m", colonne)                                            # aucun test dans une colonne

    def test_vert_au_rejeu_la_suite_est_instable_et_pas_rouge(self):                      # « Green at the replay »
        lab = self.lab
        self.conteneur_rouge(["ci_passage : phase portable : verte · 3 s"], 0)
        self.lancer()
        ligne = lab.lignes_lourde()[-1]
        self.assertEqual((ligne[7], ligne[8]), ("", "a"))

    def test_sans_ligne_de_tests_le_conteneur_rejoue_la_suite_entiere(self):               # repli (Q29 o)
        self.conteneur_rouge(["ci_passage : phase portable : verte · 3 s"], 0, ligne_id=None)
        code, sortie, _ = self.lancer()
        self.assertEqual(code, 0, sortie)
        self.assertEqual(self.arguments("conteneur", 2), ["run", "--travail", "a"])

    def test_une_liste_mixte_rejoue_le_test_et_la_suite_shell_entiere(self):
        self.conteneur_rouge(["ci_passage : phase portable : verte · 3 s"], 0, suites="a s")
        self.lancer()
        self.assertEqual(self.arguments("conteneur", 2), ["run", "--travail", "a--test_m--C--t2", "s"])

    def test_la_phase_mac_rejoue_les_noms_seuls(self):
        lab = self.lab
        lab.doublure("mac", [{"code": 1, "lignes": ["TOTAL : 6 tests dans 2 suites · 1 suite(s) en échec : a · durée totale 3,0 s", ID]},
                             {"code": 1, "lignes": ["TOTAL : 1 tests dans 1 suites · 1 suite(s) en échec : a · durée totale 1,0 s"]}])
        code, sortie, _ = self.lancer()
        self.assertEqual(code, 0, sortie)
        self.assertEqual(self.arguments("mac", 2), ["a--test_m--C--t2"])
        ligne = lab.lignes_lourde()[-1]
        self.assertEqual((ligne[5], ligne[6], ligne[7], ligne[8]), ("rouge", "mac", "a", ""))
        self.assertEqual(lab.appels("mac"), 2)

    def test_la_phase_mac_verte_au_rejeu_donne_une_suite_instable(self):
        lab = self.lab
        lab.doublure("mac", [{"code": 1, "lignes": ["TOTAL : 6 tests dans 2 suites · 1 suite(s) en échec : a · durée totale 3,0 s", ID]},
                             {"code": 0, "lignes": MAC_VERT}])
        self.lancer()
        ligne = lab.lignes_lourde()[-1]
        self.assertEqual((ligne[7], ligne[8]), ("", "a"))

    def test_portables_mac_rouge_est_rejouee_test_par_test_dans_la_phase_conteneur(self):   # « portables_mac replayed by test » (D7)
        lab = self.lab
        long = "test_rien_ne_change_dans_les_lieux_surveilles_ni_dans_l_arbre_d_execution_et_le_contexte"
        lab.doublure("conteneur", [{"code": 1, "lignes": ["ci_passage : phase portable : rouge · 12 s : portables_mac", f"run_all : tests en échec : portables_mac : test_passe.Isolement.{long}"]},
                                   {"code": 0, "lignes": ["ci_passage : phase portable : verte · 3 s"]}])
        code, sortie, _ = self.lancer()
        self.assertEqual(code, 0, sortie)
        self.assertEqual(self.arguments("conteneur", 2), ["run", "--travail", f"portables_mac--test_passe--Isolement--{long}"])
        self.assertIn(PREFIXE + "rejeu par test : portables_mac (1 test(s))", sans_horodatage(sortie).splitlines())

    def test_un_nom_que_le_rejeu_ne_peut_pas_rejouer_laisse_la_suite_rouge_jamais_verte(self):   # règle de l'auteur (Q29)
        lab = self.lab
        for lignes_rejeu, code_rejeu in ((["ci_passage : phase portable : rouge · 3 s : a"], 1), ([], 2), ([], 0)):   # encore rouge, refusé par la règle du nom, sans ligne de la suite
            with self.subTest(code_rejeu=code_rejeu):
                lab = Laboratoire2(self)
                lab.doublure("colima", [{"code": 0}])
                lab.doublure("mac", [{"code": 0, "lignes": MAC_VERT}])
                lab.doublure("mecanique", [{"code": 0}, {"code": 0}])
                lab.doublure("conteneur", [{"code": 1, "lignes": ["ci_passage : phase portable : rouge · 12 s : a", "run_all : tests en échec : a : test_m.C.test_t_é"]},
                                           {"code": code_rejeu, "lignes": lignes_rejeu}])
                code, sortie, _ = lab.lancer(PORTABLES_MAC_CONTENEUR=str(lab.faux / "conteneur"), PORTABLES_MAC_MAC=str(lab.faux / "mac"),
                                             PORTABLES_MAC_MECANIQUE=str(lab.faux / "mecanique"), PORTABLES_MAC_COLIMA=str(lab.faux / "colima"))
                self.assertEqual(code, 0, sortie)
                ligne = lab.lignes_lourde()[-1]
                self.assertEqual(ligne[5], "rouge", ligne)
                self.assertEqual(ligne[7], "a", ligne)                                       # jamais vide, jamais instable sans rejeu réussi
                self.assertNotIn("é", " ".join(lab.faux.joinpath("conteneur.args.2").read_text(encoding="utf-8").split()) if lab.appels("conteneur") > 1 else "")

    def test_un_succes_inattendu_dans_la_sortie_du_conteneur_fait_rejouer_la_suite_entiere(self):   # revue d'Argus, tour 1, P1
        for sortie in ([], [ID]):
            with self.subTest(ligne_nommee=bool(sortie)):
                lab = Laboratoire2(self)
                lab.doublure("colima", [{"code": 0}])
                lab.doublure("mac", [{"code": 0, "lignes": MAC_VERT}])
                lab.doublure("mecanique", [{"code": 0}, {"code": 0}])
                lab.doublure("conteneur", [{"code": 1, "lignes": ["ci_passage : phase portable : rouge · 12 s : a", "UNEXPECTED SUCCESS: test_t3 (test_m.C.test_t3)", *sortie]},
                                           {"code": 0, "lignes": ["ci_passage : phase portable : verte · 3 s"]}])
                code, texte, _ = lab.lancer(PORTABLES_MAC_CONTENEUR=str(lab.faux / "conteneur"), PORTABLES_MAC_MAC=str(lab.faux / "mac"),
                                            PORTABLES_MAC_MECANIQUE=str(lab.faux / "mecanique"), PORTABLES_MAC_COLIMA=str(lab.faux / "colima"))
                self.assertEqual(code, 0, texte)
                self.assertEqual((lab.faux / "conteneur.args.2").read_text(encoding="utf-8").split(), ["run", "--travail", "a"])
                self.assertIn(PREFIXE + "rejeu de la suite entière : a", sans_horodatage(texte).splitlines())

    def test_une_phase_base_rouge_n_est_pas_rejouee(self):                                # « Base phase red »
        lab = self.lab
        lab.doublure("conteneur", [{"code": 1, "lignes": ["ci_passage : phase portable : verte · 5 s", "ci_passage : phase base : rouge · 9 s : flow_store", ID]}])
        code, sortie, _ = self.lancer()
        self.assertEqual(code, 0, sortie)
        self.assertEqual(lab.appels("conteneur"), 1)
        self.assertEqual(lab.lignes_lourde()[-1][7], "base")

    def test_la_relance_est_annoncee_avant_le_rejeu(self):
        lab = self.lab
        self.conteneur_rouge(["ci_passage : phase portable : verte · 3 s"], 0)
        code, sortie, _ = self.lancer()
        self.assertEqual(code, 0, sortie)
        lignes = sans_horodatage(sortie).splitlines()
        self.assertIn(PREFIXE + "rejeu par test : a (1 test(s))", lignes)
        self.assertFalse([ligne for ligne in lignes if "test_m" in ligne], lignes)


class Horodatage(unittest.TestCase):
    def test_une_ligne_de_phrase_porte_l_heure_locale_lue_a_l_impression(self):          # « Timestamped line »
        fuseau = ZoneInfo("Europe/Paris")                                                  # même fuseau pour le sous-processus (TZ) et les bornes : indépendant du fuseau de la machine
        debut = datetime.now(fuseau).replace(microsecond=0, tzinfo=None)
        fait = appeler('pm_phrase inchange', env={"TZ": "Europe/Paris"})
        fin = datetime.now(fuseau).replace(tzinfo=None)
        self.assertEqual(fait.returncode, 0, fait.stderr)
        m = re.fullmatch(f"({HORODATAGE}) portables_mac : main inchangé depuis la dernière passe verte : rien à faire\n", fait.stdout)
        self.assertIsNotNone(m, fait.stdout)
        heure = datetime.strptime(m.group(1), "%Y-%m-%dT%H:%M:%S")
        self.assertTrue(debut <= heure <= fin, (debut, heure, fin))

    def test_chaque_ligne_imprimee_par_une_passe_commence_par_l_horodatage(self):
        lab = Laboratoire2(self)
        lab.lanceur([rouge_1([UN]), *seules()])
        code, sortie, _ = lab.rejouer()
        self.assertEqual(code, 0, sortie)
        lignes = sortie.splitlines()
        self.assertTrue(lignes)
        for ligne in lignes:
            self.assertRegex(ligne, f"^{HORODATAGE} portables_mac : ")

    def test_les_fichiers_de_resultats_ne_portent_pas_le_prefixe(self):
        lab = Laboratoire2(self)
        code, sortie, _ = lab.rejouer()
        self.assertEqual(code, 0, sortie)
        self.assertNotIn("portables_mac", lab.resultats.read_text(encoding="utf-8"))
        self.assertTrue(sortie.splitlines())                                               # la sortie a des lignes à préfixer, le fichier non

    def test_les_phrases_apres_le_prefixe_sont_inchangees(self):
        fait = appeler('pm_phrase_impossible lanceur 3')
        self.assertRegex(fait.stdout, f"^{HORODATAGE} portables_mac : passe impossible : lanceur \\(code 3\\)\n$")


if __name__ == "__main__":
    unittest.main()
