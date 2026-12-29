"""
Les balayages du dépôt entier sortis de la suite run_all (change suites-lourdes-perimetre, R-20261221-54 (2), cadrage de Winston Q3 a) : cinq tests qui lisent tout un pan du dépôt réel (les fichiers suivis, tests/**/*.py, tests/*/*.sh,
les blocs « # /// script ») déplacés tels quels, nom et corps, depuis tests/run_all/ ; le sixième, UnSeulEcrivain, est dans test_avant_poussee_un_seul_ecrivain.py. Cette suite est au plancher avant poussée (tests/socle_poussee.txt) :
la suite run_all, hors de son périmètre, est reportée à la nuit, et ces six balayages tournent à chaque poussée. Un test de tests/select_suites compare chacun à son texte du sommet b40441a3c.
Seul écart : la liste des fichiers admis du premier test nomme aussi ce fichier (il y cite les variables qu'il cherche).

    python3 -m unittest discover -s tests/run_all_balayages -v
"""
import ast
import re
import subprocess
import unittest
from pathlib import Path

RACINE_DEPOT = Path(__file__).resolve().parents[2]
DEPOT = RACINE_DEPOT
RUN_ALL = Path(__file__).resolve().parents[1] / "run_all.sh"
RACINE_TESTS = Path(__file__).resolve().parent.parent
MOT = "serve_" + "forever"   # coupé pour que ce fichier ne se cite pas lui-même


def suites_shell_du_depot():
    """[(chemin, nom, interprète)] de tests/suites_shell.txt, dans l'ordre du fichier (commentaires et lignes vides ignorés)."""
    entrees = []
    for ligne in (RUN_ALL.parent / "suites_shell.txt").read_text(encoding="utf-8").splitlines():
        mots = ligne.split("#", 1)[0].split()
        if mots:
            entrees.append(tuple(mots))
    return entrees


def scripts_shell():
    """Les chemins des scripts de test shell que le lanceur liste (tests/suites_shell.txt)."""
    return [chemin for chemin, _, _ in suites_shell_du_depot()]


