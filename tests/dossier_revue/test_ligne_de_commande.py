"""Dossier de revue (change review-dossier, tâche 1.1) : la ligne de commande de tools/dossier_revue.py. Les trois objets, les motifs de la clé et du
change (design D1), la forme de l'ancien sommet, le change dérivé du nom de la branche, les refus d'usage (code 2, phrases de D8), les refus sans
rien écrire. Écrits avant l'outil : rouges.

    bash tests/run_all.sh dossier_revue
"""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide_dossier import Lab, champ, exiger_ecrit  # noqa: E402

CLE_INVALIDE = "clé invalide : un seul segment en minuscules, chiffres et tirets"
CLE_INVALIDE_EN = "invalid key: one segment of lower case letters, digits and hyphens"
CHANGE_INVALIDE = "nom de change invalide"
CHANGE_INVALIDE_EN = "invalid change name"
ANCIEN_INVALIDE = "ancien sommet introuvable ou mal formé"
ANCIEN_INVALIDE_EN = "former tip not found or malformed"


class Usage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lab = Lab()
        cls.f = cls.lab.fixtures()

    @classmethod
    def tearDownClass(cls):
        cls.lab.fermer()

    def refuse(self, code, phrase, *args):
        avant = self.lab.contenu_des_brouillons()
        r = self.lab.lancer(*args)
        self.assertEqual(r.returncode, code, (args, r.stdout, r.stderr))
        self.assertIn(phrase, r.stderr)
        self.assertEqual(r.stdout, "")
        self.assertEqual(self.lab.contenu_des_brouillons(), avant, "un refus n'écrit rien")
        return r

    def test_cle_refusee_dans_chaque_forme(self):
        b = self.f["branche"]
        for cle in ("", "a/b", "a.b", "..", ".", "ABC", "Refonte", "a_b", "-a", "a-", "a--b", "a" * 41, "é", "a b", "/etc"):
            with self.subTest(cle=cle):
                self.refuse(2, CLE_INVALIDE, "branche", cle, b)

    def test_cle_acceptee_a_40_caracteres_et_forme_minimale(self):
        b = self.f["branche"]
        for cle in ("a" * 40, "refonte", "a-b-c1", "9"):
            with self.subTest(cle=cle):
                r = self.lab.lancer("branche", cle, b, "--remplacer")
                exiger_ecrit(self, self.lab, r, "branche", cle, self.f["sommet"])

    def test_cle_refusee_en_anglais(self):
        self.refuse(2, CLE_INVALIDE_EN, "branche", "..", self.f["branche"], "--language", "en")

    def test_change_refuse(self):
        b = self.f["branche"]
        for nom in ("", "a/b", "..", "A", "a" * 41, "a_b"):
            with self.subTest(nom=nom):
                self.refuse(2, CHANGE_INVALIDE, "branche", "refonte", b, "--change", nom)
                self.refuse(2, CHANGE_INVALIDE_EN, "branche", "refonte", b, "--change", nom, "--language", "en")

    def test_branche_introuvable(self):
        self.refuse(2, "branche introuvable : feat/absente", "branche", "refonte", "feat/absente")
        self.refuse(2, "branch not found: feat/absente", "branche", "refonte", "feat/absente", "--language", "en")

    def test_une_branche_est_lue_comme_reference_de_branche_seulement(self):
        """Le sommet est refs/heads/<branche> : un nom de tag ou un hash n'est pas une branche."""
        git = self.lab.git
        git(self.lab.espace, "tag", "etiquette", self.f["sommet"])
        self.refuse(2, "branche introuvable : etiquette", "branche", "refonte", "etiquette")
        self.refuse(2, "branche introuvable : " + self.f["sommet"][:12], "branche", "refonte", self.f["sommet"][:12])

    def test_ancien_sommet_mal_forme_ou_introuvable(self):
        b = self.f["branche"]
        phrase = "ancien sommet introuvable ou mal formé"
        for ancien in ("", "abc", "ABCDEF1", "xyz1234", "a" * 41, "1234567890" * 5, "0" * 40, "deadbee"):
            with self.subTest(ancien=ancien):
                self.refuse(2, phrase, "rebase", "refonte", b, "--ancien", ancien)
                self.refuse(2, ANCIEN_INVALIDE_EN, "rebase", "refonte", b, "--ancien", ancien, "--language", "en")

    def test_ancien_sommet_obligatoire_pour_rebase(self):
        avant = self.lab.contenu_des_brouillons()
        r = self.lab.lancer("rebase", "refonte", self.f["branche"])
        self.assertEqual(r.returncode, 2)
        self.assertIn("usage", r.stderr.lower())
        self.assertEqual(self.lab.contenu_des_brouillons(), avant)

    def test_ancien_sommet_qui_n_est_pas_un_commit(self):
        arbre = self.lab.git_texte(self.lab.espace, "rev-parse", "HEAD^{tree}").strip()
        self.refuse(2, "ancien sommet introuvable ou mal formé", "rebase", "refonte", self.f["branche"], "--ancien", arbre[:12])

    def test_usage_d_argparse(self):
        for args in ((), ("inconnu",), ("branche",), ("branche", "refonte"), ("index", "refonte"), ("branche", "refonte", "feat/x", "--inconnue")):
            with self.subTest(args=args):
                r = self.lab.lancer(*args)
                self.assertEqual(r.returncode, 2, r.stderr)
                self.assertIn("usage", r.stderr.lower())
                self.assertEqual(r.stdout, "")

    def test_sommet_deja_dans_main(self):
        self.lab.git(self.lab.espace, "branch", "deja-dans-main", "main")
        self.refuse(2, "aucun commit propre : le sommet est déjà dans main", "branche", "refonte", "deja-dans-main")
        self.refuse(2, "no own commit: the tip is already in main", "branche", "refonte", "deja-dans-main", "--language", "en")


