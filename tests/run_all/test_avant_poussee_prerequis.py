"""
test-strategy-run-prerequisites, tâche 1 (design D1 à D7, tests du design) : le lancement avant poussée contrôle en tête ses prérequis (Python du worktree, Node,
node_modules, image du conteneur pour l'arbre), reconstruit ce qui manque sans relance, et n'échoue (code 7, en secondes, avec la cause) que si la reconstruction échoue.

    python3 -m unittest discover -s tests/run_all -p 'test_avant_poussee_prerequis.py' -v

Doubles seulement : la racine est un worktree lié d'un dépôt Git jetable (le lanceur COPIÉ, voir aide_avant_poussee.py ; npm_ci_conditions.verifier exige un worktree lié
sous le dossier des worktrees, ici RUN_ALL_WORKTREES), uv, fnm, node, npm et tools/ci_local.sh sont des doublures qui notent leurs appels et lisent leur état dans un
dossier hors du dépôt. Jamais un vrai uv, fnm, npm, jamais une vraie image ni une vraie base, jamais le vrai dossier de données.

Doublures : « uv python find » rend le chemin absolu de l'interpréteur doublé (ou celui de interp_courant, posé par un test) ; l'interpréteur doublé répond « Python 3.14.2 » à --version
et réussit pour -c ; « tools/ci_local.sh cle » écrit la clé (40 caractères hexadécimaux) sur sa sortie et sort avec 0, 3, 5 ou le code de image_code ; « tools/ci_local.sh build » sort
avec build_code (0 par défaut) ; « fnm install <v> » crée <FNM_DIR>/node-versions/v<v>/installation/bin/node (le dossier bin de cette version passe en tête du PATH).
Les cas de npm ci (reconstruit, en échec, bornes décidées par l'auteur, H-3) sont dans test_avant_poussee_npm_ci.py ; la revue d'Argus du 20/12 (B2, B3, B6) ajoute ici la vérification
qui échoue fermé, l'interpréteur refusé et les causes des codes de build.
"""
import json
import os
import re
import shutil
import sys
import time

from aide_avant_poussee import DepotFaux, RACINE_DEPOT, selecteur

DOSSIER = "mothra"
VERSION_NODE = "26.12.1"
VERSION_PYTHON = "3.14"
AUTRE_NODE = "25.0.0"
P = "run_all : --avant-poussee : prérequis "
FIN = "run_all : aucune suite lancée, aucun relevé écrit"
CHEMIN_MASQUAGE = "mothra/masquage/regle.py"

