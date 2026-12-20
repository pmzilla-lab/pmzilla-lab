"""
Change test-strategy-escapes (design D2 ; spec tooling-test-escapes, « The learned links are committed to a tracked table pushed by the push envelope »).
Niveau suite (echappements). Scenarios : « Learned commit », « A budget exit leaves the list intact », « Fourteen days removes the line », plus : table triee sans doublon, aucun lien retire, rien a commiter.
Un depot jetable sur la branche apprentissage/<AAAAMMJJ> (le worktree de Janus), un dossier de donnees jetable ; jamais le vrai depot. Interface : aide_echappements.py.

    bash tests/run_all.sh echappements
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide_echappements import Banc, installer_socle, lignes_donnees  # noqa: E402

TABLE = "# liens appris\ntools/a.py\tmanual\n"


class AvecAppliquer(unittest.TestCase):
    def installer(self, jour="2026-12-20", entree="2026-12-10", table=TABLE, durees=None, suites=("manual", "outils_figes", "select_suites")):
        self.b = Banc(self)
        self.jour = jour
        self.branche = "apprentissage/" + jour.replace("-", "")
        installer_socle(self.b, suites, entree, table, self.branche)
        self.b.durees(durees or {"manual": 10, "outils_figes": 20, "select_suites": 15})
        self.tete = self.b.git("rev-parse", "HEAD")

    def appliquer(self, *supplement):
        return self.b.outil("appliquer", "--donnees", self.b.donnees, "--jour", self.jour, "--root", self.b.depot, "--configuration", self.b.conf, *supplement)

    def table(self):
        return lignes_donnees((self.b.depot / "tests" / "select_suites_appris.tsv").read_text(encoding="utf-8"))

    def liste(self):
        return lignes_donnees((self.b.depot / "tests" / "socle_poussee.txt").read_text(encoding="utf-8"))

    def nombre_de_commits(self):
        return int(self.b.git("rev-list", "--count", "HEAD"))


class CommitApprentissage(AvecAppliquer):
    def test_scenario_un_commit_ajoute_le_seul_lien_absent_avec_son_message(self):
        self.installer()
        self.b.en_attente(self.jour, [("tools/a.py", "manual"), ("tools/b.py", "outils_figes")])
        avant = self.nombre_de_commits()
        r = self.appliquer()
        self.assertEqual(r.code, 0, r.texte)
        self.assertEqual(self.nombre_de_commits(), avant + 1, "un seul commit")
        self.assertEqual(self.b.git("log", "-1", "--format=%s"), "apprentissage : 1 liens, 0 sorties du socle (nuit 2026-12-20)")
        self.assertEqual(self.b.git("rev-parse", "--abbrev-ref", "HEAD"), self.branche)
        self.assertEqual(self.table(), ["tools/a.py\tmanual", "tools/b.py\toutils_figes"])
        self.assertEqual(self.b.git("diff", "--name-only", "HEAD~1", "HEAD").splitlines(), ["tests/select_suites_appris.tsv"], "le plancher n'est pas touche : aucune sortie")
        diff = [l for l in self.b.git("diff", "-U0", "HEAD~1", "HEAD", "--", "tests/select_suites_appris.tsv").splitlines() if l.startswith(("+", "-")) and not l.startswith(("+++", "---"))]
        self.assertEqual(diff, ["+tools/b.py\toutils_figes"], "le seul lien ajoute, aucun retire")

    def test_la_table_est_triee_sans_doublon(self):
        self.installer(table="tools/z.py\tmanual\ntools/a.py\toutils_figes\n")
        self.b.en_attente(self.jour, [("tools/m.py", "manual"), ("tools/a.py", "outils_figes")])
        r = self.appliquer()
        self.assertEqual(r.code, 0, r.texte)
        self.assertEqual(self.table(), ["tools/a.py\toutils_figes", "tools/m.py\tmanual", "tools/z.py\tmanual"])

    def test_aucun_lien_existant_n_est_retire(self):
        self.installer(table="tools/a.py\tmanual\ntools/old.py\tselect_suites\n")
        self.b.en_attente(self.jour, [("tools/b.py", "manual")])
        self.appliquer()
        self.assertEqual(self.table(), ["tools/a.py\tmanual", "tools/b.py\tmanual", "tools/old.py\tselect_suites"])

    def test_rien_a_ajouter_ni_a_retirer_pas_de_commit_code_0(self):
        self.installer()
        self.b.en_attente(self.jour, [("tools/a.py", "manual")])
        r = self.appliquer()
        self.assertEqual(r.code, 0, r.texte)
        self.assertIn("apprentissage : rien à commiter", r.sortie.splitlines())
        self.assertEqual(self.b.git("rev-parse", "HEAD"), self.tete)

    def test_sans_fichier_en_attente_pas_de_commit_code_0(self):
        self.installer()
        r = self.appliquer()
        self.assertEqual(r.code, 0, r.texte)
        self.assertIn("apprentissage : rien à commiter", r.sortie.splitlines())
        self.assertEqual(self.b.git("rev-parse", "HEAD"), self.tete)


class SortiesDuSocle(AvecAppliquer):
    def test_scenario_une_sortie_de_budget_laisse_la_liste_intacte(self):
        self.installer(durees={"manual": 57, "outils_figes": 20, "select_suites": 15})
        r = self.appliquer()
        self.assertEqual(r.code, 0, r.texte)
        self.assertIn("apprentissage : rien à commiter", r.sortie.splitlines())
        self.assertIn("manual", self.liste())
        self.assertEqual(self.b.git("rev-parse", "HEAD"), self.tete)
        sans_budget = self.b.socle(self.jour)
        self.assertEqual(sans_budget.code, 0, sans_budget.texte)
        self.assertEqual([s["suite"] for s in sans_budget.json()["sorties"]], ["manual"])
        self.b.configuration(socle_budget_s=100)
        retour = self.b.socle(self.jour)
        self.assertEqual(retour.code, 0, retour.texte)
        self.assertIn("manual", retour.json()["socle"], "manual revient quand le budget monte a 100")
        self.assertEqual(retour.json()["sorties"], [])

    def test_une_suite_sans_mesure_n_est_jamais_effacee_de_la_liste(self):
        self.installer(durees={"manual": 10, "select_suites": 15})
        r = self.appliquer()
        self.assertEqual(r.code, 0, r.texte)
        self.assertIn("outils_figes", self.liste())
        self.assertEqual(self.b.git("rev-parse", "HEAD"), self.tete)

    def test_scenario_quatorze_jours_retire_la_seule_ligne_de_la_suite(self):
        self.installer(jour="2027-01-03", entree="2026-12-20")
        self.b.prises(("2027-01-02", "manual"), ("2027-01-02", "select_suites"))
        r = self.appliquer()
        self.assertEqual(r.code, 0, r.texte)
        self.assertEqual(self.b.git("log", "-1", "--format=%s"), "apprentissage : 0 liens, 1 sorties du socle (nuit 2027-01-03)")
        self.assertEqual(self.b.git("rev-parse", "--abbrev-ref", "HEAD"), "apprentissage/20270103")
        self.assertEqual(self.liste(), ["manual", "select_suites"])
        self.assertEqual(self.b.git("diff", "--name-only", "HEAD~1", "HEAD").splitlines(), ["tests/socle_poussee.txt"], "le fichier du plancher seul")
        diff = [l for l in self.b.git("diff", "-U0", "HEAD~1", "HEAD").splitlines() if l.startswith(("+", "-")) and not l.startswith(("+++", "---"))]
        self.assertEqual(diff, ["-outils_figes"])

    def test_la_sortie_de_budget_n_est_pas_comptee_ni_ecrite_avec_celle_des_quatorze_jours(self):
        self.installer(jour="2027-01-03", entree="2026-12-20", durees={"manual": 57, "outils_figes": 20, "select_suites": 15})
        self.b.prises(("2027-01-02", "manual"), ("2027-01-02", "select_suites"))
        r = self.appliquer()
        self.assertEqual(r.code, 0, r.texte)
        self.assertEqual(self.b.git("log", "-1", "--format=%s"), "apprentissage : 0 liens, 1 sorties du socle (nuit 2027-01-03)")
        self.assertEqual(self.liste(), ["manual", "select_suites"], "outils_figes (14 jours) part, manual (budget) reste dans la liste")

    def test_liens_et_sortie_dans_un_seul_commit(self):
        self.installer(jour="2027-01-03", entree="2026-12-20")
        self.b.prises(("2027-01-02", "manual"), ("2027-01-02", "select_suites"))
        self.b.en_attente(self.jour, [("tools/b.py", "manual")])
        avant = self.nombre_de_commits()
        r = self.appliquer()
        self.assertEqual(r.code, 0, r.texte)
        self.assertEqual(self.nombre_de_commits(), avant + 1)
        self.assertEqual(self.b.git("log", "-1", "--format=%s"), "apprentissage : 1 liens, 1 sorties du socle (nuit 2027-01-03)")


if __name__ == "__main__":
    unittest.main()
