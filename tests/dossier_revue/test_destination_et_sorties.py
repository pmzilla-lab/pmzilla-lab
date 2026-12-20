"""Dossier de revue (change review-dossier, tâche 1.1, lignes 11 à 13 de la table Tests) : la destination (design D7), l'atomicité (un échec de Git à
chaque étape de D8), les codes de sortie et les phrases en français et en anglais, le code 78, l'erreur inattendue. Écrits avant l'outil : rouges.

    bash tests/run_all.sh dossier_revue
"""
import json
import os
import re
import shutil
import stat
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide_dossier import ETAPES, Lab, OUTILS, a_echoue, champ, exiger_ecrit, faux_git, outil, photo_arbre_de_fichiers, sha  # noqa: E402


class Destination(unittest.TestCase):
    def setUp(self):
        self.lab = Lab()
        self.f = self.lab.fixtures()
        self.nom = "dossier-" + self.f["sommet"][:12]

    def tearDown(self):
        self.lab.fermer()

    def lancer(self, *extra, cle="dest"):
        return self.lab.lancer("branche", cle, self.f["branche"], *extra)

    def test_brouillons_absents_refus_rien_cree(self):
        shutil.rmtree(self.lab.brouillons)
        for langue, phrase in (("fr", "dossier des brouillons introuvable"), ("en", "drafts folder not found")):
            with self.subTest(langue=langue):
                r = self.lancer("--language", langue)
                self.assertEqual((r.returncode, r.stdout), (3, ""))
                self.assertIn(phrase, r.stderr)
                self.assertFalse(self.lab.brouillons.exists(), "l'outil ne crée jamais le dossier des brouillons")

    def test_dossier_de_la_cle_en_lien_refuse(self):
        dehors = self.lab.tmp / "dehors"
        dehors.mkdir()
        os.symlink(dehors, self.lab.brouillons / "dest")
        r = self.lancer()
        self.assertEqual(r.returncode, 3)
        self.assertIn("destination refusée : lien symbolique", r.stderr)
        self.assertEqual(list(dehors.iterdir()), [], "rien d'écrit de l'autre côté du lien")
        r = self.lancer("--language", "en")
        self.assertIn("destination refused: symbolic link", r.stderr)

    def test_dossier_en_lien_refuse(self):
        (self.lab.brouillons / "dest").mkdir()
        dehors = self.lab.tmp / "dehors"
        dehors.mkdir()
        os.symlink(dehors, self.lab.brouillons / "dest" / self.nom)
        r = self.lancer("--remplacer")
        self.assertEqual(r.returncode, 3)
        self.assertIn("destination refusée : lien symbolique", r.stderr)
        self.assertEqual(list(dehors.iterdir()), [])

    def test_brouillons_lui_meme_en_lien_est_suivi(self):
        reel = self.lab.tmp / "brouillons-reels"
        reel.mkdir()
        self.lab.brouillons.rmdir()
        os.symlink(reel, self.lab.brouillons)
        r = self.lancer()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue((reel / "dest" / self.nom / "index.md").is_file())

    def test_modes_0700_et_0600(self):
        r = self.lancer()
        self.assertEqual(r.returncode, 0, r.stderr)
        d = self.lab.brouillons / "dest" / self.nom
        self.assertEqual(stat.S_IMODE(d.stat().st_mode), 0o700)
        self.assertEqual(stat.S_IMODE((self.lab.brouillons / "dest").stat().st_mode), 0o700)
        for chemin in d.rglob("*"):
            attendu = 0o700 if chemin.is_dir() else 0o600
            self.assertEqual(stat.S_IMODE(chemin.stat().st_mode), attendu, str(chemin))

    def test_present_sans_remplacer_refuse_et_intact(self):
        self.assertEqual(self.lancer().returncode, 0)
        d = self.lab.brouillons / "dest" / self.nom
        (d / "marque.txt").write_text("à garder", encoding="utf-8")
        avant = {p.name: p.read_bytes() for p in d.iterdir() if p.is_file()}
        r = self.lancer()
        self.assertEqual(r.returncode, 3)
        self.assertIn("dossier déjà présent : dest/" + self.nom + " (--remplacer pour le refaire)", r.stderr)
        self.assertEqual({p.name: p.read_bytes() for p in d.iterdir() if p.is_file()}, avant)
        r = self.lancer("--language", "en")
        self.assertIn("dossier already present: dest/" + self.nom + " (--remplacer to redo it)", r.stderr)

    def test_remplacer_refait_un_dossier_reconnu(self):
        self.assertEqual(self.lancer().returncode, 0)
        d = self.lab.brouillons / "dest" / self.nom
        (d / "diff.patch").write_text("altéré", encoding="utf-8")
        r = self.lancer("--remplacer")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotEqual((d / "diff.patch").read_text(encoding="utf-8"), "altéré")
        self.assertEqual(sorted(p.name for p in (self.lab.brouillons / "dest").iterdir()), [self.nom], "aucun reste de l'ancien ni de temporaire")

    def test_remplacer_un_dossier_avec_fichier_inconnu_s_arrete_et_le_dit(self):
        self.assertEqual(self.lancer().returncode, 0)
        d = self.lab.brouillons / "dest" / self.nom
        (d / "inconnu.txt").write_text("pas à moi", encoding="utf-8")
        avant = photo_arbre_de_fichiers(d)
        for langue, phrase in (("fr", "dossier existant non reconnu : dest/" + self.nom), ("en", "existing folder not recognised: dest/" + self.nom)):
            with self.subTest(langue=langue):
                r = self.lancer("--remplacer", "--language", langue)
                self.assertEqual(r.returncode, 3, r.stderr)
                self.assertIn(phrase, r.stderr)
                self.assertEqual(r.stdout, "")
                self.assertEqual(photo_arbre_de_fichiers(d), avant, "l'ancien dossier est inchangé en entier, le fichier inconnu n'est jamais supprimé")
                self.assertEqual(sorted(p.name for p in (self.lab.brouillons / "dest").iterdir()), [self.nom], "aucun temporaire")

    def test_dossier_non_reconnu_refuse_avec_remplacer(self):
        d = self.lab.brouillons / "dest" / self.nom
        d.mkdir(parents=True)
        (d / "index.md").write_text("autre chose\n", encoding="utf-8")
        (d / "mien.txt").write_text("mien", encoding="utf-8")
        for langue, phrase in (("fr", "dossier existant non reconnu : dest/" + self.nom), ("en", "existing folder not recognised: dest/" + self.nom)):
            with self.subTest(langue=langue):
                r = self.lancer("--remplacer", "--language", langue)
                self.assertEqual(r.returncode, 3)
                self.assertIn(phrase, r.stderr)
                self.assertEqual((d / "mien.txt").read_text(encoding="utf-8"), "mien")
                self.assertEqual((d / "index.md").read_text(encoding="utf-8"), "autre chose\n")

    def test_dossier_sans_index_non_reconnu(self):
        d = self.lab.brouillons / "dest" / self.nom
        d.mkdir(parents=True)
        (d / "mien.txt").write_text("mien", encoding="utf-8")
        r = self.lancer("--remplacer")
        self.assertEqual(r.returncode, 3)
        self.assertIn("dossier existant non reconnu", r.stderr)

    @unittest.skipIf(os.geteuid() == 0, "root écrit partout")
    def test_ecriture_impossible(self):
        (self.lab.brouillons / "dest").mkdir()
        (self.lab.brouillons / "dest").chmod(0o500)
        for langue, phrase in (("fr", "écriture impossible : dest/" + self.nom), ("en", "write impossible: dest/" + self.nom)):
            with self.subTest(langue=langue):
                r = self.lancer("--language", langue)
                self.assertEqual(r.returncode, 3, r.stderr)
                self.assertIn(phrase, r.stderr)
        (self.lab.brouillons / "dest").chmod(0o700)
        self.assertEqual(list((self.lab.brouillons / "dest").iterdir()), [])

    def test_rien_n_est_ecrit_ailleurs_que_sous_les_brouillons(self):
        avant = sorted(str(p.relative_to(self.lab.tmp)) for p in self.lab.tmp.rglob("*") if ".git" not in p.parts and "brouillons" not in p.parts)
        exiger_ecrit(self, self.lab, self.lancer(), "branche", "dest", self.f["sommet"])
        apres = sorted(str(p.relative_to(self.lab.tmp)) for p in self.lab.tmp.rglob("*") if ".git" not in p.parts and "brouillons" not in p.parts)
        self.assertEqual(apres, avant)


