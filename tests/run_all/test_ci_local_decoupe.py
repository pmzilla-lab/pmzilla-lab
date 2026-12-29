"""
Le découpage de la suite ci_local en quatre suites shell (change workflow-pruning, design E-D9, R-20261204-16 ; tâches 2.2 à 2.5) : chacune est dans tests/suites_mac.txt avec sa raison, dans SANS_CHEVAUCHEMENT de
tests/run_all.sh avec sa raison (sauf ci_local, qui en sort : test-strategy-ci-local-overlap, trois suites listées : ci_local_base, ci_local_e2e, ci_local_index), dans tests/suites_shell.txt avec un script qui existe ; les fixtures partagées sont dans un seul fichier sourcé ; `cle` reste en dernier de ci_local_index ; aucune assertion n'est
perdue (le nombre de cas verifie du fichier d'avant, 395, ne baisse pas).

    bash tests/run_all.sh run_all

Niveau G : lit les vrais fichiers du dépôt, rien n'est lancé. Remplace : rien (preuve neuve). Retrait : avec le découpage.
"""
import re
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
SUITES = ("ci_local", "ci_local_base", "ci_local_e2e", "ci_local_index")
SCRIPTS = {"ci_local": "tests/ci_local/test_ci_local.sh", "ci_local_base": "tests/ci_local/test_ci_local_base.sh", "ci_local_e2e": "tests/ci_local/test_ci_local_e2e.sh",
           "ci_local_index": "tests/ci_local/test_ci_local_index.sh"}
CAS_AVANT_LE_DECOUPAGE = 395   # lignes d'appel « verifie "… » de tests/ci_local/test_ci_local.sh avant le découpage (tâche 2.1) ; la ligne de définition de la fonction ne compte pas


def lire(chemin: str) -> str:
    return (RACINE / chemin).read_text(encoding="utf-8")


class ListesDuLanceur(unittest.TestCase):
    def test_chaque_suite_est_dans_la_liste_du_mac_avec_sa_raison(self):
        lignes = [l for l in lire("tests/suites_mac.txt").splitlines() if l and not l.startswith("#")]
        for suite in SUITES:
            correspondantes = [l for l in lignes if l.startswith(f"{suite}:shell")]
            self.assertEqual(len(correspondantes), 1, suite)
            self.assertRegex(correspondantes[0], rf"^{suite}:shell # \S.{{15,}}", f"{suite} : raison obligatoire")

    def test_chaque_suite_est_dans_la_liste_sans_chevauchement_avec_sa_raison(self):
        # Assertion modifiée : ci_local n'est plus une entrée de SANS_CHEVAUCHEMENT (son cas d'interruption est dans ci_local_base), les trois autres gardent leur entrée avec raison,
        # test-strategy-ci-local-overlap (R-20261204-16 amendée, 20/12 15:43). Avant : les quatre suites, ci_local comprise.
        bloc = re.search(r"^SANS_CHEVAUCHEMENT=\(\n(.*?)^\)", lire("tests/run_all.sh"), re.S | re.M).group(1)
        entrees = [l.strip() for l in bloc.splitlines() if l.strip() and not l.strip().startswith("#")]
        for suite in ("ci_local_base", "ci_local_e2e", "ci_local_index"):
            correspondantes = [l for l in entrees if l.startswith(f"{suite}:shell")]
            self.assertEqual(len(correspondantes), 1, suite)
            self.assertRegex(correspondantes[0], rf"^{suite}:shell\s+# \S.{{15,}}", f"{suite} : raison obligatoire")
        self.assertEqual([l for l in entrees if re.match(r"ci_local:shell\b", l)], [], "ci_local:shell n'est pas une entrée de la liste")

    def test_chaque_suite_a_son_script_dans_la_liste_des_suites_shell(self):
        lignes = [l.split() for l in lire("tests/suites_shell.txt").splitlines() if l.strip() and not l.startswith("#")]
        par_nom = {l[1]: l for l in lignes}
        for suite in SUITES:
            self.assertIn(suite, par_nom)
            self.assertEqual(par_nom[suite][0], SCRIPTS[suite])
            self.assertEqual(par_nom[suite][2], "bash")
            self.assertTrue((RACINE / SCRIPTS[suite]).is_file(), SCRIPTS[suite])
        self.assertEqual(par_nom["ci_local_mesure"][0], "tests/ci_local/test_mesure_masquage.sh", "la suite de la mesure du masquage ne change pas")

    def test_la_liste_des_suites_shell_reste_triee_par_chemin(self):
        chemins = [l.split()[0] for l in lire("tests/suites_shell.txt").splitlines() if l.strip() and not l.startswith("#")]
        self.assertEqual(chemins, sorted(chemins))


class ScriptsDecoupes(unittest.TestCase):
    def test_les_fixtures_sont_dans_un_seul_fichier_source(self):
        self.assertTrue((RACINE / "tests/ci_local/aide_ci_local.sh").is_file())
        for suite in SUITES:
            self.assertIn('. "$(dirname "$0")/aide_ci_local.sh"', lire(SCRIPTS[suite]), suite)
        texte = lire("tests/ci_local/aide_ci_local.sh")
        for definition in ("verifie()", "nouveau_depot()", "lance()", "construire_image()", "tenir_place()", "lacher_places()"):
            self.assertIn(definition, texte)
        for suite in SUITES:
            for definition in ("verifie()", "nouveau_depot()"):
                self.assertNotIn(definition, lire(SCRIPTS[suite]), f"{suite} ne redéfinit pas {definition}")

    def test_aucune_assertion_n_est_perdue_par_le_decoupage(self):
        total = sum(1 for s in SUITES for ligne in lire(SCRIPTS[s]).splitlines() if 'verifie "' in ligne)
        self.assertGreaterEqual(total, CAS_AVANT_LE_DECOUPAGE)

    def test_chaque_suite_a_ses_cas_et_son_verdict_de_fin(self):
        for suite in SUITES:
            texte = lire(SCRIPTS[suite])
            self.assertGreater(len(re.findall(r'^\s*verifie "', texte, re.M)), 10, suite)
            self.assertTrue(texte.rstrip().endswith('[ "$ko" -eq 0 ]'), suite)

    def test_cle_reste_en_dernier_de_ci_local_index(self):
        texte = lire(SCRIPTS["ci_local_index"])
        dernier = texte.rindex("lance cle")
        self.assertGreater(dernier, texte.rindex("ci_local places typées"), "cle vient après les cas de places typées")
        self.assertNotIn("lance cle", "".join(lire(SCRIPTS[s]) for s in SUITES if s != "ci_local_index"), "cle n'est que dans ci_local_index")
        self.assertIn("ci/Dockerfile", texte[texte.rindex("RUN true # cle") - 200:texte.rindex("RUN true # cle") + 200])

    def test_les_bandes_sont_reparties_comme_la_conception(self):
        self.assertIn("passage.sh", lire(SCRIPTS["ci_local_base"]))
        self.assertIn("phase e2e", lire(SCRIPTS["ci_local_e2e"]))
        self.assertIn("run --index", lire(SCRIPTS["ci_local_index"]))
        self.assertIn("--help", lire(SCRIPTS["ci_local"]))


if __name__ == "__main__":
    unittest.main()
