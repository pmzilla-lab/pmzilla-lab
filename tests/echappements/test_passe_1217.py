"""
Passe de nuit avancee du 17/12 (decision de l'auteur 17:06 ; constats d'Argus argus-bugs.md N2 a N5, argus-securite.md S3) : tests ecrits avant le code, rouges sur main (0e330a9da).
Niveau suite (echappements). Doublures : depot jetable (faux selecteur), dossier de donnees jetable ; jamais le vrai depot ni le vrai dossier de donnees.

  N2 apprendre ecarte les suites que le releve avant poussee de l'arbre de la poussee dit lancees (produit.lancees), au lieu de ne se fier qu'a une selection recalculee.
  N3 socle lit le fichier de durees de RUN_ALL_DURATIONS quand la variable est posee, comme le lanceur.
  N4 une ligne abimee d'un <jour>.tsv ou une date impossible de socle.tsv ne met pas le plancher en liste entiere : ligne ignoree, signalee par la ligne du matin.
  N5 socle lit la liste du plancher a main (git show main:tests/socle_poussee.txt), pas dans l'arbre de la branche.
  S3 une valeur de poussees.tsv qui n'est pas un SHA de 40 hexadecimaux est refusee (ligne ignoree) : aucune option Git n'atteint git diff ni le selecteur.

Hypotheses (Pénélope, reversibles oui) : H-1 le releve est <donnees>/ci/avant-poussee/<arbre>.json, <arbre> commencant par l'arbre court (colonne 5 de poussees.tsv) ; H-2 la ligne du matin
signale une ligne ignoree par une ligne qui commence par « échappements : » et contient « ignorée » ; H-3 `main` est la branche locale main du depot de la racine.

    bash tests/run_all.sh echappements
"""
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide_echappements import ENTETE_DUREES, DANS_LA_FENETRE, JOUR, OUTIL, Banc, duree, installer_socle  # noqa: E402

SUITES = ["manual", "outils_figes", "select_suites"]


class AvecPoussee(unittest.TestCase):
    def setUp(self):
        self.b = Banc(self)
        self.avant = self.b.base
        self.apres = self.b.valider("tools/a.py")
        self.b.preuve_lourde()
        self.b.poussees([(DANS_LA_FENETRE, self.avant, self.apres, "poussee")])
        self.b.repondre(self.avant, self.apres, 0, ["outils_figes"])

    def releve(self, lancees, arbre=None):
        arbre = arbre or self.apres[:12] + "0" * 28
        chemin = self.b.donnees / "ci" / "avant-poussee" / (arbre + ".json")
        self.b.ecrire(chemin, json.dumps({"format": 1, "arbre": arbre, "base": self.avant, "debut": "2026-12-19T14:00:00", "duree_s": 40, "gardes": "0",
                                          "produit": {"lancees": list(lancees), "coupees": []}, "masquage": None, "verdict": "vert"}))


class SuitesLanceesAvantPoussee(AvecPoussee):
    def test_une_suite_lancee_verte_avant_la_poussee_n_est_pas_apprise(self):          # N2
        self.releve(["manual", "outils_figes"])
        r = self.b.apprendre("manual,outils_figes")
        self.assertEqual(r.code, 0, r.texte)
        self.assertEqual(self.b.liens(), [], "manual a ete lancee (plancher ou reste) avant la poussee : ce n'est pas un echappement du selecteur")

    def test_une_suite_absente_du_releve_reste_apprise(self):                          # temoin
        self.releve(["alpha"])
        r = self.b.apprendre("manual,outils_figes")
        self.assertEqual(r.code, 0, r.texte)
        self.assertEqual([(p, s) for p, s, _ in self.b.liens()], [("tools/a.py", "manual")])

    def test_sans_releve_le_comportement_d_avant_est_garde(self):                      # temoin
        r = self.b.apprendre("manual,outils_figes")
        self.assertEqual(r.code, 0, r.texte)
        self.assertEqual([(p, s) for p, s, _ in self.b.liens()], [("tools/a.py", "manual")])


class ValeursDuJournalDesPoussees(AvecPoussee):
    def poussee_forgee(self, avant, apres):
        self.b.poussees([(DANS_LA_FENETRE, avant, apres, "poussee")])
        self.b.repondre(avant, apres, 0, [])

    def test_une_option_git_au_champ_avant_est_refusee(self):                          # S3
        cible = self.b.tmp / "pwn"
        self.poussee_forgee("--output=" + str(cible), self.apres)
        r = self.b.apprendre("manual")
        self.assertEqual(r.code, 0, r.texte)
        self.assertEqual(list(self.b.tmp.glob("pwn*")), [], "aucun fichier ecrit par une option de git diff")
        self.assertFalse([a for a in self.b.appels_selecteur() if "--output" in a], "l'option n'atteint pas le selecteur")
        self.assertEqual(self.b.liens(), [])

    def test_une_option_git_au_champ_apres_est_refusee(self):                          # S3
        cible = self.b.tmp / "pwn2"
        self.poussee_forgee(self.avant, "--output=" + str(cible))
        r = self.b.apprendre("manual")
        self.assertEqual(r.code, 0, r.texte)
        self.assertEqual(list(self.b.tmp.glob("pwn2*")), [])
        self.assertFalse([a for a in self.b.appels_selecteur() if "--output" in a])

    def test_une_valeur_qui_n_est_pas_un_sha_de_40_hexadecimaux_est_refusee(self):     # S3
        for valeur in (self.apres[:12], "HEAD", self.apres.upper(), self.apres[:39] + "g"):
            with self.subTest(valeur=valeur):
                self.poussee_forgee(self.avant, valeur)
                n = len(self.b.appels_selecteur())
                r = self.b.apprendre("manual")
                self.assertEqual(r.code, 0, r.texte)
                self.assertEqual(len(self.b.appels_selecteur()), n, "le selecteur n'est pas lance pour une valeur qui n'est pas un SHA complet")
                self.assertEqual(self.b.liens(), [])

    def test_une_poussee_bien_formee_reste_apprise(self):                              # temoin
        self.b.poussees([(DANS_LA_FENETRE, self.avant, self.apres, "poussee")])
        self.b.repondre(self.avant, self.apres, 0, [])
        self.b.apprendre("manual")
        self.assertEqual([(p, s) for p, s, _ in self.b.liens()], [("tools/a.py", "manual")])


