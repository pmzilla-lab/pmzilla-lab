"""
Gestes délégués, tranche 1 : contrat commun, `colima-reglages`, `copie-epinglee` (change guard-delegation-colima-pinned-shape, tâches 1.1, 1.2, 1.3 et 1.5 ; design D1 à D5, D2b ;
règle A8 : une preuve de délégation par borne, la forme admise passe, toute autre est refusée). Écrits AVANT le code, depuis la spec seule.

    uv run tools/pilot.py freeze --check && bash tests/run_all.sh outils_figes

Tout travaille sur des doublures dans un dossier jetable : colima, osascript, l'outil copie_epinglee.sh figé (qui note ses arguments et son environnement et
déplace, ou non, une vraie copie jetable créée par git sous le dossier jetable), un faux dépôt de développement, un faux relevé de preuve. Jamais le vrai Colima, la
vraie copie épinglée, la vraie base, le Trousseau, ni tools/copie_epinglee.sh réel.

Interface que ces tests imposent à l'enveloppe (à coder par Amelia ; chaque choix est une hypothèse H-n du compte rendu, à corriger par une réponse, jamais par un
affaiblissement du test) :
 - H-1 : le dossier du lab est le parent de l'espace de travail de dossiers.conf ; la copie épinglée est <lab>/copie-epinglee (le défaut de LAB_PINNED_TREE), la preuve
   est <lab>/portables-mac/preuve-lourde.tsv, le verrou de la copie est <lab>/portables-mac/copie-epinglee.verrou ;
 - H-2 : le dossier de données est la clé donnees de dossiers.conf : le registre est <donnees>/gestes-delegues.tsv (une ligne : heure, sous-commande, code, mot de
   cause, séparés par des tabulations), le verrou des gestes sur la vraie base est <donnees>/gestes-base-reelle.verrou/pid, le marqueur du 99 ouvert est
   <donnees>/gestes-base-reelle.99, le repère du passage de la sauvegarde est <donnees>/sauvegarde.encours/pid (noms du design de la tranche 2 et de tools/db_backup.sh) ;
 - H-3 : la copie figée copie/tools/copie_epinglee.sh est celle que l'enveloppe lance (relevée au code 97) ; le dernier vert est calculé par la copie figée
   copie/tools/copie_epinglee.py (`dernier-vert --repo <espace de travail> --preuve-lourde <preuve>`), le dépôt de développement est l'espace de travail ;
 - H-4 : osascript et colima sont cherchés d'abord dans <maison>/.local/bin (le PATH de fige_env), jamais par chemin absolu ;
 - H-5 : la remise en arrière de la copie qui échoue est forcée par un verrou d'index de git posé dans la copie par la doublure de l'outil (la spec dit « faux git » :
   l'enveloppe lance git par un chemin système sous env -i, qu'une doublure ne peut pas remplacer ; le résultat observable est le même, la remise en arrière échoue).
Remplace : rien. Retrait : avec le bac à sable.
"""
import os
import re
import stat
import subprocess
import unittest

import test_outils_figes as base

git = base.git
RACINE = base.RACINE
L96_ARG = base.L96_ARG
L95 = "outil figé : borne non remplie : {}"
L91 = "outil figé : geste de l'auteur : {}"
L98 = "outil figé : échec, restauration faite : {}"
L99 = "outil figé : échec, restauration en échec : geste de l'auteur"
L0 = "outil figé : {} : fait"
BORNE_BASE = "geste en cours sur la vraie base"
BORNE_VERT = "preuve verte absente pour le commit visé"
BORNE_VERROU = "verrou de geste groupé posé"
SESSION_OUTIL = "refus de session de l'outil"