# Interpréteur doublé (uv python find) : --version et -c sont les seules façons de le questionner.
FAUX_INTERP = """#!/bin/bash
for a in "$@"; do [ "$a" = --version ] && { echo "Python 3.14.2"; exit 0; }; done
exit 0
"""
# uv doublé : python find / python install / run (garde la règle de base du lanceur, comme le faux uv de l'aide).
FAUX_UV = """#!/bin/bash
E="$FAUX_ETAT"
echo "uv $*" >> "$E/appels.log"
if [ "$1 $2" = "python find" ]; then
  [ -f "$E/python_ok" ] && { if [ -f "$E/interp_courant" ]; then cat "$E/interp_courant"; else echo "$FAUX_INTERP"; fi; exit 0; }
  exit 1
fi
if [ "$1 $2" = "python install" ]; then
  touch "$E/marque_uv_python_install"
  if [ -f "$E/python_dort" ]; then sleep 30 & echo $! > "$E/pid_sleep"; echo $$ > "$E/pid_stub"; wait; exit 0; fi
  if [ -f "$E/python_echec" ]; then echo "uv : installation de Python impossible (simulee)"; exit "$(cat "$E/python_echec")"; fi
  [ -f "$E/interp_apres" ] && cp "$E/interp_apres" "$E/interp_courant"
  [ -L "$E/lien_image" ] && [ -f "$E/interp_apres" ] && ln -sfn "$(cat "$E/interp_apres")" "$E/lien_image"
  touch "$E/python_ok"; exit 0
fi
while [ $# -gt 0 ] && [ "$1" != python ]; do shift; done
shift
exec python3 "$@"
"""
FAUX_FNM = """#!/bin/bash
E="$FAUX_ETAT"
echo "fnm $*" >> "$E/appels_fnm.log"
case "$1" in
  install)
    v=${2#v}
    mkdir -p "$FNM_DIR/node-versions/v$v/installation/bin"
    printf '#!/bin/bash\\necho "v%s"\\n' "$v" > "$FNM_DIR/node-versions/v$v/installation/bin/node"
    chmod 755 "$FNM_DIR/node-versions/v$v/installation/bin/node"
    exit 0 ;;
  list|ls) ls "$FNM_DIR/node-versions" 2>/dev/null; exit 0 ;;
  exec) shift; [ "$1" = --using ] && { v=${2#v}; shift 2; PATH="$FNM_DIR/node-versions/v$v/installation/bin:$PATH"; export PATH; }; [ "$1" = -- ] && shift; exec "$@" ;;
esac
exit 0
"""
FAUX_NODE = '#!/bin/bash\necho "v${FAUX_NODE_VERSION:-%s}"\n' % VERSION_NODE
FAUX_NPM = """#!/bin/bash
E="$FAUX_ETAT"
echo "args=$*" >> "$E/npm.log"
echo "node=$(node --version)" >> "$E/npm.log"
env | grep '^npm_config_' >> "$E/npm_config.log"
[ "$1" = ci ] && touch "$E/marque_npm_ci"
printf 'TAP version 13\\nok 1 - alpha\\n1..1\\n# tests 1\\n# pass 1\\n# fail 0\\n# cancelled 0\\n# skipped 0\\n# todo 0\\n'
exit 0
"""
# tools/ci_local.sh doublé : cle (0 présente, 3 Docker muet, 5 absente tant que build n'a pas tourné) et build (pose sa marque).
FAUX_CI_IMAGE = """#!/bin/bash
E="$FAUX_ETAT"
printf '%s\\n' "$*" >> "$E/appels_ci.log"
case "$1" in
  cle)
    code=$(cat "$E/image_code" 2>/dev/null || echo 0)
    [ -f "$E/marque_build" ] && code=0
    echo "0123456789abcdef0123456789abcdef01234567"
    exit "$code" ;;
  build)
    touch "$E/marque_build"
    [ -f "$E/build_dort" ] && { echo "build lent"; sleep 30; }
    echo "build : sortie simulee"
    exit "$(cat "$E/build_code" 2>/dev/null || echo 0)" ;;
esac
exit 0
"""
# relais python3 : l'appel de vérification de npm_ci_conditions (-I -B -c <script qui nomme npm_ci_conditions>) meurt sans rien écrire (verif_code) ou écrit du bruit puis sort en 1.
RELAIS_PYTHON = """#!/bin/bash
if [ -f "$FAUX_ETAT/verif_code" ] && [ "$3" = -c ]; then
  case "$4" in *npm_ci_conditions*) exit "$(cat "$FAUX_ETAT/verif_code")" ;; esac
fi
exec @PY@ "$@"
"""
VERROU = {"lockfileVersion": 3, "packages": {
    "": {"name": "mothra"},
    "node_modules/a": {"version": "1.0.0", "resolved": "https://registry.npmjs.org/a/-/a-1.0.0.tgz", "integrity": "sha512-aaa"},
}}


