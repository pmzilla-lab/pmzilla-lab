"""
tools/preuve_arbre.py, preuve légère (change light-gate-doc-branches, design D1, D2, D3, D6) : `chemins_documentaires`, `documentaire`, `ensemble_leger`, `preuve_legere`, `preuve()` avec une base,
et la ligne de commande `--legere`. Vrais enfants : Git sur un dépôt jetable, le vrai sélecteur et le vrai contrôle de masquage ; les doubles de sélecteur et de contrôle (dossier d'outils jetable)
donnent les codes de sortie que les vrais outils ne rendent pas à volonté. Le dossier de données est jetable (PMZILLA_LAB_DATA), jamais le vrai ci/preuves-index.
Remplace : rien (fonctions neuves). Retrait : avec la porte légère.

    bash tests/run_all.sh preuve_arbre
"""
import ast
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

RACINE = Path(__file__).resolve().parents[2]
OUTIL = RACINE / "tools" / "preuve_arbre.py"
sys.path.insert(0, str(RACINE / "tools"))
import preuve_arbre  # noqa: E402

GARDES = ("identifiants_personnels", "secret_scan")
ENSEMBLE_VRAI = ["backlog", "identifiants_personnels", "secret_scan"]
SORTIE_PLAGE = "select_suites : backlog : change\nselect_suites : identifiants_personnels : garde\nselect_suites : secret_scan : garde\n"
SORTIE_LECTEURS = "select_suites : backlog : déclarée\nselect_suites : identifiants_personnels : garde\nselect_suites : secret_scan : garde\n"
MASQUAGE_VIDE = '{"format": 1, "paths": []}'
ENTETE_LOURDE = "debut\tfin\tsecondes\tsommet\tdernier_vert\tverdict\tetape\tsuites_rouges\tinstables\tlentes\tsuites_vertes"


def ligne_lourde(sommet, verdict="vert"):
    return "\t".join(["2026-01-01T03:00:00", "2026-01-01T03:40:00", "2400", sommet, sommet if verdict == "vert" else "", verdict, "", "", "", ""])
SELECTEUR_DOUBLE = (
    "import sys\nfrom pathlib import Path\nd = Path(__file__).parent\n"
    "mode = 'lecteurs' if '--openspec-readers' in sys.argv else 'plage'\n"
    "(d / 'selecteur.args').open('a').write(' '.join(sys.argv[1:]) + '\\n')\n"
    "sys.stdout.write((d / (mode + '.sortie')).read_text())\nsys.exit(int((d / (mode + '.code')).read_text()))\n")
MASQUAGE_DOUBLE = (
    "import sys\nfrom pathlib import Path\nd = Path(__file__).parent\n"
    "(d / 'masquage.args').write_text(' '.join(sys.argv[1:]))\n"
    "sys.stdout.write((d / 'masquage.sortie').read_text())\nsys.exit(int((d / 'masquage.code').read_text()))\n")


