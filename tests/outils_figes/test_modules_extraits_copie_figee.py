"""
Lot 2 du chantier « Stratégie de tests » (change test-strategy-protected-merge, design D5 ; décision d'Ulysse du 10/12 : jamais finish_checks.py depuis la copie figée) : les MODULES AUTONOMES extraits de tools/finish_checks.py et
portés par la copie figée de l'enveloppe fusionner_protegee.sh. Niveau U de docs/pmzilla/strategie-tests.md, tests d'acceptation écrits AVANT le code.

Ce que ce fichier fige :
  - l'autonomie : bibliothèque standard seulement (hors registre pour clearance_masquage.py, que la clearance importe : arbitrage d'Ulysse du 10/12), tous les imports en tête de fichier (aucun import tardif), aucun import de finish_checks, aucun chargement dynamique ;
  - le module est lancé SEUL, sous « python -I », depuis un dossier qui ne contient que lui (et registre.py, lab_paths.py pour clearance_masquage.py) : aucun autre fichier de tools/ à côté ;
  - clearance_masquage.py masking-range lit les listes de masquage du DÉPÔT à origin/main, à main et au sommet (masking_paths, couvert() de finish_checks.py), jamais le fichier finish_masking_paths.txt posé à côté du module ;
  - mêmes réponses que finish_checks.py avant l'extraction (code et JSON) pour masking-range et pour gardes, sur les mêmes dépôts jetables ;
  - la parité « route_r2 contre chemin_r2 et causes_de_retour » (arbitrage d'Ulysse du 10/12, à la place d'une parité d'identité de decision avec finish_checks, fausse par construction) : sur des dépôts jetables, le champ chemins_r2 de
    route_r2.py est les chemins de chemin_r2 (causes_r2.py) seuls (guard-r2-postures-out, D2 : les fichiers évalués du contrôle 6 n'y sont plus) ; ses causes contiennent celles de causes_de_retour (sans leur préfixe) et rien d'autre que des causes de chemins.
decision_r2.py est abandonné (tree et decision passent par route_r2.py et son champ chemins_r2). Les DEUX NOMS de modules sont posés par Pénélope (le design D5 les laisse à l'agent du code) : la constante MODULES, ici, et MODULES_EXTRAITS de test_enveloppe_fusion_protegee.py, sont les seuls endroits à renommer.
Dépôts jetables, aucune lecture du dépôt réel, aucune donnée réelle.

    uv run python tests/outils_figes/test_modules_extraits_copie_figee.py
"""
import ast
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_outils_figes as base  # noqa: E402

RACINE = base.RACINE
OUTILS = RACINE / "tools"
MODULES = ("tri_gardes.py", "clearance_masquage.py")
LOCAUX_ADMIS = {"clearance_masquage.py": {"registre", "voie_protegee"}}      # registre.py (ligne C de la liste figée) : la clearance l'importe ; il importe lab_paths, déjà dans la copie figée
SEUL = {"clearance_masquage.py": ("registre.py", "lab_paths.py", "voie_protegee.py")}   # ce qui est copié avec le module pour le lancer seul
ROUTE = ("route_r2.py", "causes_r2.py")                    # feat/ts-pousser-main : lancés ensemble, seuls dans leur dossier, pour la parité de la route R2
FINISH_CHECKS = OUTILS / "finish_checks.py"


def stdlib():
    return set(sys.stdlib_module_names)


def importations(arbre):
    """(nom de module racine, imbriqué ?) pour chaque import ; imbriqué : sous une fonction, une classe ou un lambda (import tardif)."""
    trouves = []

    def visite(noeud, dans_fonction):
        for enfant in ast.iter_child_nodes(noeud):
            interieur = dans_fonction or isinstance(enfant, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda))
            if isinstance(enfant, ast.Import):
                trouves.extend((a.name.split(".")[0], dans_fonction) for a in enfant.names)
            elif isinstance(enfant, ast.ImportFrom):
                trouves.append(((enfant.module or "").split(".")[0], dans_fonction))
            visite(enfant, interieur)

    visite(arbre, False)
    return trouves


