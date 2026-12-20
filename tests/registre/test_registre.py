"""
tools/registre.py (change reduire-gestes-auteur-registre, design D1 ; R-20261205-42) : le registre des décisions en deux fichiers (registre.md, registre-archive.md), le rangement des
lignes remplacées, closes, levées ou portées, l'identifiant suivant, le dernier fichier de la racine, l'archive mensuelle du dossier des décisions et la vérification des liens.

    bash tests/run_all.sh registre

  - U : `lignes_registre` (les deux fichiers, l'archive absente vide), `prochain-id` sur les deux fichiers, `dernier` sur la racine seule ;
  - G : `ranger`, `archiver` et `verifier-liens` sur un faux dossier du lab (un dépôt Git jetable : un fichier suivi et un fichier non suivi), jamais le vrai.
Pourquoi G : les déplacements, `git mv` et la lecture du dossier du lab demandent de vrais fichiers et un vrai dépôt.
"""
import datetime
import importlib
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
OUTILS = RACINE / "tools"

ENTETE = "# Registre des décisions\n\n| id | date | règle | source | statut |\n|---|---|---|---|---|\n"
ED = "etapes" + "/decisions"   # en deux morceaux : un fichier publié ne nomme pas le dossier privé


def P(texte):
    return texte.replace("§", ED)


MOIS_COURANT = datetime.date.today().strftime("%Y-%m")


def ligne(identifiant, statut="en vigueur", regle=None):
    return f"| {identifiant} | 2026-12-05 | {regle or 'règle ' + identifiant} | l'auteur | {statut} |\n"


def outil():
    if str(OUTILS) not in sys.path:
        sys.path.insert(0, str(OUTILS))
    return importlib.import_module("registre")