class Prerequis(DepotFaux):
    """Worktree lié d'une fausse racine, avec un dossier npm « mothra », un .python-version, des doublures uv, fnm, node, npm et ci_local.sh."""

    def setUp(self):
        super().setUp()
        for nom in ("npm_lock_check.py", "npm_ci_conditions.py"):
            self.ecrire(f"tools/{nom}", (RACINE_DEPOT / "tools" / nom).read_text(encoding="utf-8"))
        self.ecrire(f"{DOSSIER}/package-lock.json", json.dumps(VERROU))
        self.ecrire(f"{DOSSIER}/.node-version", VERSION_NODE + "\n")
        self.ecrire(".python-version", VERSION_PYTHON + "\n")
        self.ecrire("tools/ci_local.sh", FAUX_CI_IMAGE)
        self.ecrire(".gitignore", "__pycache__/\nnode_modules/\n")
        self.valider("un dossier npm, Python fixé, image doublée")
        # le worktree lié : npm_ci_conditions.verifier n'admet que le dossier mothra d'un worktree lié sous le dossier des worktrees
        self.worktrees = self.base / "worktrees"
        self.worktrees.mkdir()
        lie = self.worktrees / "wt"
        self.git("worktree", "add", "-q", "-b", "feat/y", str(lie))
        self.racine = lie.resolve()
        self.etat = self.base / "etat"
        self.etat.mkdir()
        self.fnm_dir = self.base / "fnm"
        self.interp = self.base / "interp" / "python"
        self.interp.parent.mkdir()
        self.interp.write_text(FAUX_INTERP)
        self.interp.chmod(0o755)
        for nom, texte in (("uv", FAUX_UV), ("fnm", FAUX_FNM), ("node", FAUX_NODE), ("npm", FAUX_NPM)):
            (self.base / "bin" / nom).write_text(texte)
            (self.base / "bin" / nom).chmod(0o755)
        # relais vers l'interpréteur qui exécute les tests (le python3 système est trop ancien pour tools/npm_ci_conditions.py) : seul outil hors système du PATH isolé
        (self.base / "bin" / "python3").write_text(RELAIS_PYTHON.replace("@PY@", sys.executable))
        (self.base / "bin" / "python3").chmod(0o755)
        self.tmp = self.base / "tmp"
        self.tmp.mkdir()
        self.etat_python(True)

    # ---- état des doublures ----
    def etat_python(self, present):
        (self.etat / "python_ok").unlink(missing_ok=True)
        if present:
            (self.etat / "python_ok").write_text("")

    def installer_modules(self, etat="identique"):
        dossier = self.racine / DOSSIER
        shutil.rmtree(dossier / "node_modules", True)
        if etat == "absent":
            return
        cache = json.loads(json.dumps(VERROU))
        cache["packages"] = {k: v for k, v in cache["packages"].items() if k}
        (dossier / "node_modules").mkdir()
        (dossier / "node_modules" / ".package-lock.json").write_text(json.dumps(cache))
        for chemin in cache["packages"]:
            (dossier / chemin).mkdir(parents=True, exist_ok=True)
            (dossier / chemin / "package.json").write_text("{}")

    def toucher_masquage(self):
        self.ecrire(CHEMIN_MASQUAGE, "x = 1\n")
        self.valider("un chemin du masquage")

    def lancer_prerequis(self, session=None, **variables):
        reglages = {"RUN_ALL_ROOT": str(self.racine), "RUN_ALL_SUITES_NPM": f"{DOSSIER}:{DOSSIER}", "FAUX_ETAT": str(self.etat), "FAUX_INTERP": str(self.interp),
                    "FNM_DIR": str(self.fnm_dir), "TMPDIR": str(self.tmp), "RUN_ALL_WORKTREES": str(self.worktrees),
                    "RUN_ALL_FOURNIR_MOTHRA_PYTHON": "1", "RUN_ALL_RACINES_REFUSEES": str(self.base / "refusee-inexistante"),
                    "RUN_ALL_PYTHON_IMAGE": str(self.interp),
                    "PATH": f"{self.base / 'bin'}:/usr/bin:/bin:/usr/sbin:/sbin"}   # PATH isolé : doublures et outils système seuls, jamais un vrai fnm, npm, uv ou docker
        reglages.update(variables)
        return self.lancer("--avant-poussee", session=session, **reglages)

    # ---- lectures ----
    def appels(self, nom):
        fichier = self.etat / nom
        return fichier.read_text().splitlines() if fichier.exists() else []

    def marque(self, nom):
        return (self.etat / nom).exists()

    def temporaires(self):
        return sorted(p.name for p in self.tmp.glob("pmzilla-avant-poussee.*"))

    def journal_prerequis(self):
        fichier = self.donnees / "journal" / "prerequis-avant-poussee.tsv"
        return fichier.read_text(encoding="utf-8").splitlines() if fichier.is_file() else []

    def verifier_echec(self, resultat, cause_debut, exact=None, sortie_commande=()):
        """Design D6 : la ligne d'échec (une seule), ses lignes de commande indentées de deux espaces (20 au plus), la ligne de clôture, rien après ; exit 7 ; rien n'a tourné."""
        self.assertEqual(resultat.returncode, 7, resultat.stdout + resultat.stderr)
        lignes = resultat.stdout.splitlines()
        echec = [i for i, l in enumerate(lignes) if l.startswith(cause_debut)]
        self.assertEqual(len(echec), 1, resultat.stdout)
        i = echec[0]
        if exact is not None:
            self.assertEqual(lignes[i], exact, resultat.stdout)
        corps = lignes[i + 1:-1]
        self.assertLessEqual(len(corps), 20, resultat.stdout)
        for ligne in corps:
            self.assertTrue(ligne.startswith("  ") and ligne.strip(), "ligne de commande indentée de deux espaces : " + resultat.stdout)
        for attendue in sortie_commande:
            self.assertIn("  " + attendue, corps, resultat.stdout)
        self.assertEqual(lignes[-1], FIN, resultat.stdout)
        self.verifier_rien_n_a_tourne()

    def verifier_rien_n_a_tourne(self):
        self.assertEqual(self.suites_lancees(), set(), "ni sélecteur, ni garde, ni suite")
        self.assertIsNone(self.releve(), "aucun relevé pour l'arbre")
        self.assertFalse((self.donnees / "ci" / "avant-poussee").exists(), "aucun fichier sous ci/avant-poussee")
        self.assertEqual(self.temporaires(), [], "aucun dossier pmzilla-avant-poussee.* laissé")


