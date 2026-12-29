"""
test-strategy-mac-part : le rejeu complet sous macOS ne joue que sur `--release-replay` (une fois par release) ; il ne joue rien d'autre, et chaque suite rouge y est rejouée
entière et seule, avec sa ligne au journal et dans release-reds.tsv. Le vrai script, des doublures. Le lancement programmé sans rejeu est dans test_lourde.py, les refus dans test_refus.py.

    bash tests/run_all.sh portables_mac
"""
import os
import re
import stat
import subprocess
import sys
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide_portables import PREFIXE, ligne_durees, sans_horodatage  # noqa: E402
from test_lourde import MAC_VERT, AvecLourde  # noqa: E402,F401
from test_rejeu_par_test import Laboratoire2  # noqa: E402

ENTETE_ROUGES = "debut\tsommet\theure\tsuite\ttest\tseule"
ANNONCE = "run_all : tests en échec : watch_index : test_m.C.t2"
NON_INSCRITS = PREFIXE + "rouges du rejeu de release non inscrits"


def premier(*suites, annonces=()):
    """Premier lancement rouge : `suites` = (nom, genre) rouges, plus une suite verte."""
    lignes = [ligne_durees("ESSAI-1", nom, genre, "2.0", "échec") for nom, genre in suites] + [ligne_durees("ESSAI-1", "gamma", "python", "4.0", "ok")]
    return {"code": 1, "lignes": lignes, "sortie": list(annonces)}


def seule(numero, nom, genre="python", rouge=False):
    return {"code": 1 if rouge else 0, "lignes": [ligne_durees(f"ESSAI-{numero}", nom, genre, "2.0", "échec" if rouge else "ok")]}


class Base(unittest.TestCase):
    def setUp(self):
        self.lab = Laboratoire2(self)
        self.rouges = self.lab.job / "release-reds.tsv"

    def lignes_rouges(self):
        texte = self.rouges.read_text(encoding="utf-8").split("\n")
        self.assertEqual(texte[0], ENTETE_ROUGES)
        return [ligne.split("\t") for ligne in texte[1:] if ligne]


class RienDAutre(Base):
    def test_le_rejeu_lance_a_la_main_ne_joue_que_la_passe_portable(self):        # « Replay launched by hand »
        lab = self.lab
        audit = lab.faux / "audit"
        lab.doublure("audit")
        lab._ecrire_script("bin/date", 'if [ "$1" = "+%H" ]; then echo 19; else exec /bin/date "$@"; fi\n')   # heure du soir : l'audit npm serait dû
        attente = lab.donnees / "ci" / "range_scan-pending.tsv"
        attente.parent.mkdir(parents=True, exist_ok=True)
        ligne_attente = f"{lab.sommet()}\t{lab.sommet()}\tessai\n"
        attente.write_text(ligne_attente, encoding="utf-8")
        code, sortie, _ = lab.rejouer(PORTABLES_MAC_NPM=str(audit))
        self.assertEqual(code, 0, sortie)
        self.assertEqual(lab.appels("lanceur"), 1)
        self.assertEqual(lab.arguments(1), ["--portable"])
        for nom in ("conteneur", "mac", "mecanique", "colima", "audit", "copie"):
            self.assertEqual(lab.appels(nom), 0, nom)
        self.assertEqual(attente.read_text(encoding="utf-8"), ligne_attente)
        for absent in ("preuve-lourde.tsv", "witness-proof.tsv", "audit-npm.tsv", "range-scan.tsv"):
            self.assertFalse((lab.job / absent).exists(), absent)
        self.assertEqual([ligne[4] for ligne in lab.lignes_resultats()], ["vert"])

    def test_main_inchange_depuis_le_dernier_rejeu_vert_une_ligne_inchange(self):  # « Main unchanged since the last green replay »
        lab = self.lab
        self.assertEqual(lab.rejouer()[0], 0)
        code, sortie, _ = lab.rejouer()
        self.assertEqual(code, 0, sortie)
        self.assertEqual(lab.appels("lanceur"), 1)
        self.assertEqual([ligne[4] for ligne in lab.lignes_resultats()], ["vert", "inchangé"])

    def test_un_rejeu_vert_porte_le_nombre_de_suites_et_aucun_fichier_de_rouges(self):   # « Green replay »
        lab = self.lab
        lab.lanceur([{"code": 0, "lignes": [ligne_durees("ESSAI-1", f"s{n}", "python", "1.0", "ok") for n in range(118)]}])
        code, sortie, _ = lab.rejouer()
        self.assertEqual(code, 0, sortie)
        (ligne,) = lab.lignes_resultats()
        self.assertEqual((ligne[3], ligne[4], ligne[5], ligne[6], ligne[7], ligne[8], ligne[9]), (lab.sommet(), "vert", "", "118", "", "", ""))
        self.assertFalse(self.rouges.exists())

    def test_un_rejeu_demande_pendant_une_passe_donne_5_sans_ligne(self):           # « Replay asked during a pass »
        lab = self.lab
        titulaire = subprocess.Popen(["sleep", "30"])
        self.addCleanup(titulaire.kill)
        verrou = lab.job / "verrou"
        verrou.mkdir(parents=True)
        (verrou / "pid").write_text(str(titulaire.pid), encoding="utf-8")
        (verrou / "debut").write_text(str(int(time.time())), encoding="utf-8")
        code, sortie, _ = lab.rejouer()
        self.assertEqual(code, 5, sortie)
        self.assertIn(PREFIXE + "une autre passe est en cours", sans_horodatage(sortie).splitlines())
        self.assertFalse(lab.resultats.exists())
        self.assertEqual(lab.appels("lanceur"), 0)


