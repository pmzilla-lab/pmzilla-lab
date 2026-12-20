"""
workflow-gesture-simulation-checks (R-20261214-41) : les quatre contrôles de la simulation des gestes (tools/simulation_geste.py), tâches de tests 1.1 à 1.4.
Écrit avant le code ; chaque test est vu rouge pour la bonne raison (fonction ou comportement absent) avant le code d'Amelia.

Interface supposée (les signatures que les tests fixent) :
  declarations(lignes) -> dict : clés "BR" et/ou "TIP" présentes seulement si le corps les affecte ; valeur = texte littéral, None si la valeur contient $ ou une apostrophe inverse
  requetes(lignes) -> [(NOM, valeur|None)] : une entrée par affectation d'une variable REQ_*, dans l'ordre ; None quand la valeur contient $ ou une apostrophe inverse
  controle_agents(processus, conteneurs) -> ligne : processus = sortie de pgrep (texte), conteneurs = noms des conteneurs (texte) ou None quand Docker est injoignable
  controle_revue(decl, code_plage, code_clearance) -> ligne : codes de masking-range et de clearance (None : non lus)
  controle_mot_de_passe(lignes, premiere=1) -> ligne : lignes du corps, numéro de la première (comme verifier_corps)
  controle_requete(requetes, planifier) -> ligne : planifier(sql) -> None (planifiée) ou la ligne ERROR ; peut lever ServeurIndisponible
  planifier(sql, executeur) -> None | ligne ERROR : executeur(entree) -> (code, sortie) lance psql avec entree sur l'entrée standard
  conclure(echos, controles, essai_rouge=None) -> (lignes à imprimer, code de sortie)
  VARIABLES_MOT_DE_PASSE : tuple des variables que db_rehearsal.sh up exige, dans l'ordre de cette boucle
Chaque contrôle rend la ligne complète « contrôle <nom> : <verdict> ».

    python3 -I -m unittest discover -s tests/simulation_geste -v
"""
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import simulation_geste  # noqa: E402
from test_simulation_geste import CORPS, GABARIT, ZSH, construire  # noqa: E402

SHA = "0123456789abcdef0123456789abcdef01234567"
V1, V2, V3 = ("PMZILLA_LAB_DB_PASSWORD", "PMZILLA_LAB_DB_PASSWORD_PMZILLA_FLOW", "PMZILLA_LAB_DB_PASSWORD_PMZILLA_FLOW_VIEWS")
REHEARSAL_OK = f'faire env {V1}="$MDP_REP" {V2}="$MDP_REP" {V3}="$MDP_REP" bash "$PIN/tools/db_rehearsal.sh" up'


# --- 1.1 Fonctions pures sur des textes ------------------------------------------------------------------------------------------------------

class Declarations(unittest.TestCase):
    def test_br_et_tip_litteraux(self):
        self.assertEqual(simulation_geste.declarations([f'BR="feat/essai"', f'TIP="{SHA}"']), {"BR": "feat/essai", "TIP": SHA})

    def test_aucune_declaration(self):
        self.assertEqual(simulation_geste.declarations(["echo a", '# BR="x"', 'BRX="y"', 'MON_TIP="z"']), {})

    def test_valeur_non_litterale_est_none(self):
        self.assertEqual(simulation_geste.declarations(['BR="feat/x"', "TIP=$(git rev-parse HEAD)"]), {"BR": "feat/x", "TIP": None})
        self.assertEqual(simulation_geste.declarations(['BR="$AUTRE"', f'TIP="{SHA}"']), {"BR": None, "TIP": SHA})
        self.assertEqual(simulation_geste.declarations(['TIP="`git rev-parse HEAD`"']), {"TIP": None})

    def test_une_seule_des_deux(self):
        self.assertEqual(simulation_geste.declarations(['BR="feat/x"']), {"BR": "feat/x"})


class Requetes(unittest.TestCase):
    def test_affectations_req_dans_l_ordre(self):
        lignes = ['REQ_DROITS="select 1"', "REQ_B='select 2'", "AUTRE=\"select 3\"", '# REQ_E="x"', 'REQ_C="select $X"', 'REQ_D="select `x`"']
        self.assertEqual(simulation_geste.requetes(lignes), [("REQ_DROITS", "select 1"), ("REQ_B", "select 2"), ("REQ_C", None), ("REQ_D", None)])

    def test_aucune(self):
        self.assertEqual(simulation_geste.requetes(["echo a", 'X="select 1"']), [])