FAUX_COLIMA = """#!/bin/sh
echo "$@" >> "{aux}/trace-colima.txt"
env > "{aux}/trace-colima-env.txt"
case "$1" in
  status) [ -f "{aux}/colima-demarre" ] && exit 0; exit 1 ;;
  stop) rm -f "{aux}/colima-demarre"; exit 0 ;;
  start)
    if [ -f "{aux}/code-start" ]; then
      c=$(cat "{aux}/code-start")
      if [ "$c" != 0 ]; then [ -f "{aux}/demarre-malgre-echec" ] && : > "{aux}/colima-demarre"; exit "$c"; fi
    fi
    : > "{aux}/colima-demarre"; exit 0 ;;
esac
exit 99
"""
FAUX_OSASCRIPT = """#!/bin/sh
echo "$@" >> "{aux}/trace-osascript.txt"
exit 0
"""
# La doublure de tools/copie_epinglee.sh figée : note ses arguments et son environnement, puis, selon les fichiers de commande de aux/, déplace la copie, pose un verrou
# d'index (la remise en arrière échouera) et rend le code demandé.
FAUX_COPIE = """#!/bin/bash
echo "$@" >> "{aux}/trace-copie.txt"
env > "{aux}/trace-copie-env.txt"
if [ -f "{aux}/deplace-vers" ]; then
  cible=$(cat "{aux}/deplace-vers")
  if [ -d "{pinned}" ]; then git -C "{pinned}" checkout -q --detach "$cible"; else git -C "{ws}" worktree add -q --detach "{pinned}" "$cible"; fi
fi
if [ -f "{aux}/pose-verrou-index" ] && [ -d "{pinned}" ]; then : > "$(git -C "{pinned}" rev-parse --absolute-git-dir)/index.lock"; fi
[ -f "{aux}/code-copie" ] && exit "$(cat "{aux}/code-copie")"
exit 0
"""


def entete_preuve_reelle():
    """L'en-tête de la preuve lourde, lu dans tools/portables_mac.sh (PM_ENTETE_LOURDE) : jamais recopié ici."""
    texte = (RACINE / "tools" / "portables_mac.sh").read_text(encoding="utf-8")
    m = re.search(r"^PM_ENTETE_LOURDE=\$'([^']*)'", texte, re.M)
    assert m, "PM_ENTETE_LOURDE introuvable dans tools/portables_mac.sh"
    return m.group(1).replace("\\t", "\t").split("\t")


def ligne_preuve(colonnes, sommet, verdict):
    valeurs = {c: "" for c in colonnes}
    valeurs.update({"debut": "2026-12-20T03:00:00", "fin": "2026-12-20T03:40:00", "secondes": "2400", "sommet": sommet, "verdict": verdict,
                    "dernier_vert": sommet if verdict == "vert" else ""})
    return "\t".join(valeurs[c] for c in colonnes)