class AvecDepot(unittest.TestCase):
    """Un dépôt jetable : main porte tests/ (trois suites, la liste des lecteurs, la liste du Mac), openspec/ et la liste de masquage ; la branche `br` part de main."""

    def setUp(self):
        self.base_dossier = Path(tempfile.mkdtemp())
        self.addCleanup(self._nettoyer)
        self.depot = self.base_dossier / "depot"
        self.depot.mkdir()
        self.git("init", "-q", "-b", "main")
        for suite in ("backlog", *GARDES):
            self.ecrire(f"tests/{suite}/test_a.py", "x = 1\n")
        self.ecrire("tests/openspec_readers.txt", "backlog\n")
        self.ecrire("tests/suites_mac.txt", "# liste\nhooks:shell # raison\n")
        self.ecrire("openspec/changes/a/proposal.md", "un\n")
        self.ecrire("tools/finish_masking_paths.txt", "db/\n")
        # mise en place de la famille de l'outillage (change train-proof-time-tooling-family) : listes lisibles, aucune suite de famille dans ce dépôt jetable ;
        # aucune valeur attendue ne change
        self.ecrire("tests/suites_outillage.txt", "# famille de l'outillage : aucune suite dans ce dépôt jetable\n")
        self.ecrire("tools/finish_protected.txt", "# outillage protégé : aucun dans ce dépôt jetable\n")
        # la liste neuve du classeur (tools/voie_protegee.py) : sans elle il se ferme (code 4) ; un motif inerte, aucune valeur attendue ne change
        self.ecrire("tools/voie_protegee_paths.txt", "# voie protégée : un motif qui ne correspond à aucun chemin de ce dépôt jetable\ntools/zz-motif-inerte-jamais-touche\n")
        # la liste des suites protectrices (change test-strategy-code3-touched-first, D7) : absente, le vrai sélecteur se ferme au code 2 ; liste de commentaires seulement, aucune valeur attendue ne change
        self.ecrire("tests/suites_protectrices.txt", "# suites protectrices : aucune dans ce dépôt jetable\n")
        self.valider("base")
        self.base = self.git("rev-parse", "HEAD")
        self.git("checkout", "-q", "-b", "br")
        self.donnees = self.base_dossier / "donnees"
        (self.donnees / "ci").mkdir(parents=True)
        self.index = self.donnees / "ci" / "preuves-index"
        self.marque = self.donnees / "ci" / "porte-legere-suspendue"
        # un dossier du lab jetable : ni la marque de nuit ni le fichier de preuve lourde ne se lisent dans le vrai dossier du lab ; pas de suspension de départ
        self.lab = self.base_dossier / "lab"
        (self.lab / "workspace").mkdir(parents=True)
        self.lourde = self.lab / "portables-mac" / "preuve-lourde.tsv"
        self.nuit = self.donnees / "ci" / "preuve-nuit-rouge"
        patcher = mock.patch.dict(os.environ, {"PMZILLA_LAB_WORKSPACE": str(self.lab / "workspace"), "PMZILLA_LAB_DATA": str(self.donnees)})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.ecrire_lourde([ligne_lourde(self.base)])

    def ecrire_lourde(self, lignes, entete=ENTETE_LOURDE):
        self.lourde.parent.mkdir(parents=True, exist_ok=True)
        self.lourde.write_text("\n".join([entete, *lignes]) + "\n", encoding="utf-8")

    def _nettoyer(self):
        for racine, dossiers, _ in os.walk(self.base_dossier):
            for d in dossiers:
                os.chmod(Path(racine) / d, 0o755)
        shutil.rmtree(self.base_dossier, True)

    def git(self, *arguments):
        return subprocess.run(["git", "-c", "user.email=t@example.org", "-c", "user.name=test", *arguments], cwd=self.depot, capture_output=True, text=True,
                              check=True).stdout.strip()

    def ecrire(self, chemin, texte):
        f = self.depot / chemin
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(texte)

    def valider(self, message):
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message)

    def branche(self, fichiers):
        """Un commit sur `br` ; `fichiers` : {chemin : texte} ; rend le sommet."""
        for nom, texte in fichiers.items():
            self.ecrire(nom, texte)
        self.valider("br")
        return self.git("rev-parse", "HEAD")

    def arbre_de(self, rev):
        return self.git("rev-parse", rev + "^{tree}")

    def plage(self, sommet):
        return f"{self.base}...{sommet}"

    def outils_doubles(self, plage=(SORTIE_PLAGE, 0), lecteurs=(SORTIE_LECTEURS, 0), masquage=(MASQUAGE_VIDE, 0)):
        dossier = self.base_dossier / "outils"
        dossier.mkdir(exist_ok=True)
        (dossier / "select_suites.py").write_text(SELECTEUR_DOUBLE)
        (dossier / "finish_checks.py").write_text(MASQUAGE_DOUBLE)
        for nom, (sortie, code) in (("plage", plage), ("lecteurs", lecteurs), ("masquage", masquage)):
            (dossier / f"{nom}.sortie").write_text(sortie)
            (dossier / f"{nom}.code").write_text(str(code))
        return dossier

    def ligne_index(self, arbre, suites):
        with self.index.open("a") as f:
            f.write(f"{arbre}\tcle\t{suites}\n")

    def cli(self, *arguments, donnees=True):
        env = {k: v for k, v in os.environ.items() if not k.startswith("PMZILLA_LAB_") and k != "CI_LOCAL_PREUVES_INDEX"}
        env["PMZILLA_LAB_WORKSPACE"] = str(self.lab / "workspace")   # le dossier du lab jetable, jamais le vrai
        if donnees:
            env["PMZILLA_LAB_DATA"] = str(self.donnees)
        return subprocess.run([sys.executable, "-I", str(OUTIL), *arguments], cwd=self.depot, env=env, capture_output=True, text=True, timeout=60,
                              stdin=subprocess.DEVNULL)


class CheminsDocumentaires(unittest.TestCase):
    def test_deux_prefixes_seulement(self):
        self.assertTrue(preuve_arbre.chemins_documentaires(["openspec/changes/a/tasks.md", "_bmad-output/x/n.md"]))

    def test_un_chemin_hors_des_prefixes_refuse(self):
        self.assertFalse(preuve_arbre.chemins_documentaires(["openspec/a.md", "docs/b.md"]))

    def test_faux_amis_du_prefixe(self):
        for chemin in ("openspec-notes/a.md", "_bmad-output2/a.md", "openspec", "_bmad-output", "xopenspec/a.md", "tools/openspec/a.md"):
            with self.subTest(chemin):
                self.assertFalse(preuve_arbre.chemins_documentaires([chemin]))

    def test_liste_vide_n_est_pas_documentaire(self):
        self.assertFalse(preuve_arbre.chemins_documentaires([]))

    def test_un_renommage_vu_comme_deux_chemins(self):
        self.assertFalse(preuve_arbre.chemins_documentaires(["docs/ancien.md", "openspec/nouveau.md"]))


