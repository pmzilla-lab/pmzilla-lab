"""
L'enveloppe figée gestes.sh (change session-gestures-transfer, tâche 1.4, design D4, D5, D7 ; R-20261118-03, R-20261118-05 (1) et (3)) : `colima-start` (Colima nu, quand il est arrêté),
`cli <nom>` (réinstallation globale d'une CLI à la version de l'épinglage de ci/Dockerfile de main) et, tranche C3 (tâche 8.2, design D6), `dbtest [--e2e] [--worktree <dossier>]`
(le script est un faux : jamais le vrai tools/dbtest.sh). Chaque test bâtit un dossier jetable qui joue le dossier des outils figés ;
Colima, npm et la CLI sont des doublures en tête du PATH de la maison jetable, qui notent leurs arguments et leur environnement dans un dossier voisin. Rien ne touche le vrai Colima,
le vrai npm, le réseau ni un vrai dossier de la session.

Remplace : rien. Retrait : avec le bac à sable.

    uv run tools/pilot.py freeze --check && bash tests/run_all.sh outils_figes
"""
import os
import re
import stat
import unittest

import test_outils_figes as base

git = base.git
L96_ARG = base.L96_ARG
DOCKERFILE = """FROM node:26-slim
# CLI OpenSpec (suites) : version = celle du Mac de l'auteur
# RUN npm install -g @fission-ai/openspec@1.0.0
RUN npm install -g @fission-ai/openspec@2.0.0
RUN echo fin
"""
FAUX_COLIMA = """#!/bin/sh
echo "$@" >> "{aux}/trace-colima.txt"
env > "{aux}/trace-colima-env.txt"
case "$1" in
  status) [ -f "{aux}/colima-demarre" ] && exit 0; exit 1 ;;
  start) [ -f "{aux}/code-start" ] && exit "$(cat "{aux}/code-start")"; exit 0 ;;
esac
exit 99
"""
FAUX_NPM = """#!/bin/sh
echo "$@" >> "{aux}/trace-npm.txt"
env > "{aux}/trace-npm-env.txt"
[ -f "{aux}/code-npm" ] && exit "$(cat "{aux}/code-npm")"
if [ "$1" = install ] && [ "$2" = -g ]; then
  if [ -f "{aux}/version-forcee" ]; then cp "{aux}/version-forcee" "{aux}/version-installee"; else printf '%s\\n' "${{3##*@}}" > "{aux}/version-installee"; fi
fi
exit 0
"""
FAUX_OPENSPEC = """#!/bin/sh
echo "$@" >> "{aux}/trace-openspec.txt"
cat "{aux}/version-installee" 2>/dev/null
"""
EN_PLUS = base.AJOUTES_PAR_LES_INTERPRETEURS


def partage_colima_reglages(lignes):
    """Groupe 0 de guard-delegation-colima-pinned-shape (tâche 0.1, design D4) : sépare les lignes de code de gestes.sh en (celles de la seule sous-commande `colima-reglages`,
    les autres). La sous-commande est une branche de case (`colima-reglages)` jusqu'au `;;`) ou une fonction (`colima_reglages() {` jusqu'à l'accolade fermante en colonne 0)."""
    dedans, dehors, ouvert = [], [], None
    for ligne in lignes:
        s = ligne.strip()
        if ouvert is None:
            if re.match(r"colima-reglages\)", s):
                ouvert = "case"
            elif re.match(r"(function\s+)?colima_reglages\s*\(\)", s):
                ouvert = "fonction"
            else:
                dehors.append(ligne)
                continue
        dedans.append(ligne)
        if (ouvert == "case" and s.endswith(";;")) or (ouvert == "fonction" and ligne.rstrip() == "}"):
            ouvert = None
    return dedans, dehors


def partage_npm_ci(lignes):
    """Revue b7d57ded8 F3 (design D9) : rend (les noms des fonctions qui portent une ligne `npm ci` ; `<hors fonction>` pour une ligne en colonne 0 ou dans un case), les lignes qui APPELLENT
    npm_ci (hors sa définition). Une fonction s'ouvre par `nom() {` en colonne 0 et se ferme par `}` en colonne 0."""
    courante, fonctions, appels = None, [], []
    for ligne in lignes:
        m = re.match(r"^(?:function\s+)?([A-Za-z_][\w]*)\s*\(\)\s*\{", ligne)
        if m:
            courante = m.group(1)
            continue
        if ligne.rstrip() == "}":
            courante = None
            continue
        if re.search(r"(?<![\w-])npm\s+ci(?![\w-])", ligne):
            fonctions.append(courante or "<hors fonction>")
        if re.search(r"(?<![\w-])npm_ci(?![\w-])", ligne):
            appels.append(ligne)
    return fonctions, appels


class Gestes(base.Dossier):
    def setUp(self):
        super().setUp()
        for nom, texte in (("colima", FAUX_COLIMA), ("npm", FAUX_NPM), ("openspec", FAUX_OPENSPEC)):
            chemin = self.maison / ".local" / "bin" / nom
            self.ecrire(chemin, texte.format(aux=self.aux))
            chemin.chmod(chemin.stat().st_mode | stat.S_IXUSR)
        git("init", "-q", cwd=self.workspace)
        git("symbolic-ref", "HEAD", "refs/heads/main", cwd=self.workspace)
        self.ecrire(self.workspace / "ci" / "Dockerfile", DOCKERFILE)
        git("add", "-A", cwd=self.workspace)
        git("commit", "-q", "-m", "initial", cwd=self.workspace)
        # R-20261118-12 : le démarrage de Colima est celui de la copie figée de tools/ci_local.sh (`up --colima-seulement`), une seule mise en œuvre : la VRAIE copie du dépôt remplace la
        # doublure de la classe de base (relevé refait), et le profil Colima de la maison jetable existe (le fichier colima.yaml du profil « default »).
        self.ecrire(self.figes / "copie" / "tools" / "ci_local.sh", (base.RACINE / "tools" / "ci_local.sh").read_text(encoding="utf-8"))
        self.ecrire(self.maison / ".colima" / "default" / "colima.yaml", "")
        self.releve()

    def lance_gestes(self, *args, **kw):
        return self.lance("gestes.sh", *args, **kw)

    def trace_txt(self, nom):
        fichier = self.aux / nom
        return fichier.read_text(encoding="utf-8").splitlines() if fichier.exists() else []

    def cles_env(self, nom):
        return {l.split("=", 1)[0] for l in self.trace_txt(nom) if "=" in l}

    def verrou(self, pid):
        dossier = self.workspace / ".git" / "pmzilla-fin-en-cours"
        dossier.mkdir(exist_ok=True)
        (dossier / "pid").unlink(missing_ok=True)
        if pid is not None:
            (dossier / "pid").write_text(f"{pid}\n", encoding="utf-8")