class Autonomie(unittest.TestCase):
    def source(self, module):
        chemin = OUTILS / module
        self.assertTrue(chemin.is_file(), f"tools/{module} est à poser (module extrait, design D5)")
        return chemin.read_text(encoding="utf-8")

    def test_chaque_module_existe_et_se_lit(self):
        for module in MODULES:
            with self.subTest(module=module):
                ast.parse(self.source(module))

    def test_bibliotheque_standard_seulement_et_aucun_import_de_finish_checks(self):
        for module in MODULES:
            with self.subTest(module=module):
                for nom, _ in importations(ast.parse(self.source(module))):
                    self.assertNotEqual(nom, "finish_checks", "la copie figée n'a pas finish_checks.py")
                    self.assertTrue(nom in stdlib() or nom in LOCAUX_ADMIS.get(module, set()), f"import hors bibliothèque standard : {nom}")

    def test_aucun_import_tardif(self):
        for module in MODULES:
            with self.subTest(module=module):
                tardifs = [nom for nom, tardif in importations(ast.parse(self.source(module))) if tardif]
                self.assertEqual(tardifs, [], "tous les imports en tête de fichier (un import tardif échoue à l'exécution dans la copie)")

    def test_aucun_chargement_dynamique(self):
        for module in MODULES:
            with self.subTest(module=module):
                arbre = ast.parse(self.source(module))
                noms = {n.id for n in ast.walk(arbre) if isinstance(n, ast.Name)}
                self.assertFalse(noms & {"__import__", "exec", "eval"}, noms & {"__import__", "exec", "eval"})
                self.assertNotIn("importlib", {nom for nom, _ in importations(arbre)})

    def test_finish_checks_importe_les_modules_extraits_une_source_unique(self):
        """Design D5 : « imported by finish_checks.py (one source, no copy) » : finish_checks.py nomme chaque module extrait dans un import, et n'en garde pas la fonction."""
        arbre = ast.parse(FINISH_CHECKS.read_text(encoding="utf-8"))
        racines = {nom for nom, _ in importations(arbre)}
        for module in ("tri_gardes", "clearance_masquage"):
            self.assertIn(module, racines, f"finish_checks.py doit importer {module} (une source, aucune copie)")
        definies = {n.name for n in ast.walk(arbre) if isinstance(n, ast.FunctionDef)}
        self.assertNotIn("trier_branche_gardes", definies, "trier_branche_gardes vit dans tri_gardes.py")
        self.assertNotIn("masking_paths", definies, "masking_paths vit dans clearance_masquage.py")