class Delegue(base.Dossier):
    def setUp(self):
        super().setUp()
        self.lab = self.base
        self.pinned = self.lab / "copie-epinglee"
        self.preuve = self.lab / "portables-mac" / "preuve-lourde.tsv"
        self.verrou_copie = self.lab / "portables-mac" / "copie-epinglee.verrou"
        self.registre = self.donnees / "gestes-delegues.tsv"
        for nom, texte in (("colima", FAUX_COLIMA), ("osascript", FAUX_OSASCRIPT)):
            chemin = self.maison / ".local" / "bin" / nom
            self.ecrire(chemin, texte.format(aux=self.aux))
            chemin.chmod(chemin.stat().st_mode | stat.S_IXUSR)
        git("init", "-q", cwd=self.workspace)
        git("symbolic-ref", "HEAD", "refs/heads/main", cwd=self.workspace)
        self.commits = []
        for i in range(3):
            self.ecrire(self.workspace / f"f{i}.txt", f"{i}\n")
            git("add", "-A", cwd=self.workspace)
            git("commit", "-q", "-m", f"c{i + 1}", cwd=self.workspace)
            self.commits.append(git("rev-parse", "HEAD", cwd=self.workspace))
        self.c1, self.c2, self.c3 = self.commits
        self.colonnes = entete_preuve_reelle()
        self.ecrire_preuve([(self.c2, "vert")])
        # La copie figée de l'outil : la doublure ; celle du dernier vert : la vraie (les autres dépendances restent des doublures).
        self.ecrire(self.figes / "copie" / "tools" / "copie_epinglee.sh", FAUX_COPIE.format(aux=self.aux, pinned=self.pinned, ws=self.workspace))
        self.ecrire(self.figes / "copie" / "tools" / "copie_epinglee.py", (RACINE / "tools" / "copie_epinglee.py").read_text(encoding="utf-8"))
        self.copie_pinned_a(self.c1)
        self.releve()

    # --- constructions -------------------------------------------------------------------------------------------------------------------
    def ecrire_preuve(self, lignes, colonnes=None):
        colonnes = colonnes or self.colonnes
        self.ecrire(self.preuve, "\n".join(["\t".join(colonnes)] + [ligne_preuve(colonnes, s, v) for s, v in lignes]) + "\n")

    def copie_pinned_a(self, commit):
        git("worktree", "add", "-q", "--detach", str(self.pinned), commit, cwd=self.workspace)

    def tete(self):
        return git("rev-parse", "HEAD", cwd=self.pinned)

    def commande(self, nom, texte):
        self.ecrire(self.aux / nom, texte)

    def lance_gestes(self, *args, **kw):
        return self.lance("gestes.sh", *args, **kw)

    def trace(self, nom):
        fichier = self.aux / nom
        return fichier.read_text(encoding="utf-8").splitlines() if fichier.exists() else []

    def lignes_registre(self):
        if not self.registre.exists():
            return []
        return [l.split("\t") for l in self.registre.read_text(encoding="utf-8").splitlines() if l.strip()]

    def ligne(self, r):
        return r.stderr.strip()

    def verifie(self, r, code, ligne, sous, cause=None, notifications=None):
        """Le code, la ligne de l'enveloppe, une ligne de registre (sous-commande, code, mot de cause) et le nombre de notifications."""
        self.assertEqual((r.returncode, self.ligne(r)), (code, ligne), r.stdout)
        lignes = self.lignes_registre()
        self.assertEqual(len(lignes), 1, lignes)
        self.assertGreaterEqual(len(lignes[0]), 4, lignes)
        self.assertTrue(lignes[0][0].strip(), "l'heure du registre est vide")
        self.assertEqual((lignes[0][1], lignes[0][2]), (sous, str(code)))
        if cause is not None:
            self.assertEqual(lignes[0][3], cause)
        if notifications is not None:
            notes = self.trace("trace-osascript.txt")
            self.assertEqual(len(notes), notifications, notes)
            for note in notes:        # la sous-commande et le code seulement : aucun chemin, aucune valeur
                self.assertIn(sous, note)
                self.assertIn(str(code), note)
                for interdit in (str(self.base), str(self.maison), "/Users/", str(self.c1), str(self.c2), str(self.c3)):
                    self.assertNotIn(interdit, note)

    def verrou_vivant(self, dossier, pid=None):
        dossier.mkdir(parents=True, exist_ok=True)
        (dossier / "pid").write_text(f"{pid or os.getpid()}\n", encoding="utf-8")

    def pid_mort(self):
        p = subprocess.Popen(["/usr/bin/true"])
        p.wait()
        return p.pid