class DestinationEnProcessus(unittest.TestCase):
    """Les refus de D7 que la ligne de commande ne peut pas atteindre (clé validée, PID inconnu), vus dans le processus. Contrat fixé ici, comme lire_git :
    `construire_dossier(depot, objet, cle, branche=...)` retourne un dict dont la clé `"cle"` est celle du dossier ; `ecrire_dossier(enregistrement, brouillons, langue="fr")`
    écrit sous le dossier des brouillons, retourne l'enregistrement, et lève une exception dont `str()` est la phrase de D8 (attribut `code` : 3 si elle en porte un)."""

    def setUp(self):
        self.lab = Lab()
        self.f = self.lab.fixtures()
        self.dr = outil()
        self.enr = self.dr.construire_dossier(self.lab.espace, "branche", "dest", branche=self.f["branche"])
        self.assertIsInstance(self.enr, dict)
        self.nom = "dossier-" + self.f["sommet"][:12]

    def tearDown(self):
        self.lab.fermer()

    def test_destination_resolue_hors_des_brouillons_refusee(self):
        avant_lab = sorted(os.listdir(self.lab.lab))
        avant_b = self.lab.contenu_des_brouillons()
        for langue, phrase in (("fr", "destination refusée : hors du dossier des brouillons"), ("en", "destination refused: outside the drafts folder")):
            with self.subTest(langue=langue):
                enr = dict(self.enr)
                enr["cle"] = ".."
                with self.assertRaises(Exception) as cm:
                    if langue == "fr":
                        self.dr.ecrire_dossier(enr, self.lab.brouillons)
                    else:
                        self.dr.ecrire_dossier(enr, self.lab.brouillons, langue="en")
                self.assertIn(phrase, str(cm.exception))
                self.assertEqual(getattr(cm.exception, "code", 3), 3)
                self.assertEqual(sorted(os.listdir(self.lab.lab)), avant_lab, "rien n'est écrit hors des brouillons")
                self.assertEqual(self.lab.contenu_des_brouillons(), avant_b, "rien n'est écrit dans les brouillons")

    def test_dossier_temporaire_en_lien_refuse(self):
        (self.lab.brouillons / "dest").mkdir()
        dehors = self.lab.tmp / "dehors"
        dehors.mkdir()
        lien = self.lab.brouillons / "dest" / (".%s.tmp-%d" % (self.nom, os.getpid()))
        os.symlink(dehors, lien)
        with self.assertRaises(Exception):
            self.dr.ecrire_dossier(dict(self.enr), self.lab.brouillons)
        self.assertEqual(list(dehors.iterdir()), [], "rien d'écrit de l'autre côté du lien")
        self.assertTrue(os.path.islink(lien), "le lien reste intact")
        self.assertEqual(os.readlink(lien), str(dehors))
        self.assertFalse((self.lab.brouillons / "dest" / self.nom).exists(), "aucun dossier final")


