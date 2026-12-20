"""Dossier de revue (change review-dossier, tâche 1.2, lignes 5 à 9 de la table Tests) : sondes sur de vrais dépôts jetables. Chaque fichier de D4 égale
la sortie de Git correspondante ; les trois objets ; la lecture seule (photo avant et après) ; l'auteur sentinelle absent de tout fichier et de toute
sortie ; la branche qui bouge pendant la lecture ; `construire_dossier` n'écrit rien. Écrits avant l'outil : rouges.

    bash tests/run_all.sh dossier_revue
"""
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide_dossier import (AUTEUR2_MAIL, AUTEUR2_NOM, COMMITTER_MAIL, COMMITTER_NOM, CONTENU_UNIQUE, MARQUE, SENTINELLE_MAIL, SENTINELLE_NOM, Lab, champ,  # noqa: E402
                          exiger_ecrit, faux_git, outil, photo_arbre_de_fichiers, sha, tableau)

OPTIONS = ("--no-color", "--no-ext-diff", "--no-textconv", "--no-renames")


class Branche(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lab = Lab()
        cls.f = cls.lab.fixtures()
        cls.r = cls.lab.lancer("branche", "sonde", cls.f["branche"])
        cls.d = cls.lab.dossier("sonde", "dossier-" + cls.f["sommet"][:12])

    @classmethod
    def tearDownClass(cls):
        cls.lab.fermer()

    def lu(self, nom):
        return (self.d / nom).read_bytes()

    def git(self, *args):
        return self.lab.git(self.lab.espace, *args)

    def test_sortie_zero_et_fichiers_attendus(self):
        self.assertEqual(self.r.returncode, 0, self.r.stderr)
        attendus = {"index.md", "diff.patch", "historique.txt", "fichiers.txt", "base.txt", "main-depuis.txt", "intersection.txt", "main-intersection.patch",
                    "main-change/proposal.md", "main-change/tasks.md", "main-change/specs/cap-a/spec.md", "main-change/specs/cap-b/spec.md"}
        self.assertEqual(set(self.lab.noms_du_dossier(self.d)), attendus)

    def test_diff_egale_git_diff_de_la_base_au_sommet(self):
        self.assertEqual(self.lu("diff.patch"), self.git("diff", *OPTIONS, self.f["base"], self.f["sommet"]))
        self.assertIn(CONTENU_UNIQUE.encode(), self.lu("diff.patch"), "le contenu est copié tel que Git le donne")

    def test_base(self):
        self.assertEqual(self.lu("base.txt").decode().strip(), self.f["base"])
        self.assertEqual(len(self.lu("base.txt").decode().splitlines()), 1)

    def test_fichiers_et_main_depuis(self):
        self.assertEqual(self.lu("fichiers.txt"), self.git("diff", "--name-status", *OPTIONS, self.f["base"], self.f["sommet"]))
        self.assertEqual(self.lu("main-depuis.txt"), self.git("diff", "--name-status", *OPTIONS, self.f["base"], "refs/heads/main"))

    def test_intersection_et_extrait_de_main(self):
        self.assertEqual(self.lu("intersection.txt").decode().split(), ["common.txt"])
        self.assertEqual(self.lu("main-intersection.patch"), self.git("diff", *OPTIONS, self.f["base"], "refs/heads/main", "--", "common.txt"))
        self.assertNotIn(b"main-only.txt", self.lu("main-intersection.patch"))

    def test_historique_du_plus_ancien_au_plus_recent_avec_fusion(self):
        texte = self.lu("historique.txt").decode()
        hashes = self.lab.git_texte(self.lab.espace, "rev-list", self.f["base"] + ".." + self.f["sommet"]).split()
        self.assertEqual(len(hashes), 4, "le scénario : première étape, ajout côté, suite, fusion")
        for h in hashes:
            self.assertEqual(texte.count(h), 1, "hash complet, une fois")
            parents = self.lab.git_texte(self.lab.espace, "rev-list", "--parents", "-n", "1", h).split()[1:]
            for p in parents:
                if p in hashes:
                    self.assertLess(texte.index(p), texte.index(h), "le plus ancien d'abord : un parent avant son enfant")
        fusion = self.f["sommet"]
        ligne_fusion = next(l for l in texte.splitlines() if fusion in l)
        self.assertIn("fusion", ligne_fusion)
        for h in hashes:
            if h != fusion:
                self.assertNotIn("fusion", next(l for l in texte.splitlines() if h in l))
        for sujet in ("première étape de la branche", "Joindre le cote", "suite de la branche"):
            self.assertIn(sujet, texte)
        self.assertIn("Corps de la première étape", texte, "le corps du message est copié")

    def test_aucune_identite_dans_aucun_fichier(self):
        for nom, octets in photo_arbre_de_fichiers(self.d).items():
            texte = octets.decode("utf-8", "replace")
            self.assertNotIn(SENTINELLE_NOM, texte, nom)
            self.assertNotIn(SENTINELLE_MAIL, texte, nom)
            self.assertNotIn("zorglub", texte.lower(), nom)
        self.assertIn(MARQUE, self.lu("historique.txt").decode(), "le nom cité dans un corps de message est remplacé")
        self.assertGreaterEqual(int(champ(self.lu("index.md").decode(), "identites_retirees")), 2, "nom et adresse du corps de message")

    def test_aucune_identite_ni_ligne_de_contenu_sur_les_sorties(self):
        exiger_ecrit(self, self.lab, self.r, "branche", "sonde", self.f["sommet"])
        self.assertNotEqual(self.r.stdout.strip(), "")
        for sortie in (self.r.stdout, self.r.stderr):
            self.assertNotIn(SENTINELLE_NOM, sortie)
            self.assertNotIn(SENTINELLE_MAIL, sortie)
            self.assertNotIn(CONTENU_UNIQUE, sortie)
            self.assertNotIn("Corps de la première étape", sortie)

    def test_change_de_main_et_pas_de_la_branche(self):
        self.assertEqual(self.lu("main-change/tasks.md"), self.git("show", "refs/heads/main:openspec/changes/mychange/tasks.md"))
        self.assertIn(b"[ ]", self.lu("main-change/tasks.md"), "la version de main, pas la version cochée de la branche")
        self.assertEqual(self.lu("main-change/proposal.md"), self.git("show", "refs/heads/main:openspec/changes/mychange/proposal.md"))
        self.assertFalse((self.d / "main-change" / "design.md").exists(), "un fichier absent de main n'est pas écrit")

    def test_une_specification_par_capacite(self):
        for capacite, texte in (("cap-a", b"## ADDED A\n"), ("cap-b", b"## ADDED B\n")):
            self.assertEqual(self.lu("main-change/specs/%s/spec.md" % capacite), texte)

    def test_listes_vides_ecrites_aucun(self):
        wt = self.lab.arbre("feat/sans-commun", "main")
        self.lab.ecrire(wt, {"seul.txt": "s\n"})
        sommet = self.lab.valider(wt, "propre sans fichier commun")
        r = self.lab.lancer("branche", "vide", "feat/sans-commun")
        self.assertEqual(r.returncode, 0, r.stderr)
        d = self.lab.dossier("vide", "dossier-" + sommet[:12])
        self.assertEqual((d / "intersection.txt").read_text(encoding="utf-8"), "(aucun)\n")
        self.assertEqual((d / "main-intersection.patch").read_bytes(), b"")
        self.assertEqual(sorted(p.name for p in d.iterdir() if p.is_dir()), [], "aucun change : pas de dossier main-change")
        self.assertEqual(champ((d / "index.md").read_text(encoding="utf-8"), "change"), "aucun")
        rangees = tableau((d / "index.md").read_text(encoding="utf-8"))
        self.assertEqual(rangees["main-intersection.patch"], (0, sha(b"")), "diff vide : un fichier vide nommé au tableau, 0 ligne")
        self.assertEqual(rangees["intersection.txt"], (1, sha(b"(aucun)\n")))

    def test_sommet_deja_dans_main_n_ecrit_rien(self):
        self.lab.git(self.lab.espace, "branch", "feat/vieux", self.f["base"])
        avant = self.lab.contenu_des_brouillons()
        r = self.lab.lancer("branche", "vieux", "feat/vieux")
        self.assertEqual(r.returncode, 2)
        self.assertIn("aucun commit propre : le sommet est déjà dans main", r.stderr)
        self.assertEqual(r.stdout, "")
        self.assertEqual(self.lab.contenu_des_brouillons(), avant)


class BrancheQuiBouge(unittest.TestCase):
    def test_tous_les_fichiers_viennent_du_sommet_resolu_au_depart(self):
        lab = Lab()
        try:
            f = lab.fixtures()
            env, compteur = faux_git(lab, deplacer=(f["branche"], f["wt"]))
            r = lab.lancer("branche", "bouge", f["branche"], env=env)
            self.assertEqual(r.returncode, 0, r.stderr)
            nouveau = lab.git_texte(lab.espace, "rev-parse", f["branche"]).strip()
            self.assertNotEqual(nouveau, f["sommet"], "la branche a bien bougé pendant la lecture")
            d = lab.dossier("bouge", "dossier-" + f["sommet"][:12])
            self.assertTrue(d.is_dir(), lab.contenu_des_brouillons())
            self.assertNotIn(b"bouge.txt", (d / "diff.patch").read_bytes())
            self.assertNotIn("commit apres la resolution", (d / "historique.txt").read_text(encoding="utf-8"))
            self.assertEqual(champ((d / "index.md").read_text(encoding="utf-8"), "sommet"), f["sommet"])
        finally:
            lab.fermer()


class ConstruireNEcritRien(unittest.TestCase):
    def test_construire_dossier_ne_touche_ni_les_brouillons_ni_le_depot(self):
        lab = Lab()
        try:
            f = lab.fixtures()
            dr = outil()
            avant_b = lab.contenu_des_brouillons()
            avant_d = lab.photo_du_depot(lab.espace)
            fichiers_avant = sorted(str(p) for p in lab.espace.rglob("*") if ".git" not in p.parts)
            resultat = dr.construire_dossier(lab.espace, "branche", "sonde", branche=f["branche"])
            self.assertIsNotNone(resultat)
            self.assertEqual(lab.contenu_des_brouillons(), avant_b)
            self.assertEqual(lab.photo_du_depot(lab.espace), avant_d)
            self.assertEqual(sorted(str(p) for p in lab.espace.rglob("*") if ".git" not in p.parts), fichiers_avant)
        finally:
            lab.fermer()


class LectureSeule(unittest.TestCase):
    """Références, noms et nombre d'objets, octets et date de l'index, configuration : identiques avant et après, pour chaque objet."""

    def photo_avant_apres(self, lab, cwd, *args):
        avant = lab.photo_du_depot(cwd)
        r = lab.lancer(*args)
        exiger_ecrit(self, lab, r, args[0], args[1])
        self.assertEqual(lab.photo_du_depot(cwd), avant)

    def test_branche(self):
        lab = Lab()
        try:
            f = lab.fixtures()
            self.photo_avant_apres(lab, lab.espace, "branche", "ro", f["branche"])
            self.photo_avant_apres(lab, f["wt"], "branche", "ro", f["branche"], "--remplacer")
        finally:
            lab.fermer()

    def test_index(self):
        lab = Lab()
        try:
            lab.fixtures()
            wt = lab.arbre("feat/idx-ro", "feat/mychange-t2")
            lab.ecrire(wt, {"common.txt": "un\ndeux\ntrois\nindexé\n", "autre.txt": "modifié\n"})
            lab.git(wt, "add", "common.txt")
            self.photo_avant_apres(lab, wt, "index", "ro", "--depot", wt)
        finally:
            lab.fermer()

    def test_rebase(self):
        lab = Lab()
        try:
            f = lab.fixtures()
            ancien = f["sommet"]
            lab.git(f["wt"], "rebase", "-q", "main")
            self.photo_avant_apres(lab, lab.espace, "rebase", "ro", f["branche"], "--ancien", ancien[:10])
        finally:
            lab.fermer()


class Rebase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lab = Lab()
        cls.f = cls.lab.fixtures()
        cls.ancien = cls.f["sommet"]
        cls.ancienne_base = cls.f["base"]
        cls.lab.git(cls.f["wt"], "rebase", "-q", "--rebase-merges", "main")
        cls.nouveau = cls.lab.git_texte(cls.lab.espace, "rev-parse", cls.f["branche"]).strip()
        cls.nouvelle_base = cls.lab.git_texte(cls.lab.espace, "merge-base", "main", cls.f["branche"]).strip()
        cls.r = cls.lab.lancer("rebase", "rb", cls.f["branche"], "--ancien", cls.ancien[:9])
        cls.d = cls.lab.dossier("rb", "dossier-" + cls.nouveau[:12])

    @classmethod
    def tearDownClass(cls):
        cls.lab.fermer()

    def test_rebase_ecrit_le_dossier_du_nouveau_sommet(self):
        self.assertEqual(self.r.returncode, 0, self.r.stderr)
        self.assertNotEqual(self.nouveau, self.ancien)
        self.assertTrue(self.d.is_dir(), self.lab.contenu_des_brouillons())

    def test_ancien_et_ancienne_base_dans_l_index(self):
        t = (self.d / "index.md").read_text(encoding="utf-8")
        self.assertTrue(t.startswith("dossier de revue : format=1 ; objet=rebase ; sommet=" + self.nouveau))
        self.assertEqual(champ(t, "ancien"), self.ancien)
        self.assertEqual(champ(t, "ancienne_base"), self.ancienne_base)
        self.assertEqual(champ(t, "base"), self.nouvelle_base)
        self.assertNotEqual(self.ancienne_base, self.nouvelle_base)

    def test_range_diff_depuis_les_deux_bases_sans_auteur(self):
        brut = self.lab.git_texte(self.lab.espace, "range-diff", "--no-color", self.ancienne_base + ".." + self.ancien, self.nouvelle_base + ".." + self.nouveau)
        ecrit = (self.d / "range-diff.txt").read_text(encoding="utf-8")
        self.assertTrue(ecrit.strip(), "range-diff non vide")
        self.assertEqual(len(ecrit.splitlines()), len(brut.splitlines()), "mêmes lignes, seules les identités sont remplacées")
        self.assertNotIn(SENTINELLE_NOM, ecrit)
        self.assertNotIn(SENTINELLE_MAIL, ecrit)
        for ligne in ecrit.splitlines():
            m = re.search(r"Author:(.*)$", ligne)
            if m:
                self.assertEqual(m.group(1).strip(), MARQUE, ligne)
        if "Author:" in brut:
            self.assertIn("Author: " + MARQUE, ecrit)
            self.assertGreaterEqual(int(champ((self.d / "index.md").read_text(encoding="utf-8"), "identites_retirees")), 1)

    def test_pas_de_range_diff_pour_les_autres_objets(self):
        r = self.lab.lancer("branche", "autre", self.f["branche"])
        d = exiger_ecrit(self, self.lab, r, "branche", "autre", self.nouveau)
        self.assertFalse((d / "range-diff.txt").exists())
        self.assertTrue((self.d / "range-diff.txt").is_file(), "le témoin : l'objet rebase l'écrit")


class RangeDiffAuteurChange(unittest.TestCase):
    """Le remplacement des lignes « Author: » de range-diff, sans condition : un rebase qui change l'auteur de chaque commit fait apparaître les métadonnées."""

    @classmethod
    def setUpClass(cls):
        cls.lab = Lab()
        cls.f = cls.lab.fixtures()
        wt = cls.f["wt"]
        cls.ancien = cls.f["sommet"]
        cls.lab.git(wt, "rebase", "-q", "main", "--exec", 'git commit -q --amend --no-edit --author="%s <%s>"' % (AUTEUR2_NOM, AUTEUR2_MAIL))
        cls.nouveau = cls.lab.git_texte(cls.lab.espace, "rev-parse", cls.f["branche"]).strip()
        cls.ancienne_base = cls.f["base"]
        cls.nouvelle_base = cls.lab.git_texte(cls.lab.espace, "merge-base", "main", cls.f["branche"]).strip()
        cls.r = cls.lab.lancer("rebase", "auteurs", cls.f["branche"], "--ancien", cls.ancien)
        cls.d = cls.lab.dossier("auteurs", "dossier-" + cls.nouveau[:12])

    @classmethod
    def tearDownClass(cls):
        cls.lab.fermer()

    def test_le_scenario_fait_apparaitre_des_lignes_author(self):
        brut = self.lab.git_texte(self.lab.espace, "range-diff", "--no-color", self.ancienne_base + ".." + self.ancien, self.nouvelle_base + ".." + self.nouveau)
        self.assertIn("Author:", brut, "sans ligne Author: le test serait vide")
        self.assertIn(AUTEUR2_NOM, brut)

    def test_lignes_author_remplacees_et_identites_absentes(self):
        self.assertEqual(self.r.returncode, 0, self.r.stderr)
        ecrit = (self.d / "range-diff.txt").read_text(encoding="utf-8")
        self.assertIn("Author: " + MARQUE, ecrit)
        lignes_author = [l for l in ecrit.splitlines() if re.search(r"Author:", l)]
        self.assertTrue(lignes_author)
        for ligne in lignes_author:
            self.assertEqual(re.search(r"Author:(.*)$", ligne).group(1).strip(), MARQUE, ligne)
        for sentinelle in (SENTINELLE_NOM, SENTINELLE_MAIL, AUTEUR2_NOM, AUTEUR2_MAIL, "zorglub", "quasar"):
            self.assertNotIn(sentinelle, ecrit.lower() if sentinelle.islower() else ecrit)
        self.assertGreaterEqual(int(champ((self.d / "index.md").read_text(encoding="utf-8"), "identites_retirees")), 1)
        for sortie in (self.r.stdout, self.r.stderr):
            self.assertNotIn(AUTEUR2_NOM, sortie)
            self.assertNotIn(AUTEUR2_MAIL, sortie)


class FichiersEtIntersection(unittest.TestCase):
    """L'ordre et la forme de fichiers.txt et d'intersection.txt : l'ordre des chemins en octets (pas celui des statuts), un chemin avec une tabulation
    gardé tel que Git le cite, plusieurs chemins communs."""

    @classmethod
    def setUpClass(cls):
        cls.lab = Lab()
        cls.f = cls.lab.fixtures()
        wt = cls.f["wt"]
        cls.tab = "a\tb.txt"
        cls.communs = [cls.tab, "b-commun.txt", "sous/dossier/c-commun.txt", "ébauche-commune.txt"]
        cls.lab.ecrire(wt, {nom: "branche\n" for nom in cls.communs + ["zzz-seul-branche.txt", "ébène-seul-branche.txt"]})
        cls.lab.valider(wt, "fichiers communs côté branche")
        cls.lab.ecrire(cls.lab.espace, {nom: "main\n" for nom in cls.communs + ["autre-seul-main.txt"]})
        cls.lab.valider(cls.lab.espace, "fichiers communs côté main")
        cls.sommet = cls.lab.git_texte(cls.lab.espace, "rev-parse", cls.f["branche"]).strip()
        cls.base = cls.lab.git_texte(cls.lab.espace, "merge-base", "main", cls.f["branche"]).strip()
        cls.r = cls.lab.lancer("branche", "ordre", cls.f["branche"])
        cls.d = cls.lab.dossier("ordre", "dossier-" + cls.sommet[:12])

    @classmethod
    def tearDownClass(cls):
        cls.lab.fermer()

    def git(self, *args):
        return self.lab.git(self.lab.espace, *args)

    def test_fichiers_egal_git_et_chemins_tries_par_octets(self):
        self.assertEqual(self.r.returncode, 0, self.r.stderr)
        brut = self.git("diff", "--name-status", *OPTIONS, self.base, self.sommet)
        self.assertEqual((self.d / "fichiers.txt").read_bytes(), brut)
        lignes = (self.d / "fichiers.txt").read_text(encoding="utf-8").splitlines()
        chemins = [l.split("\t", 1)[1] for l in lignes]
        simples = [c for c in chemins if not c.startswith('"')]
        self.assertEqual(simples, sorted(simples, key=lambda c: c.encode("utf-8")), "les chemins sont triés par octets UTF-8")
        self.assertEqual(len(chemins), len(set(chemins)))

    def test_lignes_non_triees_par_statut(self):
        lignes = (self.d / "fichiers.txt").read_text(encoding="utf-8").splitlines()
        statuts = {l.split("\t", 1)[0] for l in lignes}
        self.assertGreaterEqual(len(statuts), 2, "le scénario mêle plusieurs statuts (A et M)")
        self.assertNotEqual(lignes, sorted(lignes), "un tri des lignes entières (par statut d'abord) est une erreur : l'ordre est celui des chemins")

    def test_chemin_avec_tabulation_garde_la_forme_citee_par_git(self):
        cite = '"a\\tb.txt"'
        for nom in ("fichiers.txt", "intersection.txt", "main-depuis.txt"):
            with self.subTest(fichier=nom):
                self.assertIn(cite, (self.d / nom).read_text(encoding="utf-8").splitlines() if nom == "intersection.txt" else
                              [l.split("\t", 1)[1] for l in (self.d / nom).read_text(encoding="utf-8").splitlines()])

    def test_intersection_plusieurs_chemins_dans_l_ordre_de_git(self):
        lignes = (self.d / "fichiers.txt").read_text(encoding="utf-8").splitlines()
        principaux = [l.split("\t", 1)[1] for l in lignes]
        main = {l.split("\t", 1)[1] for l in (self.d / "main-depuis.txt").read_text(encoding="utf-8").splitlines()}
        attendu = [c for c in principaux if c in main]
        self.assertGreaterEqual(len(attendu), 4)
        self.assertEqual((self.d / "intersection.txt").read_text(encoding="utf-8").splitlines(), attendu)
        simples = [c for c in attendu if not c.startswith('"')]
        self.assertEqual(simples, sorted(simples, key=lambda c: c.encode("utf-8")))

    def test_extrait_de_main_porte_tous_les_chemins_communs(self):
        attendu = self.git("diff", *OPTIONS, self.base, "refs/heads/main", "--", "common.txt", *self.communs)   # common.txt : modifié des deux côtés par fixtures()
        self.assertEqual((self.d / "main-intersection.patch").read_bytes(), attendu)
        self.assertNotIn(b"autre-seul-main", (self.d / "main-intersection.patch").read_bytes())


class CommitterDistinct(unittest.TestCase):
    """Un committer différent de l'auteur, cité dans le corps d'un autre commit : absent de tout fichier et de toute sortie, compté dans identites_retirees."""

    def test_committer_absent_et_compte(self):
        lab = Lab()
        try:
            f = lab.fixtures()
            controle = lab.lancer("branche", "controle", f["branche"])
            self.assertEqual(controle.returncode, 0, controle.stderr)
            avant = int(champ((lab.dossier("controle", "dossier-" + f["sommet"][:12]) / "index.md").read_text(encoding="utf-8"), "identites_retirees"))
            wt = f["wt"]
            lab.ecrire(wt, {"par-un-autre.txt": "x\n"})
            lab.valider_committer(wt, "commit rejoué par un autre committer", (COMMITTER_NOM, COMMITTER_MAIL))
            lab.ecrire(wt, {"cite.txt": "y\n"})
            sommet = lab.valider(wt, "commit qui cite le committer\n\nRejoué par %s <%s>." % (COMMITTER_NOM, COMMITTER_MAIL))
            r = lab.lancer("branche", "committer", f["branche"], "--json")
            self.assertEqual(r.returncode, 0, r.stderr)
            d = lab.dossier("committer", "dossier-" + sommet[:12])
            for sortie in (r.stdout, r.stderr):
                self.assertNotIn(COMMITTER_NOM, sortie)
                self.assertNotIn(COMMITTER_MAIL, sortie)
            for nom, octets in photo_arbre_de_fichiers(d).items():
                texte = octets.decode("utf-8", "replace")
                self.assertNotIn(COMMITTER_NOM, texte, nom)
                self.assertNotIn(COMMITTER_MAIL, texte, nom)
                self.assertNotIn("pulsar", texte.lower(), nom)
            apres = int(champ((d / "index.md").read_text(encoding="utf-8"), "identites_retirees"))
            self.assertGreaterEqual(apres, avant + 2, "le nom et l'adresse du committer cités dans le corps sont comptés")
        finally:
            lab.fermer()


class ArbreDeTravailJamaisLu(unittest.TestCase):
    """L'arbre de travail et l'index du worktree de la branche ne paraissent dans aucun fichier du dossier (objet branche) : seul l'objet index lit l'index."""

    def test_modifications_non_validees_absentes(self):
        lab = Lab()
        try:
            f = lab.fixtures()
            propre = lab.lancer("branche", "propre", f["branche"])
            self.assertEqual(propre.returncode, 0, propre.stderr)
            d_propre = lab.dossier("propre", "dossier-" + f["sommet"][:12])
            wt = f["wt"]
            lab.ecrire(wt, {"common.txt": "un\ndeux\ntrois\nMODIF-NON-INDEXEE-5150\n", "suite.txt": "suite\nMODIF-INDEXEE-5151\n", "non-suivi-5152.txt": "NON-SUIVI-5152\n"})
            lab.git(wt, "add", "suite.txt")
            sale = lab.lancer("branche", "sale", f["branche"])
            self.assertEqual(sale.returncode, 0, sale.stderr)
            d_sale = lab.dossier("sale", "dossier-" + f["sommet"][:12])
            for nom, octets in photo_arbre_de_fichiers(d_sale).items():
                for marque in (b"MODIF-NON-INDEXEE-5150", b"MODIF-INDEXEE-5151", b"NON-SUIVI-5152", b"non-suivi"):
                    self.assertNotIn(marque, octets, nom)
            for nom in ("diff.patch", "fichiers.txt"):
                self.assertEqual((d_sale / nom).read_bytes(), (d_propre / nom).read_bytes(), nom)
            self.assertEqual(tableau((d_sale / "index.md").read_text(encoding="utf-8")), tableau((d_propre / "index.md").read_text(encoding="utf-8")),
                             "mêmes lignes et mêmes empreintes : l'arbre de travail n'entre pas")
        finally:
            lab.fermer()


class Index(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lab = Lab()
        cls.f = cls.lab.fixtures()
        cls.wt = cls.lab.arbre("feat/sonde-index", "feat/mychange-t2")
        cls.lab.ecrire(cls.wt, {"propre.txt": "propre\n"})
        cls.tete = cls.lab.valider(cls.wt, "commit propre de la branche")
        cls.lab.ecrire(cls.wt, {"common.txt": "un\ndeux\ntrois\nligne indexée\n", "nouveau-indexe.txt": "ni\n", "autre.txt": "non indexé\n"})
        cls.lab.git(cls.wt, "add", "common.txt", "nouveau-indexe.txt")
        cls.r = cls.lab.lancer("index", "idx", "--depot", cls.wt)
        cls.diff_index = cls.lab.git(cls.wt, "diff", "--cached", "HEAD")
        cls.d = cls.lab.dossier("idx", "dossier-index-" + sha(cls.diff_index)[:12])

    @classmethod
    def tearDownClass(cls):
        cls.lab.fermer()

    def test_diff_de_la_base_et_diff_de_l_index_seul(self):
        self.assertEqual(self.r.returncode, 0, self.r.stderr)
        base = self.lab.git_texte(self.wt, "merge-base", "main", "HEAD").strip()
        self.assertEqual((self.d / "diff.patch").read_bytes(), self.lab.git(self.wt, "diff", "--cached", *OPTIONS, base))
        self.assertEqual((self.d / "diff-index.patch").read_bytes(), self.diff_index)
        self.assertNotIn(b"non index", (self.d / "diff.patch").read_bytes(), "l'arbre de travail non indexé n'entre pas")
        self.assertIn(b"propre.txt", (self.d / "diff.patch").read_bytes())
        self.assertNotIn(b"propre.txt", (self.d / "diff-index.patch").read_bytes())

    def test_historique_finit_par_la_ligne_de_l_index_non_commite(self):
        derniere = (self.d / "historique.txt").read_text(encoding="utf-8").rstrip("\n").splitlines()[-1]
        self.assertEqual(derniere, "index non commité : 2 fichiers")

    def test_empreinte_et_sommet(self):
        t = (self.d / "index.md").read_text(encoding="utf-8")
        self.assertEqual(champ(t, "sommet"), self.tete)
        self.assertEqual(champ(t, "empreinte_index"), sha(self.diff_index))

    def test_fichiers_du_dossier_index(self):
        noms = set(self.lab.noms_du_dossier(self.d))
        self.assertTrue({"index.md", "diff.patch", "diff-index.patch", "historique.txt", "fichiers.txt", "base.txt", "main-depuis.txt", "intersection.txt",
                         "main-intersection.patch"} <= noms, noms)


class Identites(unittest.TestCase):
    def test_auteur_et_adresse_sentinelles_absents_des_fichiers_et_des_sorties(self):
        lab = Lab()
        try:
            f = lab.fixtures()
            lab.git(f["wt"], "rebase", "-q", "--rebase-merges", "main")
            for args in (("branche", "id", f["branche"], "--json"), ("rebase", "id2", f["branche"], "--ancien", f["sommet"], "--json")):
                with self.subTest(objet=args[0]):
                    r = lab.lancer(*args)
                    self.assertEqual(r.returncode, 0, r.stderr)
                    for sortie in (r.stdout, r.stderr):
                        self.assertNotIn(SENTINELLE_NOM, sortie)
                        self.assertNotIn(SENTINELLE_MAIL, sortie)
            for cle in ("id", "id2"):
                for dossier in (lab.brouillons / cle).iterdir():
                    for nom, octets in photo_arbre_de_fichiers(dossier).items():
                        texte = octets.decode("utf-8", "replace")
                        self.assertNotIn(SENTINELLE_NOM, texte, nom)
                        self.assertNotIn(SENTINELLE_MAIL, texte, nom)
        finally:
            lab.fermer()


if __name__ == "__main__":
    unittest.main()