class TousPresents(Prerequis):
    def test_tous_presents_ligne_des_prerequis_et_aucune_reconstruction(self):
        self.toucher_masquage()
        self.installer_modules("identique")
        resultat = self.lancer_prerequis()
        self.assertIn(P + "présents : python, node, node_modules, image", resultat.stdout.splitlines(), resultat.stdout)
        self.assertNotEqual(resultat.returncode, 7, resultat.stdout)
        self.assertFalse(self.marque("marque_uv_python_install"))
        self.assertEqual(self.appels("appels_fnm.log"), [])
        self.assertFalse(self.marque("marque_npm_ci"))
        self.assertFalse(self.marque("marque_build"))
        self.assertTrue({"secret_scan", "identifiants_personnels"} <= self.suites_lancees(), "le sélecteur a tourné : " + resultat.stdout)

    def test_racine_injectee_refusee_d_abord_en_session(self):
        self.installer_modules("absent")
        resultat = self.lancer_prerequis(session="1")
        self.assertEqual(resultat.returncode, 6, resultat.stdout + resultat.stderr)
        self.assertNotIn("prérequis", resultat.stdout)
        for nom in ("appels.log", "appels_fnm.log", "npm.log", "appels_ci.log"):
            self.assertEqual(self.appels(nom), [], f"aucune doublure appelée : {nom}")
        self.assertFalse(self.marque("marque_uv_python_install"))
        self.assertIsNone(self.releve())

    def test_image_non_controlee_hors_de_la_plage_du_masquage(self):
        self.installer_modules("identique")
        (self.etat / "image_code").write_text("5")
        resultat = self.lancer_prerequis()
        self.assertIn(P + "présents : python, node, node_modules", resultat.stdout.splitlines(), resultat.stdout)
        self.assertEqual(self.appels("appels_ci.log"), [], "ni cle ni build")
        self.assertNotEqual(resultat.returncode, 7, resultat.stdout)