class ColimaReglages(Delegue):
    ADMIS = ("colima-reglages", "--cpu", "4", "--memoire", "8", "--disque", "100")

    def test_reglages_admis_stop_puis_start_avec_les_trois_reglages_et_code_0(self):
        (self.aux / "colima-demarre").write_text("", encoding="utf-8")
        r = self.lance_gestes(*self.ADMIS)
        self.verifie(r, 0, L0.format("colima-reglages"), "colima-reglages", notifications=0)
        trace = self.trace("trace-colima.txt")
        iarret = next(i for i, l in enumerate(trace) if l.split()[:1] == ["stop"])
        idemarre = next(i for i, l in enumerate(trace) if l.split()[:1] == ["start"])
        self.assertLess(iarret, idemarre)
        demarre = trace[idemarre].split()
        for option, valeur in (("--cpu", "4"), ("--memory", "8"), ("--disk", "100")):
            self.assertEqual(demarre[demarre.index(option) + 1], valeur, trace[idemarre])
        self.assertTrue((self.aux / "colima-demarre").exists())

    def test_les_arguments_hors_de_la_forme_sont_refuses_colima_intact(self):
        formes = (("--cpu", "4"), ("--cpu", "4", "--memoire", "8"), (), ("--cpu", "4", "--memoire", "8", "--disque", "100", "--profil", "x"),
                  ("--memoire", "8", "--cpu", "4", "--disque", "100"), ("--cpu", "x", "--memoire", "8", "--disque", "100"), ("--cpu", "4.5", "--memoire", "8", "--disque", "100"),
                  ("--cpu", "-4", "--memoire", "8", "--disque", "100"), ("--cpu", "", "--memoire", "8", "--disque", "100"), ("--cpu", "4;ls", "--memoire", "8", "--disque", "100"),
                  ("--cpu", "4", "--memoire", "8", "--disque", "100", "5"), ("--cpu=4", "--memoire=8", "--disque=100"), ("--cpu", "04", "--memoire", "8", "--disque", "100"))
        for args in formes:
            with self.subTest(args=args):
                r = self.lance_gestes("colima-reglages", *args)
                self.assertEqual((r.returncode, self.ligne(r)), (96, L96_ARG.format("colima-reglages")), r.stdout)
                self.assertEqual(self.trace("trace-colima.txt"), [])
                self.assertEqual(self.lignes_registre(), [])           # un 96 ne passe pas le contrôle des arguments : aucune ligne
                self.assertEqual(self.trace("trace-osascript.txt"), [])

    def test_colima_arrete_apres_un_echec_code_99_et_une_notification(self):
        self.commande("code-start", "1\n")
        r = self.lance_gestes(*self.ADMIS)
        self.verifie(r, 99, L99, "colima-reglages", cause="colima-arrete", notifications=1)

    def test_colima_echoue_mais_tourne_apres_code_98(self):
        self.commande("code-start", "1\n")
        self.commande("demarre-malgre-echec", "")
        r = self.lance_gestes(*self.ADMIS)
        self.verifie(r, 98, L98.format("colima-reglages"), "colima-reglages", cause="colima-echec", notifications=1)

    def test_geste_en_cours_sur_la_vraie_base_refuse_quatre_etats_colima_non_appele(self):
        etats = {
            "verrou des gestes sur la base réelle tenu par un processus vivant": lambda s: s.verrou_vivant(s.donnees / "gestes-base-reelle.verrou"),
            "99 ouvert": lambda s: s.ecrire(s.donnees / "gestes-base-reelle.99", "marqueur\n"),
            "verrou de geste groupé de la copie": lambda s: s.verrou_copie.mkdir(parents=True),
            "repère de passage de la sauvegarde tenu par un processus vivant": lambda s: s.verrou_vivant(s.donnees / "sauvegarde.encours"),
        }
        for nom, pose in etats.items():
            with self.subTest(etat=nom):
                self.setUp_propre()
                pose(self)
                r = self.lance_gestes(*self.ADMIS)
                self.verifie(r, 95, L95.format(BORNE_BASE), "colima-reglages", cause=BORNE_BASE, notifications=1)
                self.assertEqual(self.trace("trace-colima.txt"), [])

    def test_un_verrou_ou_un_repere_d_un_processus_mort_ne_bloque_pas(self):
        self.verrou_vivant(self.donnees / "gestes-base-reelle.verrou", self.pid_mort())
        self.verrou_vivant(self.donnees / "sauvegarde.encours", self.pid_mort())
        r = self.lance_gestes(*self.ADMIS)
        self.assertEqual(r.returncode, 0, r.stderr)

    def setUp_propre(self):
        """Remet à zéro les doublures et les marqueurs entre deux états d'un même test."""
        for chemin in (self.donnees / "gestes-base-reelle.verrou", self.donnees / "sauvegarde.encours", self.verrou_copie):
            subprocess.run(["rm", "-rf", str(chemin)], check=True)
        for chemin in (self.donnees / "gestes-base-reelle.99", self.registre, *self.aux.glob("trace-*")):
            chemin.unlink(missing_ok=True)

    def test_l_environnement_est_ferme(self):
        r = self.lance_gestes(*self.ADMIS, env={"CLAUDECODE": "1", "COLIMA_HOME": "/ailleurs", "SECRET_SESSION": "s"})
        self.assertEqual(r.returncode, 0, r.stderr)
        cles = {l.split("=", 1)[0] for l in self.trace("trace-colima-env.txt") if "=" in l}
        self.assertLessEqual(cles - base.AJOUTES_PAR_LES_INTERPRETEURS, {"PATH", "HOME", "LANG"})


