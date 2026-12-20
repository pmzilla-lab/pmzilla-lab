"""Dossier de revue (change review-dossier, tâche 1.1, ligne 2 de la table Tests) : le fichier d'index au format 1 (design D5) : première ligne exacte,
champs dans l'ordre, date de Paris, nom du dossier pour un sommet et pour un index, tableau des fichiers (lignes, SHA-256), aucun chemin absolu,
l'arbre, l'outil modifié. Écrits avant l'outil : rouges.

    bash tests/run_all.sh dossier_revue
"""
import re
import shutil
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide_dossier import CHAMPS_DANS_L_ORDRE, Lab, champ, champs, exiger_ecrit, sha, tableau  # noqa: E402


class IndexDeBranche(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lab = Lab()
        cls.f = cls.lab.fixtures()
        cls.r = cls.lab.lancer("branche", "refonte", cls.f["branche"])
        cls.dossier = cls.lab.dossier("refonte", "dossier-" + cls.f["sommet"][:12])

    @classmethod
    def tearDownClass(cls):
        cls.lab.fermer()

    def index(self):
        return (self.dossier / "index.md").read_text(encoding="utf-8")

    def test_dossier_nomme_par_les_12_premiers_caracteres_du_sommet(self):
        self.assertEqual(self.r.returncode, 0, self.r.stderr)
        self.assertTrue(self.dossier.is_dir(), self.lab.contenu_des_brouillons())

    def test_premiere_ligne_exacte(self):
        self.assertEqual(self.index().splitlines()[0], "dossier de revue : format=1 ; objet=branche ; sommet=" + self.f["sommet"])

    def test_champs_dans_l_ordre_de_d5(self):
        noms = [n for n, _ in champs(self.index())]
        retenus = [n for n in noms if n in CHAMPS_DANS_L_ORDRE]
        attendus = [n for n in CHAMPS_DANS_L_ORDRE if n not in ("empreinte_index", "ancien", "ancienne_base")]
        self.assertEqual(retenus, attendus)
        for absent in ("empreinte_index", "ancien", "ancienne_base"):
            self.assertNotIn(absent, noms, "champ réservé à un autre objet")

    def test_valeurs(self):
        t = self.index()
        self.assertEqual(champ(t, "cle"), "refonte")
        self.assertEqual(champ(t, "branche"), self.f["branche"])
        self.assertEqual(champ(t, "sommet"), self.f["sommet"])
        self.assertEqual(champ(t, "base"), self.f["base"])
        self.assertEqual(champ(t, "main"), self.f["main"])
        self.assertEqual(champ(t, "change"), "mychange")
        self.assertEqual(champ(t, "outil_modifie"), "non")
        self.assertRegex(champ(t, "outil"), r"^[0-9a-f]{40}$")
        self.assertEqual(champ(t, "outil"), self.lab.git_texte(self.lab.espace, "rev-parse", "HEAD").strip())

    def test_date_de_paris(self):
        self.assertRegex(champ(self.index(), "date"), r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d[+-]\d\d:\d\d$")

    def test_compte_des_commits_et_des_fichiers(self):
        t = self.index()
        git = self.lab.git_texte
        self.assertEqual(champ(t, "commits"), str(len(git(self.lab.espace, "rev-list", self.f["base"] + ".." + self.f["sommet"]).split())))
        self.assertEqual(champ(t, "fichiers"), str(len(git(self.lab.espace, "diff", "--name-only", "--no-renames", self.f["base"], self.f["sommet"]).split())))
        self.assertEqual(champ(t, "fichiers_main"), str(len(git(self.lab.espace, "diff", "--name-only", "--no-renames", self.f["base"], "main").split())))
        self.assertEqual(champ(t, "fichiers_communs"), "1")

    def test_arbre_est_le_nom_du_dossier_du_worktree_jamais_un_chemin(self):
        t = self.index()
        self.assertEqual(champ(t, "arbre"), self.f["wt"].name)
        self.assertNotIn(str(self.lab.tmp), t)
        self.assertNotRegex(t, r"(^|[\s|:=])/(Users|private|tmp|var|home)/")

    def test_arbre_aucun_quand_la_branche_n_est_pas_extraite(self):
        self.lab.git(self.lab.espace, "branch", "feat/sans-arbre", "feat/mychange-t2")
        wt = self.lab.arbre("feat/temporaire", "feat/mychange-t2")
        self.lab.ecrire(wt, {"propre.txt": "p\n"})
        sommet = self.lab.valider(wt, "propre")
        self.lab.git(self.lab.espace, "update-ref", "refs/heads/feat/sans-arbre", sommet)
        r = self.lab.lancer("branche", "aucun-arbre", "feat/sans-arbre")
        self.assertEqual(r.returncode, 0, r.stderr)
        t = (self.lab.dossier("aucun-arbre", "dossier-" + sommet[:12]) / "index.md").read_text(encoding="utf-8")
        self.assertEqual(champ(t, "arbre"), "aucun")

    def test_lignes_du_change_sur_main(self):
        t = self.index()
        lignes = t.splitlines()
        self.assertTrue(any("proposal" in l and "présent" in l and "absent" not in l for l in lignes), "proposal présent")
        self.assertTrue(any("tasks" in l and "présent" in l for l in lignes), "tasks présent")
        self.assertTrue(any("design" in l and "absent de main" in l for l in lignes), "design absent de main")
        self.assertEqual(sum(1 for l in lignes if "spec" in l and "présent" in l and "cap-" in l), 2, "un présent par fichier de spécification delta")

    def test_tableau_decrit_chaque_fichier_autre_que_index(self):
        rangees = tableau(self.index())
        presents = {n for n in self.lab.noms_du_dossier(self.dossier)} - {"index.md"}
        self.assertEqual(set(rangees), presents)
        for nom, (lignes, empreinte) in rangees.items():
            octets = (self.dossier / nom).read_bytes()
            self.assertEqual(empreinte, sha(octets), nom)
            self.assertEqual(lignes, len(octets.splitlines()), nom)
        self.assertEqual(list(rangees), sorted(rangees), "lignes triées")

    def test_en_tete_du_tableau(self):
        self.assertIn("| fichier | lignes | sha256 |", self.index())

    def test_aucun_chemin_absolu_nulle_part_dans_le_dossier(self):
        exiger_ecrit(self, self.lab, self.r, "branche", "refonte", self.f["sommet"])
        noms = self.lab.noms_du_dossier(self.dossier)
        self.assertIn("index.md", noms)
        self.assertIn("historique.txt", noms)
        for nom in self.lab.noms_du_dossier(self.dossier):
            if nom.endswith(".patch"):
                continue
            texte = (self.dossier / nom).read_text(encoding="utf-8")
            self.assertNotIn(str(self.lab.tmp), texte, nom)


class OutilModifie(unittest.TestCase):
    def test_non_puis_oui_sur_une_copie_modifiee(self):
        lab = Lab()
        try:
            f = lab.fixtures()
            # l'outil est déjà versionné par le commit de base de Lab : pas de second commit (il sortirait 1, « nothing to commit »)
            r = lab.lancer("branche", "outil", f["branche"])
            self.assertEqual(r.returncode, 0, r.stderr)
            t = (lab.dossier("outil", "dossier-" + f["sommet"][:12]) / "index.md").read_text(encoding="utf-8")
            self.assertEqual(champ(t, "outil_modifie"), "non")
            self.assertEqual(champ(t, "outil"), lab.git_texte(lab.espace, "rev-parse", "HEAD").strip())
            chemin = lab.espace / "tools" / "dossier_revue.py"
            chemin.write_text(chemin.read_text(encoding="utf-8") + "\n# copie modifiée\n", encoding="utf-8")
            r = lab.lancer("branche", "outil", f["branche"], "--remplacer")
            self.assertEqual(r.returncode, 0, r.stderr)
            t = (lab.dossier("outil", "dossier-" + f["sommet"][:12]) / "index.md").read_text(encoding="utf-8")
            self.assertEqual(champ(t, "outil_modifie"), "oui")
        finally:
            lab.fermer()


class IndexDEIndex(unittest.TestCase):
    def test_nom_empreinte_et_champs_d_un_dossier_index(self):
        lab = Lab()
        try:
            f = lab.fixtures()
            wt = lab.arbre("feat/idx", "feat/mychange-t2")
            lab.ecrire(wt, {"common.txt": "un\ndeux\ntrois\nchangement indexé\n"})
            lab.git(wt, "add", "common.txt")
            lab.ecrire(wt, {"autre.txt": "modifié hors de l'index\n"})
            r = lab.lancer("index", "revue-index", "--depot", wt)
            self.assertEqual(r.returncode, 0, r.stderr)
            diff_index = lab.git(wt, "diff", "--cached", "HEAD")
            nom = "dossier-index-" + sha(diff_index)[:12]
            dossier = lab.dossier("revue-index", nom)
            self.assertTrue(dossier.is_dir(), lab.contenu_des_brouillons())
            t = (dossier / "index.md").read_text(encoding="utf-8")
            head = lab.git_texte(wt, "rev-parse", "HEAD").strip()
            self.assertEqual(t.splitlines()[0], "dossier de revue : format=1 ; objet=index ; sommet=" + head)
            self.assertEqual(champ(t, "empreinte_index"), sha(diff_index))
            self.assertEqual(champ(t, "arbre"), wt.name)
            self.assertEqual(champ(t, "branche"), "feat/idx")
            noms = [n for n, _ in champs(t)]
            self.assertLess(noms.index("empreinte_index"), noms.index("base"))
        finally:
            lab.fermer()

    def test_tete_detachee_branche_et_change_aucun(self):
        lab = Lab()
        try:
            lab.fixtures()
            wt = lab.arbres / "wt-detache"
            lab.git(lab.espace, "worktree", "add", "-q", "--detach", str(wt), "feat/mychange-t2")
            lab.ecrire(wt, {"common.txt": "un\ndeux\ntrois\nindexé sur tête détachée\n"})
            lab.git(wt, "add", "common.txt")
            r = lab.lancer("index", "detache", "--depot", wt)
            self.assertEqual(r.returncode, 0, r.stderr)
            diff_index = lab.git(wt, "diff", "--cached", "HEAD")
            t = (lab.dossier("detache", "dossier-index-" + sha(diff_index)[:12]) / "index.md").read_text(encoding="utf-8")
            self.assertEqual(champ(t, "branche"), "aucune")
            self.assertEqual(champ(t, "change"), "aucun")
            self.assertEqual(champ(t, "arbre"), "wt-detache")
        finally:
            lab.fermer()

    def test_un_nouvel_index_donne_un_nouveau_dossier(self):
        lab = Lab()
        try:
            lab.fixtures()
            wt = lab.arbre("feat/idx2", "feat/mychange-t2")
            lab.ecrire(wt, {"common.txt": "un\ndeux\ntrois\nA\n"})
            lab.git(wt, "add", "common.txt")
            self.assertEqual(lab.lancer("index", "k", "--depot", wt).returncode, 0)
            lab.ecrire(wt, {"common.txt": "un\ndeux\ntrois\nB\n"})
            lab.git(wt, "add", "common.txt")
            self.assertEqual(lab.lancer("index", "k", "--depot", wt).returncode, 0)
            self.assertEqual(len([p for p in (lab.brouillons / "k").iterdir()]), 2)
        finally:
            lab.fermer()


if __name__ == "__main__":
    unittest.main()