class ChangeNomme(unittest.TestCase):
    """Un change nommé par --change qui n'est pas sur main : sortie 0, « change : <nom> », puis une ligne « absent de main » pour chacun des trois fichiers
    (D4 : un fichier absent de main n'est pas écrit et l'index le dit), aucune ligne de spécification, aucun dossier main-change. Le nom de 40 caractères est accepté."""

    @classmethod
    def setUpClass(cls):
        cls.lab = Lab()
        cls.f = cls.lab.fixtures()

    @classmethod
    def tearDownClass(cls):
        cls.lab.fermer()

    def verifier_absent(self, cle, nom):
        r = self.lab.lancer("branche", cle, self.f["branche"], "--change", nom)
        self.assertEqual(r.returncode, 0, r.stderr)
        d = self.lab.dossier(cle, "dossier-" + self.f["sommet"][:12])
        t = (d / "index.md").read_text(encoding="utf-8")
        self.assertEqual(champ(t, "change"), nom)
        lignes = [l for l in t.splitlines()[1:] if not l.startswith("|")]
        absentes = [l for l in lignes if "absent de main" in l]
        self.assertEqual(len(absentes), 3, lignes)
        for fichier in ("proposal", "design", "tasks"):
            self.assertEqual(len([l for l in absentes if fichier in l]), 1, (fichier, absentes))
        self.assertEqual([l for l in lignes if "présent" in l], [], "rien n'est présent sur main")
        self.assertEqual([l for l in lignes if "spec" in l], [], "aucune ligne de spécification")
        self.assertEqual([n for n in self.lab.noms_du_dossier(d) if n.startswith("main-change")], [], "aucun fichier ni dossier main-change")
        self.assertFalse((d / "main-change").exists())

    def test_change_nomme_absent_de_main(self):
        self.verifier_absent("chg-absent", "inexistant")

    def test_change_de_40_caracteres_accepte(self):
        self.verifier_absent("chg-quarante", "c" * 40)