class Python(Prerequis):
    def test_python_absent_reconstruit(self):
        self.installer_modules("identique")
        self.etat_python(False)
        resultat = self.lancer_prerequis()
        lignes = resultat.stdout.splitlines()
        self.assertIn(P + f"python absent (Python introuvable au lieu de {VERSION_PYTHON}, fixé par .python-version) : reconstruction : uv python install", lignes, resultat.stdout)
        self.assertTrue(any(re.fullmatch(re.escape(P) + r"python reconstruit en \d+ s", l) for l in lignes), resultat.stdout)
        self.assertTrue(self.marque("marque_uv_python_install"))
        self.assertNotEqual(resultat.returncode, 7, resultat.stdout)
        self.assertTrue({"secret_scan", "identifiants_personnels"} <= self.suites_lancees(), "le lancement est allé au sélecteur : " + resultat.stdout)

    def test_python_reconstruction_en_echec(self):
        self.installer_modules("identique")
        self.etat_python(False)
        (self.etat / "python_echec").write_text("1")
        resultat = self.lancer_prerequis()
        self.verifier_echec(resultat, P + "python non reconstruit", exact=P + "python non reconstruit : uv python install en échec (code 1)",
                            sortie_commande=("uv : installation de Python impossible (simulee)",))
        self.assertEqual(self.appels("appels_fnm.log"), [], "aucune commande Node")
        self.assertEqual(self.appels("npm.log"), [], "aucune commande npm")
        self.assertEqual(self.appels("appels_ci.log"), [], "aucune commande d'image")


class PythonRefuse(Prerequis):
    """Revue d'Argus B3 (design D2) : l'interpréteur de la bonne version doit aussi être accepté par fournir_mothra_python."""
    CAUSE = "chemin résolu sous une racine refusée"

    def setUp(self):
        super().setUp()
        self.installer_modules("identique")
        self.refusee = str(self.interp.parent)

    def test_interpreteur_refuse_reconstruit_par_uv_python_install(self):
        autre = self.base / "interp-accepte" / "python"
        autre.parent.mkdir()
        autre.write_text(FAUX_INTERP)
        autre.chmod(0o755)
        (self.etat / "interp_apres").write_text(str(autre) + "\n")
        # sous Linux le lanceur lit RUN_ALL_PYTHON_IMAGE, pas « uv python find » : un lien, d'abord vers l'interpréteur refusé, que la fausse installation repointe
        lien = self.etat / "lien_image"
        lien.symlink_to(self.interp)
        resultat = self.lancer_prerequis(RUN_ALL_RACINES_REFUSEES=self.refusee, RUN_ALL_PYTHON_IMAGE=str(lien))
        lignes = resultat.stdout.splitlines()
        self.assertIn(P + f"python absent (interpréteur refusé : {self.CAUSE}) : reconstruction : uv python install", lignes, resultat.stdout)
        self.assertTrue(self.marque("marque_uv_python_install"))
        self.assertTrue(any(re.fullmatch(re.escape(P) + r"python reconstruit en \d+ s", l) for l in lignes), resultat.stdout)
        self.assertNotEqual(resultat.returncode, 7, resultat.stdout)

    def test_interpreteur_toujours_refuse_apres_reconstruction_nomme_la_cause(self):
        resultat = self.lancer_prerequis(RUN_ALL_RACINES_REFUSEES=self.refusee)
        self.assertIn(P + f"python absent (interpréteur refusé : {self.CAUSE}) : reconstruction : uv python install", resultat.stdout.splitlines(), resultat.stdout)
        self.verifier_echec(resultat, P + "python non reconstruit",
                            exact=P + f"python non reconstruit : toujours absent après reconstruction (interpréteur refusé : {self.CAUSE})")
        self.assertEqual(self.appels("npm.log"), [], "aucune commande npm")

    def test_sans_fournir_mothra_python_l_interpreteur_n_est_pas_controle(self):
        # même condition d'activation que l'appel de fournir_mothra_python plus loin : racine injectée sans RUN_ALL_FOURNIR_MOTHRA_PYTHON, rien n'est refusé
        resultat = self.lancer_prerequis(RUN_ALL_RACINES_REFUSEES=self.refusee, RUN_ALL_FOURNIR_MOTHRA_PYTHON="")
        self.assertNotIn("interpréteur refusé", resultat.stdout)
        self.assertFalse(self.marque("marque_uv_python_install"))
        self.assertNotEqual(resultat.returncode, 7, resultat.stdout)