class ControleAgents(unittest.TestCase):
    def test_vert(self):
        self.assertEqual(simulation_geste.controle_agents("", ""), "contrôle agents : vert")
        self.assertEqual(simulation_geste.controle_agents("\n", "\n"), "contrôle agents : vert")

    def test_run_all(self):
        self.assertEqual(simulation_geste.controle_agents("12345\n", ""), "contrôle agents : rouge (run_all en cours)")

    def test_conteneur_de_preuve_ou_de_dbtest(self):
        self.assertEqual(simulation_geste.controle_agents("", "pmzilla-ci-abc\n"), "contrôle agents : rouge (conteneur de preuve ou de dbtest en cours)")
        self.assertEqual(simulation_geste.controle_agents("", "pmzilla-lab-test-db-1\n"), "contrôle agents : rouge (conteneur de preuve ou de dbtest en cours)")

    def test_les_deux_donnent_la_raison_run_all(self):
        self.assertEqual(simulation_geste.controle_agents("1\n", "pmzilla-ci-x\n"), "contrôle agents : rouge (run_all en cours)")

    def test_docker_injoignable(self):
        self.assertEqual(simulation_geste.controle_agents("", None), "contrôle agents : rouge (Docker injoignable)")


class ControleRevue(unittest.TestCase):
    BON = {"BR": "feat/x", "TIP": SHA}

    def test_aucune_branche_declaree(self):
        self.assertEqual(simulation_geste.controle_revue({}, None, None), "contrôle revue : sans objet (aucune branche déclarée)")

    def test_litteraux_attendus(self):
        attendu = "contrôle revue : rouge (BR et TIP littéraux attendus)"
        for decl in ({"BR": "feat/x"}, {"TIP": SHA}, {"BR": "feat/x", "TIP": None}, {"BR": None, "TIP": SHA}, {"BR": "feat/x", "TIP": SHA[:39]},
                     {"BR": "feat/x", "TIP": SHA + "0"}, {"BR": "feat/x", "TIP": "z" * 40}):
            with self.subTest(decl=decl):
                self.assertEqual(simulation_geste.controle_revue(decl, None, None), attendu)

    def test_aucun_chemin_de_masquage(self):
        self.assertEqual(simulation_geste.controle_revue(self.BON, 0, None), "contrôle revue : sans objet (aucun chemin de masquage)")

    def test_clearance_admise(self):
        self.assertEqual(simulation_geste.controle_revue(self.BON, 1, 0), "contrôle revue : vert (clearance admise)")

    def test_clearance_non_admise(self):
        self.assertEqual(simulation_geste.controle_revue(self.BON, 1, 1), "contrôle revue : rouge (clearance non admise : revue d'Argus absente du registre)")

    def test_codes_illisibles(self):
        self.assertEqual(simulation_geste.controle_revue(self.BON, 2, None), "contrôle revue : rouge (clearance illisible, code 2)")
        self.assertEqual(simulation_geste.controle_revue(self.BON, 4, None), "contrôle revue : rouge (clearance illisible, code 4)")
        self.assertEqual(simulation_geste.controle_revue(self.BON, 1, 2), "contrôle revue : rouge (clearance illisible, code 2)")
        self.assertEqual(simulation_geste.controle_revue(self.BON, 1, 4), "contrôle revue : rouge (clearance illisible, code 4)")