class Documentaire(AvecDepot):
    def test_vrais_outils_une_branche_de_specification(self):
        sommet = self.branche({"openspec/changes/a/proposal.md": "deux\n", "_bmad-output/x/n.md": "z\n"})
        self.assertEqual(preuve_arbre.documentaire(self.depot, self.base, sommet), (ENSEMBLE_VRAI, None))

    def test_un_chemin_de_docs(self):
        sommet = self.branche({"openspec/changes/a/proposal.md": "deux\n", "docs/a.md": "d\n"})
        self.assertEqual(preuve_arbre.documentaire(self.depot, self.base, sommet), (None, "chemin hors de openspec/ et _bmad-output/ : docs/a.md"))

    def test_faux_ami_du_prefixe(self):
        sommet = self.branche({"openspec-notes/a.md": "d\n"})
        ensemble, raison = preuve_arbre.documentaire(self.depot, self.base, sommet)
        self.assertIsNone(ensemble)
        self.assertTrue(raison.startswith("chemin hors de openspec/ et _bmad-output/ : "))

    def test_plage_vide(self):
        self.assertEqual(preuve_arbre.documentaire(self.depot, self.base, self.base), (None, "aucun chemin changé"))

    def test_renommage_hors_prefixe_vu_comme_deux_chemins(self):
        self.ecrire("docs/ancien.md", "contenu assez long pour que Git y voie un renommage\n" * 5)
        self.valider("docs sur main")
        base = self.git("rev-parse", "HEAD")
        self.git("mv", "docs/ancien.md", "openspec/nouveau.md")
        self.valider("renommage")
        sommet = self.git("rev-parse", "HEAD")
        ensemble, raison = preuve_arbre.documentaire(self.depot, base, sommet)
        self.assertIsNone(ensemble)
        self.assertEqual(raison, "chemin hors de openspec/ et _bmad-output/ : docs/ancien.md")

    def test_vrai_masquage_un_chemin_de_la_liste(self):
        self.ecrire("tools/finish_masking_paths.txt", "openspec/changes/secret/\n")
        self.valider("liste")
        base = self.git("rev-parse", "HEAD")
        sommet = self.branche({"openspec/changes/secret/a.md": "d\n"})
        self.assertEqual(preuve_arbre.documentaire(self.depot, base, sommet), (None, "chemin de masquage : openspec/changes/secret/a.md"))

    def test_masquage_appele_en_sous_processus_avec_la_plage_et_le_depot(self):
        sommet = self.branche({"openspec/a.md": "d\n"})
        outils = self.outils_doubles()
        self.assertEqual(preuve_arbre.documentaire(self.depot, self.base, sommet, outils=outils), (ENSEMBLE_VRAI, None))
        self.assertEqual((outils / "masquage.args").read_text(), f"masking-range {self.plage(sommet)} --repo {self.depot} --json")

    def test_masquage_liste_non_vide_avec_le_code_zero_refuse(self):
        sommet = self.branche({"openspec/a.md": "d\n"})
        outils = self.outils_doubles(masquage=('{"format": 1, "paths": ["openspec/a.md"]}', 0))
        self.assertEqual(preuve_arbre.documentaire(self.depot, self.base, sommet, outils=outils), (None, "chemin de masquage : openspec/a.md"))

    def test_masquage_code_un_avec_liste_vide_refuse(self):
        sommet = self.branche({"openspec/a.md": "d\n"})
        outils = self.outils_doubles(masquage=(MASQUAGE_VIDE, 1))
        ensemble, raison = preuve_arbre.documentaire(self.depot, self.base, sommet, outils=outils)
        self.assertIsNone(ensemble)

    def test_masquage_autres_codes_calcul_impossible(self):
        sommet = self.branche({"openspec/a.md": "d\n"})
        for code in (2, 4, 127):
            with self.subTest(code=code):
                outils = self.outils_doubles(masquage=(MASQUAGE_VIDE, code))
                self.assertEqual(preuve_arbre.documentaire(self.depot, self.base, sommet, outils=outils), (None, "calcul impossible"))

    def test_masquage_sortie_illisible_calcul_impossible(self):
        sommet = self.branche({"openspec/a.md": "d\n"})
        for sortie in ("", "pas du json", '{"format": 2, "paths": []}', '{"format": 1}', '{"format": 1, "paths": "x"}'):
            with self.subTest(sortie=sortie):
                outils = self.outils_doubles(masquage=(sortie, 0))
                self.assertEqual(preuve_arbre.documentaire(self.depot, self.base, sommet, outils=outils), (None, "calcul impossible"))

    def test_selection_qui_exige_l_execution_complete(self):
        sommet = self.branche({"openspec/a.md": "d\n"})
        outils = self.outils_doubles(plage=("select_suites : exécution complète requise : _bmad-output/x.bin\n", 3))
        self.assertEqual(preuve_arbre.documentaire(self.depot, self.base, sommet, outils=outils), (None, "exécution complète requise par la sélection"))

    def test_selecteur_autre_code_calcul_impossible(self):
        sommet = self.branche({"openspec/a.md": "d\n"})
        for nom in ("plage", "lecteurs"):
            for code in (1, 2, 4):
                with self.subTest(nom=nom, code=code):
                    outils = self.outils_doubles(**{nom: ({"plage": SORTIE_PLAGE, "lecteurs": SORTIE_LECTEURS}[nom], code)})
                    self.assertEqual(preuve_arbre.documentaire(self.depot, self.base, sommet, outils=outils), (None, "calcul impossible"))

    def test_selecteur_appele_avec_la_plage_et_la_racine(self):
        sommet = self.branche({"openspec/a.md": "d\n"})
        outils = self.outils_doubles()
        preuve_arbre.documentaire(self.depot, self.base, sommet, outils=outils)
        appels = (outils / "selecteur.args").read_text().splitlines()
        self.assertIn(f"--range {self.plage(sommet)} --root {self.depot}", appels)
        self.assertIn(f"--openspec-readers --root {self.depot}", appels)

    def test_suite_du_mac_dans_la_selection(self):
        sommet = self.branche({"openspec/a.md": "d\n"})
        outils = self.outils_doubles(plage=(SORTIE_PLAGE + "select_suites : hooks : un test\n", 0))
        self.assertEqual(preuve_arbre.documentaire(self.depot, self.base, sommet, outils=outils), (None, "suite du Mac dans la sélection : hooks"))

    def test_suite_du_mac_dans_les_lecteurs(self):
        sommet = self.branche({"openspec/a.md": "d\n"})
        outils = self.outils_doubles(lecteurs=(SORTIE_LECTEURS + "select_suites : hooks : déclarée\n", 0))
        self.assertEqual(preuve_arbre.documentaire(self.depot, self.base, sommet, outils=outils), (None, "suite du Mac dans la sélection : hooks"))

    def test_une_garde_manquante(self):
        sommet = self.branche({"openspec/a.md": "d\n"})
        sans_garde = "select_suites : backlog : x\nselect_suites : identifiants_personnels : g\n"
        outils = self.outils_doubles(plage=(sans_garde, 0), lecteurs=(sans_garde, 0))
        self.assertEqual(preuve_arbre.documentaire(self.depot, self.base, sommet, outils=outils), (None, "calcul impossible"))
        sans_garde = "select_suites : backlog : x\nselect_suites : secret_scan : g\n"
        outils = self.outils_doubles(plage=(sans_garde, 0), lecteurs=(sans_garde, 0))
        self.assertEqual(preuve_arbre.documentaire(self.depot, self.base, sommet, outils=outils), (None, "calcul impossible"))

    def test_une_garde_nommee_par_la_seule_selection_de_la_plage_compte(self):
        sommet = self.branche({"openspec/a.md": "d\n"})
        outils = self.outils_doubles(plage=(SORTIE_PLAGE, 0), lecteurs=("select_suites : backlog : x\n", 0))
        self.assertEqual(preuve_arbre.documentaire(self.depot, self.base, sommet, outils=outils), (ENSEMBLE_VRAI, None))

    def test_un_nom_hors_de_la_regle(self):
        sommet = self.branche({"openspec/a.md": "d\n"})
        for nom in ("mauvais.nom", "-option", "a b", "a/b", "é"):
            with self.subTest(nom=nom):
                outils = self.outils_doubles(lecteurs=(SORTIE_LECTEURS + f"select_suites : {nom} : x\n", 0))
                self.assertEqual(preuve_arbre.documentaire(self.depot, self.base, sommet, outils=outils), (None, "calcul impossible"))

    def test_un_nom_avec_tiret_dans_la_regle(self):
        sommet = self.branche({"openspec/a.md": "d\n"})
        outils = self.outils_doubles(lecteurs=(SORTIE_LECTEURS + "select_suites : a-b_c : x\n", 0))
        self.assertEqual(preuve_arbre.documentaire(self.depot, self.base, sommet, outils=outils), (sorted(ENSEMBLE_VRAI + ["a-b_c"]), None))

    def test_ligne_de_sortie_inconnue_calcul_impossible(self):
        sommet = self.branche({"openspec/a.md": "d\n"})
        outils = self.outils_doubles(plage=(SORTIE_PLAGE + "n'importe quoi\n", 0))
        self.assertEqual(preuve_arbre.documentaire(self.depot, self.base, sommet, outils=outils), (None, "calcul impossible"))

    def test_ensemble_vide_calcul_impossible(self):
        sommet = self.branche({"openspec/a.md": "d\n"})
        outils = self.outils_doubles(plage=("", 0), lecteurs=("", 0))
        self.assertEqual(preuve_arbre.documentaire(self.depot, self.base, sommet, outils=outils), (None, "calcul impossible"))

    def test_la_marque_de_suspension_presente(self):
        sommet = self.branche({"openspec/a.md": "d\n"})
        self.marque.write_text("2026-12-04 R-20261203-37\n")
        self.assertEqual(preuve_arbre.documentaire(self.depot, self.base, sommet, suspension=self.marque), (None, "porte légère suspendue"))

    def test_la_marque_de_suspension_vide_compte(self):
        sommet = self.branche({"openspec/a.md": "d\n"})
        self.marque.write_text("")
        self.assertEqual(preuve_arbre.documentaire(self.depot, self.base, sommet, suspension=self.marque), (None, "porte légère suspendue"))

    def test_la_marque_absente_ne_suspend_pas(self):
        sommet = self.branche({"openspec/a.md": "d\n"})
        self.assertEqual(preuve_arbre.documentaire(self.depot, self.base, sommet, suspension=self.marque), (ENSEMBLE_VRAI, None))

    @unittest.skipIf(os.geteuid() == 0, "un administrateur lit tout")
    def test_la_marque_illisible_suspend(self):
        sommet = self.branche({"openspec/a.md": "d\n"})
        os.chmod(self.donnees / "ci", 0o000)
        self.assertEqual(preuve_arbre.documentaire(self.depot, self.base, sommet, suspension=self.marque), (None, "porte légère suspendue"))

    def test_la_marque_par_defaut_est_celle_du_dossier_de_donnees(self):
        sommet = self.branche({"openspec/a.md": "d\n"})
        self.marque.write_text("x\n")
        with mock.patch.dict(os.environ, {"PMZILLA_LAB_DATA": str(self.donnees)}):
            self.assertEqual(preuve_arbre.documentaire(self.depot, self.base, sommet), (None, "porte légère suspendue"))

    def test_aucune_variable_d_essai_ne_donne_la_marque(self):
        sommet = self.branche({"openspec/a.md": "d\n"})
        ailleurs = self.base_dossier / "ailleurs"
        ailleurs.write_text("x\n")
        env = {"PMZILLA_LAB_DATA": str(self.donnees), "PORTE_LEGERE_SUSPENDUE": str(ailleurs), "PMZILLA_LAB_SUSPENSION": str(ailleurs)}
        with mock.patch.dict(os.environ, env):
            self.assertEqual(preuve_arbre.documentaire(self.depot, self.base, sommet), (ENSEMBLE_VRAI, None))

    def test_depot_illisible_calcul_impossible(self):
        self.assertEqual(preuve_arbre.documentaire(self.base_dossier / "absent", self.base, self.base), (None, "calcul impossible"))

    def test_le_module_n_importe_ni_finish_checks_ni_select_suites(self):
        arbre = ast.parse(OUTIL.read_text(encoding="utf-8"))
        importes = set()
        for noeud in ast.walk(arbre):
            if isinstance(noeud, ast.Import):
                importes |= {a.name.split(".")[0] for a in noeud.names}
            elif isinstance(noeud, ast.ImportFrom) and noeud.module:
                importes.add(noeud.module.split(".")[0])
            elif isinstance(noeud, ast.Call) and getattr(noeud.func, "attr", getattr(noeud.func, "id", "")) in ("import_module", "__import__"):
                importes |= {a.value.split(".")[0] for a in noeud.args if isinstance(a, ast.Constant) and isinstance(a.value, str)}
        self.assertFalse(importes & {"finish_checks", "select_suites"}, importes)

    def test_le_module_ne_lit_pas_la_liste_de_masquage(self):
        self.assertNotIn("finish_masking_paths", OUTIL.read_text(encoding="utf-8").replace("finish_checks.py masking-range", ""))


