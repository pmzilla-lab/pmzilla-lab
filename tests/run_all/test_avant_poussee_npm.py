"""
test-strategy-run-npm-precheck, tâche 1.1 et 1.2 (design D1 à D4) : le lancement avant poussée refuse en secondes, code 7, un arbre dont Node ou node_modules ne
correspondent pas au verrou, avant le sélecteur, les gardes et toute suite, sans relevé, et laisse passer un arbre conforme.

    python3 -m unittest discover -s tests/run_all -v

Faux : la racine (dépôt Git jetable avec le lanceur COPIÉ, voir aide_avant_poussee.py), le dossier personnel, Node et npm (dans un dossier de PATH propre au test ;
npm note chacun de ses appels). Jamais le vrai lanceur lancé sur le dépôt, jamais un vrai npm, jamais le vrai dossier de données : en session, la copie du lanceur
remplace l'appel getpwuid par le dossier personnel simulé (APPEL_GETPWUID, comme les tests de session existants), N1 de la revue de spec d'Argus.
"""
import json
import re
import shutil
import sys
import unittest

from aide_avant_poussee import APPEL_GETPWUID, DepotFaux, RACINE_DEPOT
from test_avant_poussee_prerequis import FAUX_FNM

DOSSIER = "mothra"
VERSION = "26.12.1"
FAUX_NODE = '#!/bin/bash\necho "${FAUX_NODE_VERSION:-v26.12.1}"\n'
# Faux npm : note ses arguments dans le journal et sort sans rien contacter ; la sortie est celle d'une suite npm verte.
FAUX_NPM = """#!/bin/bash
echo "args=$*" >> "$FAUX_NPM_JOURNAL"
printf 'TAP version 13\\nok 1 - alpha\\n1..1\\n# tests 1\\n# pass 1\\n# fail 0\\n# cancelled 0\\n# skipped 0\\n# todo 0\\n'
exit 0
"""
# test-strategy-run-prerequisites, tâche 0.1 : npm doublé qui, appelé en « ci », écrit le verrou caché que lit npm_lock_check.py (la reconstruction réussit).
FAUX_NPM_CI = FAUX_NPM.replace('printf', 'if [ "$1" = ci ]; then mkdir -p node_modules/a; echo "{}" > node_modules/a/package.json; printf "%s" \'{CACHE}\' > node_modules/.package-lock.json; exit 0; fi\nprintf', 1)
VERROU = {"lockfileVersion": 3, "packages": {
    "": {"name": "mothra"},
    "node_modules/a": {"version": "1.0.0", "resolved": "https://registry.npmjs.org/a/-/a-1.0.0.tgz", "integrity": "sha512-aaa"},
}}
INDENT_REFUS = "dépendances npm à mettre en conformité"
CACHE = json.dumps({"lockfileVersion": 3, "packages": {k: v for k, v in VERROU["packages"].items() if k}})
P = "run_all : --avant-poussee : prérequis "


