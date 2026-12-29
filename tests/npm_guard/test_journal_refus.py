"""Garde npm et journal des refus (change delivery-refusal-logs, design D1, D2 et D4, tâche 1.2) : `cause_npm` réduit la première forme refusée à un code
d'une liste fermée (jamais le mot écrit) ; lancée comme hook avec une entrée de session, la garde ajoute une ligne `npm`, `refus` et ce code ; un échec
du journal, ou un écrivain introuvable ou cassé, ne change ni le code, ni les sorties.

    bash tests/run_all.sh npm_guard

Chaque lancement a PMZILLA_LAB_DATA sur un dossier jetable : aucun test n'écrit dans le vrai dossier de données.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
OUTILS = RACINE / "tools"
OUTIL = OUTILS / "npm_guard.py"
sys.path.insert(0, str(OUTILS))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import npm_guard  # noqa: E402
import test_npm_guard as cas_existants  # noqa: E402

# Retiré (guard-radical-removal, design D5 et revue d'Argus d91af093a B2 ; table « Tests removed or cut », ligne « test_journal_refus.py : the hook no longer decides », pour Argus, T4) :
# la classe CauseNpm (13 méthodes, 47 cas) et ses aides (CAUSES, MOTIF_CAUSE, cause) : cause_npm n'avait plus que l'écriture au journal pour appelant ; la fonction est retirée de tools/npm_guard.py.
# L'analyse (refus_de) reste couverte par test_npm_guard.py.


def entree(commande, cwd, session=True, **autres):
    donnees = {"tool_name": "Bash", "tool_input": {"command": commande}, "cwd": str(cwd)}
    if session:
        donnees.update({"hook_event_name": "PreToolUse", "session_id": "session-SECRET-42"})
    donnees.update(autres)
    return json.dumps(donnees)


def lancer(outil, texte, donnees, cwd):
    env = {**os.environ, "PMZILLA_LAB_DATA": str(donnees)}
    r = subprocess.run([sys.executable, "-I", str(outil)], input=texte, capture_output=True, text=True, cwd=cwd, env=env, timeout=60)
    return r.returncode, r.stdout, r.stderr


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(os.path.realpath(tempfile.mkdtemp(prefix="npm-journal-")))
        self.donnees = self.tmp / "donnees"
        self.donnees.mkdir()
        self.addCleanup(self.nettoyer)

    def nettoyer(self):
        for chemin in self.tmp.rglob("*"):
            if chemin.is_dir():
                os.chmod(chemin, 0o700)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def lignes(self, donnees=None):
        dossier = (donnees or self.donnees) / "journaux-gardes"
        if not dossier.is_dir():
            return []
        return [ligne for f in sorted(dossier.iterdir()) for ligne in f.read_text(encoding="utf-8").splitlines()]

    def lancer(self, texte, outil=OUTIL, donnees=None):
        return lancer(outil, texte, donnees or self.donnees, self.tmp)


class Journal(Base):
    def test_un_passage_n_ecrit_rien(self):
        for commande in ("npm test", "npm run build", "node f.js", "ls", ""):
            with self.subTest(commande=commande):
                self.assertEqual(self.lancer(entree(commande, self.tmp))[0], 0)
        self.assertFalse((self.donnees / "journaux-gardes").exists())

    def test_entree_sans_session_ou_a_moitie_vide_n_ecrit_rien(self):
        base = {"tool_name": "Bash", "tool_input": {"command": "npm install"}, "cwd": str(self.tmp)}
        for texte in (entree("npm install", self.tmp, session=False), json.dumps({**base, "hook_event_name": "PreToolUse"}),
                      json.dumps({**base, "session_id": "s"}), json.dumps({**base, "hook_event_name": 1, "session_id": "s"}),
                      "", "pas du json", '{"tool_name": "Bash"}'):
            with self.subTest(texte=texte):
                self.assertEqual(self.lancer(texte)[0], 2)
        self.assertEqual(self.lignes(), [])

    def test_main_en_processus_n_ecrit_rien(self):
        ancien = os.environ.get("PMZILLA_LAB_DATA")
        os.environ["PMZILLA_LAB_DATA"] = str(self.donnees)
        try:
            self.assertEqual(npm_guard.main([], entree("npm install", self.tmp)), 2)
            self.assertEqual(npm_guard.main([], entree("npm ci --x", self.tmp)), 2)
        finally:
            if ancien is None:
                del os.environ["PMZILLA_LAB_DATA"]
            else:
                os.environ["PMZILLA_LAB_DATA"] = ancien
        self.assertEqual(self.lignes(), [])


class SortiesInchangees(Base):
    def etats(self):
        ecrivable, fichier, lecture, absent = (self.tmp / n for n in ("ecrivable", "fichier", "lecture", "absent"))
        for d in (ecrivable, fichier, lecture):
            d.mkdir()
        (fichier / "journaux-gardes").write_text("pas un dossier", encoding="utf-8")
        (lecture / "journaux-gardes").mkdir(mode=0o700)
        os.chmod(lecture / "journaux-gardes", 0o500)
        return {"ecrivable": ecrivable, "fichier": fichier, "lecture": lecture, "absent": absent}

    def test_refus_npm_ci_et_passage_identiques_dans_chaque_etat(self):
        for commande, attendu in (("npm install", 2), ("npm ci", 2), ("npm test", 0)):
            sorties = {nom: lancer(OUTIL, entree(commande, self.tmp), dossier, self.tmp) for nom, dossier in self.etats().items()}
            for nom, sortie in sorties.items():
                with self.subTest(commande=commande, etat=nom):
                    self.assertEqual(sortie, sorties["ecrivable"])
                    self.assertEqual(sortie[0], attendu)
            for d in self.tmp.rglob("*"):
                if d.is_dir():
                    os.chmod(d, 0o700)
            shutil.rmtree(self.tmp / "ecrivable"), shutil.rmtree(self.tmp / "fichier"), shutil.rmtree(self.tmp / "lecture")

    def test_la_sortie_est_celle_d_une_entree_sans_session(self):
        for commande in ("npm install", "npm ci", "npm test"):
            with self.subTest(commande=commande):
                self.assertEqual(self.lancer(entree(commande, self.tmp)), self.lancer(entree(commande, self.tmp, session=False)))


class ConditionsIntrouvables(Base):
    """Retiré (guard-radical-removal, design D5 ; table « Tests removed or cut », ligne « test_journal_refus.py : the hook no longer decides », pour Argus, T4) :
    test_meme_comportement_que_l_ecrivain_soit_sain_absent_ou_casse (écrivain du journal absent ou cassé : la garde npm ne l'importe plus, le test passait quoi que fasse le code).
    La copie ne porte plus journal_refus.py ; le cas du module des conditions absent reste."""

    def copie(self, avec_conditions=True):
        racine = Path(os.path.realpath(tempfile.mkdtemp(prefix="npm-copie-")))
        self.addCleanup(shutil.rmtree, racine, ignore_errors=True)
        tools = racine / "tools"
        tools.mkdir()
        for nom in ("npm_guard.py", "lab_paths.py") + (("npm_ci_conditions.py",) if avec_conditions else ()):
            shutil.copy2(OUTILS / nom, tools / nom)
        return tools / "npm_guard.py"

    def test_npm_ci_sans_le_module_des_conditions_est_une_verification_impossible(self):
        donnees = self.tmp / "sans-conditions"
        donnees.mkdir()
        code, _, erreur = lancer(self.copie(avec_conditions=False), entree("npm ci", self.tmp), donnees, self.tmp)
        self.assertEqual(code, 2)
        self.assertIn("vérification impossible", erreur)
        self.assertEqual(self.lignes(donnees), [])   # guard-radical-removal : le crochet npm n'écrit plus au journal


if __name__ == "__main__":
    unittest.main()