class PartageNpmCi(unittest.TestCase):
    def test_le_cas_synthetique_prouve_que_npm_ci_hors_de_sa_fonction_est_vu(self):
        """Le cas qui rend le test Cli rouge pour la bonne raison (revue b7d57ded8 F3) : un `npm ci` placé dans une autre fonction ou dans un case est rendu hors de npm_ci."""
        bon = ["npm_ci() {", "  npm ci --no-audit --no-fund", "}", 'case "$sous" in', "  npm-ci) npm_ci ;;", "esac"]
        self.assertEqual(partage_npm_ci(bon), (["npm_ci"], ["  npm-ci) npm_ci ;;"]))
        dans_cli = ["npm_ci() {", "  true", "}", "cli() {", "  npm ci --no-audit --no-fund", "}", 'case "$sous" in', "  npm-ci) npm_ci ;;", "esac"]
        self.assertEqual(partage_npm_ci(dans_cli)[0], ["cli"])
        dans_case = ["npm_ci() {", "  true", "}", 'case "$sous" in', "  cli) npm ci --no-audit --no-fund ;;", "  npm-ci) npm_ci ;;", "esac"]
        self.assertEqual(partage_npm_ci(dans_case)[0], ["<hors fonction>"])
        appel_ailleurs = bon + ["  cli) npm_ci ;;"]
        self.assertEqual(len(partage_npm_ci(appel_ailleurs)[1]), 2)


class SousCommandes(Gestes):
    def test_les_deux_sous_commandes_sont_les_seules(self):
        # C3 (R-20261118-03 (dbtest après fix/garde-port-url), R-20261118-05 (1), design D6) : `dbtest` est retiré de CETTE liste de sous-commandes refusées, parce qu'il est désormais
        # une sous-commande admise (la classe Dbtest ci-dessous la teste, dont tout argument refusé en 96) ; les autres entrées sont inchangées, aucune assertion n'est retirée ni affaiblie.
        for sous in ("up", "build", "start", "stop", "colima", "delete", "colima-stop", "dbtest-x", "dbtests", "", "x; rm", "cli;x"):
            with self.subTest(sous=sous):
                attendu = base.L96_SOUS.format(sous if re.fullmatch(r"[A-Za-z0-9-]+", sous) else "?")
                self.refuse(self.lance_gestes(*([sous] if sous else [])), 96, attendu)

    def test_une_fonction_de_la_session_ou_une_variable_ne_change_rien(self):
        r = self.lance_gestes("colima-start", env={"COLIMA_HOME": "/ailleurs", "BASH_ENV": "/ailleurs/x.sh", "FNM_DIR": "/ailleurs"})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.trace_txt("trace-colima.txt"), ["status", "start"])