class MemeEnregistrement(unittest.TestCase):
    """Exigence « Logic in service functions » : la même lecture donne le même enregistrement par la sortie texte, par --json et par ecrire_dossier."""

    @classmethod
    def setUpClass(cls):
        cls.lab = Lab()
        cls.f = cls.lab.fixtures()

    @classmethod
    def tearDownClass(cls):
        cls.lab.fermer()

    def test_texte_et_json_disent_la_meme_chose(self):
        b = self.f["branche"]
        nom = "dossier-" + self.f["sommet"][:12]
        r1 = self.lab.lancer("branche", "texte", b)
        r2 = self.lab.lancer("branche", "jsn", b, "--json")
        self.assertEqual((r1.returncode, r2.returncode), (0, 0), (r1.stderr, r2.stderr))
        enr = json.loads(r2.stdout)
        m = re.match(r"^dossier de revue écrit : texte/(\S+) \((\d+) fichiers, (\d+) commits, (\d+) fichiers communs avec main\)$", r1.stdout.splitlines()[0])
        self.assertIsNotNone(m, r1.stdout)
        self.assertEqual(m.group(1), nom)
        self.assertEqual(int(m.group(2)), len(self.lab.noms_du_dossier(self.lab.dossier("texte", nom))))
        self.assertEqual(int(m.group(3)), enr["comptes"]["commits"])
        self.assertEqual(int(m.group(4)), enr["comptes"]["fichiers_communs"])
        self.assertEqual(r1.stdout.splitlines()[1], "sommet : " + enr["sommet"])
        self.assertEqual(enr["dossier"], "jsn/" + nom)
        t1 = (self.lab.dossier("texte", nom) / "index.md").read_text(encoding="utf-8")
        t2 = (self.lab.dossier("jsn", nom) / "index.md").read_text(encoding="utf-8")
        for champ_commun in ("branche", "arbre", "sommet", "base", "main", "outil", "outil_modifie", "change", "commits", "fichiers", "fichiers_main", "fichiers_communs",
                             "identites_retirees"):
            self.assertEqual(champ(t1, champ_commun), champ(t2, champ_commun), champ_commun)
        for nom_compte, valeur in enr["comptes"].items():
            self.assertEqual(str(valeur), champ(t2, nom_compte), nom_compte)

    def test_json_egal_au_retour_de_ecrire_dossier(self):
        b = self.f["branche"]
        r = self.lab.lancer("branche", "jsn2", b, "--json")
        self.assertEqual(r.returncode, 0, r.stderr)
        cli = json.loads(r.stdout)
        brouillons2 = self.lab.tmp / "brouillons2"
        brouillons2.mkdir()
        dr = outil()
        direct = dr.ecrire_dossier(dr.construire_dossier(self.lab.espace, "branche", "jsn2", branche=b), brouillons2)
        direct = json.loads(json.dumps(direct))
        for enr in (cli, direct):
            enr.pop("date", None)
            enr["fichiers"] = [f for f in enr["fichiers"] if f["nom"] != "index.md"]
        self.assertEqual(direct, cli)