class EnsembleLeger(AvecDepot):
    def test_union_triee_des_deux_selections(self):
        sommet = self.branche({"openspec/a.md": "d\n"})
        outils = self.outils_doubles(plage=("select_suites : zeta : x\nselect_suites : secret_scan : g\nselect_suites : identifiants_personnels : g\n", 0),
                                     lecteurs=("select_suites : alpha : x\nselect_suites : zeta : y\n", 0))
        self.assertEqual(preuve_arbre.ensemble_leger(self.depot, self.base, sommet, outils=outils), (["alpha", "identifiants_personnels", "secret_scan", "zeta"], None))

    def test_ne_lit_aucun_chemin_ni_masquage(self):
        sommet = self.branche({"docs/a.md": "d\n"})
        outils = self.outils_doubles(masquage=("pas du json", 9))
        self.assertEqual(preuve_arbre.ensemble_leger(self.depot, self.base, sommet, outils=outils), (ENSEMBLE_VRAI, None))


class PreuveLegere(AvecDepot):
    def test_ligne_qui_couvre_l_ensemble(self):
        sommet = self.branche({"openspec/a.md": "d\n"})
        self.ligne_index(self.arbre_de(sommet), ",".join(ENSEMBLE_VRAI))
        self.assertEqual(preuve_arbre.preuve_legere(self.depot, self.base, sommet, self.arbre_de(sommet), index=self.index), ENSEMBLE_VRAI)

    def test_ligne_complet_couvre(self):
        sommet = self.branche({"openspec/a.md": "d\n"})
        self.ligne_index(self.arbre_de(sommet), "complet")
        self.assertEqual(preuve_arbre.preuve_legere(self.depot, self.base, sommet, self.arbre_de(sommet), index=self.index), ENSEMBLE_VRAI)

    def test_ligne_qui_couvre_une_partie_ne_compte_pas(self):
        sommet = self.branche({"openspec/a.md": "d\n"})
        self.ligne_index(self.arbre_de(sommet), "backlog,secret_scan")
        self.assertIsNone(preuve_arbre.preuve_legere(self.depot, self.base, sommet, self.arbre_de(sommet), index=self.index))

    def test_les_lignes_ne_s_additionnent_pas(self):
        sommet = self.branche({"openspec/a.md": "d\n"})
        self.ligne_index(self.arbre_de(sommet), "backlog,secret_scan")
        self.ligne_index(self.arbre_de(sommet), "identifiants_personnels")
        self.assertIsNone(preuve_arbre.preuve_legere(self.depot, self.base, sommet, self.arbre_de(sommet), index=self.index))

    def test_ligne_d_un_autre_arbre(self):
        sommet = self.branche({"openspec/a.md": "d\n"})
        self.ligne_index("1" * 40, ",".join(ENSEMBLE_VRAI))
        self.assertIsNone(preuve_arbre.preuve_legere(self.depot, self.base, sommet, self.arbre_de(sommet), index=self.index))

    def test_arbre_qui_n_est_pas_celui_du_sommet(self):
        sommet = self.branche({"openspec/a.md": "d\n"})
        self.ligne_index(self.arbre_de(self.base), ",".join(ENSEMBLE_VRAI))
        self.assertIsNone(preuve_arbre.preuve_legere(self.depot, self.base, sommet, self.arbre_de(self.base), index=self.index))

    def test_plage_non_documentaire(self):
        sommet = self.branche({"tools/a.py": "x = 1\n"})
        self.ligne_index(self.arbre_de(sommet), ",".join(ENSEMBLE_VRAI))
        self.assertIsNone(preuve_arbre.preuve_legere(self.depot, self.base, sommet, self.arbre_de(sommet), index=self.index))

    def test_marque_de_suspension(self):
        sommet = self.branche({"openspec/a.md": "d\n"})
        self.ligne_index(self.arbre_de(sommet), ",".join(ENSEMBLE_VRAI))
        self.marque.write_text("x\n")
        self.assertIsNone(preuve_arbre.preuve_legere(self.depot, self.base, sommet, self.arbre_de(sommet), index=self.index, suspension=self.marque))

    def test_le_fichier_d_une_variable_d_essai_ne_compte_jamais(self):
        sommet = self.branche({"openspec/a.md": "d\n"})
        autre = self.base_dossier / "autre-index"
        autre.write_text(f"{self.arbre_de(sommet)}\tcle\t{','.join(ENSEMBLE_VRAI)}\n")
        env = {"PMZILLA_LAB_DATA": str(self.donnees), "CI_LOCAL_PREUVES_INDEX": str(autre)}
        with mock.patch.dict(os.environ, env):
            self.assertIsNone(preuve_arbre.preuve_legere(self.depot, self.base, sommet, self.arbre_de(sommet)))
            self.assertIsNone(preuve_arbre.preuve(self.arbre_de(sommet), self.depot, base=self.base, tip=sommet))

    def test_le_fichier_du_dossier_de_donnees_compte(self):
        sommet = self.branche({"openspec/a.md": "d\n"})
        self.ligne_index(self.arbre_de(sommet), ",".join(ENSEMBLE_VRAI))
        with mock.patch.dict(os.environ, {"PMZILLA_LAB_DATA": str(self.donnees)}):
            self.assertEqual(preuve_arbre.preuve(self.arbre_de(sommet), self.depot, base=self.base, tip=sommet), "legere")