class ColimaStart(Gestes):
    def test_colima_arrete_colima_start_nu_est_lance(self):
        r = self.lance_gestes("colima-start")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.trace_txt("trace-colima.txt"), ["status", "start"])          # `start` seul : aucune option

    def test_colima_deja_demarre_rien_n_est_lance(self):
        (self.aux / "colima-demarre").write_text("", encoding="utf-8")
        r = self.lance_gestes("colima-start")
        self.assertEqual((r.returncode, r.stderr.strip()), (0, "outil figé : colima déjà démarré : rien n'est lancé"))
        self.assertEqual(self.trace_txt("trace-colima.txt"), ["status"])

    def test_le_code_de_colima_start_est_rendu(self):
        (self.aux / "code-start").write_text("7\n", encoding="utf-8")
        r = self.lance_gestes("colima-start")
        self.assertEqual(r.returncode, 7, r.stderr)
        self.assertEqual(self.trace_txt("trace-colima.txt"), ["status", "start"])

    def test_aucun_profil_colima_arrete_code_9_et_colima_start_n_est_pas_lance(self):
        """R-20261118-12 : sans profil, un `colima start` nu en créerait un par défaut ; le refus est celui de la mise en œuvre unique (code 9 du script figé), rendu tel quel."""
        (self.maison / ".colima" / "default" / "colima.yaml").unlink()
        r = self.lance_gestes("colima-start")
        self.assertEqual(r.returncode, 9, r.stderr)
        self.assertEqual(r.stderr.strip(), "ci_local : aucun profil Colima ; recréer le profil (8 processeurs, 16 Go, R-20261103-25) est un geste de l'auteur, jamais de la session ; rien n'est lancé")
        self.assertEqual(self.trace_txt("trace-colima.txt"), ["status"])

    def test_aucun_profil_colima_deja_demarre_rien_n_est_lance_et_pas_de_refus(self):
        (self.maison / ".colima" / "default" / "colima.yaml").unlink()
        (self.aux / "colima-demarre").write_text("", encoding="utf-8")
        r = self.lance_gestes("colima-start")
        self.assertEqual((r.returncode, r.stderr.strip()), (0, "outil figé : colima déjà démarré : rien n'est lancé"))
        self.assertEqual(self.trace_txt("trace-colima.txt"), ["status"])

    def test_une_seule_mise_en_oeuvre_du_demarrage_celle_de_la_copie_figee_de_ci_local(self):
        """R-20261118-12 : gestes.sh n'écrit aucun `colima start` ; il lance la copie figée de tools/ci_local.sh (`up --colima-seulement`), qui porte l'unique appel nu, sous un
        environnement fermé et depuis un chemin figé relevé au code 97."""
        code = [l for l in (base.SOURCE / "gestes.sh").read_text(encoding="utf-8").splitlines() if l.strip() and not l.lstrip().startswith("#")]
        _, dehors = partage_colima_reglages(code)       # groupe 0 (tâche 0.1) : seule la sous-commande colima-reglages porte `colima start`
        self.assertEqual([l for l in dehors if re.search(r"colima\s+start", l)], [])
        appels = [l for l in code if 'copie/tools/ci_local.sh" up --colima-seulement' in l]
        self.assertEqual(len(appels), 1, appels)
        self.assertIn('/usr/bin/env -i "${ENV_COLIMA[@]}" /bin/bash "$FIGES/copie/tools/ci_local.sh"', appels[0])
        self.assertTrue([l for l in code if l.startswith("fige_verifier") and "copie/tools/ci_local.sh" in l], "la copie figée n'est pas relevée")
        ci = [l for l in (base.RACINE / "tools" / "ci_local.sh").read_text(encoding="utf-8").splitlines() if l.strip() and not l.lstrip().startswith("#")]
        nus = [l for l in ci if re.search(r'"\$COLIMA" start(\s|$)', l)]
        self.assertEqual(len(nus), 1, nus)
        self.assertEqual(nus[0].strip(), '"$COLIMA" start')

    def test_aucun_argument_n_est_admis_rien_n_est_lance(self):
        for args in (("--cpu", "4"), ("x",), ("--memory", "32"), ("--profile", "p"), ("", ), ("a", "b")):
            with self.subTest(args=args):
                self.refuse(self.lance_gestes("colima-start", *args), 96, L96_ARG.format("colima-start"))

    def test_environnement_ferme_sans_le_dossier_de_fnm(self):
        r = self.lance_gestes("colima-start", env={"COLIMA_HOME": "/ailleurs", "SECRET_SESSION": "s", "DOCKER_HOST": "unix:///x"})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertLessEqual(self.cles_env("trace-colima-env.txt") - EN_PLUS, {"PATH", "HOME", "LANG"})
        env = dict(l.split("=", 1) for l in self.trace_txt("trace-colima-env.txt") if "=" in l)
        self.assertEqual(env["HOME"], str(self.maison))
        self.assertNotIn("fnm", env["PATH"])
        self.assertEqual(env["PATH"].split(":")[0], str(self.maison / ".local" / "bin"))

    def test_colima_reglages_est_la_seule_sous_commande_qui_porte_stop_start_et_les_options(self):
        """Tâche 0.1 : la sous-commande existe dans gestes.sh et porte `colima stop`, `colima start` et --cpu, --memory, --disk (rouge tant qu'elle n'est pas écrite)."""
        code = [l for l in (base.SOURCE / "gestes.sh").read_text(encoding="utf-8").splitlines() if l.strip() and not l.lstrip().startswith("#")]
        dedans, dehors = partage_colima_reglages(code)
        self.assertTrue(dedans, "la sous-commande colima-reglages n'est pas dans gestes.sh")
        texte = "\n".join(dedans)
        for attendu in (r"colima\s+stop", r"colima\s+start\s+\S", r"--cpu", r"--memory", r"--disk"):
            self.assertRegex(texte, attendu)
        for ligne in dehors:
            self.assertIsNone(re.search(r"colima\s+stop|--(cpu|memory|disk)", ligne), ligne)

    def test_le_partage_refuse_un_stop_ou_une_option_hors_de_colima_reglages(self):
        """Le cas qui prouve que l'interdiction tient ailleurs : sur un texte synthétique, un stop ou --cpu hors de la branche colima-reglages tombe dans « dehors »."""
        script = ["case \"$1\" in", "  colima-reglages)", "    colima stop", "    colima start --cpu 4 --memory 8 --disk 100", "    ;;", "  cli)", "    colima stop", "    npm i --cpu 2", "    ;;", "esac"]
        dedans, dehors = partage_colima_reglages(script)
        self.assertEqual([l.strip() for l in dedans], ["colima-reglages)", "colima stop", "colima start --cpu 4 --memory 8 --disk 100", ";;"])
        self.assertEqual([l.strip() for l in dehors if re.search(r"colima\s+stop|--cpu", l)], ["colima stop", "npm i --cpu 2"])
        fonction = ["colima_reglages() {", "  colima stop", "}", "autre() {", "  colima stop", "}"]
        dedans, dehors = partage_colima_reglages(fonction)
        self.assertEqual(len(dedans), 3)
        self.assertEqual([l.strip() for l in dehors if "stop" in l], ["colima stop"])

    def test_les_options_cpu_memory_disk_sont_refusees_hors_de_colima_reglages(self):
        """Tâche 0.1, cas comportemental : les formes de l'enveloppe qui ne sont pas colima-reglages refusent toujours --cpu, --memory et --disk (96, rien n'est lancé)."""
        for sous, args in (("colima-start", ("--cpu", "4")), ("colima-start", ("--memory", "8")), ("colima-start", ("--disk", "100")), ("cli", ("openspec", "--cpu", "4")),
                           ("dbtest", ("--memory", "8")), ("dbtest", ("--disk", "100"))):
            with self.subTest(sous=sous, args=args):
                r = self.lance_gestes(sous, *args)
                self.assertEqual(r.returncode, 96, r.stderr)
        self.assertEqual(self.trace_txt("trace-colima.txt"), [])

    def test_le_code_n_a_ni_stop_ni_delete_ni_option_de_colima(self):
        code = [l for l in (base.SOURCE / "gestes.sh").read_text(encoding="utf-8").splitlines() if l.strip() and not l.lstrip().startswith("#")]
        # Groupe 0 (tâche 0.1, design D4) : `colima stop`, `colima start` et les options --cpu, --memory, --disk ne sont admis que dans la sous-commande colima-reglages ;
        # partout ailleurs dans gestes.sh ils restent interdits, et `colima delete` (comme kill, prune, template, ssh, nerdctl) l'est partout, colima-reglages comprise.
        dedans, dehors = partage_colima_reglages(code)
        for ligne in code:
            self.assertIsNone(re.search(r"colima\s+(delete|kill|prune|template|ssh|nerdctl)\b", ligne), ligne)
        for ligne in dehors:
            self.assertIsNone(re.search(r"colima\s+(stop|start\s+\S)", ligne), ligne)
            self.assertIsNone(re.search(r"--(cpu|memory|disk|runtime|profile|vm-type|mount|network|edit|force)", ligne), ligne)
        for ligne in dedans:
            self.assertIsNone(re.search(r"--(runtime|profile|vm-type|mount|network|edit|force)", ligne), ligne)     # même dedans : pas d'autre option que cpu, memory, disk
        # R-20261118-12 (réécriture de cette dernière assertion, R-20261112-42 : application littérale d'une décision, aucune vérification retirée ; elle est PLUS stricte) : le démarrage nu
        # n'est plus une ligne de gestes.sh, c'est l'appel de la mise en œuvre unique ; l'unique `colima start` nu est dans la copie figée de tools/ci_local.sh, dont aucune ligne ne porte
        # d'option de configuration de Colima ni de stop ou de delete.
        self.assertTrue([l for l in code if re.search(r'/bin/bash "\$FIGES/copie/tools/ci_local.sh" up --colima-seulement$', l.strip())], "le démarrage de Colima n'est pas appelé")
        ci = [l for l in (base.RACINE / "tools" / "ci_local.sh").read_text(encoding="utf-8").splitlines() if l.strip() and not l.lstrip().startswith("#")]
        self.assertTrue([l for l in ci if re.search(r'"\$COLIMA" start$', l.strip())], "le démarrage nu de Colima n'est pas dans le code")
        for ligne in ci:        # (les options de docker run, --cpus, --cpuset-cpus et --memory, ne comptent pas : seules les lignes qui lancent ou citent `colima start` sont lues)
            self.assertIsNone(re.search(r"(COLIMA\"?\s+start|colima start).* --(cpu|memory|disk|runtime|vm-type|profile)([^a-z-]|$)", ligne), ligne)
            self.assertIsNone(re.search(r"COLIMA\"?\s+(stop|delete|kill|prune|template)\b", ligne), ligne)