class NpmAvantPoussee(DepotFaux):
    """Fausse racine avec un dossier npm « mothra » : verrou et .node-version suivis par Git, node_modules ignoré (arbre propre)."""

    def setUp(self):
        super().setUp()
        for nom in ("npm_lock_check.py", "npm_ci_conditions.py"):
            self.ecrire(f"tools/{nom}", (RACINE_DEPOT / "tools" / nom).read_text(encoding="utf-8"))
        self.ecrire(f"{DOSSIER}/package-lock.json", json.dumps(VERROU))
        self.ecrire(f"{DOSSIER}/.node-version", VERSION + "\n")
        self.ecrire(".gitignore", "__pycache__/\nnode_modules/\n")
        for nom, texte in (("node", FAUX_NODE), ("npm", FAUX_NPM)):
            (self.base / "bin" / nom).write_text(texte)
            (self.base / "bin" / nom).chmod(0o755)
        # relais vers l'interpréteur qui exécute les tests (le python3 système est trop ancien pour tools/npm_ci_conditions.py) : seul outil hors système du PATH isolé
        (self.base / "bin" / "python3").write_text(f'#!/bin/bash\nexec {sys.executable} "$@"\n')
        (self.base / "bin" / "python3").chmod(0o755)
        self.journal_npm = self.base / "npm.log"
        self.tmp = self.base / "tmp"
        self.tmp.mkdir()
        self.valider("un dossier npm")

    def en_worktree_lie(self):
        """Tâche 0.1 : la reconstruction exige un worktree lié sous le dossier des worktrees et origin/main égal à la tête (conditions de npm ci), fnm et npm doublés."""
        self.worktrees = self.base / "worktrees"
        self.worktrees.mkdir()
        lie = self.worktrees / "wt"
        self.git("worktree", "add", "-q", "-b", "feat/y", str(lie))
        self.racine = lie.resolve()
        self.git("update-ref", "refs/remotes/origin/main", "HEAD")
        self.etat = self.base / "etat"
        self.etat.mkdir()
        self.fnm_dir = self.base / "fnm"
        for nom, texte in (("fnm", FAUX_FNM), ("npm", FAUX_NPM_CI.replace("{CACHE}", CACHE))):
            (self.base / "bin" / nom).write_text(texte)
            (self.base / "bin" / nom).chmod(0o755)

    def lancer_reconstruction(self, **variables):
        return self.lancer_npm("--avant-poussee", session=None, RUN_ALL_ROOT=str(self.racine), FAUX_ETAT=str(self.etat), FNM_DIR=str(self.fnm_dir), RUN_ALL_WORKTREES=str(self.worktrees), **variables)

    def verifier_reconstruit(self, resultat, prerequis, cause, commande):
        """Design D6 : la ligne « absent (cause) : reconstruction : commande », puis « reconstruit en n s » ; le lancement va jusqu'aux gardes."""
        lignes = resultat.stdout.splitlines()
        absent = f"{P}{prerequis} absent ({cause}) : reconstruction : {commande}"
        self.assertIn(absent, lignes, resultat.stdout)
        self.assertRegex(lignes[lignes.index(absent) + 1], "^" + re.escape(f"{P}{prerequis} reconstruit en ") + r"\d+ s$", resultat.stdout)
        self.assertNotEqual(resultat.returncode, 7, resultat.stdout)
        self.assertTrue({"secret_scan", "identifiants_personnels"} <= self.suites_lancees(), resultat.stdout)

    def installer(self, etat="identique"):
        """node_modules : identique au verrou, different (version d'un paquet), absent."""
        dossier = self.racine / DOSSIER
        shutil.rmtree(dossier / "node_modules", True)
        if etat == "absent":
            return
        cache = json.loads(json.dumps(VERROU))
        cache["packages"] = {k: v for k, v in cache["packages"].items() if k}
        if etat == "different":
            cache["packages"]["node_modules/a"]["version"] = "1.0.1"
        (dossier / "node_modules").mkdir()
        (dossier / "node_modules" / ".package-lock.json").write_text(json.dumps(cache))
        for chemin in cache["packages"]:
            (dossier / chemin).mkdir(parents=True, exist_ok=True)
            (dossier / chemin / "package.json").write_text("{}")

    def lancer_npm(self, *arguments, **variables):
        reglages = {"RUN_ALL_SUITES_NPM": f"{DOSSIER}:{DOSSIER}", "FAUX_NPM_JOURNAL": str(self.journal_npm), "TMPDIR": str(self.tmp),
                    "PATH": f"{self.base / 'bin'}:/usr/bin:/bin:/usr/sbin:/sbin"}   # PATH isolé : doublures et outils système seuls
        reglages.update(variables)
        return self.lancer(*arguments, **reglages)

    def appels_npm(self):
        return self.journal_npm.read_text().splitlines() if self.journal_npm.exists() else []

    def temporaires(self):
        return sorted(p.name for p in self.tmp.glob("pmzilla-avant-poussee.*"))

    def commande(self):
        return f"cd {self.racine}/{DOSSIER} && npm ci --no-audit --no-fund"

    def verifier_refus(self, resultat, cause_debut, ecart=False, etape="lancer : "):
        """Les lignes de design D3, dans l'ordre, puis rien n'a tourné : ni sélecteur, ni garde, ni suite, ni relevé, ni dossier temporaire."""
        self.assertEqual(resultat.returncode, 7, resultat.stdout + resultat.stderr)
        lignes = resultat.stdout.splitlines()
        cause = [i for i, l in enumerate(lignes) if l.startswith(cause_debut)]
        self.assertEqual(len(cause), 1, resultat.stdout)
        i = cause[0] + 1
        if ecart:
            self.assertTrue(lignes[i].startswith("  ") and lignes[i].strip(), "la ligne du contrôle du verrou, indentée de deux espaces : " + resultat.stdout)
            i += 1
        self.assertEqual(lignes[i].replace(f"{self.racine.resolve()}/", f"{self.racine}/"), f"run_all : {etape}{self.commande()}", resultat.stdout)
        self.assertEqual(lignes[i + 1], "run_all : aucune suite lancée, aucun relevé écrit")
        self.assertEqual(len(lignes), i + 2, "rien d'autre : aucun sélecteur, aucune garde, aucune suite : " + resultat.stdout)
        self.assertEqual(self.suites_lancees(), set())
        self.assertIsNone(self.releve(), "aucun relevé pour l'arbre")
        self.assertEqual(self.appels_npm(), [], "le contrôle ne lance aucune commande npm")
        self.assertEqual(self.temporaires(), [], "aucun dossier pmzilla-avant-poussee.* laissé")