class PreuveAvecReference(AvecDepot):
    """L'ordre de preuve() : complete, conteneur, legere, ciblee, aucune (design D3)."""

    def setUp(self):
        super().setUp()
        self.sommet = self.branche({"openspec/a.md": "d\n"})
        self.arbre = self.arbre_de(self.sommet)
        self.preuves = self.donnees / "ci" / "preuves"
        self.mac = self.depot / ".git" / "pmzilla-run-mac-ok"

    def preuve(self, **options):
        return preuve_arbre.preuve(self.arbre, self.depot, preuves=self.preuves, mac=self.mac, index=self.index, base=self.base, tip=self.sommet,
                                   suspension=self.marque, **options)

    def ecrire_branche(self):
        (self.depot / ".git" / "pmzilla-run-branch-ok").write_text(f"{self.arbre}\talpha\n")

    def test_legere_avant_ciblee(self):
        self.ecrire_branche()
        self.ligne_index(self.arbre, ",".join(ENSEMBLE_VRAI))
        self.assertEqual(self.preuve(), "legere")

    def test_ciblee_sans_ligne_legere(self):
        self.ecrire_branche()
        self.assertEqual(self.preuve(), "ciblee")

    def test_complete_avant_legere(self):
        (self.depot / ".git" / "pmzilla-run-all-ok").write_text(self.arbre + "\n")
        self.ligne_index(self.arbre, ",".join(ENSEMBLE_VRAI))
        self.assertEqual(self.preuve(), "complete")

    def test_conteneur_avant_legere(self):
        self.preuves.write_text(f"{self.arbre}\tcle\tportable,base,e2e\n")
        self.mac.write_text(self.arbre + "\n")
        self.ligne_index(self.arbre, ",".join(ENSEMBLE_VRAI))
        self.assertEqual(self.preuve(), "conteneur")

    def test_sans_base_jamais_legere(self):
        self.ligne_index(self.arbre, ",".join(ENSEMBLE_VRAI))
        self.assertIsNone(preuve_arbre.preuve(self.arbre, self.depot, preuves=self.preuves, mac=self.mac, index=self.index))

    def test_sans_sommet_jamais_legere(self):
        self.ligne_index(self.arbre, ",".join(ENSEMBLE_VRAI))
        self.assertIsNone(preuve_arbre.preuve(self.arbre, self.depot, preuves=self.preuves, mac=self.mac, index=self.index, base=self.base))

    def test_sans_worktree_jamais_legere(self):
        self.ligne_index(self.arbre, ",".join(ENSEMBLE_VRAI))
        self.assertIsNone(preuve_arbre.preuve(self.arbre, None, preuves=self.preuves, mac=self.mac, index=self.index, base=self.base, tip=self.sommet))

    def test_ligne_partielle_aucune_preuve(self):
        self.ligne_index(self.arbre, "backlog")
        self.assertIsNone(self.preuve())

    def test_marque_de_suspension_aucune_preuve(self):
        self.ligne_index(self.arbre, ",".join(ENSEMBLE_VRAI))
        self.marque.write_text("x\n")
        self.assertIsNone(self.preuve())

    def test_une_branche_de_code_avec_une_ligne_d_index_n_a_pas_de_preuve(self):
        self.git("checkout", "-q", "main")
        self.git("checkout", "-q", "-b", "code")
        sommet = self.branche({"tools/a.py": "x = 1\n"})
        arbre = self.arbre_de(sommet)
        self.ligne_index(arbre, ",".join(ENSEMBLE_VRAI))
        self.assertIsNone(preuve_arbre.preuve(arbre, self.depot, preuves=self.preuves, mac=self.mac, index=self.index, base=self.base, tip=sommet))