class Cli(Gestes):
    def test_installe_la_version_de_l_epinglage_de_main_et_la_relit(self):
        r = self.lance_gestes("cli", "openspec")
        self.assertEqual((r.returncode, r.stderr.strip()), (0, "outil figé : CLI réinstallée à la version de l'épinglage"), r.stdout)
        self.assertEqual(self.trace_txt("trace-npm.txt"), ["install -g @fission-ai/openspec@2.0.0"])
        self.assertEqual(self.trace_txt("trace-openspec.txt"), ["--version"])

    def test_la_version_vient_de_main_pas_de_l_arbre_de_travail_ni_de_la_branche_courante(self):
        git("checkout", "-q", "-b", "autre", cwd=self.workspace)
        self.ecrire(self.workspace / "ci" / "Dockerfile", DOCKERFILE.replace("@2.0.0", "@9.9.9"))
        git("add", "-A", cwd=self.workspace)
        git("commit", "-q", "-m", "épinglage de la branche", cwd=self.workspace)
        self.ecrire(self.workspace / "ci" / "Dockerfile", DOCKERFILE.replace("@2.0.0", "@8.8.8"))      # et une modification non commitée
        r = self.lance_gestes("cli", "openspec")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.trace_txt("trace-npm.txt"), ["install -g @fission-ai/openspec@2.0.0"])

    def test_une_ligne_en_commentaire_n_est_pas_un_epinglage(self):
        self.ecrire(self.workspace / "ci" / "Dockerfile", "FROM x\n# RUN npm install -g @fission-ai/openspec@1.0.0\n")
        git("add", "-A", cwd=self.workspace)
        git("commit", "-q", "-m", "plus d'épinglage", cwd=self.workspace)
        self.refuse(self.lance_gestes("cli", "openspec"), 95, "outil figé : version introuvable dans l'épinglage : rien n'est installé")
        self.assertEqual(self.trace_txt("trace-npm.txt"), [])

    def test_un_autre_paquet_epingle_n_est_pas_celui_de_la_liste(self):
        self.ecrire(self.workspace / "ci" / "Dockerfile", "FROM x\nRUN npm install -g @fission-ai/openspec-autre@2.0.0\nRUN npm install -g une-autre-cli@3.1.4\n")
        git("add", "-A", cwd=self.workspace)
        git("commit", "-q", "-m", "autres paquets", cwd=self.workspace)
        self.refuse(self.lance_gestes("cli", "openspec"), 95, "outil figé : version introuvable dans l'épinglage : rien n'est installé")

    def test_main_ou_le_dockerfile_absent_version_introuvable(self):
        git("rm", "-q", "-r", "ci", cwd=self.workspace)
        git("commit", "-q", "-m", "plus de Dockerfile", cwd=self.workspace)
        self.refuse(self.lance_gestes("cli", "openspec"), 95, "outil figé : version introuvable dans l'épinglage : rien n'est installé")

    def test_la_liste_des_noms_est_fermee_et_un_seul_argument_est_admis(self):
        for args in (("cli",), ("cli", "openspec", "3.0.0"), ("cli", "autre"), ("cli", "openspec2"), ("cli", "@fission-ai/openspec"), ("cli", "../x"),
                     ("cli", ""), ("cli", "x; rm -rf"), ("cli", "OPENSPEC"), ("cli", "--force"), ("cli", "-g")):
            with self.subTest(args=args):
                r = self.lance_gestes(*args)
                self.refuse(r, 96, L96_ARG.format("cli"), secrets=[a for a in args[1:] if len(a) > 3])
                self.assertEqual(self.trace_txt("trace-npm.txt"), [])

    def test_version_installee_differente_code_95(self):
        (self.aux / "version-forcee").write_text("2.0.1\n", encoding="utf-8")
        r = self.lance_gestes("cli", "openspec")
        self.assertEqual((r.returncode, r.stderr.strip()), (95, "outil figé : version installée différente de l'épinglage"), r.stdout)

    def test_version_illisible_apres_l_installation_code_95(self):
        (self.aux / "version-forcee").write_text("", encoding="utf-8")
        r = self.lance_gestes("cli", "openspec")
        self.assertEqual((r.returncode, r.stderr.strip()), (95, "outil figé : version installée différente de l'épinglage"), r.stdout)

    def test_fin_en_cours_code_95_et_npm_n_est_pas_lance(self):
        for pid in (os.getpid(), None):                       # un verrou dont le processus vit ; un verrou sans pid lisible (échec fermé)
            with self.subTest(pid=pid):
                self.verrou(pid)
                self.refuse(self.lance_gestes("cli", "openspec"), 95, "outil figé : installation refusée : fin en cours")
                self.assertEqual(self.trace_txt("trace-npm.txt"), [])

    def test_un_verrou_perime_n_arrete_pas_l_installation(self):
        import subprocess
        mort = subprocess.Popen(["true"])
        mort.wait()
        self.verrou(mort.pid)
        self.assertEqual(self.lance_gestes("cli", "openspec").returncode, 0)

    def test_le_code_de_npm_est_rendu_tel_quel(self):
        (self.aux / "code-npm").write_text("42\n", encoding="utf-8")
        r = self.lance_gestes("cli", "openspec")
        self.assertEqual(r.returncode, 42, r.stderr)
        self.assertEqual(self.trace_txt("trace-openspec.txt"), [])                  # rien n'est lu après un échec de npm

    def test_environnement_ferme_node_par_defaut_de_la_maison(self):
        fnm = self.maison / ".local" / "share" / "fnm" / "aliases" / "default" / "bin"
        r = self.lance_gestes("cli", "openspec", env={"NPM_CONFIG_PREFIX": "/ailleurs", "FNM_DIR": "/ailleurs", "NODE_OPTIONS": "--x", "SECRET_SESSION": "s",
                                                       "npm_config_registry": "http://ailleurs.example"})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertLessEqual(self.cles_env("trace-npm-env.txt") - EN_PLUS, {"PATH", "HOME", "LANG"})
        env = dict(l.split("=", 1) for l in self.trace_txt("trace-npm-env.txt") if "=" in l)
        chemins = env["PATH"].split(":")
        self.assertEqual(chemins[0], str(self.maison / ".local" / "bin"))
        self.assertIn(str(fnm), chemins)
        self.assertNotIn("/ailleurs", env["PATH"])

    def test_aucune_ligne_n_imprime_la_valeur_d_un_argument(self):
        r = self.lance_gestes("cli", "secret-valeur-ne-doit-pas-sortir")
        self.assertEqual(r.returncode, 96)
        self.assertNotIn("secret-valeur", r.stdout + r.stderr)

    def test_le_code_n_a_ni_version_en_argument_ni_installation_de_projet(self):
        code = [l for l in (base.SOURCE / "gestes.sh").read_text(encoding="utf-8").splitlines() if l.strip() and not l.lstrip().startswith("#")]
        appels = [l for l in code if '"${ENV_NPM[@]}" npm' in l]
        self.assertEqual(len(appels), 1, appels)
        self.assertIn('npm install -g "$paquet@$version"', appels[0])
        self.assertEqual(len([l for l in code if "npm install -g" in l]), 1)
        # D9 : npm ci n'est admis que dans la sous-commande npm-ci, sous la forme exacte « npm ci --no-audit --no-fund » ; partout ailleurs toujours refusé.
        admis = []
        for ligne in code:
            if re.search(r"(?<![\w-])npm\s+ci(?![\w-])", ligne):
                admis.append(ligne)
                self.assertRegex(ligne, r"(?<![\w-])npm ci --no-audit --no-fund(?![\w-])", ligne)
                self.assertNotRegex(ligne, r"npm ci(?! --no-audit --no-fund)", ligne)
        self.assertEqual(len(admis), 1, admis)
        # revue b7d57ded8, F3 : la ligne unique est DANS la fonction npm_ci, et npm_ci n'est appelée que par la branche `npm-ci)` du case de distribution.
        fonctions, appels = partage_npm_ci(code)
        self.assertEqual(fonctions, ["npm_ci"], fonctions)
        self.assertEqual(len(appels), 1, appels)
        self.assertRegex(appels[0], r"^\s*npm-ci\)\s*npm_ci\b", appels[0])
        self.assertIsNone(re.search(r"(?<![\w-])(npx|yarn|pnpm|npm\s+(i|update|uninstall|exec))(?![\w-])", " ".join(code)))
        self.assertFalse([l for l in code if re.search(r"(?<![\w-])npm\s+ci(?![\w-])", l) and re.search(r"\bcli\)|\bdbtest\)|colima", l)])
        for ligne in code:
            self.assertIsNone(re.search(r"\$[{]?[3-9]", ligne), ligne)          # aucun argument au-delà du nom n'est lu