class Node(Prerequis):
    def test_node_absent_reconstruit(self):
        self.installer_modules("identique")
        self.ecrire("tools/select_suites.py", selecteur(("secret_scan", "identifiants_personnels", "alpha", "mothra")))
        self.valider("sélecteur : la suite npm est exigée")
        resultat = self.lancer_prerequis(FAUX_NODE_VERSION=AUTRE_NODE)
        lignes = resultat.stdout.splitlines()
        self.assertIn(P + f"node absent (Node {AUTRE_NODE} au lieu de {VERSION_NODE}, fixé par {DOSSIER}/.node-version) : reconstruction : fnm install {VERSION_NODE}", lignes, resultat.stdout)
        self.assertTrue(any(re.fullmatch(re.escape(P) + r"node reconstruit en \d+ s", l) for l in lignes), resultat.stdout)
        self.assertIn(f"fnm install {VERSION_NODE}", self.appels("appels_fnm.log"))
        self.assertEqual([l for l in self.appels("appels_fnm.log") if l.startswith(("fnm default", "fnm alias"))], [], "l'alias par défaut de fnm n'est jamais changé")
        self.assertNotEqual(resultat.returncode, 7, resultat.stdout)
        vus = [l for l in self.appels("npm.log") if l.startswith("node=")]
        self.assertTrue(vus and set(vus) == {f"node=v{VERSION_NODE}"}, f"la suite npm voit la version attendue en tête du PATH : {vus}")

    def test_fnm_introuvable(self):
        self.installer_modules("identique")
        (self.base / "bin" / "fnm").unlink()
        resultat = self.lancer_prerequis(FAUX_NODE_VERSION=AUTRE_NODE)
        self.verifier_echec(resultat, P + "node non reconstruit", exact=P + "node non reconstruit : fnm introuvable")
        self.assertEqual(self.appels("npm.log"), [], "npm jamais appelé")


class NodeModules(Prerequis):
    """Échec rapide qui nomme la cause ; les cas « reconstruit » et « npm ci en échec » sont dans test_avant_poussee_npm_ci.py."""

    def test_node_modules_absent_conditions_de_npm_ci_non_remplies(self):
        # origin/main ne contient pas le verrou de la branche : verifier refuse, la cause est nommée, npm n'est jamais appelé
        self.installer_modules("absent")
        resultat = self.lancer_prerequis()
        self.verifier_echec(resultat, P + "node_modules non reconstruit")
        ligne = [l for l in resultat.stdout.splitlines() if l.startswith(P + "node_modules non reconstruit")][0]
        self.assertTrue(ligne.startswith(P + "node_modules non reconstruit : conditions de npm ci non remplies : package-lock.json différent de origin/main : "), ligne)
        self.assertTrue(ligne.endswith(f"{DOSSIER}/package-lock.json"), ligne)
        self.assertEqual(self.appels("npm.log"), [], "npm jamais appelé")
        self.assertFalse(self.marque("marque_npm_ci"))

    def test_verification_qui_meurt_sans_rien_ecrire_echoue_ferme(self):
        # revue d'Argus B2 : un processus de vérification sorti en 1 sans sortie ne vaut jamais « conditions remplies »
        self.installer_modules("absent")
        (self.etat / "verif_code").write_text("1")
        resultat = self.lancer_prerequis()
        self.verifier_echec(resultat, P + "node_modules non reconstruit",
                            exact=P + "node_modules non reconstruit : conditions de npm ci non remplies : vérification impossible")
        self.assertEqual(self.appels("npm.log"), [], "aucun appel à npm")
        self.assertFalse(self.marque("marque_npm_ci"))

    def test_verification_qui_sort_en_zero_sans_rien_ecrire_echoue_ferme(self):
        self.installer_modules("absent")
        (self.etat / "verif_code").write_text("0")
        resultat = self.lancer_prerequis()
        self.verifier_echec(resultat, P + "node_modules non reconstruit",
                            exact=P + "node_modules non reconstruit : conditions de npm ci non remplies : vérification impossible")
        self.assertEqual(self.appels("npm.log"), [], "aucun appel à npm")

    def test_ordre_python_node_node_modules(self):
        # design D1 : node reconstruit avant l'échec de node_modules
        self.installer_modules("absent")
        resultat = self.lancer_prerequis(FAUX_NODE_VERSION=AUTRE_NODE)
        lignes = resultat.stdout.splitlines()
        i_node = [i for i, l in enumerate(lignes) if l.startswith(P + "node reconstruit")]
        i_modules = [i for i, l in enumerate(lignes) if l.startswith(P + "node_modules non reconstruit")]
        self.assertTrue(i_node and i_modules and i_node[0] < i_modules[0], resultat.stdout)
        self.assertEqual(resultat.returncode, 7)