class ReconstructionHorsSession(NpmAvantPoussee):
    ENTETE = "run_all : --avant-poussee : dépendances npm à mettre en conformité ("

    def test_node_modules_absent(self):
        # Assertion modifiée (test-strategy-run-prerequisites, 0.1) : le refus de code 7 devient la reconstruction par « npm ci --no-audit --no-fund » (design D4, D6).
        self.en_worktree_lie()
        self.installer("absent")
        resultat = self.lancer_reconstruction()
        self.verifier_reconstruit(resultat, "node_modules", f"node_modules absent ou différent du verrou : {DOSSIER}", "npm ci --no-audit --no-fund")
        self.assertEqual([l for l in self.appels_npm() if l.startswith("args=ci")], ["args=ci --no-audit --no-fund"])

    def test_node_modules_different_du_verrou(self):
        # Assertion modifiée (test-strategy-run-prerequisites, 0.1) : le refus de code 7 devient la reconstruction par « npm ci --no-audit --no-fund » (design D4, D6).
        self.en_worktree_lie()
        self.installer("different")
        resultat = self.lancer_reconstruction()
        self.verifier_reconstruit(resultat, "node_modules", f"node_modules absent ou différent du verrou : {DOSSIER}", "npm ci --no-audit --no-fund")
        self.assertEqual([l for l in self.appels_npm() if l.startswith("args=ci")], ["args=ci --no-audit --no-fund"])

    def test_node_d_une_autre_version(self):
        # Assertion modifiée (test-strategy-run-prerequisites, 0.1) : le refus de code 7 devient « fnm install <version> » puis le lancement va au bout (design D3, D6).
        self.en_worktree_lie()
        self.installer("identique")
        resultat = self.lancer_reconstruction(FAUX_NODE_VERSION="v25.0.0")
        self.verifier_reconstruit(resultat, "node", f"Node 25.0.0 au lieu de {VERSION}, fixé par {DOSSIER}/.node-version", f"fnm install {VERSION}")

    def test_le_refus_vient_avant_le_refus_d_arbre_vide_et_les_autres_refus_gardent_leur_code(self):
        # plafond invalide : code 2, avant le contrôle npm (les refus d'usage de avant_poussee passent en premier)
        self.installer("absent")
        resultat = self.lancer_npm("--avant-poussee", session=None, RUN_ALL_PLAFOND_S="abc")
        self.assertEqual(resultat.returncode, 2, resultat.stdout)
        self.assertNotIn(INDENT_REFUS, resultat.stdout)