FAUX_DBTEST = """#!/bin/bash
# Doublure de tools/dbtest.sh : note ses appels, son chemin et son environnement.
printf 'ARGS:%s\\n' "$*" >> "{aux}/trace-dbtest.txt"
printf 'SCRIPT:%s\\n' "$0" >> "{aux}/trace-dbtest.txt"
env > "{aux}/trace-dbtest-env.txt"
[ -f "{aux}/code-dbtest" ] && exit "$(cat "{aux}/code-dbtest")"
exit 0
"""
FAUX_E2E_STEPS = """#!/bin/bash
# Doublure de tools/e2e_steps.sh : jamais lancée par gestes.sh (seul son contenu est comparé à main).
exit 0
"""
L95_ABSENT = "outil figé : dbtest refusé : tools/dbtest.sh introuvable"
L95_DIFFERENT = "outil figé : dbtest refusé : {} n'est pas identique à main"
ADRESSE_DE_SESSION = "postgresql://hote-de-session.invalid:5999/base-distinctive-de-session"      # valeur non secrète (ni identifiant ni mot de passe), posée sur une variable de la session
VARIABLES_DE_LA_SESSION = {"DBTEST_RUN_ALL": "/ailleurs/x", "DBTEST_RECORD": "/ailleurs/y", "DBTEST_PORT": "1", "DBTEST_SONDE": "/ailleurs/s", "DBTEST_ATTENTE": "1",
                           "DBTEST_E2E_BUILD": "/ailleurs/b", "PMZILLA_LAB_DB_PORT": "55432", "PMZILLA_LAB_DB_URL": ADRESSE_DE_SESSION,
                           "FINISH_LOCK_TOKEN": "jeton", "PMZILLA_SKIP_GREEN_CHECK": "1", "MOTHRA_PORT": "1", "SECRET_SESSION": "s", "DOCKER_HOST": "unix:///x", "BASH_ENV": "/ailleurs/x.sh"}