class ControleMotDePasse(unittest.TestCase):
    def test_aucune_copie_de_repetition(self):
        attendu = "contrôle mot de passe : sans objet (aucune copie de répétition)"
        self.assertEqual(simulation_geste.controle_mot_de_passe([]), attendu)
        self.assertEqual(simulation_geste.controle_mot_de_passe(["echo a", 'faire bash "$PIN/tools/db_rehearsal.sh" status', 'faire bash "$PIN/tools/db_rehearsal.sh" down']), attendu)

    def test_vert(self):
        self.assertEqual(simulation_geste.controle_mot_de_passe(["echo a", REHEARSAL_OK]), "contrôle mot de passe : vert")

    def test_variables_absentes_ligne_et_premiere_variable(self):
        lignes = ["echo a", 'faire bash "$PIN/tools/db_rehearsal.sh" up']
        self.assertEqual(simulation_geste.controle_mot_de_passe(lignes, 11), f"contrôle mot de passe : rouge (ligne 12 : {V1} absente)")

    def test_la_premiere_variable_manquante_dans_l_ordre(self):
        sans_v2 = f'faire env {V1}="$M" {V3}="$M" bash "$PIN/tools/db_rehearsal.sh" up'
        sans_v3 = f'faire env {V1}="$M" {V2}="$M" bash "$PIN/tools/db_rehearsal.sh" up'
        self.assertEqual(simulation_geste.controle_mot_de_passe([sans_v2]), f"contrôle mot de passe : rouge (ligne 1 : {V2} absente)")
        self.assertEqual(simulation_geste.controle_mot_de_passe([sans_v3]), f"contrôle mot de passe : rouge (ligne 1 : {V3} absente)")

    def test_affectation_vide(self):
        for vide in ('""', "", "''"):
            with self.subTest(vide=vide):
                ligne = f'faire env {V1}={vide} {V2}="$M" {V3}="$M" bash "$PIN/tools/db_rehearsal.sh" up'
                self.assertEqual(simulation_geste.controle_mot_de_passe([ligne]), f"contrôle mot de passe : rouge (ligne 1 : {V1} absente)")

    def test_la_premiere_ligne_en_defaut_par_ligne(self):
        mauvaise = 'faire bash "$PIN/tools/db_rehearsal.sh" up'
        self.assertEqual(simulation_geste.controle_mot_de_passe([REHEARSAL_OK, mauvaise], 5), f"contrôle mot de passe : rouge (ligne 6 : {V1} absente)")
        self.assertEqual(simulation_geste.controle_mot_de_passe([mauvaise, mauvaise]), f"contrôle mot de passe : rouge (ligne 1 : {V1} absente)")

    def test_ligne_continuee(self):
        ok = [f'faire env {V1}="$M" \\', f'  {V2}="$M" \\', f'  {V3}="$M" \\', '  bash "$PIN/tools/db_rehearsal.sh" up']
        self.assertEqual(simulation_geste.controle_mot_de_passe(ok), "contrôle mot de passe : vert")
        ko = [f'faire env {V1}="$M" \\', f'  {V2}="$M" \\', '  bash "$PIN/tools/db_rehearsal.sh" up']
        self.assertEqual(simulation_geste.controle_mot_de_passe(["echo a"] + ko, 3), f"contrôle mot de passe : rouge (ligne 4 : {V3} absente)")

    def test_aucune_valeur_n_est_imprimee(self):
        ligne = f'faire env {V1}="secret-visible" {V2}="secret-visible" bash "$PIN/tools/db_rehearsal.sh" up'
        self.assertNotIn("secret-visible", simulation_geste.controle_mot_de_passe([ligne]))


class ControleRequete(unittest.TestCase):
    def test_aucune_requete(self):
        self.assertEqual(simulation_geste.controle_requete([], lambda sql: self.fail("rien à planifier")), "contrôle requête : sans objet (aucune requête déclarée)")

    def test_vert(self):
        vues = []
        ligne = simulation_geste.controle_requete([("REQ_A", "select 1"), ("REQ_B", "select 2")], lambda sql: vues.append(sql))
        self.assertEqual(ligne, "contrôle requête : vert (2 requête(s))")
        self.assertEqual(vues, ["select 1", "select 2"])

    def test_requete_refusee(self):
        ligne = simulation_geste.controle_requete([("REQ_A", "select 1"), ("REQ_B", "select bad")], lambda sql: "ERROR:  boom" if "bad" in sql else None)
        self.assertEqual(ligne, "contrôle requête : rouge (REQ_B : ERROR:  boom)")

    def test_non_litterale_sans_rien_planifier(self):
        ligne = simulation_geste.controle_requete([("REQ_A", "select 1"), ("REQ_B", None)], lambda sql: self.fail("aucun serveur pour une requête non littérale"))
        self.assertEqual(ligne, "contrôle requête : rouge (REQ_B non littérale)")

    def test_serveur_indisponible(self):
        def planifier(sql):
            raise simulation_geste.ServeurIndisponible("pas prêt")
        self.assertEqual(simulation_geste.controle_requete([("REQ_A", "select 1")], planifier), "contrôle requête : rouge (serveur jetable indisponible)")