class RefusEnSession(NpmAvantPoussee):
    def test_racine_injectee_refusee_d_abord_en_session(self):
        self.installer("absent")
        resultat = self.lancer_npm("--avant-poussee", RUN_ALL_ROOT=str(self.racine))
        self.assertEqual(resultat.returncode, 6, resultat.stdout + resultat.stderr)
        self.assertIn("run_all : session Claude Code : RUN_ALL_ROOT posée pour un lancement complet, lancement refusé", resultat.stdout)
        self.assertNotIn(INDENT_REFUS, resultat.stdout)
        self.assertEqual(self.suites_lancees(), set())
        self.assertIsNone(self.releve())

    def test_refus_en_session_depuis_une_copie_sans_racine_injectee(self):
        # la copie du lanceur lit le dossier personnel simulé (APPEL_GETPWUID remplacé) : le vrai dossier de données n'est jamais le relevé visé
        self.assertNotIn(APPEL_GETPWUID, (self.racine / "tests" / "run_all.sh").read_text(encoding="utf-8"))
        self.installer("absent")
        resultat = self.lancer_npm("--avant-poussee", session="1", PMZILLA_LAB_DATA=None)
        self.verifier_refus(resultat, f"run_all : --avant-poussee : dépendances npm à mettre en conformité (node_modules absent ou différent du verrou : {DOSSIER})")
        self.assertFalse((self.donnees / "ci" / "avant-poussee").exists(), "rien n'est écrit dans le dossier de données simulé")


class ArbreConforme(NpmAvantPoussee):
    def test_dependances_conformes_le_lancement_va_au_bout_et_ecrit_son_releve(self):
        self.installer("identique")
        resultat = self.lancer_npm("--avant-poussee", session=None)
        self.assertNotIn(INDENT_REFUS, resultat.stdout)
        self.assertNotEqual(resultat.returncode, 7, resultat.stdout)
        self.assertTrue({"secret_scan", "identifiants_personnels", "alpha"} <= self.suites_lancees(), resultat.stdout)
        # le verdict du relevé n'est pas jugé ici (la suite npm de la fausse racine n'a pas d'interpréteur Mothra) : seul compte qu'il soit écrit
        self.assertRegex(resultat.stdout, r"run_all : relevé avant poussée écrit pour l'arbre [0-9a-f]{7,40} \((vert|rouge)\)")
        self.assertIsNotNone(self.releve())

    def test_dossier_npm_absent_n_est_pas_refuse_par_le_controle(self):
        resultat = self.lancer_npm("--avant-poussee", session=None, RUN_ALL_SUITES_NPM="absent:absent")
        self.assertNotIn(INDENT_REFUS, resultat.stdout)
        self.assertNotEqual(resultat.returncode, 7, resultat.stdout)
        self.assertTrue({"secret_scan", "identifiants_personnels"} <= self.suites_lancees(), "le lancement est allé jusqu'au sélecteur et aux gardes : " + resultat.stdout)

    def test_le_controle_ne_lance_ni_npm_ni_installation(self):
        self.installer("identique")
        self.lancer_npm("--avant-poussee", session=None)
        autres = [l for l in self.appels_npm() if l != "args=test"]
        self.assertEqual(autres, [], "npm n'est appelé que par la suite npm elle-même (npm test), jamais pour installer, mettre à jour ou télécharger")


if __name__ == "__main__":
    unittest.main()