class SuiteRougeRejoueeSeule(Base):
    PHRASE = re.compile(re.escape(PREFIXE) + r"rejeu de release : (\S+) : (\S+) : rouge, suite rejouée seule à (\d\d:\d\d:\d\d) : (verte|rouge)")

    def phrases(self, sortie):
        return [m.groups() for m in (self.PHRASE.fullmatch(ligne) for ligne in sans_horodatage(sortie).splitlines()) if m]

    def test_rouge_puis_verte_seule(self):                                          # « Red, then green alone »
        lab = self.lab
        lab.lanceur([premier(("watch_index", "python"), annonces=[ANNONCE]), seule(2, "watch_index")])
        code, sortie, _ = lab.rejouer()
        self.assertEqual(code, 0, sortie)
        self.assertEqual(lab.appels("lanceur"), 2)
        self.assertEqual(lab.arguments(2), ["watch_index"])
        (ligne,) = lab.lignes_resultats()
        self.assertEqual((ligne[4], ligne[7], ligne[8]), ("rouge non reproduit", "", "watch_index"))
        ((suite, test, heure, resultat),) = self.phrases(sortie)
        self.assertEqual((suite, test, resultat), ("watch_index", "test_m.C.t2", "verte"))
        (rouge,) = self.lignes_rouges()
        self.assertEqual(rouge, [ligne[0], lab.sommet(), heure, "watch_index", "test_m.C.t2", "verte"])
        self.assertEqual(stat.S_IMODE(os.stat(self.rouges).st_mode), 0o600)

    def test_rouge_deux_fois(self):                                                 # « Red twice »
        lab = self.lab
        lab.lanceur([premier(("watch_index", "python"), annonces=[ANNONCE]), seule(2, "watch_index", rouge=True), seule(3, "watch_index")])
        code, sortie, _ = lab.rejouer()
        self.assertEqual(code, 0, sortie)
        self.assertEqual(lab.appels("lanceur"), 2, "jamais un troisième passage")
        (ligne,) = lab.lignes_resultats()
        self.assertEqual((ligne[4], ligne[7], ligne[8]), ("rouge confirmé", "watch_index", ""))
        (rouge,) = self.lignes_rouges()
        self.assertEqual(rouge[3:], ["watch_index", "test_m.C.t2", "rouge"])

    def test_lancement_seul_refuse_confirme_le_rouge(self):                        # « Launch alone refused »
        lab = self.lab
        lab.lanceur([premier(("watch_index", "python"), annonces=[ANNONCE]), {"code": 5}])
        code, sortie, _ = lab.rejouer()
        self.assertEqual(code, 0, sortie)
        self.assertEqual(lab.appels("lanceur"), 2)
        (ligne,) = lab.lignes_resultats()
        self.assertEqual((ligne[4], ligne[7], ligne[8]), ("rouge confirmé", "watch_index", ""))

    def test_deux_suites_rouges_chacune_son_lancement(self):                        # « Two red suites »
        lab = self.lab
        lab.lanceur([premier(("alpha", "python"), ("beta", "python")), seule(2, "alpha"), seule(3, "beta", rouge=True)])
        code, sortie, _ = lab.rejouer()
        self.assertEqual(code, 0, sortie)
        self.assertEqual(lab.appels("lanceur"), 3)
        self.assertEqual([lab.arguments(2), lab.arguments(3)], [["alpha"], ["beta"]])
        (ligne,) = lab.lignes_resultats()
        self.assertEqual((ligne[4], ligne[7], ligne[8]), ("rouge confirmé", "beta", "alpha"))
        self.assertEqual([(r[3], r[5]) for r in self.lignes_rouges()], [("alpha", "verte"), ("beta", "rouge")])

    def test_deux_tests_rouges_d_une_suite_deux_lignes_un_seul_lancement(self):
        lab = self.lab
        lab.lanceur([premier(("watch_index", "python"), annonces=[ANNONCE + " test_m.C.t3"]), seule(2, "watch_index")])
        code, sortie, _ = lab.rejouer()
        self.assertEqual(code, 0, sortie)
        self.assertEqual(lab.arguments(2), ["watch_index"])
        self.assertEqual([r[4] for r in self.lignes_rouges()], ["test_m.C.t2", "test_m.C.t3"])

    def test_suite_shell_rouge_sans_test_nomme(self):                               # « Red suite with no named test »
        lab = self.lab
        lab.lanceur([premier(("pre_push", "shell")), seule(2, "pre_push", genre="shell")])
        code, sortie, _ = lab.rejouer()
        self.assertEqual(code, 0, sortie)
        (rouge,) = self.lignes_rouges()
        self.assertEqual(rouge[3:], ["pre_push", "pre_push", "verte"])

    def test_deux_rejeux_une_seule_ligne_d_en_tete(self):
        lab = self.lab
        lab.lanceur([premier(("watch_index", "python"), annonces=[ANNONCE]), seule(2, "watch_index"),
                     premier(("watch_index", "python"), annonces=[ANNONCE]), seule(4, "watch_index")])
        lab.lancer(arguments=("--release-replay",))
        lab.rejouer()
        self.assertEqual(self.rouges.read_text(encoding="utf-8").count(ENTETE_ROUGES), 1)
        self.assertEqual(len(self.lignes_rouges()), 2)

    def test_fichier_des_rouges_non_inscriptible_code_4_sans_ligne_de_resultat(self):   # « File of reds not writable »
        lab = self.lab
        self.rouges.mkdir(parents=True)
        lab.lanceur([premier(("watch_index", "python"), annonces=[ANNONCE]), seule(2, "watch_index")])
        code, sortie, _ = lab.rejouer()
        self.assertEqual(code, 4, sortie)
        self.assertIn(NON_INSCRITS, sans_horodatage(sortie).splitlines())
        self.assertEqual(lab.lignes_resultats(), [])