class Atomicite(unittest.TestCase):
    def test_un_echec_de_git_a_chaque_appel_ne_laisse_rien(self):
        lab = Lab()
        try:
            f = lab.fixtures()
            env, compteur = faux_git(lab)
            r = lab.lancer("branche", "atom", f["branche"], env=env)
            self.assertEqual(r.returncode, 0, r.stderr)
            total = int(compteur.read_text())
            self.assertGreaterEqual(total, 10, "l'outil lit Git plusieurs fois (D2 à D4)")
            shutil.rmtree(lab.brouillons)
            lab.brouillons.mkdir()
            for n in range(1, total + 1):
                with self.subTest(appel=n):
                    env, _ = faux_git(lab, echec_au_appel=n)
                    r = lab.lancer("branche", "atom", f["branche"], env=env)
                    self.assertIn(r.returncode, (2, 4), (n, r.stderr))
                    if n > 1:
                        self.assertEqual(r.returncode, 4, (n, r.stderr))
                    if r.returncode == 4:
                        self.assertRegex(r.stderr, r"^(lecture git impossible : (%s)|main introuvable|aucune base commune avec main)\n?$" % "|".join(ETAPES), r.stderr)
                    self.assertNotIn("Traceback", r.stderr)
                    self.assertNotIn("injected", r.stderr, "aucun texte d'erreur de Git")
                    self.assertEqual(r.stdout, "")
                    restes = [p for p in lab.contenu_des_brouillons() if "dossier-" in p or ".tmp" in p]
                    self.assertEqual(restes, [], "ni dossier final ni temporaire")
        finally:
            lab.fermer()

    def test_echec_de_git_pendant_un_remplacement_laisse_l_ancien_dossier_entier(self):
        lab = Lab()
        try:
            f = lab.fixtures()
            self.assertEqual(lab.lancer("branche", "atom2", f["branche"]).returncode, 0)
            d = lab.dossier("atom2", "dossier-" + f["sommet"][:12])
            env, compteur = faux_git(lab)
            lab.lancer("branche", "atom2", f["branche"], "--remplacer", env=env)
            total = int(compteur.read_text())
            avant = {p.name: p.read_bytes() for p in d.rglob("*") if p.is_file()}   # photographié après le passage de comptage : l'index.md porte la date de chaque passage
            env, _ = faux_git(lab, echec_au_appel=total)
            r = lab.lancer("branche", "atom2", f["branche"], "--remplacer", env=env)
            self.assertEqual(r.returncode, 4)
            self.assertEqual({p.name: p.read_bytes() for p in d.rglob("*") if p.is_file()}, avant)
        finally:
            lab.fermer()