class AvecSocle(unittest.TestCase):
    def installer(self, entree="2026-12-20"):
        self.b = Banc(self)
        installer_socle(self.b, SUITES, entree)

    def socle(self, jour="2026-12-25", **env):
        e = {"PATH": os.environ.get("PATH", ""), "HOME": str(self.b.tmp), "LC_ALL": "C", "TZ": "Europe/Paris", **env}
        p = subprocess.run([sys.executable, "-I", str(OUTIL), "socle", "--donnees", str(self.b.donnees), "--root", str(self.b.depot), "--jour", jour, "--configuration", str(self.b.conf), "--json"],
                           capture_output=True, text=True, stdin=subprocess.DEVNULL, cwd=str(self.b.tmp), env=e)
        return p


class DureesDuLanceur(AvecSocle):
    def fichier_durees(self):
        f = self.b.tmp / "autres" / "durees.tsv"
        self.b.ecrire(f, "\n".join([ENTETE_DUREES, *(duree(s, d) for s, d in {"manual": 10, "outils_figes": 20, "select_suites": 15}.items())]) + "\n")
        return f

    def test_run_all_durations_pose_le_plancher_lit_ce_fichier(self):                  # N3
        self.installer()
        f = self.fichier_durees()
        p = self.socle(RUN_ALL_DURATIONS=str(f))
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        j = json.loads(p.stdout)
        self.assertEqual((j["socle"], j["sorties"], j["duree_s"]), (SUITES, [], 45), "les durees du fichier de la variable sont celles du plancher")

    def test_sans_la_variable_le_fichier_du_dossier_de_donnees_est_lu(self):                 # temoin
        self.installer()
        p = self.socle()
        self.assertEqual(json.loads(p.stdout)["socle"], [], "aucune duree dans le dossier de donnees : toutes sans mesure")


class SourcesAbimees(AvecSocle):
    def test_une_ligne_a_quatre_colonnes_dans_un_jour_tsv_n_empeche_pas_le_plancher(self):   # N4
        self.installer()
        self.b.durees({"manual": 10, "outils_figes": 20, "select_suites": 15})
        self.b.ecrire(self.b.donnees / "echappements" / "2026-12-24.tsv", "tools/a.py\tmanual\tabcdef0\ntools/b\tc.py\tmanual\tabcdef0\n")
        p = self.socle()
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertEqual(json.loads(p.stdout)["socle"], SUITES, "ligne ignoree, pas de liste entiere")

    def test_une_date_impossible_dans_socle_tsv_est_ignoree(self):                       # N4
        self.installer()
        self.b.durees({"manual": 10, "outils_figes": 20, "select_suites": 15})
        self.b.ecrire(self.b.donnees / "echappements" / "socle.tsv", "2026-02-30\tmanual\tabcdef012345\n2026-12-24\toutils_figes\tabcdef012345\n")
        p = self.socle()
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertEqual(json.loads(p.stdout)["socle"], SUITES)

    def test_la_ligne_du_matin_signale_la_ligne_ignoree_sans_planter(self):               # N4 : signalee
        self.installer()
        self.b.ecrire(self.b.donnees / "echappements" / (JOUR + ".tsv"), "tools/a.py\tmanual\tabcdef0\ntools/b\tc.py\tmanual\tabcdef0\n")
        r = self.b.ligne_matin()
        self.assertEqual(r.code, 0, r.texte)
        lignes = r.sortie.splitlines()
        self.assertIn("échappements : 1 liens appris (nuit %s)" % JOUR, lignes, "la ligne bien formee reste")
        self.assertTrue([l for l in lignes if l.startswith("échappements :") and "ignorée" in l], lignes)


class ListeALaMain(AvecSocle):
    def test_une_branche_qui_reduit_la_liste_ne_reduit_pas_son_plancher(self):           # N5
        self.installer()
        self.b.durees({"manual": 10, "outils_figes": 20, "select_suites": 15})
        self.b.git("checkout", "-q", "-b", "feat/x")
        self.b.ecrire(self.b.depot / "tests" / "socle_poussee.txt", "# plancher\nmanual\n")
        self.b.git("add", "-A")
        self.b.git("-c", "commit.gpgsign=false", "commit", "-q", "-m", "reduit le plancher")
        p = self.socle()
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertEqual(json.loads(p.stdout)["socle"], SUITES, "la liste lue est celle de main")

    def test_sur_main_la_liste_de_l_arbre_est_celle_de_main(self):                       # temoin
        self.installer()
        self.b.durees({"manual": 10, "outils_figes": 20, "select_suites": 15})
        self.assertEqual(json.loads(self.socle().stdout)["socle"], SUITES)


if __name__ == "__main__":
    unittest.main()