class DbtestBase(Gestes):
    """Fixture de `gestes.sh dbtest` : les faux dbtest.sh et e2e_steps.sh, commités sur main du dépôt jetable. Aucun test ici."""

    def setUp(self):
        super().setUp()
        self.faux(self.workspace)
        # R-20261119-03 : les deux faux sont ceux de main (le contrôle « identique à main » lit la branche locale main du dépôt jetable).
        git("add", "-A", cwd=self.workspace)
        git("commit", "-q", "-m", "faux dbtest et e2e_steps", cwd=self.workspace)
        self.releve()

    def faux(self, racine):
        """Écrit les deux faux scripts (dbtest.sh et e2e_steps.sh) ; le contenu est celui de main quand la racine est l'espace de travail ou un worktree sans écart."""
        for nom, texte in (("dbtest.sh", FAUX_DBTEST), ("e2e_steps.sh", FAUX_E2E_STEPS)):
            chemin = racine / "tools" / nom
            self.ecrire(chemin, texte.format(aux=self.aux))
            chemin.chmod(chemin.stat().st_mode | stat.S_IXUSR)
        return racine / "tools" / "dbtest.sh"

    def appels(self):
        return [l for l in self.trace_txt("trace-dbtest.txt") if l.startswith("ARGS:")]

    def scripts(self):
        return [l[len("SCRIPT:"):] for l in self.trace_txt("trace-dbtest.txt") if l.startswith("SCRIPT:")]