class AncienBornes(unittest.TestCase):
    """Bornes de l'ancien sommet : 7 caractères hexadécimaux d'un vrai commit acceptés, 6 refusés, 40 acceptés."""

    @classmethod
    def setUpClass(cls):
        cls.lab = Lab()
        cls.f = cls.lab.fixtures()
        cls.ancien = cls.f["sommet"]
        cls.lab.git(cls.f["wt"], "rebase", "-q", "--rebase-merges", "main")

    @classmethod
    def tearDownClass(cls):
        cls.lab.fermer()

    def test_sept_et_quarante_caracteres_acceptes(self):
        for cle, ancien in (("sept", self.ancien[:7]), ("quarante", self.ancien)):
            with self.subTest(longueur=len(ancien)):
                r = self.lab.lancer("rebase", cle, self.f["branche"], "--ancien", ancien)
                exiger_ecrit(self, self.lab, r, "rebase", cle, self.lab.git_texte(self.lab.espace, "rev-parse", self.f["branche"]).strip())
                t = (self.lab.unique_dossier(cle) / "index.md").read_text(encoding="utf-8")
                self.assertEqual(champ(t, "ancien"), self.ancien, "l'ancien sommet abrégé est résolu en entier")

    def test_six_caracteres_refuses(self):
        for langue, phrase in (("fr", ANCIEN_INVALIDE), ("en", ANCIEN_INVALIDE_EN)):
            with self.subTest(langue=langue):
                avant = self.lab.contenu_des_brouillons()
                r = self.lab.lancer("rebase", "six", self.f["branche"], "--ancien", self.ancien[:6], "--language", langue)
                self.assertEqual(r.returncode, 2, r.stderr)
                self.assertIn(phrase, r.stderr)
                self.assertEqual(self.lab.contenu_des_brouillons(), avant)


class ChangeDerive(unittest.TestCase):
    """Le change est le nom de la branche sans son type ni son -t<n> final, quand sa proposition existe sur main ; sinon « change : aucun »."""

    @classmethod
    def setUpClass(cls):
        cls.lab = Lab()
        cls.f = cls.lab.fixtures()
        for branche in ("fix/mychange", "chore/mychange-t12", "test/inconnu-t1", "mychange-t3"):
            wt = cls.lab.arbre(branche, "feat/mychange-t2")
            cls.lab.ecrire(wt, {"propre-" + branche.replace("/", "-") + ".txt": "x\n"})
            cls.lab.valider(wt, "commit propre")

    @classmethod
    def tearDownClass(cls):
        cls.lab.fermer()

    def change_de(self, branche, *extra):
        r = self.lab.lancer("branche", "chg", branche, "--remplacer", *extra)
        self.assertEqual(r.returncode, 0, r.stderr)
        sommet = self.lab.git_texte(self.lab.espace, "rev-parse", "refs/heads/" + branche).strip()
        return champ((self.lab.brouillons / "chg" / ("dossier-" + sommet[:12]) / "index.md").read_text(encoding="utf-8"), "change")

    def test_type_et_suffixe_retires(self):
        self.assertEqual(self.change_de("feat/mychange-t2"), "mychange")
        self.assertEqual(self.change_de("fix/mychange"), "mychange")
        self.assertEqual(self.change_de("chore/mychange-t12"), "mychange")

    def test_sans_type_connu_le_nom_entier_est_le_candidat(self):
        self.assertEqual(self.change_de("mychange-t3"), "mychange")

    def test_pas_de_proposition_sur_main_donne_aucun(self):
        self.assertEqual(self.change_de("test/inconnu-t1"), "aucun")

    def test_option_change_prime_sur_le_nom(self):
        self.assertEqual(self.change_de("test/inconnu-t1", "--change", "mychange"), "mychange")