class Image(Prerequis):
    def setUp(self):
        super().setUp()
        self.toucher_masquage()
        self.installer_modules("identique")

    def test_image_absente_reconstruite(self):
        (self.etat / "image_code").write_text("5")
        resultat = self.lancer_prerequis()
        lignes = resultat.stdout.splitlines()
        motif = re.escape(P) + r"image absent \(image de la clé [0-9a-f]{12} absente pour l'arbre " + self.arbre()[:12] + r"\) : reconstruction : bash tools/ci_local\.sh build"
        self.assertTrue(any(re.fullmatch(motif, l) for l in lignes), resultat.stdout)
        self.assertTrue(any(re.fullmatch(re.escape(P) + r"image reconstruit en \d+ s", l) for l in lignes), resultat.stdout)
        self.assertTrue(self.marque("marque_build"))
        self.assertNotEqual(resultat.returncode, 7, resultat.stdout)
        self.assertTrue({"secret_scan", "identifiants_personnels"} <= self.suites_lancees(), resultat.stdout)

    def test_docker_ne_repond_pas(self):
        (self.etat / "image_code").write_text("3")
        resultat = self.lancer_prerequis()
        self.verifier_echec(resultat, P + "image non reconstruit", exact=P + "image non reconstruit : Docker ne répond pas")
        self.assertFalse(self.marque("marque_build"), "build jamais appelé")


class CausesDesCodes(Prerequis):
    """Revue d'Argus B6 (design D5, D7) : codes 8 et 9 de tools/ci_local.sh nommés ; le délai n'est dit que par le marqueur du relais, jamais par un code 124 de la commande."""
    CAUSES = {8: "place libre insuffisante dans la machine Colima", 9: "aucun profil Colima"}

    def setUp(self):
        super().setUp()
        self.toucher_masquage()
        self.installer_modules("identique")

    def test_build_codes_8_et_9_nommes(self):
        for code, cause in self.CAUSES.items():
            with self.subTest(code=code):
                self.nettoyer_etat()
                (self.etat / "image_code").write_text("5")
                (self.etat / "build_code").write_text(str(code))
                resultat = self.lancer_prerequis()
                self.verifier_echec(resultat, P + "image non reconstruit",
                                    exact=P + f"image non reconstruit : bash tools/ci_local.sh build en échec (code {code} : {cause})",
                                    sortie_commande=("build : sortie simulee",))

    def test_cle_codes_8_et_9_nommes(self):
        for code, cause in self.CAUSES.items():
            with self.subTest(code=code):
                self.nettoyer_etat()
                (self.etat / "image_code").write_text(str(code))
                resultat = self.lancer_prerequis()
                self.verifier_echec(resultat, P + "image non reconstruit",
                                    exact=P + f"image non reconstruit : bash tools/ci_local.sh cle en échec (code {code} : {cause})")
                self.assertFalse(self.marque("marque_build"), "build jamais appelé")

    def test_code_124_rendu_par_la_commande_n_est_pas_un_delai(self):
        (self.etat / "image_code").write_text("5")
        (self.etat / "build_code").write_text("124")
        resultat = self.lancer_prerequis()
        self.verifier_echec(resultat, P + "image non reconstruit", exact=P + "image non reconstruit : bash tools/ci_local.sh build en échec (code 124)")
        self.assertNotIn("délai dépassé", resultat.stdout)

    def test_cle_124_rendu_par_la_commande_n_est_pas_un_delai(self):
        (self.etat / "image_code").write_text("124")
        resultat = self.lancer_prerequis()
        self.verifier_echec(resultat, P + "image non reconstruit", exact=P + "image non reconstruit : bash tools/ci_local.sh cle en échec (code 124)")
        self.assertNotIn("délai dépassé", resultat.stdout)

    def test_python_124_rendu_par_la_commande_n_est_pas_un_delai(self):
        self.etat_python(False)
        (self.etat / "python_echec").write_text("124")
        resultat = self.lancer_prerequis()
        self.verifier_echec(resultat, P + "python non reconstruit", exact=P + "python non reconstruit : uv python install en échec (code 124)")
        self.assertNotIn("délai dépassé", resultat.stdout)

    def test_delai_reel_du_build_dit_delai_depasse(self):
        (self.etat / "image_code").write_text("5")
        (self.etat / "build_dort").write_text("")
        debut = time.monotonic()
        resultat = self.lancer_prerequis(RUN_ALL_DELAI_PREREQUIS="2")
        self.assertLess(time.monotonic() - debut, 10, "arrêt en moins de 10 secondes")
        self.verifier_echec(resultat, P + "image non reconstruit", exact=P + "image non reconstruit : délai dépassé (2 s)")

    def nettoyer_etat(self):
        for p in self.etat.iterdir():
            p.unlink()
        self.etat_python(True)