def lignes_fautives(racine):
    fautives = []
    for fichier in sorted(racine.rglob("*.py")):
        if fichier == Path(__file__).resolve() or "__pycache__" in fichier.parts:
            continue
        for numero, ligne in enumerate(fichier.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if MOT in ligne and "poll_interval" not in ligne:
                fautives.append(f"{fichier.relative_to(racine.parent)}:{numero}")
    return fautives


class SessionConteneur(unittest.TestCase):
    def test_aucun_fichier_suivi_ne_lit_plus_les_variables_de_la_garde_retiree(self):
        # Contrepartie du retrait de la classe EnSession et des tests de refus de RUN_ALL_GUARD_LOCK / RUN_ALL_GUARD_WAIT (mécanisme disparu avec
        # la garde du code 8, R-20261104-7 P2, REMOVED « The guard's test variables are refused in a session ») : aucun fichier suivi, hors
        # commentaires et hors les tests qui les nomment comme motifs interdits, ne lit plus ces deux variables (validé par le chat, 2026-11-04).
        fichiers = subprocess.run(["git", "-C", str(RACINE_DEPOT), "ls-files"], capture_output=True, text=True, check=True).stdout.split()
        self.assertIn("tests/run_all.sh", fichiers, "la liste des fichiers suivis est lue (sinon le test passerait à vide)")
        permis = {"tests/run_all/test_session_conteneur.py", "tests/run_all_balayages/test_balayages.py"}
        trouves = []
        for nom in fichiers:
            if nom in permis or nom.startswith("openspec/") or nom.endswith((".md", ".png", ".svg", ".ico", ".woff2", ".json.gz")):
                continue
            chemin = RACINE_DEPOT / nom
            try:
                texte = chemin.read_text(encoding="utf-8")
            except (UnicodeDecodeError, OSError):
                continue
            for numero, ligne in enumerate(texte.splitlines(), 1):
                code = ligne.split("#", 1)[0] if nom.endswith((".sh", ".py", ".txt", ".yaml", ".yml", ".toml")) else ligne
                if "RUN_ALL_GUARD_LOCK" in code or "RUN_ALL_GUARD_WAIT" in code:
                    trouves.append(f"{nom}:{numero}")
        self.assertEqual(trouves, [], "variables de la garde retirée encore lues : " + ", ".join(trouves))


class GardeBytecode(unittest.TestCase):
    """Un outil lancé avec sys.executable dans un env= reconstruit perd PYTHONDONTWRITEBYTECODE (posé par run_all.sh)
    et écrit tools/__pycache__ : l'appel doit passer -B en deuxième élément (#316)."""

    APPELS = {"run", "Popen", "check_output", "check_call", "call", "lancer_sous_profil"}
    CIBLE = re.compile(r"TOOLS|OUTILS|tools/|\bSCRIPT\b")

    def _fautifs(self, chemin: Path) -> list[str]:
        arbre = ast.parse(chemin.read_text(encoding="utf-8"), filename=str(chemin))
        trouves = []
        for noeud in ast.walk(arbre):
            nom = noeud.func.attr if isinstance(noeud, ast.Call) and isinstance(noeud.func, ast.Attribute) else (
                noeud.func.id if isinstance(noeud, ast.Call) and isinstance(noeud.func, ast.Name) else None)   # attribut ou nom nu (aide du journal réel)
            if not (nom in self.APPELS and noeud.args and isinstance(noeud.args[0], ast.List)):
                continue
            elements = noeud.args[0].elts
            if not elements or not (isinstance(elements[0], ast.Attribute) and elements[0].attr == "executable"
                                    and isinstance(elements[0].value, ast.Name) and elements[0].value.id == "sys"):
                continue
            if not any(self.CIBLE.search(ast.unparse(e)) for e in elements[1:]):
                continue
            if not any(k.arg == "env" for k in noeud.keywords):
                continue
            deuxieme = elements[1] if len(elements) > 1 else None
            if not (isinstance(deuxieme, ast.Constant) and deuxieme.value == "-B"):
                trouves.append(f"{chemin}:{noeud.lineno}")
        return trouves

    def test_les_outils_lances_avec_un_env_passent_moins_b(self):
        racine = Path(__file__).resolve().parents[1]
        fautifs = []
        for chemin in sorted(racine.rglob("*.py")):
            if "__pycache__" not in chemin.parts:
                fautifs += self._fautifs(chemin)
        self.assertEqual(fautifs, [], "sys.executable + outil + env= sans -B en deuxième élément : " + ", ".join(fautifs))


class ScriptsShellDuDepot(unittest.TestCase):
    """Tout script shell de test du vrai dossier tests/ est listé dans le lanceur ou déclaré auxiliaire."""

    def test_chaque_script_shell_est_liste_ou_declare_auxiliaire(self):
        tests = RUN_ALL.parent
        texte = RUN_ALL.read_text(encoding="utf-8")
        auxiliaires = set(re.findall(r"^#\s*AUXILIAIRE\s+(\S+)", texte, re.M))
        listes = set(scripts_shell())
        oublies = []
        for script in sorted(tests.glob("*/*.sh")):
            relatif = f"tests/{script.parent.name}/{script.name}"
            if relatif not in listes and relatif not in auxiliaires:
                oublies.append(relatif)
        self.assertEqual(oublies, [], f"script(s) de test shell ni listé(s) ni déclaré(s) auxiliaire(s) : {oublies}")


class SondageDesFauxServeurs(unittest.TestCase):
    def test_aucun_faux_serveur_au_sondage_par_defaut(self):
        self.assertEqual(lignes_fautives(RACINE_TESTS), [], "ajouter poll_interval=0.01 à ces appels")


class PreparationDesEnvironnementsUv(unittest.TestCase):
    def test_les_trois_selections_de_scripts_donnent_le_meme_ensemble_sur_l_arbre_du_depot(self):
        # Gap-detector. Source unique : l'étape de préparation de ci/Dockerfile (ligne 53), qui construit l'image à partir d'une archive git, donc des
        # seuls fichiers suivis. Les deux autres lectures la suivent : la clé de l'image (scripts_pep723 de tools/ci_local.sh) et la préparation de
        # tests/run_all.sh (scripts_uv_suivis). Chaque commande est extraite du texte de son fichier, puis lancée sur l'arbre du dépôt.
        def lancer(commande):
            sortie = subprocess.run(["bash", "-c", commande], cwd=DEPOT, capture_output=True, text=True, check=True).stdout
            return sorted(l for l in sortie.splitlines() if l)

        suivis = set(lancer("git ls-files"))
        dockerfile = re.search(r"\$\(grep -rl --include='\*\.py' '\^# /// script' ([^)]+)\)", (DEPOT / "ci" / "Dockerfile").read_text(encoding="utf-8"))
        self.assertIsNotNone(dockerfile)
        image = sorted(set(lancer(f"grep -rl --include='*.py' '^# /// script' {dockerfile.group(1)}")) & suivis)
        ci_local = re.search(r"git grep -l '\^# /// script' \"\$c\" -- ([^|]+?) 2>/dev/null", (DEPOT / "tools" / "ci_local.sh").read_text(encoding="utf-8"))
        self.assertIsNotNone(ci_local)
        # --cached avant le motif (après, git le lit comme une révision et échoue) ; pipefail : un git grep en échec fait échouer le test, jamais une liste vide
        cle = lancer(f"set -o pipefail; git grep --cached -l '^# /// script' -- {ci_local.group(1)} | LC_ALL=C sort")
        fonction = re.search(r"^scripts_uv_suivis\(\) \{.*?^\}$", RUN_ALL.read_text(encoding="utf-8"), re.S | re.M)
        self.assertIsNotNone(fonction)
        lanceur = lancer(fonction.group(0) + "\nscripts_uv_suivis")
        self.assertTrue(image)
        self.assertEqual(lanceur, image)
        self.assertEqual(cle, image)


if __name__ == "__main__":
    unittest.main()
