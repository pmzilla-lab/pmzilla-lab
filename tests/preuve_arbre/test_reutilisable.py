"""
tools/preuve_arbre.py, la reprise de la preuve d'inscription (change workflow-pruning, design U-D1 ; tâche 5.3 ; requirement de la reprise de la preuve du conteneur) : `preuve_reutilisable` et sa ligne de commande
`--reutilisable` ; chaque condition (nombre de champs, phases, clé, runner, présence du Mac, ligne mal formée) est vue rouge sur un mutant qui la retire ; codes 0, 1 et 2.

    bash tests/run_all.sh preuve_arbre

Niveau U (fichiers jetables, aucune base, aucun réseau) et G pour la ligne de commande (vrai processus, vrai Git jetable). Les mutants sont le texte de tools/preuve_arbre.py avec une condition retirée,
exécuté dans un espace de noms neuf : le même contrôle (la batterie) doit y échouer. Remplace : rien (preuve neuve). Retrait : avec la reprise.
"""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
OUTIL = RACINE / "tools" / "preuve_arbre.py"
sys.path.insert(0, str(RACINE / "tools"))
import preuve_arbre  # noqa: E402

ARBRE = "a" * 40
AUTRE_ARBRE = "b" * 40
CLE = "cle-de-main"
RUNNER = "ab" * 32
AUTRE_RUNNER = "cd" * 32
PHASES = "portable,base,e2e"


def module_mute(remplacements):
    """Le texte de tools/preuve_arbre.py avec chaque (ancien, nouveau) appliqué une fois, exécuté dans un espace de noms neuf ; un ancien texte absent est une erreur du test lui-même."""
    texte = OUTIL.read_text(encoding="utf-8")
    for ancien, nouveau in remplacements:
        assert texte.count(ancien) == 1, f"mutant introuvable : {ancien}"
        texte = texte.replace(ancien, nouveau)
    espace = {"__name__": "preuve_arbre_mutant", "__file__": str(OUTIL)}
    exec(compile(texte, str(OUTIL), "exec"), espace)
    return type("Mutant", (), {k: staticmethod(v) if callable(v) and not isinstance(v, type) else v for k, v in espace.items() if not k.startswith("__")})


class AvecFichiers(unittest.TestCase):
    def setUp(self):
        self.dossier = tempfile.TemporaryDirectory()
        self.addCleanup(self.dossier.cleanup)
        self.d = Path(self.dossier.name)
        self.preuves = self.d / "preuves"
        self.mac = self.d / "mac-ok"

    def ligne(self, arbre=ARBRE, cle=CLE, phases=PHASES, runner=RUNNER):
        return "\t".join(c for c in (arbre, cle, phases, runner) if c is not None) + "\n"

    def ecrire(self, *lignes):
        self.preuves.write_text("".join(lignes), encoding="utf-8")

    def mot(self, module=preuve_arbre, **kw):
        return module.preuve_reutilisable(kw.get("arbre", ARBRE), None, kw.get("cle", CLE), kw.get("runner", RUNNER), preuves=self.preuves, mac=self.mac)


def batterie(test, module):
    """Toutes les conditions de U-D1, une assertion chacune ; lève AssertionError à la première non tenue. Les mutants y sont rejoués."""
    test.ecrire(test.ligne())
    test.assertEqual(test.mot(module), "conteneur")
    test.mac.write_text(ARBRE + "\n", encoding="utf-8")
    test.assertEqual(test.mot(module), "conteneur,mac")
    test.mac.unlink()
    for nom, ligne in (("trois champs", test.ligne(runner=None)), ("deux phases", test.ligne(phases="portable,base")), ("autre ordre", test.ligne(phases="base,portable,e2e")),
                       ("autre clé", test.ligne(cle="autre")), ("autre runner", test.ligne(runner=AUTRE_RUNNER)), ("autre arbre", test.ligne(arbre=AUTRE_ARBRE))):
        test.ecrire(ligne)
        test.assertTrue(test.mot(module).startswith("aucune"), nom)
    test.ecrire(test.ligne(runner=None), test.ligne())   # la dernière ligne de l'arbre décide
    test.assertEqual(test.mot(module), "conteneur")
    test.ecrire(test.ligne(), test.ligne(runner=None))
    test.assertTrue(test.mot(module).startswith("aucune"))
    test.ecrire(test.ligne(arbre=AUTRE_ARBRE))
    test.mac.write_text(ARBRE + "\n", encoding="utf-8")
    test.assertTrue(test.mot(module).startswith("aucune"), "le Mac seul n'est pas une reprise")
    test.mac.unlink()
    test.ecrire(test.ligne(), "deux\tchamps\n")
    with test.assertRaises(module.PreuveImpossible):
        test.mot(module)


