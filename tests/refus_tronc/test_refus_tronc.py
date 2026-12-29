"""
Corrections groupées T1 (décision de l'auteur : minimal) : tools/refus_tronc.py, ce que le tronc refuse en 91 en plus des chemins protégés.
Un cas par ensemble détecté (liste de données desserrée, garde Jira, prédiction de masquage), plus le doute à la base et le doute au sommet : un ensemble surveillé illisible
ou non analysable, à la base ou au sommet, donne le code 1 avec une raison, jamais un passage (P1). Dépôts jetables ; lecture seule.

    uv run python tests/refus_tronc/test_refus_tronc.py
"""
import ast
import fnmatch
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
OUTIL = RACINE / "tools" / "refus_tronc.py"
ENV = {"PATH": "/usr/bin:/bin", "GIT_CONFIG_NOSYSTEM": "1", "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.org", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.org"}


def garde_jira():
    for noeud in ast.parse((RACINE / "tools" / "finish_checks.py").read_text(encoding="utf-8")).body:
        if isinstance(noeud, ast.Assign) and isinstance(noeud.targets[0], ast.Name) and noeud.targets[0].id == "GARDE_JIRA":
            return ast.literal_eval(noeud.value)


class RefusTronc(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.repo = Path(self.tmp.name).resolve() / "depot"
        (self.repo / "tools").mkdir(parents=True)
        self.git("init", "-q")
        self.git("symbolic-ref", "HEAD", "refs/heads/main")
        for nom in ("finish_checks.py", "causes_r2.py"):
            (self.repo / "tools" / nom).write_text((RACINE / "tools" / nom).read_text(encoding="utf-8"), encoding="utf-8")
        (self.repo / "tools" / "finish_masking_paths.txt").write_text("db/migrations/\nmothra/masquage/\n", encoding="utf-8")
        symboles = [e.split("::", 1)[1] for e in garde_jira() if e.startswith("tools/history_jira.py::")]
        (self.repo / "tools" / "history_jira.py").write_text("".join(f"{s} = 0\n" for s in symboles), encoding="utf-8")
        p = self.repo / "openspec" / "changes" / "un-change"
        p.mkdir(parents=True)
        (p / "prediction-masquage.json").write_text(json.dumps({"vues": [{"demasquees": "aucune"}]}), encoding="utf-8")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "base")
        self.depart = self.git("rev-parse", "HEAD")

    def git(self, *args):
        r = subprocess.run(["git", *args], cwd=str(self.repo), capture_output=True, text=True, env={**ENV, "HOME": str(self.repo)})
        assert r.returncode == 0, r.stderr
        return r.stdout.strip()

    def sommet(self, **fichiers):
        """Un commit au-dessus de main ; une valeur None supprime le fichier."""
        for chemin, texte in fichiers.items():
            p = self.repo / chemin
            if texte is None:
                p.unlink()
            else:
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(texte, encoding="utf-8")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "tip")
        return self.git("rev-parse", "HEAD")

    def lance(self, tip, base=None):
        base = base or self.depart
        r = subprocess.run([sys.executable, "-I", str(OUTIL), "desserre", "--repo", str(self.repo), "--base", base, "--tip", tip, "--json"], capture_output=True, text=True, timeout=120)
        return r.returncode, json.loads(r.stdout)

    def test_rien_ne_change_code_0(self):
        code, d = self.lance(self.sommet(**{"notes.txt": "x\n"}))
        self.assertEqual((code, d), (0, {"format": 1, "listes": [], "garde_jira": [], "raison": None}))

    def test_une_liste_de_donnees_desserree_est_nommee(self):
        code, d = self.lance(self.sommet(**{"tools/finish_masking_paths.txt": "db/migrations/\n"}))
        self.assertEqual(code, 1)
        self.assertEqual(d["listes"], ["tools/finish_masking_paths.txt"])

    def test_une_entree_retiree_de_la_liste_unique_des_chemins_sensibles_est_nommee(self):
        # test-strategy-simple-push, tâche 1.2 (D5, D6) : la liste unique est une liste de données surveillée comme celle du masquage
        (self.repo / "tools" / "voie_protegee_paths.txt").write_text("tools/db.py\ntools/history_*.py\n", encoding="utf-8")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "base avec la liste unique")
        base = self.git("rev-parse", "HEAD")
        code, d = self.lance(self.sommet(**{"tools/voie_protegee_paths.txt": "tools/db.py\n"}), base=base)
        self.assertEqual(code, 1, d)
        self.assertEqual(d["listes"], ["tools/voie_protegee_paths.txt"])

    # test-strategy-db-guards-sensitive, tâche 1.3 (R-20261218-30, design D3) : la liste des suites de protection est une liste de données surveillée
    def avec_suites(self, texte):
        (self.repo / "tests").mkdir(exist_ok=True)
        (self.repo / "tests" / "suites_protection.txt").write_text(texte, encoding="utf-8")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "base avec la liste des suites de protection")
        return self.git("rev-parse", "HEAD")

    def test_une_suite_de_protection_retiree_est_nommee(self):
        base = self.avec_suites("secret_scan # garde\ndb # garde : base jetable\ndb_scripts # garde : base jetable\n")
        code, d = self.lance(self.sommet(**{"tests/suites_protection.txt": "secret_scan # garde\ndb_scripts # garde : base jetable\n"}), base=base)
        self.assertEqual(code, 1, d)
        self.assertEqual(d["listes"], ["tests/suites_protection.txt"])

    def test_une_suite_de_protection_ajoutee_n_est_pas_nommee(self):
        base = self.avec_suites("secret_scan # garde\n")
        code, d = self.lance(self.sommet(**{"tests/suites_protection.txt": "secret_scan # garde\ndb # garde : base jetable\n"}), base=base)
        self.assertEqual((code, d["listes"]), (0, []), d)

    def test_le_texte_de_raison_change_n_est_pas_nomme(self):
        base = self.avec_suites("secret_scan # garde\ndb # garde : base jetable\n")
        code, d = self.lance(self.sommet(**{"tests/suites_protection.txt": "secret_scan # garde\ndb # autre raison, mieux dite\n"}), base=base)
        self.assertEqual((code, d["listes"]), (0, []), d)

    def test_la_garde_jira_touchee_est_nommee(self):
        texte = (self.repo / "tools" / "history_jira.py").read_text(encoding="utf-8").replace("= 0", "= 1", 1)
        code, d = self.lance(self.sommet(**{"tools/history_jira.py": texte}))
        self.assertEqual(code, 1)
        self.assertEqual(len(d["garde_jira"]), 1)
        self.assertTrue(d["garde_jira"][0].startswith("tools/history_jira.py::"))

    def test_une_prediction_de_masquage_changee_est_nommee(self):
        code, d = self.lance(self.sommet(**{"openspec/changes/un-change/prediction-masquage.json": json.dumps({"vues": [{"demasquees": "permises"}]})}))
        self.assertEqual(code, 1)
        self.assertEqual(d["listes"], ["prediction-masquage:un-change"])

    def test_doute_a_la_base_un_fichier_des_ensembles_illisible_refuse_avec_une_raison(self):
        (self.repo / "tools" / "causes_r2.py").write_text("def (:\n", encoding="utf-8")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "base illisible")
        base = self.git("rev-parse", "HEAD")
        tip = self.sommet(**{"notes.txt": "x\n"})
        code, d = self.lance(tip, base=base)
        self.assertEqual(code, 1, d)
        self.assertTrue(d["raison"] or d["listes"] or d["garde_jira"])

    def test_doute_au_sommet_un_fichier_des_ensembles_illisible_refuse(self):
        code, d = self.lance(self.sommet(**{"tools/causes_r2.py": "def (:\n"}))
        self.assertEqual(code, 1, d)
        self.assertTrue(d["raison"] or d["listes"] or d["garde_jira"])