class Planifier(unittest.TestCase):
    def test_envoie_explain_et_rend_none_si_ok(self):
        vues = []
        self.assertIsNone(simulation_geste.planifier("select 1", lambda entree: (vues.append(entree), (0, ""))[1]))
        self.assertEqual(len(vues), 1)
        self.assertIn("EXPLAIN", vues[0].upper())
        self.assertIn("select 1", vues[0])

    def test_rend_la_premiere_ligne_error(self):
        sortie = "psql:<stdin>:1: ERROR:  operator does not exist: name + integer\nLINE 1: EXPLAIN select 1\nHINT:  autre"
        res = simulation_geste.planifier("select 1", lambda entree: (3, sortie))
        self.assertIn("ERROR:  operator does not exist: name + integer", res)
        self.assertNotIn("\n", res)
        self.assertNotIn("LINE 1", res)


class Conclure(unittest.TestCase):
    CONTROLES = ["contrôle agents : vert", "contrôle revue : sans objet (aucune branche déclarée)", "contrôle mot de passe : sans objet (aucune copie de répétition)",
                 "contrôle requête : sans objet (aucune requête déclarée)"]

    def test_verte(self):
        self.assertEqual(simulation_geste.conclure(3, self.CONTROLES), (self.CONTROLES + ["simulation : verte (3 commande(s) en écho)"], 0))

    def test_deux_controles_rouges(self):
        controles = ["contrôle agents : rouge (run_all en cours)", self.CONTROLES[1], "contrôle mot de passe : rouge (ligne 3 : X absente)", self.CONTROLES[3]]
        self.assertEqual(simulation_geste.conclure(3, controles), (controles + ["simulation : rouge (2 contrôle(s) rouge(s))"], 1))

    def test_essai_rouge_inchange_et_controles_imprimes(self):
        lignes, code = simulation_geste.conclure(0, self.CONTROLES, "simulation : rouge (code 3 à blanc)")
        self.assertEqual((lignes, code), (self.CONTROLES + ["simulation : rouge (code 3 à blanc)"], 1))

    def test_essai_rouge_prime_sur_les_controles_rouges(self):
        controles = ["contrôle agents : rouge (run_all en cours)"] + self.CONTROLES[1:]
        lignes, code = simulation_geste.conclure(0, controles, "simulation : rouge (délai dépassé)")
        self.assertEqual((lignes[-1], code), ("simulation : rouge (délai dépassé)", 1))


# --- 1.2 Contrat : les variables du mot de passe sont celles de db_rehearsal.sh up ----------------------------------------------------------

class Contrat(unittest.TestCase):
    def test_variables_egales_a_celles_que_db_rehearsal_exige(self):
        texte = (RACINE / "tools" / "db_rehearsal.sh").read_text(encoding="utf-8")
        m = re.search(r"^for variable in ([A-Z0-9_ ]+); do\n\s*if \[ -z \"\$\{!variable:-\}\" \]", texte, re.M)
        self.assertIsNotNone(m, "la boucle des variables exigées de db_rehearsal.sh up est introuvable")
        self.assertEqual(tuple(m.group(1).split()), (V1, V2, V3))
        self.assertEqual(tuple(simulation_geste.VARIABLES_MOT_DE_PASSE), tuple(m.group(1).split()))


# --- 1.3 L'outil, avec de faux pgrep et docker, un dépôt et un registre jetables ----------------------------------------------------------

FAUX_PGREP = """#!/bin/sh
if [ -n "$FAUX_PGREP" ] && [ -s "$FAUX_PGREP" ]; then cat "$FAUX_PGREP"; exit 0; fi
exit 1
"""