class CopieEpinglee(Delegue):
    def test_mise_a_jour_au_dernier_vert_la_tete_est_la_cible_et_code_0(self):
        self.commande("deplace-vers", self.c2)
        r = self.lance_gestes("copie-epinglee", "update")
        self.verifie(r, 0, L0.format("copie-epinglee"), "copie-epinglee", notifications=1)
        self.assertEqual(self.tete(), self.c2)
        self.assertEqual(self.trace("trace-copie.txt"), ["update"])

    def test_creation_au_dernier_vert_la_tete_est_la_cible_et_code_0(self):
        subprocess.run(["git", "-C", str(self.workspace), "worktree", "remove", "--force", str(self.pinned)], check=True)
        self.commande("deplace-vers", self.c2)
        r = self.lance_gestes("copie-epinglee", "create")
        self.verifie(r, 0, L0.format("copie-epinglee"), "copie-epinglee", notifications=1)
        self.assertEqual(self.tete(), self.c2)

    def test_la_preuve_est_lue_par_nom_de_colonne_l_ordre_des_colonnes_ne_compte_pas(self):
        colonnes = list(reversed(self.colonnes))
        self.ecrire_preuve([(self.c2, "vert")], colonnes)
        self.commande("deplace-vers", self.c2)
        r = self.lance_gestes("copie-epinglee", "update")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_aucune_preuve_verte_pour_le_commit_vise_95_la_copie_ne_bouge_pas(self):
        cas = {
            "seulement des lignes rouges": lambda s: s.ecrire_preuve([(s.c2, "rouge"), (s.c3, "rouge")]),
            "aucune ligne": lambda s: s.ecrire_preuve([]),
            "en-tête sans les colonnes sommet et verdict": lambda s: s.ecrire(s.preuve, "debut\tfin\n2026-12-20\t2026-12-21\n"),
            "en-tête sans la colonne verdict": lambda s: s.ecrire_preuve([(s.c2, "vert")], [c for c in s.colonnes if c != "verdict"]),
            "preuve absente": lambda s: s.preuve.unlink(),
            "preuve illisible (un dossier)": lambda s: (s.preuve.unlink(), s.preuve.mkdir()),
            "sommet vert hors de main": lambda s: s.ecrire_preuve([("0" * 40, "vert")]),
        }
        for nom, pose in cas.items():
            with self.subTest(cas=nom):
                self.setUp_propre_copie()
                pose(self)
                avant = self.tete()
                r = self.lance_gestes("copie-epinglee", "update")
                self.verifie(r, 95, L95.format(BORNE_VERT), "copie-epinglee", cause=BORNE_VERT, notifications=1)
                self.assertEqual(self.tete(), avant)
                self.assertEqual(self.trace("trace-copie.txt"), [])

    def setUp_propre_copie(self):
        if self.preuve.is_dir():
            self.preuve.rmdir()
        self.ecrire_preuve([(self.c2, "vert")])
        for chemin in (self.registre, *self.aux.glob("trace-*")):
            chemin.unlink(missing_ok=True)

    def test_empreinte_differente_97_l_outil_n_est_pas_lance_la_copie_ne_bouge_pas(self):
        for nom in ("copie/tools/copie_epinglee.sh", "copie/tools/copie_epinglee.py", "gestes.sh"):
            with self.subTest(fichier=nom):
                chemin = self.figes / nom
                original = chemin.read_text(encoding="utf-8")
                self.ecrire(chemin, original + "\n# modifié après le relevé\n")
                self.commande("deplace-vers", self.c2)
                r = self.lance_gestes("copie-epinglee", "update")
                self.assertEqual((r.returncode, self.ligne(r)), (97, base.L97.format(nom)), r.stdout)
                self.assertEqual(self.trace("trace-copie.txt"), [])
                self.assertEqual(self.tete(), self.c1)
                self.ecrire(chemin, original)

    def test_tete_differente_apres_le_mouvement_la_copie_est_remise_code_98(self):
        self.commande("deplace-vers", self.c3)          # l'outil rend 0 mais la copie est ailleurs que sur la cible (c2)
        r = self.lance_gestes("copie-epinglee", "update")
        self.verifie(r, 98, L98.format("copie-epinglee"), "copie-epinglee", cause="copie-remise", notifications=1)
        self.assertEqual(self.tete(), self.c1)

    def test_code_inattendu_de_l_outil_la_copie_est_remise_code_98(self):
        self.commande("deplace-vers", self.c3)
        self.commande("code-copie", "1\n")
        r = self.lance_gestes("copie-epinglee", "update")
        self.verifie(r, 98, L98.format("copie-epinglee"), "copie-epinglee", cause="copie-remise", notifications=1)
        self.assertEqual(self.tete(), self.c1)

    def test_remise_en_arriere_en_echec_verrou_pose_code_99(self):
        self.commande("deplace-vers", self.c3)
        self.commande("pose-verrou-index", "")
        r = self.lance_gestes("copie-epinglee", "update")
        self.verifie(r, 99, L99, "copie-epinglee", cause="copie-inconnue", notifications=1)
        self.assertTrue(self.verrou_copie.is_dir(), "le verrou de geste groupé de la copie n'est pas posé")

    def test_creation_sans_rien_a_restaurer_tete_differente_verrou_pose_code_99(self):
        subprocess.run(["git", "-C", str(self.workspace), "worktree", "remove", "--force", str(self.pinned)], check=True)
        self.commande("deplace-vers", self.c3)
        r = self.lance_gestes("copie-epinglee", "create")
        self.verifie(r, 99, L99, "copie-epinglee", cause="copie-inconnue", notifications=1)
        self.assertTrue(self.verrou_copie.is_dir())

    def test_creation_en_echec_de_l_outil_rien_a_restaurer_code_99(self):
        subprocess.run(["git", "-C", str(self.workspace), "worktree", "remove", "--force", str(self.pinned)], check=True)
        self.commande("code-copie", "1\n")
        r = self.lance_gestes("copie-epinglee", "create")
        self.verifie(r, 99, L99, "copie-epinglee", cause="copie-inconnue", notifications=1)

    def test_verrou_de_geste_groupe_pose_95_la_copie_et_le_verrou_sont_inchanges(self):
        self.verrou_copie.mkdir(parents=True)
        self.commande("deplace-vers", self.c2)
        r = self.lance_gestes("copie-epinglee", "update")
        self.verifie(r, 95, L95.format(BORNE_VERROU), "copie-epinglee", cause=BORNE_VERROU, notifications=1)
        self.assertEqual(self.tete(), self.c1)
        self.assertTrue(self.verrou_copie.is_dir())
        self.assertEqual(self.trace("trace-copie.txt"), [])

    def test_la_forme_est_create_ou_update_et_rien_d_autre_96(self):
        for args in ((), ("update", "--force"), ("create", "update"), ("delete",), ("status",), ("verrouiller",), ("deverrouiller",), ("UPDATE",), ("update;ls",), ("",), ("--json",)):
            with self.subTest(args=args):
                r = self.lance_gestes("copie-epinglee", *args)
                self.assertEqual((r.returncode, self.ligne(r)), (96, L96_ARG.format("copie-epinglee")), r.stdout)
                self.assertEqual(self.trace("trace-copie.txt"), [])
                self.assertEqual(self.lignes_registre(), [])

    def test_l_environnement_de_l_outil_est_ferme_sans_marque_de_session(self):
        self.commande("deplace-vers", self.c2)
        r = self.lance_gestes("copie-epinglee", "update", env={"CLAUDECODE": "1", "CLAUDE_CODE_ENTRYPOINT": "cli", "SECRET_SESSION": "s"})
        self.assertEqual(r.returncode, 0, r.stderr)
        env = {l.split("=", 1)[0] for l in self.trace("trace-copie-env.txt") if "=" in l}
        for interdit in ("CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT", "SECRET_SESSION"):
            self.assertNotIn(interdit, env)