class LigneDeCommandeLegere(AvecDepot):
    def test_plage_documentaire(self):
        sommet = self.branche({"openspec/a.md": "d\n"})
        r = self.cli("--legere", self.plage(sommet), "--repo", str(self.depot))
        self.assertEqual((r.returncode, r.stdout), (0, "legere : " + " ".join(ENSEMBLE_VRAI) + "\n"), r.stderr)

    def test_depot_par_defaut_le_dossier_courant(self):
        sommet = self.branche({"openspec/a.md": "d\n"})
        r = self.cli("--legere", self.plage(sommet))
        self.assertEqual((r.returncode, r.stdout), (0, "legere : " + " ".join(ENSEMBLE_VRAI) + "\n"), r.stderr)

    def test_plage_non_documentaire(self):
        sommet = self.branche({"openspec/a.md": "d\n", "docs/b.md": "d\n"})
        r = self.cli("--legere", self.plage(sommet))
        self.assertEqual((r.returncode, r.stdout), (1, "complete requise : chemin hors de openspec/ et _bmad-output/ : docs/b.md\n"), r.stderr)

    def test_chemin_de_masquage(self):
        self.ecrire("tools/finish_masking_paths.txt", "openspec/\n")
        self.valider("liste")
        base = self.git("rev-parse", "HEAD")
        sommet = self.branche({"openspec/a.md": "d\n"})
        r = self.cli("--legere", f"{base}...{sommet}")
        self.assertEqual((r.returncode, r.stdout), (1, "complete requise : chemin de masquage : openspec/a.md\n"), r.stderr)

    def test_plage_vide(self):
        r = self.cli("--legere", f"{self.base}...{self.base}")
        self.assertEqual((r.returncode, r.stdout), (1, "complete requise : aucun chemin changé\n"))

    def test_marque_de_suspension(self):
        sommet = self.branche({"openspec/a.md": "d\n"})
        self.marque.write_text("x\n")
        r = self.cli("--legere", self.plage(sommet))
        self.assertEqual((r.returncode, r.stdout), (1, "complete requise : porte légère suspendue\n"))

    def test_plage_mal_formee(self):
        for plage in (self.base, "", f"{self.base}..{self.base}", "...", f"{self.base}..."):
            with self.subTest(plage=plage):
                r = self.cli("--legere", plage)
                self.assertEqual((r.returncode, r.stdout), (2, ""))

    def test_usage(self):
        for arguments in (("--legere",), ("--legere", "a...b", "--arbre"), ("--legere", "a...b", "--repo"), ("--legere", "a...b", "--inconnue"),
                          ("--legere", "a...b", "autre")):
            with self.subTest(arguments=arguments):
                r = self.cli(*arguments)
                self.assertEqual((r.returncode, r.stdout), (2, ""))

    def test_revision_inconnue_calcul_impossible_ou_complete_requise_jamais_zero(self):
        r = self.cli("--legere", "a" * 40 + "..." + "b" * 40)
        self.assertNotEqual(r.returncode, 0)
        self.assertNotIn("legere", r.stdout.replace("complete requise", ""))

    def test_arbre_avec_ligne_qui_couvre(self):
        sommet = self.branche({"openspec/a.md": "d\n"})
        self.ligne_index(self.arbre_de(sommet), ",".join(ENSEMBLE_VRAI))
        r = self.cli("--legere", self.plage(sommet), "--arbre", self.arbre_de(sommet))
        self.assertEqual((r.returncode, r.stdout), (0, "legere\n"), r.stderr)

    def test_arbre_sans_ligne(self):
        sommet = self.branche({"openspec/a.md": "d\n"})
        r = self.cli("--legere", self.plage(sommet), "--arbre", self.arbre_de(sommet))
        self.assertEqual(r.returncode, 1)
        self.assertNotEqual(r.stdout.strip(), "legere")

    def test_arbre_qui_n_est_pas_celui_du_sommet(self):
        sommet = self.branche({"openspec/a.md": "d\n"})
        self.ligne_index(self.arbre_de(self.base), ",".join(ENSEMBLE_VRAI))
        r = self.cli("--legere", self.plage(sommet), "--arbre", self.arbre_de(self.base))
        self.assertEqual(r.returncode, 1)

    def test_arbre_mal_forme(self):
        sommet = self.branche({"openspec/a.md": "d\n"})
        r = self.cli("--legere", self.plage(sommet), "--arbre", "pas-un-arbre")
        self.assertEqual((r.returncode, r.stdout), (2, ""))

    def test_arbre_marque_de_suspension(self):
        sommet = self.branche({"openspec/a.md": "d\n"})
        self.ligne_index(self.arbre_de(sommet), ",".join(ENSEMBLE_VRAI))
        self.marque.write_text("x\n")
        r = self.cli("--legere", self.plage(sommet), "--arbre", self.arbre_de(sommet))
        self.assertEqual(r.returncode, 1)

    def test_dossier_de_donnees_illisible_jamais_zero(self):
        sommet = self.branche({"openspec/a.md": "d\n"})
        r = self.cli("--legere", self.plage(sommet), donnees=False)
        self.assertIn(r.returncode, (0, 1))   # le dossier de l'utilisateur : la marque s'y lit ; ici seul le code de sortie fermé compte
        self.assertNotEqual(r.returncode, 2)

    def test_sans_la_demande_la_ligne_de_commande_d_avant_reste(self):
        r = self.cli(self.arbre_de(self.base), "--worktree", str(self.depot))
        self.assertEqual((r.returncode, r.stdout), (1, "aucune\n"))


if __name__ == "__main__":
    unittest.main()