class FirstRunRedsAreNeverLost(Base):
    """Every test red at a finished first run is in release-reds.tsv, whatever ends the replay; a suite never replayed alone is never « verte »."""

    def results_by_suite(self):
        seen = {}
        for row in self.lignes_rouges():
            seen.setdefault(row[3], []).append(row[5])
        return seen

    def test_train_during_the_replay_then_green_retry_keeps_both_reds(self):
        lab = self.lab
        lab.lanceur([premier(("alpha", "python"), ("beta", "python")), seule(2, "alpha"), seule(3, "beta"),
                     {"code": 0, "lignes": [ligne_durees("ESSAI-4", nom, "python", "2.0", "ok") for nom in ("alpha", "beta", "gamma")]}],
                    dormir={3: 8})
        lab.garde([0])
        lab.npm(0)
        # the train is announced once, as soon as the replay of beta alone is running: no race on the number of reads
        lab.lecteur([0])
        lab._ecrire_script("lecteur", 'd="$(dirname "$0")"\nif [ -f "$d/lanceur.pret.3" ] && [ ! -f "$d/train.vu" ]; then : > "$d/train.vu"; exit 4; fi\nexit 0\n')
        code, sortie, _ = lab.rejouer()
        self.assertEqual(code, 0, sortie)
        self.assertTrue((lab.faux / "lanceur.term.3").exists(), "the replay of beta alone was not stopped")
        self.assertEqual(lab.appels("lanceur"), 4)
        self.assertEqual([ligne[4] for ligne in lab.lignes_resultats()], ["vert"])
        self.assertTrue(self.rouges.exists(), "the reds of the stopped attempt are lost: no release-reds.tsv")
        seen = self.results_by_suite()
        self.assertEqual(sorted(seen), ["alpha", "beta"])
        self.assertIn("verte", seen["alpha"])
        self.assertEqual(set(seen["beta"]), {"rouge"})

    def test_replay_alone_ending_impossible_still_records_the_red_suite(self):
        lab = self.lab
        lab.lanceur([premier(("alpha", "python"), ("beta", "python")), seule(2, "alpha"), {"code": 3}])
        code, sortie, _ = lab.rejouer()
        self.assertEqual(lab.appels("lanceur"), 3, sortie)
        (ligne,) = lab.lignes_resultats()
        self.assertEqual((ligne[4], ligne[5]), ("impossible", "lanceur"))
        self.assertEqual(self.results_by_suite(), {"alpha": ["verte"], "beta": ["rouge"]})


