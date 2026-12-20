"""Garde npm et journal des refus (change delivery-refusal-logs, design D1, D2 et D4, tâche 1.2) : `cause_npm` réduit la première forme refusée à un code
d'une liste fermée (jamais le mot écrit) ; lancée comme hook avec une entrée de session, la garde ajoute une ligne `npm`, `refus` et ce code ; un échec
du journal, ou un écrivain introuvable ou cassé, ne change ni le code, ni les sorties.

    bash tests/run_all.sh npm_guard

Chaque lancement a PMZILLA_LAB_DATA sur un dossier jetable : aucun test n'écrit dans le vrai dossier de données.
"""
import json
import os
import re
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

CAUSES = {"npm-commande", "npm-option", "npx", "node-eval", "gestionnaire", "nom-non-resolu", "shell", "illisible", "entree-illisible",
          "analyse-impossible", "npm-ci-forme", "npm-ci-conditions", "npm-ci-verification", "autre"}
MOTIF_CAUSE = re.compile(r"^[A-Za-z0-9]+(-[A-Za-z0-9]+)*$")


def cause(commande):
    return npm_guard.cause_npm(npm_guard.refus_de(commande))


class CauseNpm(unittest.TestCase):
    def cas(self, attendu, *commandes):
        for commande in commandes:
            with self.subTest(commande=commande):
                self.assertTrue(npm_guard.refus_de(commande), "la commande doit être refusée")
                self.assertEqual(cause(commande), attendu)

    def test_sous_commande_hors_liste_inconnue_ou_ambigue(self):
        self.cas("npm-commande", "npm install", "npm i x", "npm isntall x", "npm publish", "npm audit fix", "npm config set x 1", "npm config",
                 "npm in", "echo x | xargs npm")

    def test_option_qui_fait_lancer_un_programme(self):
        self.cas("npm-option", "npm --editor=vim ls", "npm --script-shell=/bin/sh run x", "NPM_CONFIG_PREFIX=/x npm ls", "NODE_OPTIONS=--x node f.js")

    def test_npx_et_npm_exec(self):
        self.cas("npx", "npx tsc", "env npx tsc", "npm exec x", "npm x y", "node /usr/lib/node_modules/npm/bin/npx-cli.js x")

    def test_node_evalue_ou_lit_son_programme_sur_l_entree_standard(self):
        self.cas("node-eval", "node -e 1", "node -p 1", "node --eval 1", "node -", "node", "node /dev/stdin")

    def test_autres_gestionnaires(self):
        self.cas("gestionnaire", "pnpm install", "yarn add x", "bun x", "corepack enable")

    def test_nom_de_commande_non_resolu(self):
        self.cas("nom-non-resolu", "$X ls", "${X}pm ls", "np* ls", "node $F")

    def test_shell(self):
        self.cas("shell", "sh -s", "bash < prog", "fish -c ls", "source /dev/stdin", "bash --foo=bar -c ls")

    def test_commande_illisible(self):
        self.cas("illisible", "echo 'abc", "echo $(abc")

    def test_entree_illisible_et_analyse_impossible(self):
        self.assertEqual(npm_guard.cause_npm(["entrée illisible"]), "entree-illisible")
        self.assertEqual(npm_guard.cause_npm(["analyse impossible"]), "analyse-impossible")

    def test_la_premiere_forme_decide(self):
        self.assertEqual(npm_guard.cause_npm(["npx", "npm install"]), "npx")
        self.assertEqual(npm_guard.cause_npm(["npm install", "npx"]), "npm-commande")

    def test_forme_inconnue_ou_vide_donne_autre(self):
        self.assertEqual(npm_guard.cause_npm(["quelque chose de neuf"]), "autre")
        self.assertEqual(npm_guard.cause_npm([]), "autre")

    def test_le_mot_ecrit_n_entre_jamais_dans_la_cause(self):
        for commande in ("npm isntall x", "npm INSTALL", "npm installl", "npm --editr=x ls"):
            with self.subTest(commande=commande):
                c = cause(commande)
                self.assertIn(c, CAUSES)
                self.assertRegex(c, MOTIF_CAUSE)
                self.assertLessEqual(len(c), 40)
                for mot in ("isntall", "INSTALL", "installl", "editr"):
                    self.assertNotIn(mot, c)

    def test_aucune_forme_des_cas_de_la_garde_ne_donne_autre(self):
        """Un `autre` est un défaut : la forme non reprise nomme la commande et sa forme (design D2)."""
        commandes, vus = [], set()
        for nom, valeur in vars(cas_existants).items():
            if not nom.isupper() or not isinstance(valeur, tuple):
                continue
            for element in valeur:
                for commande in (element if isinstance(element, tuple) else (element,)):
                    if isinstance(commande, str) and commande not in vus:
                        vus.add(commande)
                        commandes.append(commande)
        self.assertGreater(len(commandes), 300)
        refusees = 0
        for commande in commandes:
            formes = npm_guard.refus_de(commande)
            if not formes:
                continue
            refusees += 1
            self.assertNotEqual(npm_guard.cause_npm(formes), "autre", f"{commande!r} : forme {formes[0]!r}")
        self.assertGreater(refusees, 200)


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
    def test_un_refus_ajoute_une_ligne_avec_la_famille(self):
        code, sortie, erreur = self.lancer(entree("npm install", self.tmp))
        self.assertEqual((code, sortie), (2, ""))
        self.assertEqual(len(erreur.splitlines()), 1)
        lignes = self.lignes()
        self.assertEqual(len(lignes), 1)
        heure, garde, decision, c = lignes[0].split("\t")
        self.assertEqual((garde, decision, c), ("npm", "refus", "npm-commande"))
        self.assertRegex(heure, r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")

    def test_le_mot_ecrit_n_entre_pas_dans_le_journal(self):
        self.lancer(entree("npm isntall x", self.tmp))
        texte = "\n".join(self.lignes())
        self.assertIn("npm-commande", texte)
        for fragment in ("isntall", "npm ", "SECRET", "PreToolUse", str(self.tmp)):
            self.assertNotIn(fragment, texte)

    def test_une_famille_par_refus(self):
        for commande, attendu in (("npx tsc", "npx"), ("node -e 1", "node-eval"), ("pnpm i", "gestionnaire"), ("npm --editor=x ls", "npm-option"),
                                  ("$X ls", "nom-non-resolu"), ("echo 'abc", "illisible")):
            with self.subTest(commande=commande):
                for f in (self.donnees / "journaux-gardes").glob("*"):
                    f.unlink()
                self.assertEqual(self.lancer(entree(commande, self.tmp))[0], 2)
                self.assertEqual([ligne.split("\t")[3] for ligne in self.lignes()], [attendu])

    def test_un_passage_n_ecrit_rien(self):
        for commande in ("npm test", "npm run build", "node f.js", "ls", ""):
            with self.subTest(commande=commande):
                self.assertEqual(self.lancer(entree(commande, self.tmp))[0], 0)
        self.assertFalse((self.donnees / "journaux-gardes").exists())

    def test_les_refus_de_npm_ci(self):
        self.assertEqual(self.lancer(entree("npm ci --ignore-scripts", self.tmp))[0], 2)
        self.assertEqual(self.lancer(entree("npm ci", self.tmp))[0], 2)   # dossier jetable : ni mothra, ni worktree
        self.assertEqual([ligne.split("\t")[1:] for ligne in self.lignes()],
                         [["npm", "refus", "npm-ci-forme"], ["npm", "refus", "npm-ci-conditions"]])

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


class EcrivainIntrouvable(Base):
    def copie(self, ecrivain, avec_conditions=True):
        racine = Path(os.path.realpath(tempfile.mkdtemp(prefix="npm-copie-")))
        self.addCleanup(shutil.rmtree, racine, ignore_errors=True)
        tools = racine / "tools"
        tools.mkdir()
        for nom in ("npm_guard.py", "lab_paths.py") + (("npm_ci_conditions.py",) if avec_conditions else ()):
            shutil.copy2(OUTILS / nom, tools / nom)
        if ecrivain == "sain":
            shutil.copy2(OUTILS / "journal_refus.py", tools / "journal_refus.py")
        elif ecrivain is not None:
            (tools / "journal_refus.py").write_text(ecrivain, encoding="utf-8")
        return tools / "npm_guard.py"

    def test_meme_comportement_que_l_ecrivain_soit_sain_absent_ou_casse(self):
        casses = {"absent": None, "syntaxe": "def (:\n", "exception": "raise RuntimeError('cassé')\n",
                  "sans-consigner": "x = 1\n", "consigner-leve": "def consigner(*a, **k):\n    raise RuntimeError('cassé')\n"}
        for commande, attendu in (("npm install", 2), ("npm ci", 2), ("npm test", 0)):
            reference = lancer(self.copie("sain"), entree(commande, self.tmp), self.donnees, self.tmp)
            self.assertEqual(reference[0], attendu)
            for nom, texte in casses.items():
                with self.subTest(commande=commande, ecrivain=nom):
                    vide = self.tmp / f"vide-{nom}"
                    vide.mkdir(exist_ok=True)
                    self.assertEqual(lancer(self.copie(texte), entree(commande, self.tmp), vide, self.tmp), reference)
                    self.assertEqual(list(vide.iterdir()), [])

    def test_npm_ci_sans_le_module_des_conditions_est_une_verification_impossible(self):
        donnees = self.tmp / "sans-conditions"
        donnees.mkdir()
        code, _, erreur = lancer(self.copie("sain", avec_conditions=False), entree("npm ci", self.tmp), donnees, self.tmp)
        self.assertEqual(code, 2)
        self.assertIn("vérification impossible", erreur)
        self.assertEqual([ligne.split("\t")[1:] for ligne in self.lignes(donnees)], [["npm", "refus", "npm-ci-verification"]])


import ast  # noqa: E402


def _attrape_tout(essai):
    return bool(essai.handlers) and all(h.type is None or (isinstance(h.type, ast.Name) and h.type.id == "BaseException") for h in essai.handlers)


def verifier_import_du_journal(cas, source, exiger_une_fonction=True):
    """Contrôle plus strict que l'ancien (R-20261128-40, R-20261112-42) : l'import reste dans le bloc principal, désormais dans une fonction appelée après
    le verdict ; tout `try` qui l'entoure n'a que des gestionnaires `BaseException` ou nus ; chaque appel de `journaliser` est dans un tel `try`."""
    arbre = ast.parse(source)
    parents = {enfant: parent for parent in ast.walk(arbre) for enfant in ast.iter_child_nodes(parent)}

    def ancetres(noeud):
        while noeud in parents:
            noeud = parents[noeud]
            yield noeud

    def dans_le_corps(essai, noeud):
        return any(noeud is x for b in essai.body for x in ast.walk(b))

    principaux = [n for n in arbre.body if isinstance(n, ast.If) and ast.unparse(n.test).replace("'", '"') == '__name__ == "__main__"']
    cas.assertEqual(len(principaux), 1, "un seul bloc principal")
    imports = [n for n in ast.walk(arbre) if (isinstance(n, ast.Import) and any(a.name == "journal_refus" for a in n.names))
               or (isinstance(n, ast.ImportFrom) and n.module == "journal_refus")]
    cas.assertTrue(imports, "aucun import de journal_refus")
    for n in imports:
        chaine = list(ancetres(n))
        cas.assertIn(principaux[0], chaine, "import de journal_refus hors du bloc principal")
        jusqu_au_bloc = chaine[:chaine.index(principaux[0])]
        if exiger_une_fonction:
            cas.assertTrue(any(isinstance(a, (ast.FunctionDef, ast.AsyncFunctionDef)) for a in jusqu_au_bloc),
                           "journal_refus importé par le bloc principal avant le verdict")
        for a in jusqu_au_bloc:
            if isinstance(a, ast.Try) and dans_le_corps(a, n):
                cas.assertTrue(_attrape_tout(a), "import de journal_refus sous un except plus étroit que BaseException")
    appels = [n for n in ast.walk(arbre) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "journaliser"]
    cas.assertTrue(appels, "aucun appel de journaliser")
    for c in appels:
        essais = [a for a in ancetres(c) if isinstance(a, ast.Try) and dans_le_corps(a, c)]
        cas.assertTrue(essais and _attrape_tout(essais[0]), "journaliser appelé hors d'un try / except BaseException")


class Importation(unittest.TestCase):
    def test_l_ecrivain_n_est_importe_qu_apres_le_verdict_sous_except_baseexception(self):
        """Remplace test_l_ecrivain_n_est_importe_que_dans_le_bloc_principal_sous_try (décisions R-20261128-40 et R-20261112-42 : contrôle plus strict)."""
        verifier_import_du_journal(self, OUTIL.read_text(encoding="utf-8"))
        lignes = OUTIL.read_text(encoding="utf-8").splitlines()
        debut = next(i for i, ligne in enumerate(lignes) if ligne.startswith("if __name__"))
        for ligne in lignes[:debut]:
            self.assertNotIn("import journal_refus", ligne)

    def test_la_docstring_ne_dit_plus_qu_elle_n_ecrit_aucun_fichier(self):
        source = OUTIL.read_text(encoding="utf-8")
        debut = source.index('"""')
        entete = source[debut: source.index('"""', debut + 3)]
        self.assertNotIn("n'écrit aucun fichier", entete)
        self.assertIn("Remplace", entete)


if __name__ == "__main__":
    unittest.main()