FAUX_DOCKER = r'''#!/usr/bin/env python3
import json, os, sys, time, uuid
from pathlib import Path
base = Path(os.environ["FAUX_DOCKER_DIR"])
conteneurs = base / "conteneurs"
conteneurs.mkdir(parents=True, exist_ok=True)
args = sys.argv[1:]
with open(base / "appels.log", "a") as f:
    f.write(json.dumps(args) + "\n")
if (base / "injoignable").exists():
    sys.stderr.write("Cannot connect to the Docker daemon\n")
    sys.exit(1)
if args[:1] == ["container"]:
    args = ["ps" if args[1:2] == ["ls"] else a for a in args[1:2]] + args[2:]
cmd = args[0] if args else ""
def valeur(option):
    for i, a in enumerate(args):
        if a == option and i + 1 < len(args):
            yield args[i + 1]
        elif a.startswith(option + "="):
            yield a.split("=", 1)[1]
def etat():
    return [json.loads(p.read_text()) for p in sorted(conteneurs.iterdir())]
if cmd == "ps":
    filtres = list(valeur("--filter")) + list(valeur("-f"))
    noms = []
    pre = base / "preexistants.txt"
    if pre.exists():
        noms += [{"name": n, "labels": []} for n in pre.read_text().split() if n]
    noms += [{"name": c["name"] or c["id"], "labels": c["labels"]} for c in etat()]
    for c in noms:
        ok = not filtres
        for flt in filtres:
            cle, _, val = flt.partition("=")
            if cle == "name" and val in c["name"]:
                ok = True
            if cle == "label" and any(l == val or l.startswith(val + "=") for l in c["labels"]):
                ok = True
        if ok:
            print(c["name"])
    sys.exit(0)
if cmd == "run":
    ident = uuid.uuid4().hex[:12]
    nom = next(valeur("--name"), "")
    (conteneurs / ident).write_text(json.dumps({"id": ident, "name": nom, "labels": list(valeur("--label")) + list(valeur("-l"))}))
    print(ident)
    sys.exit(0)
if cmd in ("rm", "stop", "kill"):
    cibles = [a for a in args[1:] if not a.startswith("-")]
    for c in etat():
        if any(t == c["id"] or t == c["name"] or c["id"].startswith(t) for t in cibles):
            (conteneurs / c["id"]).unlink()
    sys.exit(0)
if any("psql" in a for a in args):
    donnees = "" if sys.stdin.isatty() else sys.stdin.read()
    if "SLOWQUERY" in donnees:
        time.sleep(60)
    if "BADQUERY" in donnees:
        sys.stderr.write("psql:<stdin>:1: ERROR:  operator does not exist: BADQUERY\nLINE 1: EXPLAIN\n")
        sys.exit(3)
sys.exit(0)
'''