class PasseProgrammeeInchangee(AvecLourde):
    def test_la_passe_programmee_rejoue_le_test_et_n_inscrit_rien_au_rejeu_de_release(self):   # « Only the failed test is relaunched »
        lab = self.lab
        lab.doublure("mac", [{"code": 1, "lignes": ["TOTAL : 6 tests dans 2 suites · 1 suite(s) en échec : a · durée totale 3,0 s", "run_all : tests en échec : a : test_m.C.t2"]},
                             {"code": 0, "lignes": MAC_VERT}])
        code, sortie, _ = self.lancer()
        self.assertEqual(code, 0, sortie)
        self.assertEqual((lab.faux / "mac.args.2").read_text(encoding="utf-8").split(), ["a--test_m--C--t2"])
        self.assertFalse((lab.job / "release-reds.tsv").exists())

    def test_the_scheduled_pass_plays_the_noted_ranges(self):
        lab = self.lab
        pending = lab.donnees / "ci" / "range_scan-pending.tsv"
        pending.parent.mkdir(parents=True, exist_ok=True)
        tip = "0" * 40   # a missing tip: recorded by pm_range_scan itself, whatever the scan tool would say
        pending.write_text(f"{lab.sommet()}\t{tip}\tfeat/x\n", encoding="utf-8")
        code, sortie, _ = self.lancer()
        self.assertEqual(code, 0, sortie)
        self.assertFalse(pending.exists(), sortie)
        rows = (lab.job / "range-scan.tsv").read_text(encoding="utf-8").splitlines()[1:]
        self.assertEqual([row.split("\t")[1:3] for row in rows], [[tip, "introuvable"]])


if __name__ == "__main__":
    unittest.main()