class Lab(unittest.TestCase):
    """Un faux lab : <tmp>/lab/travail (contenu), le dossier des décisions du lab, lab/brouillons ; un dépôt Git à la racine du lab."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.lab = Path(self.temp.name).resolve() / "lab"
        self.contenu = self.lab / "travail"
        self.decisions = self.lab / "etapes" / "decisions"
        self.brouillons = self.lab / "brouillons"
        for d in (self.contenu, self.decisions, self.brouillons):
            d.mkdir(parents=True)
        self.env = {k: os.environ[k] for k in ("PATH", "HOME", "LANG", "LC_ALL", "TMPDIR") if k in os.environ}
        self.env["PMZILLA_LAB_WORKSPACE"] = str(self.contenu)
        self.env.update({"GIT_CONFIG_SYSTEM": "/dev/null", "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_AUTHOR_NAME": "Sentinelle", "GIT_AUTHOR_EMAIL": "s@example.invalid",
                         "GIT_COMMITTER_NAME": "Sentinelle", "GIT_COMMITTER_EMAIL": "s@example.invalid"})

    def git(self, *args):
        r = subprocess.run(["git", "-c", "commit.gpgsign=false", *args], cwd=self.lab, env=self.env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def ecrire(self, chemin, texte):
        chemin.parent.mkdir(parents=True, exist_ok=True)
        chemin.write_text(texte, encoding="utf-8")
        return chemin

    def registre(self, *lignes, archive=None):
        self.ecrire(self.decisions / "registre.md", ENTETE + "".join(lignes))
        if archive is not None:
            self.ecrire(self.decisions / "registre-archive.md", ENTETE + "".join(archive))

    def lance(self, *args):
        return subprocess.run([sys.executable, "-B", "-I", str(OUTILS / "registre.py"), *args], cwd=self.contenu, env=self.env, capture_output=True, text=True,
                              stdin=subprocess.DEVNULL, timeout=60)

    def lignes_de(self, nom):
        f = self.decisions / nom
        return [l + "\n" for l in f.read_text(encoding="utf-8").splitlines() if l.startswith("| R-")] if f.exists() else []


class Lecture(Lab):
    def test_lignes_registre_lit_les_deux_fichiers_dans_l_ordre(self):
        self.registre(ligne("R-20261205-3"), archive=[ligne("R-20261205-1", "remplacée par R-20261205-3")])
        lignes = outil().lignes_registre(self.env)
        self.assertEqual([l[0] for l in lignes], ["R-20261205-3", "R-20261205-1"])
        self.assertEqual(lignes[0], ["R-20261205-3", "2026-12-05", "règle R-20261205-3", "l'auteur", "en vigueur"])

    def test_archive_absente_est_vide(self):
        self.registre(ligne("R-20261205-3"))
        self.assertEqual([l[0] for l in outil().lignes_registre(self.env)], ["R-20261205-3"])

    def test_registre_absent_leve_une_erreur_de_lecture(self):
        self.ecrire(self.decisions / "registre-archive.md", ENTETE + ligne("R-20261205-1", "caduque"))
        with self.assertRaises(OSError):
            outil().lignes_registre(self.env)


class Ranger(Lab):
    def test_une_ligne_remplacee_passe_a_l_archive_seule_avec_son_identifiant_et_son_texte(self):
        remplacee = ligne("R-20261205-2", "remplacée par R-20261205-3", regle="texte exact, avec | pas de barre")
        self.registre(ligne("R-20261205-1"), remplacee.replace(" | pas de barre", ""), ligne("R-20261205-3"))
        r = self.lance("ranger")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual([l.split()[1] for l in self.lignes_de("registre.md")], ["R-20261205-1", "R-20261205-3"])
        self.assertEqual(self.lignes_de("registre-archive.md"), [remplacee.replace(" | pas de barre", "")])

    def test_toute_ligne_remplacee_ou_close_est_deplacee(self):
        self.registre(ligne("R-20261205-1"), ligne("R-20261205-2", "remplacée par R-20261205-1"), ligne("R-20261205-3", "levée"), ligne("R-20261205-4", "close"))
        self.assertEqual(self.lance("ranger").returncode, 0)
        self.assertEqual([l.split()[1] for l in self.lignes_de("registre.md")], ["R-20261205-1"])
        self.assertEqual([l.split()[1] for l in self.lignes_de("registre-archive.md")], ["R-20261205-2", "R-20261205-3", "R-20261205-4"])

    def test_le_nombre_de_lignes_est_conserve(self):
        lignes = [ligne(f"R-20261205-{n}", "en vigueur" if n % 3 == 0 else "remplacée par R-20261205-99") for n in range(1, 13)]
        self.registre(*lignes, archive=[ligne("R-20261204-1", "caduque")])
        self.assertEqual(self.lance("ranger").returncode, 0)
        self.assertEqual(len(self.lignes_de("registre.md")) + len(self.lignes_de("registre-archive.md")), 13)

    def test_en_vigueur_a_la_fusion_ou_a_appliquer_reste_au_registre(self):
        a = ligne("R-20261205-1", "en vigueur (à la fusion du change)")
        b = ligne("R-20261205-2", "en vigueur (à appliquer)")
        self.registre(a, b)
        self.assertEqual(self.lance("ranger").returncode, 0)
        self.assertEqual(self.lignes_de("registre.md"), [a, b])
        self.assertEqual(self.lignes_de("registre-archive.md"), [])

    def test_l_archive_a_le_meme_entete_de_tableau(self):
        self.registre(ligne("R-20261205-1", "close"))
        self.assertEqual(self.lance("ranger").returncode, 0)
        texte = (self.decisions / "registre-archive.md").read_text(encoding="utf-8")
        self.assertIn("| id | date | règle | source | statut |\n|---|---|---|---|---|\n", texte)

    def test_la_prose_et_l_entete_du_registre_ne_changent_pas(self):
        self.ecrire(self.decisions / "registre.md", ENTETE + ligne("R-20261205-1") + "Une note libre.\n" + ligne("R-20261205-2", "close"))
        self.assertEqual(self.lance("ranger").returncode, 0)
        self.assertEqual((self.decisions / "registre.md").read_text(encoding="utf-8"), ENTETE + ligne("R-20261205-1") + "Une note libre.\n")

    def test_l_archive_existante_est_gardee_et_complete_sans_doublon(self):
        ancienne = ligne("R-20261204-1", "caduque")
        self.registre(ligne("R-20261205-1", "close"), archive=[ancienne])
        self.assertEqual(self.lance("ranger").returncode, 0)
        self.assertEqual(self.lignes_de("registre-archive.md"), [ancienne, ligne("R-20261205-1", "close")])
        avant = (self.decisions / "registre-archive.md").read_bytes()
        self.assertEqual(self.lance("ranger").returncode, 0, "un second passage ne change rien")
        self.assertEqual((self.decisions / "registre-archive.md").read_bytes(), avant)

    def test_registre_absent_code_4(self):
        self.assertEqual(self.lance("ranger").returncode, 4)


class RangerCritere(Lab):
    """R-20261206-75 : seuls les statuts qui commencent par remplacée, close, levée ou portée partent ; tout autre statut reste au registre."""

    def test_les_quatre_statuts_de_fin_de_vie_partent(self):
        partantes = [ligne("R-20261206-1", "remplacée par R-20261206-9"), ligne("R-20261206-2", "close"), ligne("R-20261206-3", "levée par l'auteur"),
                     ligne("R-20261206-4", "portée par la spec"), ligne("R-20261206-5", "close (avant : en vigueur)")]
        self.registre(ligne("R-20261206-6"), *partantes)
        self.assertEqual(self.lance("ranger").returncode, 0)
        self.assertEqual(self.lignes_de("registre-archive.md"), partantes)
        self.assertEqual([l.split()[1] for l in self.lignes_de("registre.md")], ["R-20261206-6"])

    def test_deleguee_et_les_autres_statuts_restent_au_registre(self):
        gardees = [ligne("R-20261206-1", "déléguée"), ligne("R-20261206-2", "déléguée (à appliquer)"), ligne("R-20261206-3", "constat"), ligne("R-20261206-4", "fait"),
                   ligne("R-20261206-5", "décision de l'auteur"), ligne("R-20261206-6", "en attente de réponse"), ligne("R-20261206-7", "caduque")]
        self.registre(*gardees)
        r = self.lance("ranger")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.lignes_de("registre.md"), gardees)
        self.assertEqual(self.lignes_de("registre-archive.md"), [])

    def test_en_vigueur_qui_cite_remplacee_reste_au_registre(self):
        a = ligne("R-20261206-1", "en vigueur (remplace R-20261205-2, remplacée en partie)")
        self.registre(a)
        self.assertEqual(self.lance("ranger").returncode, 0)
        self.assertEqual(self.lignes_de("registre.md"), [a])

    def test_un_statut_qui_cite_seulement_close_au_milieu_reste(self):
        a = ligne("R-20261206-1", "déléguée ; la décision R-20261205-2 est close")
        self.registre(a)
        self.assertEqual(self.lance("ranger").returncode, 0)
        self.assertEqual(self.lignes_de("registre.md"), [a])

    def test_la_casse_du_statut_est_ignoree_et_les_blancs_autour_aussi(self):
        a = ligne("R-20261206-1", "Remplacée par R-20261206-9")
        b = ligne("R-20261206-2", "  close")
        self.registre(a, b)
        self.assertEqual(self.lance("ranger").returncode, 0)
        self.assertEqual(self.lignes_de("registre-archive.md"), [a, b])
        self.assertEqual(self.lignes_de("registre.md"), [])

    def test_le_nombre_de_lignes_est_conserve_avec_un_statut_deleguee(self):
        lignes = [ligne(f"R-20261206-{n}", ["déléguée", "close", "en vigueur", "remplacée par R-20261206-99"][n % 4]) for n in range(1, 13)]
        self.registre(*lignes)
        self.assertEqual(self.lance("ranger").returncode, 0)
        self.assertEqual(len(self.lignes_de("registre.md")) + len(self.lignes_de("registre-archive.md")), 12)
        self.assertEqual(len(self.lignes_de("registre-archive.md")), 6)

    def test_une_ligne_close_a_cellule_en_trop_reste_au_registre_le_doute_garde(self):
        # Le statut est lu dans les cellules à partir de la cinquième : une barre dans la règle décale
        # le texte testé, qui ne commence plus par « close ». Choix fixé (R-20261206-133 : code inchangé) :
        # la ligne reste. Une lecture du statut dans la dernière cellule la ferait partir.
        a = "| R-20261206-1 | 2026-12-06 | règle avec | une barre | l'auteur | close |\n"
        b = ligne("R-20261206-2", "close")
        self.registre(a, b)
        self.assertEqual(self.lance("ranger").returncode, 0)
        self.assertEqual(self.lignes_de("registre.md"), [a])
        self.assertEqual(self.lignes_de("registre-archive.md"), [b])


class ProchainId(Lab):
    def test_le_plus_haut_numero_du_jour_est_a_l_archive(self):
        self.registre(ligne("R-20261205-3"), archive=[ligne("R-20261205-7", "caduque"), ligne("R-20261204-90", "caduque")])
        r = self.lance("prochain-id", "--jour", "20261205")
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "R-20261205-8"), r.stderr)

    def test_le_plus_haut_numero_du_jour_est_au_registre(self):
        self.registre(ligne("R-20261205-12"), ligne("R-20261205-9"), archive=[ligne("R-20261205-7", "caduque")])
        self.assertEqual(self.lance("prochain-id", "--jour", "20261205").stdout.strip(), "R-20261205-13")

    def test_aucun_numero_ce_jour_donne_un(self):
        self.registre(ligne("R-20261204-5"))
        self.assertEqual(self.lance("prochain-id", "--jour", "20261205").stdout.strip(), "R-20261205-1")

    def test_archive_absente(self):
        self.registre(ligne("R-20261205-4"))
        self.assertEqual(self.lance("prochain-id", "--jour", "20261205").stdout.strip(), "R-20261205-5")

    def test_jour_par_defaut_est_aujourd_hui(self):
        self.registre(ligne("R-20200101-4"))
        r = self.lance("prochain-id")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertRegex(r.stdout.strip(), r"^R-\d{8}-1$")

    def test_jour_mal_forme_code_2(self):
        self.registre(ligne("R-20261205-4"))
        for jour in ("2026-12-05", "26", "abcdefgh", ""):
            self.assertEqual(self.lance("prochain-id", "--jour", jour).returncode, 2, jour)

    def test_registre_absent_code_4(self):
        self.assertEqual(self.lance("prochain-id", "--jour", "20261205").returncode, 4)


class Dernier(Lab):
    def poser(self, chemin, instant):
        os.utime(chemin, (instant, instant))

    def test_le_plus_recent_de_la_racine_seule(self):
        a = self.ecrire(self.decisions / "2026-12-01-a.md", "a")
        b = self.ecrire(self.decisions / "2026-12-03-b.md", "b")
        self.registre(ligne("R-20261205-1"))
        self.ecrire(self.decisions / "registre-archive.md", ENTETE)
        archive = self.ecrire(self.decisions / "archive" / "2026-11" / "2026-11-30-z.md", "z")
        sous = self.ecrire(self.decisions / "dossier" / "2026-12-04-c.md", "c")
        self.poser(a, 1_000_000)
        self.poser(b, 2_000_000)
        self.poser(sous, 3_000_000)
        self.poser(archive, 4_000_000)
        self.poser(self.decisions / "registre.md", 5_000_000)
        self.poser(self.decisions / "registre-archive.md", 6_000_000)
        r = self.lance("dernier")
        self.assertEqual((r.returncode, r.stdout.strip()), (0, str(b)), r.stderr)

    def test_racine_sans_fichier_code_1(self):
        self.registre(ligne("R-20261205-1"))
        self.ecrire(self.decisions / "archive" / "2026-11" / "x.md", "x")
        self.assertEqual(self.lance("dernier").returncode, 1)


class Archiver(Lab):
    def setUp(self):
        super().setUp()
        self.git("init", "-q", "-b", "main")
        self.suivi = self.ecrire(self.decisions / "2020-01-03-plan.md", "plan\n")
        self.dossier = self.ecrire(self.decisions / "2020-01-15-logos" / "a.svg", "svg\n")
        self.ecrire(self.decisions / "2020-02-01-autre.md", "février\n")
        self.ecrire(self.decisions / "notes.md", "sans date\n")
        self.registre(ligne("R-20200103-1", regle=P("voir §/2020-01-03-plan.md")))
        self.ecrire(self.decisions / "registre-archive.md", ENTETE)
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "départ")
        # non suivis, créés après le commit
        self.non_suivi = self.ecrire(self.decisions / "2020-01-09-notes.md", "notes\n")
        self.brouillon_dossier = self.ecrire(self.decisions / "brouillons-spec-2020-01-20" / "b.md", "b\n")
        self.courant = self.ecrire(self.decisions / f"{MOIS_COURANT}-02-courant.md", "courant\n")

    def lien(self, depuis, *chemins):
        return self.ecrire(depuis, "".join(P(f"voir §/{c} et la suite\n") for c in chemins))

    def test_les_fichiers_et_dossiers_du_mois_clos_sont_deplaces(self):
        r = self.lance("archiver", "--mois", "2020-01")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        cible = self.decisions / "archive" / "2020-01"
        self.assertEqual(sorted(p.name for p in cible.iterdir()), ["2020-01-03-plan.md", "2020-01-09-notes.md", "2020-01-15-logos", "brouillons-spec-2020-01-20"])
        self.assertTrue((cible / "2020-01-15-logos" / "a.svg").is_file())
        racine = sorted(p.name for p in self.decisions.iterdir())
        self.assertEqual(racine, sorted(["archive", "2020-02-01-autre.md", "notes.md", "registre.md", "registre-archive.md", self.courant.name]))

    def test_un_fichier_suivi_part_par_git_mv_et_un_fichier_non_suivi_par_mv(self):
        self.assertEqual(self.lance("archiver", "--mois", "2020-01").returncode, 0)
        suivis = self.git("ls-files").splitlines()
        self.assertIn(P("§/archive/2020-01/2020-01-03-plan.md"), suivis)
        self.assertIn(P("§/archive/2020-01/2020-01-15-logos/a.svg"), suivis)
        self.assertNotIn(P("§/2020-01-03-plan.md"), suivis)
        statut = self.git("status", "--porcelain")
        self.assertRegex(statut, P(r"(?m)^R  §/2020-01-03-plan\.md -> §/archive/2020-01/2020-01-03-plan\.md$"))
        self.assertNotIn("2020-01-09-notes.md", "\n".join(suivis), "le fichier non suivi reste non suivi")
        self.assertEqual((self.decisions / "archive" / "2020-01" / "2020-01-09-notes.md").read_text(encoding="utf-8"), "notes\n")

    def test_les_liens_sont_reecrits_partout_et_le_reste_du_texte_ne_change_pas(self):
        travail = self.lien(self.contenu / "_bmad-output" / "x.md", "2020-01-03-plan.md")
        spec = self.lien(self.contenu / "openspec" / "changes" / "c" / "design.md", "2020-01-09-notes.md", "2020-01-15-logos/a.svg")
        brouillon = self.lien(self.brouillons / "y.md", "2020-01-03-plan.md")
        autre_mois = self.lien(self.contenu / "z.md", "2020-02-01-autre.md")
        r = self.lance("archiver", "--mois", "2020-01")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(travail.read_text(encoding="utf-8"), P("voir §/archive/2020-01/2020-01-03-plan.md et la suite\n"))
        self.assertEqual(spec.read_text(encoding="utf-8"), P("voir §/archive/2020-01/2020-01-09-notes.md et la suite\nvoir §/archive/2020-01/2020-01-15-logos/a.svg et la suite\n"))
        self.assertEqual(brouillon.read_text(encoding="utf-8"), P("voir §/archive/2020-01/2020-01-03-plan.md et la suite\n"))
        self.assertEqual(autre_mois.read_text(encoding="utf-8"), P("voir §/2020-02-01-autre.md et la suite\n"))
        self.assertIn(P("§/archive/2020-01/2020-01-03-plan.md"), (self.decisions / "registre.md").read_text(encoding="utf-8"))

    def test_verifier_liens_zero_apres_l_archive(self):
        self.lien(self.contenu / "_bmad-output" / "x.md", "2020-01-03-plan.md", "2020-01-15-logos/a.svg")
        self.assertEqual(self.lance("archiver", "--mois", "2020-01").returncode, 0)
        r = self.lance("verifier-liens")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_verifier_liens_un_chemin_sans_fichier_code_1_et_liste(self):
        self.lien(self.contenu / "x.md", "2020-03-99-fantome.md")
        self.lien(self.brouillons / "y.md", "2020-01-03-plan.md")
        r = self.lance("verifier-liens")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn(P("§/2020-03-99-fantome.md"), r.stdout)
        self.assertNotIn("2020-01-03-plan.md", r.stdout, "un chemin qui existe n'est pas listé")

    def test_verifier_liens_voit_un_lien_avant_l_archive_qui_n_est_plus_vrai(self):
        self.lien(self.contenu / "x.md", "2020-01-03-plan.md")
        (self.decisions / "2020-01-03-plan.md").rename(self.decisions / "ailleurs.md")
        r = self.lance("verifier-liens")
        self.assertEqual(r.returncode, 1)
        self.assertIn(P("§/2020-01-03-plan.md"), r.stdout)

    def test_le_mois_courant_est_refuse_et_rien_n_est_deplace(self):
        avant = sorted(str(p) for p in self.decisions.rglob("*"))
        r = self.lance("archiver", "--mois", MOIS_COURANT)
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertEqual(sorted(str(p) for p in self.decisions.rglob("*")), avant)

    def test_un_mois_futur_ou_mal_forme_est_refuse(self):
        for mois in ("2999-01", "2020-13", "2020-1", "janvier", "", "2020-01-03"):
            self.assertEqual(self.lance("archiver", "--mois", mois).returncode, 2, mois)
        self.assertEqual(self.lance("archiver").returncode, 2)

    def test_une_collision_ne_deplace_rien(self):
        self.ecrire(self.decisions / "archive" / "2020-01" / "2020-01-03-plan.md", "déjà là\n")
        r = self.lance("archiver", "--mois", "2020-01")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertTrue(self.non_suivi.exists() and self.suivi.exists())

    def test_un_mois_sans_fichier_ne_fait_rien(self):
        r = self.lance("archiver", "--mois", "2019-05")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse((self.decisions / "archive").exists())

    def test_le_dossier_du_lab_sans_git_utilise_mv(self):
        # un lab hors de tout dépôt : mv seulement
        autre = Path(self.temp.name) / "lab2"
        decisions = autre / "etapes" / "decisions"
        (autre / "travail").mkdir(parents=True)
        self.ecrire(decisions / "2020-01-03-plan.md", "p\n")
        self.ecrire(decisions / "registre.md", ENTETE)
        env = dict(self.env, PMZILLA_LAB_WORKSPACE=str(autre / "travail"))
        r = subprocess.run([sys.executable, "-B", "-I", str(OUTILS / "registre.py"), "archiver", "--mois", "2020-01"], cwd=autre / "travail", env=env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue((decisions / "archive" / "2020-01" / "2020-01-03-plan.md").is_file())

    def test_les_dossiers_fermes_ne_sont_pas_lus(self):
        # aucun parcours des dossiers de contenu fermés du workspace : leur texte n'est jamais réécrit
        ferme = self.lien(self.contenu / "Flux-Lab" / "rapports" / "r.md", "2020-01-03-plan.md")
        self.assertEqual(self.lance("archiver", "--mois", "2020-01").returncode, 0)
        self.assertIn(P("§/2020-01-03-plan.md"), ferme.read_text(encoding="utf-8"))
        self.assertNotIn("archive", ferme.read_text(encoding="utf-8"))


class Usage(Lab):
    def test_sans_commande_ou_commande_inconnue_code_2(self):
        self.assertEqual(self.lance().returncode, 2)
        self.assertEqual(self.lance("autre").returncode, 2)

    def test_dossier_du_lab_introuvable_code_78(self):
        env = dict(self.env, PMZILLA_LAB_WORKSPACE=str(Path(self.temp.name) / "absent"))
        r = subprocess.run([sys.executable, "-B", "-I", str(OUTILS / "registre.py"), "dernier"], cwd=self.contenu, env=env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 78, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