class AvecOutil(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        base = Path(os.path.realpath(cls._tmp.name))
        cls.base = base
        cls.depot = base / "depot"
        cls.depot.mkdir()
        shutil.copytree(RACINE / "tools", cls.depot / "tools", ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        shutil.copy(RACINE / "docker-compose.yml", cls.depot / "docker-compose.yml")
        cls.env_git = {"PATH": os.environ.get("PATH", ""), "HOME": str(base), "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
                       "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid", "GIT_CONFIG_NOSYSTEM": "1"}
        cls.git("init", "-q", "-b", "main")
        cls.git("add", "-A")
        cls.git("commit", "-q", "-m", "base")
        cls.tips = {}
        for nom, chemin in (("masquage", "db/migrations/9999_essai.sql"), ("doc", "docs/essai.md")):
            cls.git("checkout", "-q", "-b", f"feat/{nom}", "main")
            (cls.depot / chemin).parent.mkdir(parents=True, exist_ok=True)
            (cls.depot / chemin).write_text("x\n", encoding="utf-8")
            cls.git("add", "-A")
            cls.git("commit", "-q", "-m", nom)
            cls.tips[nom] = cls.git("rev-parse", "HEAD").stdout.strip()
            cls.git("checkout", "-q", "main")
        cls.decisions = base / "etapes" / "decisions"
        cls.decisions.mkdir(parents=True)

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    @classmethod
    def git(cls, *args):
        return subprocess.run(["git", *args], cwd=cls.depot, env=cls.env_git, capture_output=True, text=True, check=True)

    def setUp(self):
        self.travail = Path(tempfile.mkdtemp(dir=self.base))
        self.addCleanup(shutil.rmtree, self.travail, True)
        self.fauxbin = self.travail / "bin"
        self.fauxbin.mkdir()
        (self.fauxbin / "pgrep").write_text(FAUX_PGREP, encoding="utf-8")
        (self.fauxbin / "docker").write_text(FAUX_DOCKER, encoding="utf-8")
        for nom in ("pgrep", "docker"):
            (self.fauxbin / nom).chmod(0o755)
        self.dockerdir = self.travail / "docker"
        self.pgrep = self.travail / "pgrep.txt"
        self.pgrep.write_text("", encoding="utf-8")
        self.registre(None)

    def registre(self, ligne):
        entete = "| Id | Date | Règle | Source | Statut |\n|---|---|---|---|---|\n"
        (self.decisions / "registre.md").write_text(entete + (ligne + "\n" if ligne else ""), encoding="utf-8")

    def ligne_clearance(self, branche, sommet):
        regle = f"masquage : revue Opus complète ; bon pour le train ; {branche} ; {sommet[:12]} ; masquage : mesure lue"
        return f"| R-20261214-90 | 2026-12-14 | {regle} | essai | déléguée |"

    def env(self, **plus):
        env = {"PATH": f"{self.fauxbin}:{os.environ.get('PATH', '')}", "HOME": str(self.travail), "LANG": "C.UTF-8", "PMZILLA_LAB_WORKSPACE": str(self.depot),
               "FAUX_PGREP": str(self.pgrep), "FAUX_DOCKER_DIR": str(self.dockerdir)}
        env.update(plus)
        return env

    def script(self, corps, nom="geste.zsh"):
        dossier = self.travail / "etape"
        dossier.mkdir(exist_ok=True)
        return construire(dossier, corps, nom=nom)

    def lancer(self, script, **plus):
        return subprocess.run([sys.executable, "-I", str(self.depot / "tools" / "simulation_geste.py"), str(script)], env=self.env(**plus), cwd=self.travail,
                              capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=150)

    def appels(self):
        journal = self.dockerdir / "appels.log"
        return [json.loads(l) for l in journal.read_text().splitlines()] if journal.exists() else []

    def conteneurs(self):
        dossier = self.dockerdir / "conteneurs"
        return sorted(p.name for p in dossier.iterdir()) if dossier.exists() else []


def corps_fautif(tip):
    return "\n".join(['PIN="/pin"', 'MDP_REP="x"', 'BR="feat/masquage"', f'TIP="{tip}"', 'REQ_DROITS="SELECT 1 || BADQUERY"', 'faire bash "$PIN/tools/db_rehearsal.sh" up', "sortir 0"])


def corps_corrige(tip):
    return "\n".join(['PIN="/pin"', 'MDP_REP="x"', 'BR="feat/masquage"', f'TIP="{tip}"', 'REQ_DROITS="SELECT 1"', REHEARSAL_OK, "sortir 0"])


class Outil(AvecOutil):
    def test_quatre_defauts_du_14_12_donnent_quatre_lignes_rouges_et_le_code_1(self):
        self.pgrep.write_text("4242\n", encoding="utf-8")
        script = self.script(corps_fautif(self.tips["masquage"]))
        ligne_mdp = 1 + script.read_text(encoding="utf-8").split("\n").index('faire bash "$PIN/tools/db_rehearsal.sh" up')
        r = self.lancer(script)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        lignes = [l for l in r.stdout.split("\n") if l.startswith(("contrôle", "simulation"))]
        self.assertEqual(len(lignes), 5, r.stdout)
        self.assertEqual(lignes[0], "contrôle agents : rouge (run_all en cours)")
        self.assertEqual(lignes[1], "contrôle revue : rouge (clearance non admise : revue d'Argus absente du registre)")
        self.assertEqual(lignes[2], f"contrôle mot de passe : rouge (ligne {ligne_mdp} : {V1} absente)")
        self.assertTrue(lignes[3].startswith("contrôle requête : rouge (REQ_DROITS : ") and "ERROR" in lignes[3], lignes[3])
        self.assertEqual(lignes[4], "simulation : rouge (4 contrôle(s) rouge(s))")
        self.assertLess(r.stdout.index("à blanc : bash"), r.stdout.index("contrôle agents"))   # les contrôles viennent après l'essai à blanc
        self.assertEqual(self.conteneurs(), [])

    def test_script_corrige_code_0_quatre_lignes_vertes(self):
        self.registre(self.ligne_clearance("feat/masquage", self.tips["masquage"]))
        r = self.lancer(self.script(corps_corrige(self.tips["masquage"])))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        lignes = [l for l in r.stdout.split("\n") if l.startswith(("contrôle", "simulation"))]
        self.assertEqual(lignes[:4], ["contrôle agents : vert", "contrôle revue : vert (clearance admise)", "contrôle mot de passe : vert", "contrôle requête : vert (1 requête(s))"])
        self.assertRegex(lignes[4], r"^simulation : verte \(\d+ commande\(s\) en écho\)$")
        self.assertEqual(len(lignes), 5)
        self.assertEqual(self.conteneurs(), [])

    def test_gabarit_sans_declaration_quatre_lignes_dans_l_ordre(self):
        r = self.lancer(GABARIT)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        lignes = [l for l in r.stdout.split("\n") if l.startswith(("contrôle", "simulation"))]
        self.assertEqual(lignes, ["contrôle agents : vert", "contrôle revue : sans objet (aucune branche déclarée)", "contrôle mot de passe : sans objet (aucune copie de répétition)",
                                  "contrôle requête : sans objet (aucune requête déclarée)", "simulation : verte (0 commande(s) en écho)"])
        self.assertNotIn(["run"], [a[:1] for a in self.appels()])   # aucun serveur jetable sans requête déclarée

    def test_branche_sans_chemin_de_masquage(self):
        r = self.lancer(self.script(f'BR="feat/doc"\nTIP="{self.tips["doc"]}"\nsortir 0'))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("contrôle revue : sans objet (aucun chemin de masquage)", r.stdout)

    def test_tip_non_litteral(self):
        r = self.lancer(self.script('BR="feat/doc"\nTIP=$(git rev-parse HEAD)\nsortir 0'))
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("contrôle revue : rouge (BR et TIP littéraux attendus)", r.stdout)
        self.assertIn("simulation : rouge (1 contrôle(s) rouge(s))", r.stdout)

    def test_conteneur_de_preuve(self):
        self.dockerdir.mkdir()
        (self.dockerdir / "preexistants.txt").write_text("pmzilla-ci-essai\n", encoding="utf-8")
        r = self.lancer(self.script("sortir 0"))
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("contrôle agents : rouge (conteneur de preuve ou de dbtest en cours)", r.stdout)

    def test_docker_injoignable(self):
        self.dockerdir.mkdir()
        (self.dockerdir / "injoignable").write_text("", encoding="utf-8")
        r = self.lancer(self.script('REQ_A="SELECT 1"\nsortir 0'))
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("contrôle agents : rouge (Docker injoignable)", r.stdout)
        self.assertIn("contrôle requête : rouge (serveur jetable indisponible)", r.stdout)

    def test_requete_non_litterale_aucun_serveur(self):
        r = self.lancer(self.script('REQ_A="SELECT $HOME"\nsortir 0'))
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("contrôle requête : rouge (REQ_A non littérale)", r.stdout)
        self.assertNotIn("run", [a[0] for a in self.appels() if a])

    def test_serveur_jetable_sans_port_ni_volume_avec_etiquette_et_retire(self):
        r = self.lancer(self.script('REQ_A="SELECT 1"\nREQ_B="SELECT 2"\nsortir 0'))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("contrôle requête : vert (2 requête(s))", r.stdout)
        runs = [a for a in self.appels() if a and a[0] == "run"]
        self.assertTrue(runs, "aucun conteneur jetable démarré")
        for a in runs:
            self.assertTrue(any(x == "--label" or x.startswith("--label=") for x in a), a)
            for interdit in ("-p", "--publish", "-P", "-v", "--volume", "--mount"):
                self.assertNotIn(interdit, a)
            self.assertFalse(any(x.startswith(("--publish=", "--volume=", "--mount=")) for x in a), a)
        self.assertEqual(self.conteneurs(), [])

    def test_code_3_n_imprime_aucun_controle(self):
        r = self.lancer(self.script('rm -rf "$HOME/x"\nsortir 0'))
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertNotIn("contrôle", r.stdout)
        self.assertEqual(self.appels(), [])

    def test_aucun_mot_de_passe_imprime(self):
        r = self.lancer(self.script('PIN="/pin"\nfaire env %s="secret-visible" bash "$PIN/tools/db_rehearsal.sh" up\nsortir 0' % V1))
        self.assertIn("contrôle mot de passe : rouge", r.stdout)
        self.assertEqual(r.stdout.count("secret-visible"), 0, "aucune valeur de mot de passe n'est imprimée, pas même dans l'écho à blanc (DN1)")
        self.assertFalse([l for l in r.stdout.split("\n") if l.startswith("contrôle") and "secret-visible" in l])

    def test_serveur_jetable_retire_apres_interruption(self):
        for signal_envoye in (signal.SIGINT, signal.SIGTERM):
            with self.subTest(signal=signal_envoye.name):
                script = self.script('REQ_A="SELECT 1 /* SLOWQUERY */"\nsortir 0', nom=f"lent-{signal_envoye.name}.zsh")
                sortie = open(self.travail / f"sortie-{signal_envoye.name}.txt", "wb")
                self.addCleanup(sortie.close)
                p = subprocess.Popen([sys.executable, "-I", str(self.depot / "tools" / "simulation_geste.py"), str(script)], env=self.env(), cwd=self.travail,
                                     stdin=subprocess.DEVNULL, stdout=sortie, stderr=subprocess.STDOUT, start_new_session=True)
                self.addCleanup(lambda p=p: (p.poll() is None) and os.killpg(p.pid, signal.SIGKILL))
                fin = time.time() + 60
                while time.time() < fin and not self.conteneurs() and p.poll() is None:
                    time.sleep(0.1)
                self.assertTrue(self.conteneurs(), "le serveur jetable n'a pas démarré")
                p.send_signal(signal_envoye)
                try:
                    p.wait(timeout=30)
                except subprocess.TimeoutExpired:
                    self.fail("l'outil ne s'arrête pas après l'interruption")
                self.assertEqual(self.conteneurs(), [], "un conteneur jetable reste après l'interruption")


# --- 1.4 Phase base : le planificateur sur la base de test jetable -------------------------------------------------------------------------

class PhaseBase(unittest.TestCase):
    def setUp(self):
        sys.path.insert(0, str(RACINE / "tests" / "db"))
        try:
            import garde_base_jetable
            import db
        except Exception:
            self.skipTest("base jetable absente (lancer bash tools/dbtest.sh)")
        if not garde_base_jetable.base_jetable_disponible():
            self.skipTest("base jetable absente (lancer bash tools/dbtest.sh)")
        self.conn = db.connect(os.environ.get(db.VARIABLE_URL) or db.url_par_defaut(), password=os.environ.get(db.VARIABLE_MOT_DE_PASSE), autocommit=True)
        self.addCleanup(self.conn.close)

    def executeur(self, entree):
        try:
            self.conn.execute(entree)
        except Exception as e:   # psql dirait « ERROR:  <message> » ; seule la forme du message compte ici
            return 3, "ERROR:  " + str(e).strip().splitlines()[0]
        return 0, ""

    def test_requete_de_catalogue_mal_typee_refusee_avec_sa_ligne_error(self):
        res = simulation_geste.planifier("SELECT rolname + 1 FROM pg_roles", self.executeur)
        self.assertIsNotNone(res)
        self.assertIn("ERROR", res)
        self.assertIn("operator does not exist", res)

    def test_la_meme_requete_avec_des_casts_text_est_planifiee(self):
        self.assertIsNone(simulation_geste.planifier("SELECT rolname::text || 1::text FROM pg_roles", self.executeur))


if __name__ == "__main__":
    unittest.main()