class CorrespondanceDesCodes(Delegue):
    """Chaque ligne de la table D2b de copie-epinglee, forcée par la doublure de l'outil : le code et la ligne de l'enveloppe, le mot du registre."""

    LIGNES = (
        # (code de l'outil, code de l'enveloppe, ligne, mot du registre, notifications)
        (10, 95, L95.format(BORNE_VERT), BORNE_VERT),
        (11, 95, L95.format(BORNE_VERROU), BORNE_VERROU),
        (3, 91, L91.format(SESSION_OUTIL), SESSION_OUTIL),
        (1, 98, L98.format("copie-epinglee"), "copie-remise"),
        (4, 98, L98.format("copie-epinglee"), "copie-remise"),
        (5, 98, L98.format("copie-epinglee"), "copie-remise"),
        (9, 98, L98.format("copie-epinglee"), "copie-remise"),
    )

    def test_chaque_ligne_de_la_table(self):
        for code_outil, code, ligne, mot in self.LIGNES:
            with self.subTest(code_outil=code_outil):
                for chemin in (self.registre, *self.aux.glob("trace-*")):
                    chemin.unlink(missing_ok=True)
                self.commande("code-copie", f"{code_outil}\n")
                r = self.lance_gestes("copie-epinglee", "update")
                self.verifie(r, code, ligne, "copie-epinglee", cause=mot, notifications=1)
                self.assertEqual(self.tete(), self.c1)
                self.assertEqual(self.trace("trace-copie.txt"), ["update"])      # l'outil a bien été lancé : le code est le sien

    def test_aucun_code_de_l_outil_ne_sort_tel_quel(self):
        for code_outil in (1, 2, 4, 5, 6, 8, 9, 10, 11, 12, 124, 255):
            with self.subTest(code_outil=code_outil):
                for chemin in (self.registre, *self.aux.glob("trace-*")):
                    chemin.unlink(missing_ok=True)
                self.commande("code-copie", f"{code_outil}\n")
                r = self.lance_gestes("copie-epinglee", "update")
                attendu = {10: 95, 11: 95, 3: 91}.get(code_outil, 98)
                self.assertEqual(r.returncode, attendu, (code_outil, r.stderr))