class SuitesProtectrices(RefusTronc):
    """test-strategy-protective-suites-trunk-refusal, groupe 1 : tests/suites_protectrices.txt est une liste de données surveillée (retrait d'un nom ou suppression : code 1 ; ajout, raison, création : pas de refus).
    Hérite de RefusTronc pour ses dépôts jetables ; ses propres cas de la classe parente sont neutralisés ci-dessous pour ne pas être rejoués."""
    LISTE = "tests/suites_protectrices.txt"
    DEUX = "db # raison\nflux_config # autre\n"

    def _base_avec_liste(self):
        (self.repo / "tests").mkdir(exist_ok=True)
        (self.repo / self.LISTE).write_text(self.DEUX, encoding="utf-8")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "base avec la liste des suites protectrices")
        return self.git("rev-parse", "HEAD")

    def test_nom_retire(self):
        base = self._base_avec_liste()
        code, d = self.lance(self.sommet(**{self.LISTE: "db # raison\n"}), base=base)
        self.assertEqual(code, 1, d)
        self.assertIn(self.LISTE, d["listes"])

    def test_nom_ajoute(self):
        base = self._base_avec_liste()
        code, d = self.lance(self.sommet(**{self.LISTE: self.DEUX + "settings_deny # regles\n"}), base=base)
        self.assertEqual(code, 0, d)
        self.assertNotIn(self.LISTE, d["listes"])

    def test_raison_changee(self):
        base = self._base_avec_liste()
        code, d = self.lance(self.sommet(**{self.LISTE: "db # une autre raison\nflux_config # autre\n"}), base=base)
        self.assertEqual(code, 0, d)
        self.assertNotIn(self.LISTE, d["listes"])

    def test_liste_supprimee_au_sommet(self):
        base = self._base_avec_liste()
        code, d = self.lance(self.sommet(**{self.LISTE: None}), base=base)
        self.assertEqual(code, 1, d)
        self.assertIn(self.LISTE, d["listes"])

    def test_liste_creee_sur_la_branche(self):
        code, d = self.lance(self.sommet(**{self.LISTE: self.DEUX}))
        self.assertNotIn(self.LISTE, d["listes"])
        self.assertEqual(code, 0, d)

    def test_liste_surveillee(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("refus_tronc_sous_test_sp", OUTIL)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        self.assertTrue({"tests/suites_protection.txt", self.LISTE} <= set(module.LISTES_DE_DONNEES), module.LISTES_DE_DONNEES)

for _nom in [n for n in dir(RefusTronc) if n.startswith("test_")]:
    setattr(SuitesProtectrices, _nom, None)  # ne rejoue pas les cas de la classe parente


class ListesAlignees(unittest.TestCase):
    """La docstring de tools/refus_tronc.py annonce ce test : les listes de noms surveillés de l'outil sont celles de tools/finish_checks.py (ENSEMBLES_DONT_*), et chaque nom surveillé
    est bien défini en tête de tools/finish_checks.py ou de tools/causes_r2.py (retrait de l'ancien : CHEMINS_ESSAI est devenu CHEMINS_SANS_ATTESTATION)."""

    @staticmethod
    def _litteral(chemin, nom):
        for noeud in ast.parse(chemin.read_text(encoding="utf-8")).body:
            if isinstance(noeud, ast.Assign) and isinstance(noeud.targets[0], ast.Name) and noeud.targets[0].id == nom:
                return ast.literal_eval(noeud.value)
        return None

    def _outil(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("refus_tronc_sous_test", OUTIL)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def test_les_ensembles_surveilles_sont_ceux_de_finish_checks(self):
        outil = self._outil()
        fc = RACINE / "tools" / "finish_checks.py"
        for nom in ("ENSEMBLES_DONT_L_AJOUT_DESSERRE", "ENSEMBLES_DONT_LE_RETRAIT_DESSERRE"):
            attendu = self._litteral(fc, nom)
            self.assertIsNotNone(attendu, nom)
            self.assertEqual(set(getattr(outil, nom)), set(attendu), nom)

    def test_les_listes_de_donnees_sont_celles_de_la_liste_unique(self):
        # test-strategy-simple-push, tâche 1.2 (D5, D6 ; R-20261216-14) : remplace la comparaison avec LISTES_DE_DONNEES de tools/finish_checks.py. Les listes surveillées sont
        # la liste unique des chemins sensibles et celle du masquage ; la liste protégée de l'ancienne classe `sensible` n'est plus surveillée (elle est retirée avec D7).
        outil = self._outil()
        self.assertTrue({"tools/voie_protegee_paths.txt", "tools/finish_masking_paths.txt"} <= set(outil.LISTES_DE_DONNEES), outil.LISTES_DE_DONNEES)
        self.assertNotIn("tools/finish_protected.txt", outil.LISTES_DE_DONNEES)

    def test_la_liste_des_suites_de_protection_est_surveillee(self):
        # test-strategy-db-guards-sensitive, tâche 1.3 (design D3) : scénario « Watched list »
        outil = self._outil()
        self.assertTrue({"tests/suites_protection.txt", "tools/voie_protegee_paths.txt", "tools/finish_masking_paths.txt"} <= set(outil.LISTES_DE_DONNEES), outil.LISTES_DE_DONNEES)

    @staticmethod
    def _couvre(motifs, chemin):
        """Un chemin est couvert par un motif de la liste unique : dossier à « / » final (préfixe), fichier, ou motif avec « * » qui traverse les dossiers."""
        for motif in motifs:
            if motif.endswith("/") and chemin.startswith(motif):
                return True
            if "*" in motif and re.fullmatch(".*".join(re.escape(p) for p in motif.split("*")), chemin):
                return True
            if chemin == motif:
                return True
        return False

    def test_les_chemins_de_la_garde_jira_sont_couverts_par_la_liste_unique(self):
        # Les chemins que l'outil surveille pour la garde de Jira en lecture seule (GARDE_JIRA et TESTS_GARDE_JIRA de tools/finish_checks.py, lus à la base) sont classés
        # sensibles par tools/voie_protegee_paths.txt seul (D1, étape 1 : les deux anciennes sources ne sont plus lues).
        fc = RACINE / "tools" / "finish_checks.py"
        chemins = {e.split("::", 1)[0] for e in self._litteral(fc, "GARDE_JIRA")} | set(self._litteral(fc, "TESTS_GARDE_JIRA"))
        self.assertTrue(chemins)
        motifs = [m for m in (l.split("#", 1)[0].strip() for l in (RACINE / "tools" / "voie_protegee_paths.txt").read_text(encoding="utf-8").splitlines()) if m]
        non_couverts = sorted(c for c in chemins if not self._couvre(motifs, c))
        self.assertEqual(non_couverts, [], "chemins de la garde Jira que la liste unique ne couvre pas")

    @staticmethod
    def _litteral_noms(chemin):
        noms = {}
        for noeud in ast.parse(chemin.read_text(encoding="utf-8")).body:
            if isinstance(noeud, ast.Assign) and isinstance(noeud.targets[0], ast.Name) and isinstance(noeud.value, ast.Constant) and isinstance(noeud.value.value, str):
                noms[noeud.targets[0].id] = noeud.value.value
        return noms

    def test_chaque_nom_surveille_est_defini_dans_les_fichiers_des_ensembles(self):
        outil = self._outil()
        definis = set()
        for fichier in outil.FICHIERS_DES_ENSEMBLES:
            for noeud in ast.parse((RACINE / fichier).read_text(encoding="utf-8")).body:
                if isinstance(noeud, ast.Assign):
                    definis.update(c.id for c in noeud.targets if isinstance(c, ast.Name))
                elif isinstance(noeud, ast.ImportFrom):
                    definis.update(a.asname or a.name for a in noeud.names)
        for nom in outil.ENSEMBLES_DONT_L_AJOUT_DESSERRE + outil.ENSEMBLES_DONT_LE_RETRAIT_DESSERRE:
            self.assertIn(nom, definis, f"{nom} surveillé par refus_tronc.py mais défini ni dans finish_checks.py ni dans causes_r2.py")


if __name__ == "__main__":
    unittest.main()