class DeuxObjetsSansDepotOuAvecDepot(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lab = Lab()
        cls.f = cls.lab.fixtures()

    @classmethod
    def tearDownClass(cls):
        cls.lab.fermer()

    def test_index_exige_depot(self):
        r = self.lab.lancer("index", "refonte")
        self.assertEqual(r.returncode, 2)
        self.assertIn("usage", r.stderr.lower())

    def test_depot_etranger(self):
        import tempfile
        import os
        from pathlib import Path
        autre = Path(os.path.realpath(tempfile.mkdtemp(prefix="dossier-revue-autre-")))
        try:
            self.lab.git(autre, "init", "-q", "-b", "main")
            self.lab.ecrire(autre, {"a.txt": "a\n"})
            self.lab.valider(autre, "autre dépôt")
            self.lab.ecrire(autre, {"a.txt": "b\n"})
            self.lab.git(autre, "add", "a.txt")
            for langue, phrase in (("fr", "dépôt étranger : le worktree n'appartient pas au dépôt de l'outil"),
                                   ("en", "foreign repository: the worktree does not belong to the tool's repository")):
                with self.subTest(langue=langue):
                    r = self.lab.lancer("index", "refonte", "--depot", autre, "--language", langue)
                    self.assertEqual(r.returncode, 2, r.stderr)
                    self.assertIn(phrase, r.stderr)
                    self.assertEqual(self.lab.contenu_des_brouillons(), [])
        finally:
            import shutil
            shutil.rmtree(autre, ignore_errors=True)

    def test_index_vide(self):
        wt = self.lab.arbre("feat/vide")
        self.lab.ecrire(wt, {"vide.txt": "v\n"})
        self.lab.valider(wt, "commit propre")
        r = self.lab.lancer("index", "refonte", "--depot", wt)
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn("index vide : rien à relire", r.stderr)
        r = self.lab.lancer("index", "refonte", "--depot", wt, "--language", "en")
        self.assertIn("empty index: nothing to review", r.stderr)
        self.assertEqual(self.lab.contenu_des_brouillons(), [])

    def test_index_n_est_pas_vide_si_seul_l_arbre_de_travail_change(self):
        wt = self.lab.arbre("feat/seul-travail")
        self.lab.ecrire(wt, {"propre.txt": "p\n"})
        self.lab.valider(wt, "commit propre")
        self.lab.ecrire(wt, {"propre.txt": "modifié sans index\n"})
        r = self.lab.lancer("index", "refonte", "--depot", wt)
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn("index vide", r.stderr)


class SortieJson(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lab = Lab()
        cls.f = cls.lab.fixtures()

    @classmethod
    def tearDownClass(cls):
        cls.lab.fermer()

    def test_json_est_l_enregistrement_de_ecrire_dossier(self):
        r = self.lab.lancer("branche", "refonte", self.f["branche"], "--json")
        self.assertEqual(r.returncode, 0, r.stderr)
        enr = json.loads(r.stdout)
        self.assertEqual(enr["format"], 1)
        self.assertEqual(enr["objet"], "branche")
        self.assertEqual(enr["cle"], "refonte")
        self.assertEqual(enr["sommet"], self.f["sommet"])
        self.assertEqual(enr["dossier"], "refonte/dossier-" + self.f["sommet"][:12])
        self.assertEqual(enr["base"], self.f["base"])
        self.assertEqual(enr["main"], self.f["main"])
        self.assertIsNone(enr["empreinte_index"])
        self.assertEqual(enr["change"], "mychange")
        self.assertEqual(set(enr["comptes"]), {"commits", "fichiers", "fichiers_main", "fichiers_communs", "identites_retirees"})
        self.assertEqual({f["nom"] for f in enr["fichiers"]} >= {"diff.patch", "historique.txt", "fichiers.txt", "base.txt"}, True)
        for f in enr["fichiers"]:
            self.assertEqual(set(f), {"nom", "lignes", "sha256"})


if __name__ == "__main__":
    unittest.main()