class RegistreEtNotification(Delegue):
    def test_une_ligne_par_appel_qui_passe_le_controle_des_arguments(self):
        self.commande("deplace-vers", self.c2)
        self.lance_gestes("copie-epinglee", "update")
        self.lance_gestes("colima-reglages", "--cpu", "4", "--memoire", "8", "--disque", "100")
        self.lance_gestes("copie-epinglee", "create")           # la copie existe : refus d'outil, mais l'appel a passé le contrôle des arguments
        self.lance_gestes("copie-epinglee", "autre")             # 96 : aucune ligne
        lignes = self.lignes_registre()
        self.assertEqual([l[1] for l in lignes], ["copie-epinglee", "colima-reglages", "copie-epinglee"], lignes)
        for l in lignes:
            self.assertEqual(len(l), 4, l)

    def test_le_registre_ne_porte_ni_chemin_ni_valeur_ni_nom(self):
        self.commande("code-copie", "1\n")
        self.lance_gestes("copie-epinglee", "update")
        self.assertTrue(self.registre.exists(), "aucune ligne de registre écrite")
        texte = self.registre.read_text(encoding="utf-8")
        for interdit in (str(self.base), "/Users/", self.c1, self.c2, self.c3):
            self.assertNotIn(interdit, texte)

    def test_une_notification_par_refus_echec_et_geste_sur_la_vraie_donnee_aucune_pour_colima_fait(self):
        self.lance_gestes("colima-reglages", "--cpu", "4", "--memoire", "8", "--disque", "100")        # 0 sur Colima : pas une donnée réelle
        self.assertEqual(self.trace("trace-osascript.txt"), [])
        self.commande("deplace-vers", self.c2)
        self.lance_gestes("copie-epinglee", "update")                                              # 0 sur la copie : une notification
        self.assertEqual(len(self.trace("trace-osascript.txt")), 1)
        self.verrou_copie.mkdir(parents=True)
        self.lance_gestes("copie-epinglee", "update")                                              # 95 : une de plus
        self.assertEqual(len(self.trace("trace-osascript.txt")), 2)

    def test_un_96_ni_registre_ni_notification(self):
        self.lance_gestes("colima-reglages", "--cpu", "4")
        self.assertEqual((self.lignes_registre(), self.trace("trace-osascript.txt")), ([], []))


if __name__ == "__main__":
    unittest.main()