class AtomiciteParEtape(unittest.TestCase):
    """Un échec de Git injecté sur chaque appel de l'aide, désigné par sa sous-commande (le faux git ne compte que les appels de l'aide : `--no-pager` et
    `GIT_OPTIONAL_LOCKS=0` ; l'appel de lab_paths n'est pas compté, il est résolu avant toute lecture de Git). L'échec sort en code 128 ; l'outil dit l'étape de D8
    qui correspond, exactement, en français et en anglais, avec le code 4, rien sur la sortie standard, ni dossier final ni temporaire. Un tuple d'étapes
    acceptées n'est donné que quand D8 laisse le choix entre deux étapes voisines pour le même appel. Un motif qu'aucun appel ne rencontre laisse l'outil
    réussir : le test échoue alors (l'étape n'est pas lue par l'aide)."""

    def verifier(self, lab, args, motif, etapes, nom):
        for langue, modele in (("fr", "lecture git impossible : %s"), ("en", "git read impossible: %s")):
            with self.subTest(objet=nom, motif=motif, langue=langue):
                env, compteur = faux_git(lab, motif=motif)
                r = lab.lancer(*args, "--language", langue, env=env)
                self.assertTrue(a_echoue(compteur), "aucun appel de l'aide ne correspond au motif : " + repr(motif))
                self.assertEqual(r.returncode, 4, r.stderr)
                self.assertIn(r.stderr.strip(), [modele % e for e in etapes])
                self.assertNotIn("Traceback", r.stderr)
                self.assertNotIn("injected", r.stderr, "aucun texte d'erreur de Git")
                self.assertNotIn("fatal", r.stderr)
                self.assertEqual(r.stdout, "")
                restes = [p for p in lab.contenu_des_brouillons() if "dossier-" in p or ".tmp" in p]
                self.assertEqual(restes, [], "ni dossier final ni temporaire")

    def test_objet_branche_une_etape_apres_l_autre(self):
        lab = Lab()
        try:
            f = lab.fixtures()
            b, s = f["branche"], f["sommet"]
            principal = ["refs/heads/main", f["main"]]
            etapes = [
                (("sommet",), {"sub": "rev-parse", "contient": [b]}),
                (("main",), {"sub": "rev-parse", "contient": ["refs/heads/main"]}),
                (("base",), {"sub": "merge-base"}),
                (("historique",), {"sub": "log"}),
                (("diff",), {"sub": "diff", "contient": [s], "sans": ["--name-status", "--name-only"]}),
                (("fichiers",), {"sub": "diff", "contient": ["--name-status"], "un_de": [s]}),
                (("main", "intersection"), {"sub": "diff", "contient": ["--name-status"], "un_de": principal, "sans": [s]}),
                (("extrait",), {"sub": "diff", "egal": ["--"]}),
                (("change",), {"sub": "show"}),
                (("change",), {"sub": "ls-tree"}),
                (("arbre",), {"sub": "worktree"}),
                (("outil",), {"sub": "rev-parse", "contient": ["HEAD"], "sans": ["refs/heads"]}),
            ]
            for acceptees, motif in etapes:
                self.verifier(lab, ("branche", "etape", b), motif, acceptees, "branche")
        finally:
            lab.fermer()

    def test_objet_rebase_range_diff_et_ancienne_base(self):
        lab = Lab()
        try:
            f = lab.fixtures()
            lab.git(f["wt"], "rebase", "-q", "--rebase-merges", "main")
            args = ("rebase", "etape-rb", f["branche"], "--ancien", f["sommet"])
            self.verifier(lab, args, {"sub": "range-diff"}, ("range-diff",), "rebase")
            self.verifier(lab, args, {"sub": "merge-base", "nieme": 2}, ("base",), "rebase")
        finally:
            lab.fermer()

    def test_objet_index_diff_et_historique(self):
        lab = Lab()
        try:
            lab.fixtures()
            wt = lab.arbre("feat/idx-etape", "feat/mychange-t2")
            lab.ecrire(wt, {"common.txt": "un\ndeux\ntrois\nindexé\n"})
            lab.git(wt, "add", "common.txt")
            args = ("index", "etape-idx", "--depot", wt)
            self.verifier(lab, args, {"sub": "log"}, ("historique",), "index")
            self.verifier(lab, args, {"sub": "diff", "egal": ["--cached"]}, ("diff", "fichiers"), "index")
        finally:
            lab.fermer()