def sous_environnement(dossier):
    """L'environnement d'une enveloppe figée : rien d'hérité (sous env -i)."""
    return {"PATH": "/usr/bin:/bin", "HOME": str(dossier), "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull, "GIT_TERMINAL_PROMPT": "0", "LC_ALL": "C"}


class Banc(unittest.TestCase):
    """Un dépôt jetable (main, origine nue) et la copie figée jetable : chaque module copié SEUL dans copie/tools."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dossier = Path(self.tmp.name).resolve()
        self.depot = self.dossier / "depot"
        self.copie = self.dossier / "copie" / "tools"
        self.copie.mkdir(parents=True)
        self.depot.mkdir()
        base.git("init", "-q", "--bare", str(self.dossier / "origine.git"), cwd=self.dossier)
        base.git("init", "-q", cwd=self.depot)
        base.git("symbolic-ref", "HEAD", "refs/heads/main", cwd=self.depot)
        base.git("remote", "add", "origin", str(self.dossier / "origine.git"), cwd=self.depot)
        for module in MODULES + sum(SEUL.values(), ()) + ROUTE:
            source = OUTILS / module
            if source.is_file():
                shutil.copy(source, self.copie / module)

    def git(self, *args):
        return base.git(*args, cwd=self.depot)

    def ecrire(self, chemin, texte):
        cible = self.depot / chemin
        cible.parent.mkdir(parents=True, exist_ok=True)
        cible.write_text(texte, encoding="utf-8")

    def valider(self, message):
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", message)
        return self.git("rev-parse", "HEAD")

    def branche(self, nom, fichiers, depuis="main"):
        self.git("checkout", "-q", "-B", nom, depuis)
        for chemin, texte in fichiers.items():
            self.ecrire(chemin, texte)
        sommet = self.valider(nom)
        self.git("checkout", "-q", "main")
        return sommet

    def lance(self, module, *args, outil=None):
        """Le module de la copie figée, SEUL, sous python -I, depuis le dépôt ; ou finish_checks.py du dépôt du produit (la référence de la parité)."""
        chemin = outil or (self.copie / module)
        self.assertTrue(Path(chemin).is_file(), f"{chemin.name} est à poser")
        r = subprocess.run([sys.executable, "-I", str(chemin), *args], cwd=str(self.depot), capture_output=True, text=True, env=sous_environnement(self.dossier))
        return r.returncode, r.stdout, r.stderr

    def reference(self, *args):
        return self.lance(None, *args, outil=FINISH_CHECKS)


class Masquage(Banc):
    LISTE = "# masquage\ndb/migrations/\ntools/flow_views.py\n"

    def setUp(self):
        super().setUp()
        self.ecrire("README.md", "base\n")
        self.ecrire("tools/finish_masking_paths.txt", self.LISTE)
        self.ecrire("tools/voie_protegee_paths.txt", "# liste unique du banc : un motif inerte (le classeur est fermé sans elle)\ntools/inerte_du_banc.py\n")
        self.valider("initial")
        self.git("push", "-q", "origin", "main")

    def plage(self, sommet, *plus):
        return self.lance("clearance_masquage.py", "masking-range", f"main...{sommet}", "--repo", str(self.depot), "--json", *plus)

    def chemins(self, sommet):
        code, sortie, _ = self.plage(sommet)
        return code, (json.loads(sortie)["paths"] if sortie.strip() else None)

    def test_un_chemin_de_la_liste_donne_1_et_le_chemin(self):
        sommet = self.branche("b", {"db/migrations/002.sql": "-- deux\n", "docs/n.md": "x\n"})
        self.assertEqual(self.chemins(sommet), (1, ["db/migrations/002.sql"]))

    def test_aucun_chemin_donne_0(self):
        self.assertEqual(self.chemins(self.branche("b", {"docs/n.md": "x\n"})), (0, []))

    def test_le_sommet_qui_retire_le_motif_de_sa_liste_reste_couvert_par_celle_de_main(self):
        sommet = self.branche("b", {"tools/finish_masking_paths.txt": "# vidée\ntools/autre.py\n", "db/migrations/002.sql": "-- deux\n"})
        self.assertEqual(self.chemins(sommet), (1, ["db/migrations/002.sql"]))

    def test_le_motif_ajoute_au_sommet_couvre_son_fichier(self):
        sommet = self.branche("b", {"tools/finish_masking_paths.txt": self.LISTE + "tools/nouveau.py\n", "tools/nouveau.py": "x = 1\n"})
        self.assertEqual(self.chemins(sommet), (1, ["tools/nouveau.py"]))

    def test_le_motif_de_origin_main_seul_est_lu(self):
        """La liste d'origin/main (main local en retard) couvre : l'union des trois lectures, pas la seule liste de main local."""
        self.ecrire("tools/finish_masking_paths.txt", self.LISTE + "tools/extra.py\n")
        self.valider("liste de plus")
        self.git("push", "-q", "origin", "main")
        self.git("update-ref", "refs/heads/main", "main~1")
        self.git("reset", "-q", "--hard", "main")
        self.assertNotEqual(self.git("rev-parse", "origin/main"), self.git("rev-parse", "main"), "main local est en retard sur origin/main")
        sommet = self.branche("b", {"tools/extra.py": "x = 1\n"})
        self.assertEqual(self.chemins(sommet), (1, ["tools/extra.py"]))

    def test_la_liste_absente_partout_donne_4(self):
        self.git("rm", "-q", "tools/finish_masking_paths.txt")
        self.valider("liste retirée")
        self.git("push", "-q", "origin", "main")
        self.git("checkout", "-q", "-B", "c", "main")
        sommet = self.valider("c")
        self.git("checkout", "-q", "main")
        # sans liste à origin/main, à main ni au sommet : un calcul impossible, jamais une liste vide qui ne garderait rien
        code, sortie, _ = self.plage(sommet)
        self.assertEqual(code, 4, sortie)

    def test_un_fichier_de_liste_a_cote_du_module_n_est_jamais_lu(self):
        (self.copie / "finish_masking_paths.txt").write_text("# leurre\ntools/autre.py\n", encoding="utf-8")
        self.assertEqual(self.chemins(self.branche("a", {"tools/autre.py": "x = 1\n"})), (0, []), "la liste voisine du module décide : interdit")
        self.assertEqual(self.chemins(self.branche("b", {"db/migrations/002.sql": "-- deux\n"})), (1, ["db/migrations/002.sql"]))

    def test_plage_mal_formee_donne_2_et_revision_inconnue_4(self):
        self.assertEqual(self.lance("clearance_masquage.py", "masking-range", "main", "--repo", str(self.depot), "--json")[0], 2)
        self.assertEqual(self.lance("clearance_masquage.py", "masking-range", "main...inconnue", "--repo", str(self.depot), "--json")[0], 4)

    def test_memes_reponses_que_finish_checks_sur_les_memes_depots(self):
        cas = {"migration": {"db/migrations/002.sql": "-- deux\n"}, "doc": {"docs/n.md": "x\n"},
               "liste-videe": {"tools/finish_masking_paths.txt": "# vidée\n", "db/migrations/003.sql": "-- trois\n"},
               "liste-ajoutee": {"tools/finish_masking_paths.txt": self.LISTE + "tools/n.py\n", "tools/n.py": "x\n"}}
        for nom, fichiers in cas.items():
            with self.subTest(cas=nom):
                sommet = self.branche(nom, fichiers)
                args = ("masking-range", f"main...{sommet}", "--repo", str(self.depot), "--json")
                self.assertEqual(self.lance("clearance_masquage.py", *args)[:2], self.reference(*args)[:2])


class Gardes(Banc):
    def setUp(self):
        super().setUp()
        self.poser(["Bash(rm:*)", "Read(//secrets/**)"])
        self.valider("base")
        self.git("push", "-q", "origin", "main")

    def poser(self, deny):
        self.ecrire(".claude/settings.base.json", json.dumps({"permissions": {"deny": list(deny), "allow": []}}, indent=1) + "\n")

    def sommet(self, nom, deny):
        self.git("checkout", "-q", "-B", nom, "main")
        self.poser(deny)
        sommet = self.valider(nom)
        self.git("checkout", "-q", "main")
        return sommet

    def tri(self, sommet, base_="main", module=True):
        args = ("gardes", "--repo", str(self.depot), "--base", base_, "--tip", sommet, "--json")
        return self.lance("tri_gardes.py", *args) if module else self.reference(*args)

    def test_la_classe_est_lue_dans_le_depot_par_le_module_seul(self):
        cas = {"plus-strict": ["Bash(rm:*)", "Read(//secrets/**)", "Bash(curl:*)"], "plus-permissif": ["Bash(rm:*)"], "neutre": ["Bash(rm:*)", "Read(//secrets/**)"]}
        for classe, deny in cas.items():
            with self.subTest(classe=classe):
                code, sortie, _ = self.tri(self.sommet("b-" + classe, deny))
                self.assertEqual(code, 0)
                lu = json.loads(sortie)
                self.assertEqual((lu["format"], lu["classe"]), (1, classe))

    def test_memes_reponses_que_finish_checks(self):
        for nom, deny in {"a": ["Bash(rm:*)", "Read(//secrets/**)", "Bash(curl:*)"], "b": ["Bash(rm:*)"], "c": ["Bash(rm:*)", "Read(//secrets/**)"]}.items():
            with self.subTest(cas=nom):
                sommet = self.sommet("p-" + nom, deny)
                self.assertEqual(self.tri(sommet)[:2], self.tri(sommet, module=False)[:2])

    def test_un_calcul_impossible_reste_plus_permissif(self):
        sommet = self.sommet("b", ["Bash(rm:*)", "Read(//secrets/**)"])
        for base_ in ("inconnue", "0" * 40):
            with self.subTest(base=base_):
                code, sortie, _ = self.tri(sommet, base_=base_)
                self.assertEqual((code, json.loads(sortie)["classe"]), (0, "plus-permissif"))
                self.assertEqual(self.tri(sommet, base_=base_)[:2], self.tri(sommet, base_=base_, module=False)[:2])

    def test_un_sommet_qui_n_est_pas_exact_donne_2(self):
        for tip in ("main", "ABC", "a" * 39, "A" * 40):
            with self.subTest(tip=tip):
                self.assertEqual(self.tri(tip)[0], 2)
                self.assertEqual(self.tri(tip)[0], self.tri(tip, module=False)[0])


class RouteR2ContreChemin(Banc):
    """route_r2.py lancé SEUL avec causes_r2.py à côté, sous python -I : ROUGE tant que tools/route_r2.py et tools/causes_r2.py (feat/ts-pousser-main) ne sont pas dans cette branche, puis tant que le champ chemins_r2 n'est pas codé."""
    CONFIDENTIALITE = "# T\n## Confidentiality\nligne a\nligne b\n"

    def setUp(self):
        super().setUp()
        for nom in ROUTE:
            self.assertTrue((OUTILS / nom).is_file(), f"tools/{nom} arrive avec feat/ts-pousser-main")
        sys.path.insert(0, str(OUTILS))
        self.addCleanup(sys.path.remove, str(OUTILS))
        import causes_r2
        self.causes_r2 = causes_r2
        self.ecrire("README.md", "base\n")
        self.ecrire("CLAUDE.md", self.CONFIDENTIALITE)
        self.ecrire("tests/postures/fichiers-evalues.txt", "docs/pmzilla/postures/\n")
        self.ecrire(".claude/deny/01-x.txt", "Bash(security find-generic-password:*)\n")
        self.ecrire("docs/pmzilla/postures/p.md", "p\n")
        self.ecrire("tools/a.py", "a = 1\n")
        self.valider("initial")
        self.git("push", "-q", "origin", "main")

    def route(self, sommet):
        code, sortie, _ = self.lance("route_r2.py", f"main...{sommet}", "--json")
        return code, json.loads(sortie)

    def attendu(self, sommet):
        chemins = [c for c in self.git("diff", "--name-only", "--no-renames", f"main...{sommet}").split("\n") if c]
        r2 = sorted({c for c in chemins if self.causes_r2.chemin_r2(c)})   # guard-r2-postures-out, D2 : plus les fichiers évalués (avant : union avec eux)
        base_ = self.git("rev-parse", "main")
        prefixe = self.causes_r2.PREFIXE_RETOUR
        retour = sorted({c[len(prefixe):] for c in self.causes_r2.causes_de_retour(self.depot, [base_], sommet, chemins)})
        return r2, retour

    CAS = {
        "chemins de la route R2": {"CLAUDE.md": "# T\n## Confidentiality\nligne a\n", "mothra/CLAUDE.md": "x\n", ".claude/deny/01-x.txt": "\n", "tools/journal_lab.py": "a = 2\n"},
        "fichiers de postures, hors route R2": {".claude/skills/pmzilla-x/SKILL.md": "s\n", ".claude/agents/pmzilla-critic.md": "c\n", "tests/postures/fichiers-evalues.txt": "docs/pmzilla/postures/\nautre\n"},
        "fichier évalué du contrôle 6": {"docs/pmzilla/postures/p.md": "modifié\n"},
        "cause sans chemin de la route R2": {".claude/commands/c.md": "lancer security find-generic-password\n"},
        "mélange": {"CLAUDE.md": "# T\n## Confidentiality\nligne a\n", ".claude/commands/c.md": "security find-generic-password\n", "tools/a.py": "a = 2\n"},
        "rien": {"tools/a.py": "a = 3\n"},
    }

    def test_chemins_r2_est_chemin_r2_et_le_controle_6_et_les_causes_contiennent_causes_de_retour(self):
        for nom, fichiers in self.CAS.items():
            with self.subTest(cas=nom):
                sommet = self.branche("p-" + nom.replace(" ", "-"), fichiers)
                code, lu = self.route(sommet)
                chemins_r2, retour = self.attendu(sommet)
                self.assertEqual(lu["format"], 1)
                self.assertEqual(sorted(lu["chemins_r2"]), chemins_r2, "chemins_r2 : une seule source, chemin_r2 de causes_r2.py, plus le contrôle 6")
                self.assertLessEqual(set(retour), set(lu["causes"]), "chaque cause de causes_de_retour est une cause de route_r2.py (sans son préfixe)")
                autres = set(lu["causes"]) - set(retour)
                self.assertTrue(all(c.startswith(("chemin de la route R2 : ", "garantie du masquage touchée : ", "garde des routes touchée : ")) for c in autres), autres)
                self.assertEqual(code, 1 if lu["causes"] or lu["chemins_r2"] else 0)

    def test_les_fichiers_de_postures_ne_sont_ni_un_chemin_ni_une_cause(self):
        # guard-r2-postures-out, D1 et D2 : une valeur absolue, pas une parité avec chemin_r2 (que le code change aussi)
        sommet = self.branche("p-postures", self.CAS["fichiers de postures, hors route R2"] | self.CAS["fichier évalué du contrôle 6"])
        code, lu = self.route(sommet)
        self.assertEqual((code, lu["causes"], lu["chemins_r2"]), (0, [], []))

    def test_chemins_r2_est_toujours_rempli_meme_quand_une_cause_calculee_dit_deja_pourquoi(self):
        """Le chemin de la route R2 seul n'ajoute pas de cause quand une cause calculée existe (route_r2.py) : le champ structuré, lui, nomme toujours les chemins."""
        sommet = self.branche("p-confid", {"CLAUDE.md": "# T\n## Confidentiality\nligne a\n"})
        code, lu = self.route(sommet)
        self.assertEqual(lu["chemins_r2"], ["CLAUDE.md"])
        self.assertIn("section Confidentiality de CLAUDE.md : ligne retirée", lu["causes"])

    def test_un_depot_illisible_ou_une_revision_inconnue_donne_4_et_pas_de_chemin(self):
        code, sortie, _ = self.lance("route_r2.py", "main...inconnue", "--json")
        self.assertEqual(code, 4, sortie)


if __name__ == "__main__":
    unittest.main()