class ArretImmediat(Prerequis):
    def test_reconstruction_au_dela_de_sa_borne(self):
        self.installer_modules("identique")
        self.etat_python(False)
        (self.etat / "python_dort").write_text("")
        debut = time.monotonic()
        resultat = self.lancer_prerequis(RUN_ALL_DELAI_PREREQUIS="2")
        self.assertLess(time.monotonic() - debut, 10, "arrêt en moins de 10 secondes")
        self.verifier_echec(resultat, P + "python non reconstruit", exact=P + "python non reconstruit : délai dépassé (2 s)")
        for nom in ("pid_sleep", "pid_stub"):
            pid = int((self.etat / nom).read_text())
            for _ in range(20):
                try:
                    os.kill(pid, 0)
                except ProcessLookupError:
                    break
                time.sleep(0.1)
            else:
                self.fail(f"processus de la doublure encore vivant : {nom}")

    def test_aucun_releve_apres_un_echec(self):
        self.installer_modules("identique")
        self.etat_python(False)
        (self.etat / "python_echec").write_text("1")
        resultat = self.lancer_prerequis()
        self.assertEqual(resultat.returncode, 7, resultat.stdout)
        self.verifier_rien_n_a_tourne()


class Journal(Prerequis):
    def test_lignes_du_journal_d_un_lancement(self):
        # python présent, node reconstruit, node_modules en échec (conditions de npm ci non remplies)
        self.installer_modules("absent")
        resultat = self.lancer_prerequis(FAUX_NODE_VERSION=AUTRE_NODE)
        self.assertEqual(resultat.returncode, 7, resultat.stdout)
        lignes = self.journal_prerequis()
        self.assertEqual(len(lignes), 3, lignes)
        champs = [l.split("\t") for l in lignes]
        for c in champs:
            self.assertEqual(len(c), 4, c)
            self.assertRegex(c[0], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d")
            self.assertRegex(c[3], r"^\d+$")
        self.assertEqual(len({c[0] for c in champs}), 1, "le même instant de départ")
        self.assertEqual([(c[1], c[2]) for c in champs], [("python", "present"), ("node", "reconstruit"), ("node_modules", "echec")])
        for ligne in lignes:
            self.assertNotIn("/", ligne)
            self.assertNotIn("feat", ligne)

    def test_journal_non_inscriptible(self):
        self.installer_modules("identique")
        self.donnees.mkdir(parents=True, exist_ok=True)
        (self.donnees / "journal").write_text("un fichier à la place du dossier")
        resultat = self.lancer_prerequis()
        self.assertIn("run_all : journal des prérequis non écrit (écriture impossible)", resultat.stdout.splitlines(), resultat.stdout)
        self.assertIn(P + "présents : python, node, node_modules", resultat.stdout.splitlines(), resultat.stdout)
        self.assertNotEqual(resultat.returncode, 7, resultat.stdout)
        self.assertTrue({"secret_scan", "identifiants_personnels"} <= self.suites_lancees(), "le lancement va au bout : " + resultat.stdout)


if __name__ == "__main__":
    import unittest
    unittest.main()