class CodesEtPhrases(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lab = Lab()
        cls.f = cls.lab.fixtures()

    @classmethod
    def tearDownClass(cls):
        cls.lab.fermer()

    def test_succes_en_francais(self):
        r = self.lab.lancer("branche", "ok-fr", self.f["branche"])
        self.assertEqual(r.returncode, 0, r.stderr)
        t = (self.lab.dossier("ok-fr", "dossier-" + self.f["sommet"][:12]) / "index.md").read_text(encoding="utf-8")
        lignes = r.stdout.splitlines()
        nom = "dossier-" + self.f["sommet"][:12]
        fichiers = len([n for n in self.lab.noms_du_dossier(self.lab.dossier("ok-fr", nom))])
        self.assertEqual(lignes[0], "dossier de revue écrit : ok-fr/%s (%d fichiers, %s commits, %s fichiers communs avec main)"
                         % (nom, fichiers, champ(t, "commits"), champ(t, "fichiers_communs")))
        self.assertEqual(lignes[1], "sommet : " + self.f["sommet"])
        self.assertEqual(len(lignes), 2)
        self.assertEqual(r.stderr, "")

    def test_succes_en_anglais(self):
        r = self.lab.lancer("branche", "ok-en", self.f["branche"], "--language", "en")
        self.assertEqual(r.returncode, 0, r.stderr)
        nom = "dossier-" + self.f["sommet"][:12]
        self.assertRegex(r.stdout.splitlines()[0], r"^review dossier written: ok-en/%s \(\d+ files, \d+ commits, \d+ files in common with main\)$" % nom)
        self.assertEqual(r.stdout.splitlines()[1], "tip: " + self.f["sommet"])

    def test_main_introuvable(self):
        lab = Lab()
        try:
            f = lab.fixtures()
            lab.git(lab.espace, "checkout", "-q", "--detach")
            lab.git(lab.espace, "branch", "-m", "main", "tronc")
            for langue, phrase in (("fr", "main introuvable"), ("en", "main not found")):
                r = lab.lancer("branche", "m", f["branche"], "--language", langue)
                self.assertEqual(r.returncode, 4, r.stderr)
                self.assertIn(phrase, r.stderr)
            self.assertEqual(lab.contenu_des_brouillons(), [])
        finally:
            lab.fermer()

    def test_aucune_base_commune(self):
        lab = Lab()
        try:
            lab.fixtures()
            wt = lab.arbre("feat/orpheline")
            lab.git(wt, "checkout", "-q", "--orphan", "orpheline")
            lab.git(wt, "rm", "-q", "-rf", ".")
            lab.ecrire(wt, {"seul.txt": "s\n"})
            lab.valider(wt, "racine sans lien avec main")
            for langue, phrase in (("fr", "aucune base commune avec main"), ("en", "no common base with main")):
                r = lab.lancer("branche", "o", "orpheline", "--language", langue)
                self.assertEqual(r.returncode, 4, r.stderr)
                self.assertIn(phrase, r.stderr)
            self.assertEqual(lab.contenu_des_brouillons(), [])
        finally:
            lab.fermer()

    def test_erreur_inattendue_dit_le_type_seulement(self):
        lab = Lab()
        try:
            f = lab.fixtures()
            dr = outil()
            for langue, attendu in (("fr", "erreur inattendue : KeyError"), ("en", "unexpected error: KeyError")):
                with self.subTest(langue=langue):
                    sortie, erreur = __import__("io").StringIO(), __import__("io").StringIO()
                    with mock.patch.dict(os.environ, {"PMZILLA_LAB_WORKSPACE": str(lab.espace)}), \
                            mock.patch.object(dr, "construire_dossier", side_effect=KeyError("secret-interne")), \
                            mock.patch.object(sys, "stdout", sortie), mock.patch.object(sys, "stderr", erreur):
                        try:
                            code = dr.main(["branche", "inattendu", f["branche"], "--language", langue])
                        except SystemExit as e:
                            code = e.code
                    self.assertEqual(code, 4)
                    self.assertEqual(erreur.getvalue().strip(), attendu)
                    self.assertEqual(sortie.getvalue(), "")
                    self.assertNotIn("secret-interne", erreur.getvalue())
                    self.assertEqual(lab.contenu_des_brouillons(), [])
        finally:
            lab.fermer()

    def test_code_78_chemins_du_lab(self):
        tmp = Path(os.path.realpath(tempfile.mkdtemp(prefix="dossier-revue-copie-")))
        try:
            (tmp / "tools").mkdir()
            for nom in ("dossier_revue.py", "lab_paths.py"):
                if (OUTILS / nom).exists():
                    shutil.copy(OUTILS / nom, tmp / "tools" / nom)
            env = {k: v for k, v in os.environ.items() if not k.startswith(("PMZILLA_LAB_", "GIT_", "PYTHON"))}
            env["GIT_CEILING_DIRECTORIES"] = str(tmp.parent)
            import subprocess
            for langue, phrase in (("fr", "chemins du lab : dossier de contenu introuvable"), ("en", "lab paths: content folder not found")):
                r = subprocess.run([sys.executable, "-I", str(tmp / "tools" / "dossier_revue.py"), "branche", "cle", "feat/x", "--language", langue],
                                   capture_output=True, text=True, cwd=str(tmp), env=env, timeout=60)
                self.assertEqual(r.returncode, 78, r.stderr)
                self.assertIn(phrase, r.stderr)
                self.assertNotIn(str(tmp), r.stderr + r.stdout, "aucun chemin affiché")
                self.assertEqual(r.stdout, "")
            self.assertEqual(sorted(p.name for p in tmp.iterdir()), ["tools"], "rien n'est écrit")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_aucune_ligne_de_contenu_ni_trace_sur_aucune_sortie(self):
        sorties = []
        for args, code in ((("branche", "so", self.f["branche"]), 0), (("branche", "so", "feat/absente"), 2), (("branche", "..", self.f["branche"]), 2),
                           (("branche", "so", self.f["branche"], "--json"), 3)):
            r = self.lab.lancer(*args)
            self.assertEqual(r.returncode, code, (args, r.stderr))
            if code == 0:
                exiger_ecrit(self, self.lab, r, "branche", "so", self.f["sommet"])
            else:
                self.assertNotEqual(r.stderr.strip(), "", "un refus dit sa phrase")
            sorties.append(r.stdout + r.stderr)
        for texte in sorties:
            self.assertNotIn("Traceback", texte)
            self.assertNotIn("LIGNE-UNIQUE", texte)
            self.assertNotIn("première étape", texte)
            self.assertNotIn(str(self.lab.tmp), texte, "aucun chemin absolu")


if __name__ == "__main__":
    unittest.main()