class PreuveReutilisable(AvecFichiers):
    def test_la_batterie_passe_sur_le_vrai_module(self):
        batterie(self, preuve_arbre)

    def test_un_fichier_absent_ou_vide_donne_aucune(self):
        self.assertTrue(self.mot().startswith("aucune"))
        self.ecrire("")
        self.assertTrue(self.mot().startswith("aucune"))

    def test_un_fichier_illisible_est_un_calcul_impossible(self):
        self.preuves.mkdir()
        with self.assertRaises(preuve_arbre.PreuveImpossible):
            self.mot()

    def test_les_arguments_mal_formes_sont_un_calcul_impossible(self):
        self.ecrire(self.ligne())
        for kw in ({"arbre": "xyz"}, {"arbre": "A" * 40}, {"cle": ""}, {"cle": "a b"}, {"runner": "court"}, {"runner": "g" * 64}):
            with self.subTest(kw), self.assertRaises(preuve_arbre.PreuveImpossible):
                self.mot(**kw)

    def test_aucune_ecriture(self):
        self.ecrire(self.ligne())
        avant = self.preuves.read_bytes()
        self.mot()
        self.assertEqual(self.preuves.read_bytes(), avant)

    def test_chaque_condition_est_vue_rouge_sur_un_mutant_qui_la_retire(self):
        mutants = {
            "nombre de champs": [('if len(ligne_de_l_arbre) != 4:', 'if False:')],
            "phases": [('if tuple(p for p in ligne_de_l_arbre[2].split(",") if p) != PHASES:', 'if False:')],
            "clé": [('if ligne_de_l_arbre[1] != cle:', 'if False:')],
            "runner": [('if ligne_de_l_arbre[3] != runner:', 'if False:')],
            "Mac": [('return "conteneur,mac" if mac_proven(arbre, worktree, mac) else "conteneur"', 'return "conteneur"')],
            "ligne mal formée": [('raise PreuveImpossible("ligne mal formée")', 'continue')],
            "dernière ligne de l'arbre": [('            ligne_de_l_arbre = champs\n', '            ligne_de_l_arbre = ligne_de_l_arbre or champs\n')],
        }
        for nom, remplacement in mutants.items():
            with self.subTest(nom):
                mutant = module_mute(remplacement)
                with self.assertRaises(Exception, msg=f"le mutant « {nom} » n'est pas vu"):
                    batterie(self, mutant)


class LigneDeCommande(AvecFichiers):
    def setUp(self):
        super().setUp()
        self.depot = self.d / "depot"
        subprocess.run(["git", "init", "-q", str(self.depot)], check=True)
        (self.d / "donnees" / "ci").mkdir(parents=True)

    def lance(self, *arguments):
        import os
        env = {k: v for k, v in os.environ.items() if not k.startswith("PMZILLA_LAB_")}
        env["PMZILLA_LAB_DATA"] = str(self.d / "donnees")
        return subprocess.run([sys.executable, "-I", str(OUTIL), *arguments], cwd=self.depot, env=env, capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)

    def ecrire_donnees(self, *lignes):
        (self.d / "donnees" / "ci" / "preuves").write_text("".join(lignes), encoding="utf-8")

    def test_code_0_et_le_mot_conteneur(self):
        self.ecrire_donnees(self.ligne())
        r = self.lance(ARBRE, "--reutilisable", "--cle", CLE, "--runner", RUNNER)
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "conteneur"), r.stderr)

    def test_code_1_et_aucune_avec_la_raison(self):
        self.ecrire_donnees(self.ligne(runner=AUTRE_RUNNER))
        r = self.lance(ARBRE, "--reutilisable", "--cle", CLE, "--runner", RUNNER)
        self.assertEqual(r.returncode, 1)
        self.assertTrue(r.stdout.startswith("aucune "), r.stdout)

    def test_code_2_sans_rien_sur_la_sortie_standard(self):
        self.ecrire_donnees(self.ligne())
        for arguments in ((ARBRE, "--reutilisable", "--cle", CLE), (ARBRE, "--reutilisable", "--runner", RUNNER), ("--reutilisable", "--cle", CLE, "--runner", RUNNER),
                          (ARBRE, "--reutilisable", "--cle", CLE, "--runner", "court"), (ARBRE, AUTRE_ARBRE, "--reutilisable", "--cle", CLE, "--runner", RUNNER)):
            with self.subTest(arguments):
                r = self.lance(*arguments)
                self.assertEqual((r.returncode, r.stdout), (2, ""), r.stderr)

    def test_ligne_mal_formee_donne_2(self):
        self.ecrire_donnees("pas\tbon\n")
        r = self.lance(ARBRE, "--reutilisable", "--cle", CLE, "--runner", RUNNER)
        self.assertEqual((r.returncode, r.stdout), (2, ""))


if __name__ == "__main__":
    unittest.main()
