"""Garde de session et journal des refus (change delivery-refusal-logs, design D1, D2 et D4, tâche 1.4) : lancée comme hook avec une entrée de session,
la garde ajoute une ligne `session`, `refus` et la clé du verdict pour un refus, rien pour un passage ; sans nom d'événement ni identifiant de session,
ou appelée en processus (`main`), elle n'écrit rien. Un échec du journal, ou un écrivain introuvable ou cassé, ne change ni le code, ni les sorties.

    bash tests/run_all.sh garde_session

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

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide import Arbre, RACINE, g  # noqa: E402

OUTILS = RACINE / "tools"
OUTIL = OUTILS / "garde_session.py"
REFUSEE = "git push origin main"
PERMISE = "git status"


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
    @classmethod
    def setUpClass(cls):
        cls.a = Arbre()

    @classmethod
    def tearDownClass(cls):
        cls.a.fermer()

    def setUp(self):
        self.donnees = Path(os.path.realpath(tempfile.mkdtemp(prefix="garde-journal-")))
        self.addCleanup(self.nettoyer)

    def nettoyer(self):
        for chemin in (self.donnees, *self.donnees.rglob("*")):
            if chemin.is_dir() and not chemin.is_symlink():
                os.chmod(chemin, 0o700)
        shutil.rmtree(self.donnees, ignore_errors=True)

    def lignes(self):
        dossier = self.donnees / "journaux-gardes"
        if not dossier.is_dir():
            return []
        return [ligne for f in sorted(dossier.iterdir()) for ligne in f.read_text(encoding="utf-8").splitlines()]

    def lancer(self, texte, outil=OUTIL):
        return lancer(outil, texte, self.donnees, self.a.tmp)


class Journal(Base):
    def test_un_refus_ajoute_une_ligne_avec_la_cle_du_verdict(self):
        cle = self.a.cle(REFUSEE)
        self.assertTrue(cle)
        code, sortie, _ = self.lancer(entree(REFUSEE, self.a.tmp))
        self.assertEqual((code, sortie), (2, ""))
        lignes = self.lignes()
        self.assertEqual(len(lignes), 1)
        heure, garde, decision, cause, commande = lignes[0].split("\t")   # guard-r2-postures-out, D10 : format 2, la commande refusée en cinquième champ
        self.assertEqual((garde, decision, cause, commande), ("session", "refus", cle, REFUSEE))
        self.assertRegex(heure, r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")

    def test_le_refus_d_une_entree_illisible_n_est_pas_journalise(self):
        """Seule une entrée lisible, avec un nom d'événement et un identifiant de session, est journalisée (D4) : `entree-illisible` ne s'écrit pas."""
        for texte in ("", "pas du json", "[]", '{"tool_name": "Bash"}'):
            with self.subTest(texte=texte):
                self.assertEqual(self.lancer(texte)[0], 2)
        self.assertEqual(self.lignes(), [])

    def test_un_passage_n_ecrit_rien(self):
        for commande in (PERMISE, "ls", "echo bonjour"):
            with self.subTest(commande=commande):
                self.assertEqual(self.lancer(entree(commande, self.a.tmp))[0], 0)
        self.assertEqual(self.lignes(), [])
        self.assertFalse((self.donnees / "journaux-gardes").exists())

    def test_une_entree_sans_session_n_ecrit_rien(self):
        code, _, _ = self.lancer(entree(REFUSEE, self.a.tmp, session=False))
        self.assertEqual(code, 2)
        self.assertEqual(self.lignes(), [])

    def test_il_faut_les_deux_champs_et_des_chaines(self):
        base = {"tool_name": "Bash", "tool_input": {"command": REFUSEE}, "cwd": str(self.a.tmp)}
        cas = [{"hook_event_name": "PreToolUse"}, {"session_id": "s"}, {"hook_event_name": "PreToolUse", "session_id": 3},
               {"hook_event_name": 3, "session_id": "s"}, {"hook_event_name": None, "session_id": None}]
        for ajout in cas:
            with self.subTest(ajout=ajout):
                self.assertEqual(self.lancer(json.dumps({**base, **ajout}))[0], 2)
        self.assertEqual(self.lignes(), [])

    def test_un_appel_en_processus_de_main_n_ecrit_rien(self):
        ancien = os.environ.get("PMZILLA_LAB_DATA")
        os.environ["PMZILLA_LAB_DATA"] = str(self.donnees)
        try:
            self.assertEqual(g.main([], entree(REFUSEE, self.a.tmp), self.a.contexte()), 2)
        finally:
            if ancien is None:
                del os.environ["PMZILLA_LAB_DATA"]
            else:
                os.environ["PMZILLA_LAB_DATA"] = ancien
        self.assertEqual(self.lignes(), [])

    def test_la_ligne_porte_la_commande_et_ni_la_session_ni_le_dossier(self):
        # modifié par guard-r2-postures-out (D10, décision de l'auteur du 21/12 08:09) : la commande refusée entre au journal (cinquième champ) ; la session et le dossier de travail n'y entrent toujours pas
        commande = "git push https://exemple.invalid/SECRET-1234 --repo /Users/quelquun/chemin"
        code, _, _ = self.lancer(entree(commande, self.a.tmp))
        self.assertEqual(code, 2)
        lignes = self.lignes()
        self.assertEqual(len(lignes), 1)
        champs = lignes[0].split("\t")
        self.assertEqual(len(champs), 5, lignes[0])
        self.assertEqual(champs[4], "git push https://exemple.invalid/SECRET-1234 --repo ~/chemin")   # D-2 : le répertoire personnel est remplacé par ~, le reste du chemin reste
        for fragment in ("PreToolUse", "session-", str(self.a.tmp)):
            self.assertNotIn(fragment, "\t".join(champs[:4]))
            self.assertNotIn(fragment, champs[4])
        self.assertNotIn("/Users/", lignes[0])

    def test_un_refus_de_plus_ajoute_une_ligne_de_plus(self):
        self.lancer(entree(REFUSEE, self.a.tmp))
        self.lancer(entree(REFUSEE, self.a.tmp))
        self.assertEqual(len(self.lignes()), 2)


class SortiesInchangees(Base):
    """Code, sortie d'erreur et sortie standard identiques, que le journal s'écrive ou non (design D4)."""

    def etats(self):
        """Un dossier de données par état : écrivable, journal qui est un fichier, journal en lecture seule, dossier de données absent."""
        racine = Path(tempfile.mkdtemp(dir=self.donnees))
        ecrivable = racine / "ecrivable"
        fichier = racine / "fichier"
        lecture = racine / "lecture"
        absent = racine / "absent"
        for d in (ecrivable, fichier, lecture):
            d.mkdir()
        (fichier / "journaux-gardes").write_text("pas un dossier", encoding="utf-8")
        (lecture / "journaux-gardes").mkdir(mode=0o700)
        os.chmod(lecture / "journaux-gardes", 0o500)
        return {"ecrivable": ecrivable, "fichier": fichier, "lecture": lecture, "absent": absent}

    def test_refus_et_passage_sont_identiques_dans_chaque_etat(self):
        for commande, attendu in ((REFUSEE, 2), (PERMISE, 0)):
            etats = self.etats()
            sorties = {nom: lancer(OUTIL, entree(commande, self.a.tmp), dossier, self.a.tmp) for nom, dossier in etats.items()}
            for nom, sortie in sorties.items():
                with self.subTest(commande=commande, etat=nom):
                    self.assertEqual(sortie, sorties["ecrivable"])
                    self.assertEqual(sortie[0], attendu)
            if attendu == 2:
                self.assertEqual(sorties["ecrivable"][1], "")
                self.assertEqual(len(sorties["ecrivable"][2].splitlines()), 1)
                fichiers = list((etats["ecrivable"] / "journaux-gardes").iterdir())
                self.assertEqual(len(fichiers), 1)
                self.assertEqual(len(fichiers[0].read_text(encoding="utf-8").splitlines()), 1)
                self.assertEqual((etats["fichier"] / "journaux-gardes").read_text(encoding="utf-8"), "pas un dossier")
                self.assertEqual(list((etats["lecture"] / "journaux-gardes").iterdir()), [])
            else:
                self.assertFalse((etats["ecrivable"] / "journaux-gardes").exists())
            self.assertFalse(etats["absent"].exists())

    def test_la_sortie_est_celle_d_une_entree_sans_session(self):
        """Avec le journal ou sans lui (entrée sans session), le code et les sorties sont les mêmes."""
        avec = self.lancer(entree(REFUSEE, self.a.tmp))
        sans = self.lancer(entree(REFUSEE, self.a.tmp, session=False))
        self.assertEqual(avec, sans)


class EcrivainIntrouvable(Base):
    """La garde lancée depuis une copie sans l'écrivain, ou avec un écrivain cassé : mêmes code et sorties que la copie avec un écrivain sain, aucune ligne."""

    COPIES = ("garde_session.py", "npm_guard.py", "npm_ci_conditions.py", "lab_paths.py")

    def copie(self, ecrivain):
        """Un dossier tools/ jetable avec la garde et ses modules ; `ecrivain` : None (absent), « sain » (copie du vrai) ou le texte d'un module cassé."""
        racine = Path(os.path.realpath(tempfile.mkdtemp(prefix="garde-copie-")))
        self.addCleanup(shutil.rmtree, racine, ignore_errors=True)
        tools = racine / "tools"
        tools.mkdir()
        for nom in self.COPIES:
            shutil.copy2(OUTILS / nom, tools / nom)
        if ecrivain == "sain":
            shutil.copy2(OUTILS / "journal_refus.py", tools / "journal_refus.py")
        elif ecrivain is not None:
            (tools / "journal_refus.py").write_text(ecrivain, encoding="utf-8")
        return tools / "garde_session.py"

    def test_meme_comportement_que_l_ecrivain_soit_sain_absent_ou_casse(self):
        casses = {"absent": None, "syntaxe": "def (:\n", "exception": "raise RuntimeError('cassé')\n",
                  "sans-consigner": "x = 1\n", "consigner-leve": "def consigner(*a, **k):\n    raise RuntimeError('cassé')\n"}
        for commande, attendu in ((REFUSEE, 2), (PERMISE, 0)):
            reference = lancer(self.copie("sain"), entree(commande, self.a.tmp), self.donnees, self.a.tmp)
            self.assertEqual(reference[0], attendu)
            for nom, texte in casses.items():
                with self.subTest(commande=commande, ecrivain=nom):
                    donnees = Path(tempfile.mkdtemp(prefix="garde-vide-"))
                    self.addCleanup(shutil.rmtree, donnees, ignore_errors=True)
                    self.assertEqual(lancer(self.copie(texte), entree(commande, self.a.tmp), donnees, self.a.tmp), reference)
                    self.assertEqual(list(donnees.iterdir()), [])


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
        for i, ligne in enumerate(lignes[:debut]):
            self.assertNotIn("import journal_refus", ligne)
            self.assertNotIn("from journal_refus", ligne)

    def test_la_docstring_ne_dit_plus_qu_elle_n_ecrit_aucun_fichier(self):
        source = OUTIL.read_text(encoding="utf-8")
        debut = source.index('"""')
        entete = source[debut: source.index('"""', debut + 3)]
        self.assertNotIn("n'écrit aucun fichier", entete)
        self.assertIn("Remplace", entete)
        self.assertIn("Retrait", entete)


if __name__ == "__main__":
    unittest.main()