class Dbtest(DbtestBase):
    """C3 (change session-gestures-transfer, tâche 8.2, design D6 ; R-20261118-03, R-20261118-05, R-20261118-32 (5)) : `gestes.sh dbtest [--e2e] [--worktree <dossier>]`. Le script lancé est un
    faux : aucun test ne lance le vrai tools/dbtest.sh, ni Docker, ni une base."""

    def test_sans_argument_le_script_du_workspace_est_lance_une_fois(self):
        r = self.lance_gestes("dbtest")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.appels(), ["ARGS:"])
        self.assertEqual(self.scripts(), [str(self.workspace.resolve() / "tools" / "dbtest.sh")])

    def test_e2e_est_transmis_seul(self):
        r = self.lance_gestes("dbtest", "--e2e")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.appels(), ["ARGS:--e2e"])

    def test_un_worktree_inscrit_lance_son_script_et_l_option_n_est_pas_transmise(self):
        wt = self.worktree()
        self.faux(wt)
        for forme in (("--worktree", str(wt)), ("--e2e", "--worktree", str(wt)), ("--worktree", str(wt), "--e2e")):
            with self.subTest(forme=forme):
                (self.aux / "trace-dbtest.txt").unlink(missing_ok=True)
                r = self.lance_gestes("dbtest", *forme)
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertEqual(self.appels(), ["ARGS:--e2e" if "--e2e" in forme else "ARGS:"])
                self.assertEqual(self.scripts(), [str(wt.resolve() / "tools" / "dbtest.sh")])

    def test_tout_autre_argument_est_refuse_code_96_et_rien_n_est_lance(self):
        wt = str(self.worktree())
        for args in (("x",), ("flow_store",), ("db",), ("--port", "55433"), ("--port=55433",), ("-p", "55433"), ("--help",), ("-h",), ("--e2e", "--e2e"), ("--e2e", "db"), ("--worktree",),
                     ("--worktree", ""), (f"--worktree={wt}",), ("--worktree", wt, "--worktree", wt), ("--worktree", wt, "db"), ("", ), ("--E2E",), ("--e2e;ls",), ("--", ),
                     ("--worktree", "relatif/wt-a"), ("--worktree", "--e2e")):
            with self.subTest(args=args):
                r = self.lance_gestes("dbtest", *args)
                self.refuse(r, 96, L96_ARG.format("dbtest"), secrets=[a for a in args if len(a) > 8 and a not in ("--e2e;ls",)])

    def test_un_worktree_non_valide_est_refuse_code_96_et_rien_n_est_lance(self):
        self.faux(self.worktree("wt-libre", inscrit=False))
        dehors = self.hors / "wt"
        self.ecrire(dehors / ".git", "gitdir: x\n")
        wt = self.worktree()
        (wt / "mothra").mkdir()
        self.ecrire(wt / "mothra" / ".git", "gitdir: x\n")
        (self.worktrees / "lien").symlink_to(dehors)
        for cible in (self.worktrees / "wt-libre", dehors, self.base / "inexistant", self.worktrees, self.worktrees / "absent", wt / "mothra", self.worktrees / "lien",
                      f"{self.worktrees}/../worktrees/{wt.name}"):
            with self.subTest(cible=str(cible)):
                self.refuse(self.lance_gestes("dbtest", "--worktree", str(cible)), 96, L96_ARG.format("dbtest"), secrets=(cible,))

    def test_script_absent_ou_lien_code_95_et_rien_n_est_lance(self):
        (self.workspace / "tools" / "dbtest.sh").unlink()
        self.refuse(self.lance_gestes("dbtest"), 95, L95_ABSENT)
        vrai = self.base / "ailleurs-dbtest.sh"
        self.ecrire(vrai, FAUX_DBTEST.format(aux=self.aux))
        (self.workspace / "tools" / "dbtest.sh").symlink_to(vrai)
        self.refuse(self.lance_gestes("dbtest"), 95, L95_ABSENT)

    def test_le_code_du_script_est_rendu_tel_quel_dont_le_refus_3_d_une_fin_en_cours(self):
        for code in (3, 1, 2, 4, 0):
            with self.subTest(code=code):
                (self.aux / "code-dbtest").write_text(f"{code}\n", encoding="utf-8")
                self.assertEqual(self.lance_gestes("dbtest").returncode, code)
                self.assertEqual(self.appels()[-1:], ["ARGS:"])

    def test_environnement_ferme_aucune_variable_de_la_session_ne_passe_ni_ne_change_les_arguments(self):
        r = self.lance_gestes("dbtest", "--e2e", env=VARIABLES_DE_LA_SESSION)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.appels(), ["ARGS:--e2e"])
        cles = self.cles_env("trace-dbtest-env.txt")
        self.assertLessEqual(cles - EN_PLUS, base.ENV_FERME)
        for nom in VARIABLES_DE_LA_SESSION:
            self.assertNotIn(nom, cles)
        self.assertNotIn("FIGE_RELANCE", cles)
        env = dict(l.split("=", 1) for l in self.trace_txt("trace-dbtest-env.txt") if "=" in l)
        self.assertEqual(env["HOME"], str(self.maison))
        chemins = env["PATH"].split(":")
        self.assertEqual(chemins[0], str(self.maison / ".local" / "bin"))
        self.assertIn(str(self.maison / ".local" / "share" / "fnm" / "aliases" / "default" / "bin"), chemins)
        self.assertNotIn("/ailleurs", env["PATH"])
        # la valeur exacte posée sur PMZILLA_LAB_DB_URL n'atteint ni l'environnement du script lancé ni les sorties
        self.assertNotIn(ADRESSE_DE_SESSION, "\n".join(self.trace_txt("trace-dbtest-env.txt")))
        self.assertNotIn(ADRESSE_DE_SESSION, r.stdout + r.stderr)

    def test_un_fichier_modifie_ou_absent_du_releve_code_97_et_rien_n_est_lance(self):
        for nom in ("gestes.sh", "enveloppe.sh", "dossiers.conf"):
            with self.subTest(nom=nom):
                chemin = self.figes / nom
                avant = chemin.read_text(encoding="utf-8")
                chemin.write_text(avant + "\n# modifié\n", encoding="utf-8")
                self.refuse(self.lance_gestes("dbtest"), 97, base.L97.format(nom))
                chemin.write_text(avant, encoding="utf-8")

    def test_le_code_ne_lance_le_script_qu_une_fois_sans_option_de_port_ni_suite(self):
        code = [l for l in (base.SOURCE / "gestes.sh").read_text(encoding="utf-8").splitlines() if l.strip() and not l.lstrip().startswith("#")]
        lancements = [l for l in code if '"$script"' in l and "/bin/bash" in l]
        self.assertEqual(len(lancements), 1, lancements)
        self.assertTrue(lancements[0].lstrip().startswith("exec /usr/bin/env -i"), lancements[0])
        self.assertEqual([l for l in code if "--port" in l], [])
        self.assertEqual(len([l for l in code if "dbtest.sh" in l and "exec" in l]), 0)       # le nom du script n'est écrit qu'une fois, dans sa variable
        for ligne in code:
            self.assertIsNone(re.search(r"FINISH_LOCK_TOKEN|PMZILLA_SKIP_GREEN_CHECK|DBTEST_|PMZILLA_LAB_DB_", ligne), ligne)     # aucune variable de contournement n'est lue ni posée


class DbtestIdentiqueAMain(DbtestBase):
    """R-20261119-03 (corrige D6) : tools/dbtest.sh toujours, tools/e2e_steps.sh avec --e2e, doivent être identiques au fichier de main, sinon 95 et rien n'est lancé.
    Faux dbtest.sh seulement : jamais la vraie base, jamais le vrai tools/dbtest.sh."""

    def modifie(self, racine, nom):
        chemin = racine / "tools" / nom
        chemin.write_text(chemin.read_text(encoding="utf-8") + "# modifié\n", encoding="utf-8")

    def retire_de_main(self, nom):
        git("rm", "-q", f"tools/{nom}", cwd=self.workspace)
        git("commit", "-q", "-m", f"retire {nom}", cwd=self.workspace)

    def test_fichiers_identiques_le_script_est_lance(self):
        for args, attendu in (((), "ARGS:"), (("--e2e",), "ARGS:--e2e")):
            with self.subTest(args=args):
                (self.aux / "trace-dbtest.txt").unlink(missing_ok=True)
                r = self.lance_gestes("dbtest", *args)
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertEqual(self.appels(), [attendu])

    def test_dbtest_modifie_code_95_avec_ou_sans_e2e(self):
        self.modifie(self.workspace, "dbtest.sh")
        for args in ((), ("--e2e",)):
            with self.subTest(args=args):
                self.refuse(self.lance_gestes("dbtest", *args), 95, L95_DIFFERENT.format("tools/dbtest.sh"))

    def test_dbtest_modifie_dans_le_worktree_nomme_code_95(self):
        wt = self.worktree()
        self.faux(wt)
        self.modifie(wt, "dbtest.sh")
        self.refuse(self.lance_gestes("dbtest", "--worktree", str(wt)), 95, L95_DIFFERENT.format("tools/dbtest.sh"), secrets=(wt,))

    def test_e2e_steps_modifie_avec_e2e_code_95(self):
        self.modifie(self.workspace, "e2e_steps.sh")
        self.refuse(self.lance_gestes("dbtest", "--e2e"), 95, L95_DIFFERENT.format("tools/e2e_steps.sh"))

    def test_e2e_steps_modifie_dans_le_worktree_nomme_avec_e2e_code_95(self):
        wt = self.worktree()
        self.faux(wt)
        self.modifie(wt, "e2e_steps.sh")
        self.refuse(self.lance_gestes("dbtest", "--e2e", "--worktree", str(wt)), 95, L95_DIFFERENT.format("tools/e2e_steps.sh"), secrets=(wt,))

    def test_e2e_steps_modifie_sans_e2e_le_script_est_lance(self):
        self.modifie(self.workspace, "e2e_steps.sh")
        r = self.lance_gestes("dbtest")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.appels(), ["ARGS:"])

    def test_fichier_absent_de_main_code_95(self):
        self.retire_de_main("dbtest.sh")
        self.faux(self.workspace)           # le fichier existe dans l'arbre de travail, il n'est plus dans main
        self.refuse(self.lance_gestes("dbtest"), 95, L95_DIFFERENT.format("tools/dbtest.sh"))

    def test_e2e_steps_absent_de_main_avec_e2e_code_95_et_sans_e2e_lance(self):
        self.retire_de_main("e2e_steps.sh")
        self.faux(self.workspace)
        self.refuse(self.lance_gestes("dbtest", "--e2e"), 95, L95_DIFFERENT.format("tools/e2e_steps.sh"))
        r = self.lance_gestes("dbtest")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.appels(), ["ARGS:"])

    def test_e2e_steps_absent_de_l_arbre_avec_e2e_code_95(self):
        (self.workspace / "tools" / "e2e_steps.sh").unlink()
        self.refuse(self.lance_gestes("dbtest", "--e2e"), 95, L95_DIFFERENT.format("tools/e2e_steps.sh"))

    def test_objet_de_remplacement_ne_cache_pas_l_ecart_code_95(self):
        # Revue C1 : `git replace` du blob de main par le blob modifié de l'arbre ne doit pas rendre le contrôle égal (GIT_NO_REPLACE_OBJECTS).
        blob_main = git("rev-parse", "refs/heads/main:tools/dbtest.sh", cwd=self.workspace)
        self.modifie(self.workspace, "dbtest.sh")
        blob_arbre = git("hash-object", "-w", "tools/dbtest.sh", cwd=self.workspace)
        git("replace", blob_main, blob_arbre, cwd=self.workspace)
        self.refuse(self.lance_gestes("dbtest"), 95, L95_DIFFERENT.format("tools/dbtest.sh"))
        self.assertEqual(self.appels(), [])

    def test_un_seul_controle_pour_les_deux_fichiers(self):
        code = [l for l in (base.SOURCE / "gestes.sh").read_text(encoding="utf-8").splitlines() if l.strip() and not l.lstrip().startswith("#")]
        self.assertEqual(len([l for l in code if l.startswith("fige_identique_a_main()")]), 1)
        self.assertEqual(len([l for l in code if "show \"refs/heads/main:$2\"" in l]), 1)
        self.assertEqual(sorted(l.split("fige_identique_a_main \"$racine\" ")[1].split()[0] for l in code if "fige_identique_a_main \"$racine\"" in l), ["tools/dbtest.sh", "tools/e2e_steps.sh"])


class Empreintes(Gestes):
    def test_un_fichier_modifie_code_97_rien_n_est_lance(self):
        for nom in ("gestes.sh", "enveloppe.sh", "dossiers.conf"):
            with self.subTest(nom=nom):
                chemin = self.figes / nom
                avant = chemin.read_text(encoding="utf-8")
                chemin.write_text(avant + "\n# modifié\n", encoding="utf-8")
                for args in (("colima-start",), ("cli", "openspec")):
                    self.refuse(self.lance_gestes(*args), 97, base.L97.format(nom))
                chemin.write_text(avant, encoding="utf-8")

    def test_la_copie_figee_de_ci_local_modifiee_code_97_colima_n_est_pas_lance(self):
        """R-20261118-12 : le démarrage de Colima est celui de la copie figée de tools/ci_local.sh ; modifiée, ou absente du relevé, rien ne tourne (97)."""
        chemin = self.figes / "copie" / "tools" / "ci_local.sh"
        chemin.write_text(chemin.read_text(encoding="utf-8") + "\n# modifié\n", encoding="utf-8")
        self.refuse(self.lance_gestes("colima-start"), 97, base.L97.format("copie/tools/ci_local.sh"))
        self.releve()
        lignes = [l for l in (self.figes / "empreintes.sha256").read_text(encoding="utf-8").splitlines() if not l.endswith("  copie/tools/ci_local.sh")]
        (self.figes / "empreintes.sha256").write_text("\n".join(lignes) + "\n", encoding="utf-8")
        self.refuse(self.lance_gestes("colima-start"), 97, base.L97.format("copie/tools/ci_local.sh"))

    def test_gestes_est_exigee_au_releve(self):
        lignes = [l for l in (self.figes / "empreintes.sha256").read_text(encoding="utf-8").splitlines() if not l.endswith("  gestes.sh")]
        (self.figes / "empreintes.sha256").write_text("\n".join(lignes) + "\n", encoding="utf-8")
        self.refuse(self.lance_gestes("colima-start"), 97, base.L97.format("gestes.sh"))

    def test_une_cle_manquante_de_dossiers_conf_code_97(self):
        self.ecrire_conf(maison=None)
        self.releve()
        self.refuse(self.lance_gestes("colima-start"), 97, base.L97.format("dossiers.conf"))


if __name__ == "__main__":
    unittest.main()
