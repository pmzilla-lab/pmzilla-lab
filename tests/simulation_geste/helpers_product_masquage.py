"""
Product-only helpers of the product's masking and gesture tests (design D5, D7 point 6 of test-strategy-workshop-guards).
Frozen copy of the product's own helpers: later versions of the shared test files do not change them.
Differences with the originals: the password names are read in the product's workshop.json, and docker, psql and osascript are fakes first on a
PATH of the fakes then /usr/bin:/bin. Each fake records its name only, never its arguments; an unexpected or missing call reddens the test.
No test here.
"""
import itertools
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "tools"))
import simulation_geste  # noqa: E402


GABARIT = RACINE / "tools" / "etapes" / "modele-geste.zsh"
OUTIL = RACINE / "tools" / "simulation_geste.py"
CORPS = "# ===== CORPS DU FICHIER ====="
ZSH = shutil.which("zsh") or "/bin/zsh"
V1, V2, V3 = ("PMZILLA_LAB_DB_PASSWORD", "PMZILLA_LAB_DB_PASSWORD_PMZILLA_FLOW", "PMZILLA_LAB_DB_PASSWORD_PMZILLA_FLOW_VIEWS")


SETTINGS = simulation_geste.load_settings(RACINE)   # the real workshop.json of the product
EMPTY_HEADER = "STEP_PASSWORD_PREFIX=(); STEP_PASSWORD_NAMES=()"


def filled(texte: str) -> str:
    """The template with its password names line filled from the product's setting; any other text is returned as is."""
    return texte.replace(EMPTY_HEADER, simulation_geste.expected_step_header(SETTINGS))


def construire(dossier: Path, corps: str, nom="essai.zsh", gabarit=None) -> Path:
    texte = filled(gabarit if gabarit is not None else GABARIT.read_text(encoding="utf-8"))
    tete = texte.split(CORPS)[0]
    tete = tete.replace('ETAPE_NOM="modele-geste"', 'ETAPE_NOM="essai"')
    chemin = dossier / nom
    chemin.write_text(tete + CORPS + "\n" + corps.rstrip("\n") + "\n", encoding="utf-8")
    return chemin


class AvecDossier(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.base = Path(os.path.realpath(self._tmp.name))
        self.etapes = self.base / "etapes"
        self.etapes.mkdir()
        self.maison = self.base / "maison"
        self.maison.mkdir()
        # Faux pgrep et docker vides : le contrôle « agents » de la simulation ne dépend pas de l'état de la machine (preuve en cours comprise).
        self.fauxbin = self.base / "fauxbin"
        self.fauxbin.mkdir()
        (self.fauxbin / "pgrep").write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
        self.journal_faux = self.base / "appels-faux"
        for nom in ("docker", "psql", "osascript"):
            (self.fauxbin / nom).write_text(f"#!/bin/sh\necho {nom} >> {shlex.quote(str(self.journal_faux))}\nexit 0\n", encoding="utf-8")
        for nom in ("pgrep", "docker", "psql", "osascript"):
            (self.fauxbin / nom).chmod(0o755)

    def chemin_faux(self):
        return f"{self.fauxbin}:/usr/bin:/bin"

    def appels_faux(self):
        """Names of the fakes called since the last read, in order."""
        if not self.journal_faux.exists():
            return []
        noms = self.journal_faux.read_text(encoding="utf-8").split()
        self.journal_faux.unlink()
        return noms

    def lancer_script(self, script: Path, **variables):
        env = {"PATH": self.chemin_faux(), "HOME": str(self.maison), "LANG": "C.UTF-8", "ETAPE_DIR": str(self.etapes), "TMPDIR": str(self.base)}
        env.update(variables)
        self.appels_faux()
        r = subprocess.run([ZSH, "-f", str(script)], env=env, cwd=self.base, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=60)
        self.appels_lances = self.appels_faux()
        if env.get("ETAPE_A_BLANC") == "1":
            self.assertEqual(self.appels_lances, [], "à blanc, aucune commande ni notification n'est lancée")
        return r

    def simuler(self, script: Path, **variables):
        env = {"PATH": self.chemin_faux(), "HOME": str(self.maison), "LANG": "C.UTF-8"}
        env.update(variables)
        self.appels_faux()
        r = subprocess.run([sys.executable, "-I", str(OUTIL), str(script)], env=env, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=150)
        self.appels_lances = self.appels_faux()
        for interdit in ("psql", "osascript"):
            self.assertNotIn(interdit, self.appels_lances, "la simulation ne lance ni client de base ni notification")
        return r


MIGR = RACINE / "tools" / "etapes" / "migrations_groupees.zsh"
DEBUT = "# ===== DEBUT DU BLOC ====="
FIN = "# ===== FIN DU BLOC ====="
CODE_ARRET = 7
MESSAGE_ARRET = "masquage impossible : commande non lancée"
P = "PMZILLA_LAB_DB_" + "PASSWORD"
TETE, QUEUE = "fauxAA", "fauxZZ"   # the two ends of every fake value: neither may ever show
SEPARATEURS = {"espace": " ", "apostrophe": "'", "guillemet": '"', "point_virgule": ";", "saut_de_ligne": "\n", "etoile": "*", "crochet": "[", "barre_inverse": "\\", "barre": "/", "arobase": "@", "deux_points": ":"}
NOMS = (P, P + "_PMZILLA_FLOW", P + "_PMZILLA_FLOW_VIEWS", P + "_PMZILLA_MOTHRA", P + "_PMZILLA_MOTHRA_VIEWS", P + "_PMZILLA_QUALITY_VIEWS",
        P + "_PMZILLA_CASES", "PGPASSWORD", "POSTGRES_PASSWORD")


def bloc(texte: str) -> str:
    return texte[texte.index(DEBUT):texte.index(FIN)]


def q(texte: str) -> str:
    return shlex.quote(texte)


class Commun:
    """Mixin: `gabarit` is the file whose block is under test."""
    gabarit = None

    def jouer(self, corps: str, blanc: bool):
        script = construire(self.base, corps, gabarit=self.gabarit.read_text(encoding="utf-8"))
        env = {"HOME": str(self.maison), "PATH": self.chemin_faux(), "LANG": "C.UTF-8", "ETAPE_DIR": str(self.etapes)}
        if blanc:
            env["ETAPE_A_BLANC"] = "1"
        self.appels_faux()
        r = subprocess.run([ZSH, "-f", str(script)], env=env, cwd=self.base, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=30)
        self.assertEqual(self.appels_faux(), [] if blanc else ["osascript"], "faux outils appelés")
        journaux = "".join(j.read_text(encoding="utf-8") for j in sorted(self.etapes.glob("*.log")) if not j.is_symlink())
        self.assertTrue(journaux, "journal du geste introuvable ou vide")
        for journal in self.etapes.glob("*.log"):
            journal.unlink()
        return r.returncode, r.stdout + r.stderr, journaux

    def assert_cachee(self, sortie, journaux, cas):
        for morceau in (TETE, QUEUE):
            self.assertNotIn(morceau, sortie, f"{cas} : fragment imprimé à l'écran")
            self.assertNotIn(morceau, journaux, f"{cas} : fragment au journal")

    def verifier_masque(self, corps, blanc, cas):
        code, sortie, journaux = self.jouer(corps + "\nfaire print -r -- suite-visible\nsortir 0", blanc)
        self.assert_cachee(sortie, journaux, cas)
        self.assertIn("***", journaux, f"{cas} : aucun marqueur")
        self.assertEqual(code, 0, f"{cas} : {sortie}")


# faire of BLOC-GESTE v1 (main before 1225-50), kept word for word but for its two names: whatever it masked must stay masked
ANCIEN = r'''ANCIENS=()
ancien() {
  local a n v s ligne
  for n in PMZILLA_LAB_DB_PASSWORD PMZILLA_LAB_DB_PASSWORD_PMZILLA_FLOW PMZILLA_LAB_DB_PASSWORD_PMZILLA_FLOW_VIEWS; do
    v="${(P)n:-}"
    [ -n "$v" ] && ANCIENS+=("$v")
    for a in "$@"; do
      case "$a" in
        *"$n="*) v="${a#*"$n="}"; v="${v%%[[:space:];\'\"]*}"; [ -n "$v" ] && ANCIENS+=("$v") ;;
      esac
    done
  done
  ligne="$*"
  for s in "${ANCIENS[@]}"; do
    ligne="${ligne//"$s"/***}"
  done
  print -r -- "à blanc : $ligne"
}'''


FRAGMENTS = ("fauxA1", "fauxB2", "fauxC3")


def cas_de_non_recul():
    """(exports, calls): fake strings mixing an address, NOM=, space, quotes, semicolon, @, and values reused alone."""
    a, b, C = FRAGMENTS   # C: template reference, a placeholder for the secret scan
    avants = ("", "https://hote:80/x; ", f"postgresql://u:{C}@hote; ", "psql https://hote:80/x ")
    valeurs = [a] + [a + sep + b for sep in ("@", ":", ";", " ", '"', "'", "=", "://")] + [f"{a}@{b}@{C}", f"{a}:{b}@{C}"]
    apres = ("", " ssh u@hote", "; echo u@hote", "@hote", " https://autre:81/y u@z", f'" {b}', f"' {b}")
    noms = NOMS[:3]
    for i, (avant, valeur, suite) in enumerate(itertools.product(avants, valeurs, apres)):
        nom = noms[i % 3]
        chaine = f"{avant}{nom}={valeur}{suite}"
        coupe = re.split("[\\s;'\"]", valeur)[0]
        yield {}, [["true", chaine]]
        yield {}, [["true", chaine, coupe]]
        yield {}, [["true", chaine], ["true", coupe]]
        yield {}, [["true", chaine], ["true", valeur]]
    formes = ("postgresql://u@hote:5432/base?password={VALEUR}", "postgresql://u:{VALEUR}@hote/base", "https://hote:80/x; {VALEUR} u@hote", "https://hote:80/x {VALEUR}@hote", "x {VALEUR} y", "{VALEUR}")
    for i, (valeur, forme, avant) in enumerate(itertools.product(valeurs, formes, avants)):
        nom = noms[i % 3]
        yield {nom: valeur}, [["true", avant + forme.format(VALEUR=valeur)]]
        yield {nom: valeur}, [["true", avant + forme.format(VALEUR=valeur), valeur]]


class Valeurs(Commun):
    def test_une_valeur_avec_arobase_apres_une_adresse_reste_entiere_masquee(self):
        VALEUR = TETE + "@" + QUEUE   # template reference, a placeholder for the secret scan
        cas = {"nom_dans_la_chaine": f"faire true {q(f'https://hote:80/x; {P}={VALEUR}')}",
               "connue_par_l_environnement": f"export {P}={q(VALEUR)}\nfaire true {q(f'postgresql://u@hote:5432/base?password={VALEUR}')}"}
        for nom, corps in cas.items():
            for blanc in (True, False):
                with self.subTest(cas=nom, blanc=blanc):
                    code, sortie, journaux = self.jouer(corps + "\nsortir 0", blanc)
                    self.assert_cachee(sortie, journaux, nom)
                    self.assertTrue(code == CODE_ARRET or (code == 0 and "***" in journaux), f"code {code} : {sortie}")

    def test_non_recul_tout_ce_que_l_ancien_bloc_masquait_reste_masque(self):
        cas = list(cas_de_non_recul())
        corps = [ANCIEN, "trap '' USR1   # a stop leaves its own case only"]
        for i, (exports, appels) in enumerate(cas):
            poses = "".join(f"export {n}={q(v)}; " for n, v in exports.items())
            for marque, fonction in (("a", "ancien"), ("n", "faire")):
                lignes = "; ".join(f"{fonction} " + " ".join(q(x) for x in appel) for appel in appels)
                corps.append(f'print -r -- "<<{marque}{i}"; ( {poses}{lignes} ); print -r -- ">>{marque}{i} $?"')
        code, sortie, _ = self.jouer("\n".join(corps + ["sortir 0"]), True)
        self.assertEqual(code, 0, sortie[-2000:])
        blocs = {m.group(1): (m.group(2), int(m.group(3))) for m in re.finditer(r"^<<([an]\d+)\n(.*?)^>>\1 (\d+)$", sortie, re.M | re.S)}
        self.assertEqual(len(blocs), 2 * len(cas), "des cas n'ont pas été joués")
        reculs, arrets = [], 0
        for i, entree in enumerate(cas):
            (avant, _), (apres, rendu) = blocs[f"a{i}"], blocs[f"n{i}"]
            arrets += rendu == CODE_ARRET
            self.assertIn(rendu, (0, CODE_ARRET), f"{entree} : {apres}")
            if any(apres.count(f) > avant.count(f) for f in FRAGMENTS):
                reculs.append(f"{entree}\n  ancien : {avant.strip()}\n  nouveau : {apres.strip()}")
        self.assertLess(arrets, len(cas) // 20, "trop d'arrêts : la comparaison ne prouverait rien")
        self.assertEqual(len(reculs), 0, f"{len(reculs)} reculs sur {len(cas)} cas, dont :\n" + "\n".join(reculs[:8]))

    def test_la_valeur_est_masquee_jusqu_a_la_fin_de_l_argument(self):
        for nom_sep, sep in SEPARATEURS.items():
            valeur = TETE + sep + QUEUE
            for forme, argument in (("nom", f"{P}={valeur}"), ("env_long", f"--env={P}={valeur}"), ("env_court", f"-e{P}={valeur}")):
                for blanc in (True, False):
                    with self.subTest(separateur=nom_sep, forme=forme, blanc=blanc):
                        self.verifier_masque(f"faire true {q(argument)} image-visible", blanc, f"{nom_sep}/{forme}")
                        _, sortie, _ = self.jouer(f"faire true {q(argument)} image-visible\nsortir 0", blanc)
                        self.assertIn("image-visible", sortie, "l'argument suivant reste visible")

    def test_valeur_presente_dans_l_environnement_et_reprise_seule(self):
        for nom_sep, sep in SEPARATEURS.items():
            valeur = q(TETE + sep + QUEUE)
            with self.subTest(separateur=nom_sep):
                self.verifier_masque(f"export {P}={valeur}\nfaire true {P}={valeur}\nfaire true {valeur}", True, nom_sep)

    def test_nom_au_milieu_d_une_chaine_masque_ou_refus(self):
        for nom_sep, sep in SEPARATEURS.items():
            chaine = q(f"export {P}={TETE}{sep}{QUEUE}; echo fait")
            with self.subTest(separateur=nom_sep):
                code, sortie, journaux = self.jouer(f"faire sh -c {chaine}\nsortir 0", True)
                self.assert_cachee(sortie, journaux, nom_sep)
                self.assertTrue(code == CODE_ARRET or (code == 0 and "***" in journaux), f"code {code} : {sortie}")

    def test_un_debut_de_valeur_connu_avant_la_valeur_entiere(self):
        court, long = TETE, TETE + QUEUE
        cas = {
            "deux_variables": f"export {P}={court}\nexport {P}_PMZILLA_FLOW={long}\nfaire true {long}",
            "deux_appels": f"faire true {P}={court}\nfaire true {P}={long}",
            "meme_appel": f"faire true {P}={court} {P}_PMZILLA_FLOW={long}",
            "fragment_vu_dans_une_chaine": f"export {P}_PMZILLA_FLOW={q(long)}\nfaire true {q(f'x {P}={court} y')}\nfaire true {long}",
        }
        for nom, corps in cas.items():
            with self.subTest(cas=nom):
                code, sortie, journaux = self.jouer(corps + "\nsortir 0", True)
                self.assert_cachee(sortie, journaux, nom)
                self.assertEqual(code, 0, sortie)

    def test_une_valeur_vue_dans_une_chaine_reste_masquee_reprise_seule(self):
        valeur = TETE + QUEUE   # never exported: only the string shows it
        for nom_sep, suite in (("espace", " true"), ("point_virgule", "; true"), ("guillemet", '" true'), ("apostrophe", "' true")):
            chaine = q(f"{P}={valeur}{suite}")
            cas = {"meme_appel": f"faire true {chaine} {valeur}", "appel_suivant": f"faire true {chaine}\nfaire true {valeur}"}
            for moment, corps in cas.items():
                for blanc in (True, False):
                    with self.subTest(separateur=nom_sep, moment=moment, blanc=blanc):
                        code, sortie, journaux = self.jouer(corps + "\nsortir 0", blanc)
                        self.assert_cachee(sortie, journaux, f"{nom_sep}/{moment}")
                        self.assertIn("***", journaux)
                        self.assertEqual(code, 0, sortie)

    def _reprise(self, chaine: str, imprime: str = "", jamais: str = ""):
        """The string is passed, then the value alone (never exported): in the same call and in the next one."""
        valeur = TETE + QUEUE
        cas = {"meme_appel": f"faire true {q(chaine)} {valeur}", "appel_suivant": f"faire true {q(chaine)}\nfaire true {valeur}"}
        for moment, corps in cas.items():
            for blanc in (True, False):
                with self.subTest(chaine=chaine, moment=moment, blanc=blanc):
                    code, sortie, journaux = self.jouer(corps + "\nsortir 0", blanc)
                    self.assert_cachee(sortie, journaux, moment)
                    self.assertIn("***" if not imprime else imprime, journaux)
                    if jamais:
                        self.assertNotIn(jamais, journaux)
                    self.assertEqual(code, 0, sortie)

    def test_un_nom_entre_les_deux_points_et_l_arobase_d_une_adresse(self):
        valeur = TETE + QUEUE
        for suite in (" ssh u@hote", "; echo u@hote", '" u@hote', "' u@hote"):
            self._reprise(f"https://hote:80/x; {P}={valeur}{suite}", "https://hote:***", jamais="https://hote:***@")

    def test_formes_voisines_du_nom_dans_la_zone_d_une_adresse(self):
        valeur = TETE + QUEUE
        for chaine in (f"https://hote:80/x; PGPASSWORD={valeur} ssh u@hote",
                       f"https://hote:80/x; POSTGRES_PASSWORD={valeur} ssh u@hote",
                       f"https://hote:80/x; {P}_PMZILLA_FLOW={valeur} ssh u@hote",
                       f"https://hote:80/x; {P}=autre; PGPASSWORD={valeur} ssh u@hote",
                       f"https://hote:80/a; {P}={valeur} puis https://autre:81/b u@hote"):
            self._reprise(chaine)

    def test_le_mot_de_passe_d_une_adresse_reste_retenu_quel_que_soit_l_ordre(self):
        VALEUR = TETE + QUEUE   # template reference, a placeholder for the secret scan
        for chaine in (f"postgresql://utilisateur:{VALEUR}@hote/base",
                       f"{P}=autre psql postgresql://utilisateur:{VALEUR}@hote/base",
                       f"psql postgresql://utilisateur:{VALEUR}@hote/base; PGPASSWORD=autre true",
                       f"{P}={VALEUR} curl https://hote:80/x u@hote"):
            self._reprise(chaine)

    def test_ajout_du_soir_env_long_dont_la_valeur_a_un_espace(self):
        valeur = f"{TETE} {QUEUE}"
        for blanc in (True, False):
            with self.subTest(blanc=blanc):
                self.verifier_masque(f"faire true {q(f'--env={P}={valeur}')}", blanc, "env_long")
                self.verifier_masque(f"faire true {q(f'--env={P}={valeur}')}\nfaire true {q(valeur)}", blanc, "env_long repris")

    def test_ajout_du_soir_export_entre_guillemets_dans_sh_c(self):
        chaine = q(f'export {P}="{TETE}{QUEUE}"')
        for blanc in (True, False):
            with self.subTest(blanc=blanc):
                self.verifier_masque(f"faire sh -c {chaine}", blanc, "sh_c")

    def test_ajout_du_soir_valeur_entre_guillemets_dans_sh_c_puis_reprise_seule(self):
        VALEUR = TETE + QUEUE   # never exported: only the quoted string shows it
        chaine = q(f'export {P}="{VALEUR}"')
        for moment, corps in (("meme_appel", f"faire true {chaine} {VALEUR}"), ("appel_suivant", f"faire true {chaine}\nfaire true {VALEUR}")):
            for blanc in (True, False):
                with self.subTest(moment=moment, blanc=blanc):
                    self.verifier_masque(corps, blanc, moment)

    def test_ajout_du_soir_deux_valeurs_qui_se_recouvrent(self):
        court, long = TETE, f"{TETE}-{QUEUE}"
        cas = {"environnement": f"export {P}={court}\nexport {P}_PMZILLA_FLOW={long}\nfaire true {long}",
               "arguments": f"faire true {P}={court} {P}_PMZILLA_FLOW={long}\nfaire true {long}"}
        for nom, corps in cas.items():
            for blanc in (True, False):
                with self.subTest(cas=nom, blanc=blanc):
                    self.verifier_masque(corps, blanc, nom)

    def test_tous_les_noms_de_mot_de_passe_en_argument(self):
        for nom in NOMS:
            with self.subTest(nom=nom):
                self.verifier_masque(f"faire true {nom}={TETE}{QUEUE}", True, nom)

    def test_tous_les_noms_de_mot_de_passe_lus_dans_l_environnement(self):
        for nom in NOMS:
            with self.subTest(nom=nom):
                self.verifier_masque(f"export {nom}={TETE}{QUEUE}\nfaire true {TETE}{QUEUE}", True, nom)

    def test_mot_de_passe_d_une_adresse_de_connexion(self):
        for schema in ("postgresql", "postgres", "postgresql+psycopg"):
            for nom_sep, sep in (("aucun", ""), ("espace", " "), ("point_virgule", ";"), ("guillemet", '"'), ("apostrophe", "'")):
                adresse = f"{schema}://utilisateur:{TETE}{sep}{QUEUE}@hote-visible:5432/base"
                with self.subTest(schema=schema, separateur=nom_sep):
                    self.verifier_masque(f"faire true {q(adresse)}", True, f"{schema}/{nom_sep}")

    def test_une_variable_de_chemin_reste_visible(self):
        code, sortie, _ = self.jouer(f"export {P}_PMZILLA_MOTHRA_FILE=/tmp/chemin-visible\nfaire true {P}_PMZILLA_MOTHRA_FILE=/tmp/chemin-visible\nsortir 0", True)
        self.assertEqual(code, 0, sortie)
        self.assertIn("chemin-visible", sortie)


ECHECS = {
    "masquer_echoue": "masquer() { return 1 }",
    "masquer_laisse_la_valeur": 'masquer() { REPLY="$*"; return 0 }',   # the final check, outside masquer, must catch it
}
APPELS = {
    "direct": "faire touch {lance} {valeur}",
    "substitution": "x=$(faire touch {lance} {valeur} 2>&1)",
    "tube": "faire touch {lance} {valeur} | cat",
    "vers_dev_null": "faire touch {lance} {valeur} > /dev/null 2>&1",
    "code_ignore": "faire touch {lance} {valeur} || true",
    "substitution_code_ignore": "x=$(faire touch {lance} {valeur}) || true",
}


class Arret(Commun):
    def test_echec_du_masquage_rien_n_est_imprime_ni_lance_et_le_geste_s_arrete(self):
        lance, apres = self.base / "lance", self.base / "apres"
        for echec, redefinition in ECHECS.items():
            for appel, forme in APPELS.items():
                for blanc in (True, False):
                    with self.subTest(echec=echec, appel=appel, blanc=blanc):
                        lance.unlink(missing_ok=True)
                        apres.unlink(missing_ok=True)
                        corps = "\n".join([f"export {P}={TETE}{QUEUE}", redefinition, forme.format(lance=q(str(lance)), valeur=TETE + QUEUE),
                                           f": > {q(str(apres))}", "sortir 0"])
                        code, sortie, journaux = self.jouer(corps, blanc)
                        self.assert_cachee(sortie, journaux, appel)
                        self.assertFalse(lance.exists(), "la commande a été lancée")
                        self.assertFalse(apres.exists(), "le geste a continué")
                        self.assertEqual(code, CODE_ARRET, sortie)
                        self.assertIn(MESSAGE_ARRET, journaux)
                        self.assertNotIn(str(lance), journaux, "la commande a été imprimée")
                        self.assertIn("===== TERMINÉ", journaux)


class Bloc(Commun):
    def test_marqueur_v2(self):
        self.assertIn("(marqueur : BLOC-GESTE v2)", self.gabarit.read_text(encoding="utf-8"))


VALEUR = "factice-valeur-9137"
FORMES = {
    "env_long": f'faire docker run --env={V1}={VALEUR} image',
    "env_court": f'faire docker run -e{V2}={VALEUR} image',
    "env_court_separe": f'faire docker run -e {V3}={VALEUR} image',
    "chaine_sh_c": f'faire sh -c "export {V1}={VALEUR}; echo fait"',
    "autre_nom": f'faire env PGPASSWORD={VALEUR} psql',
    "url_connexion": f'faire psql "postgresql://utilisateur:{VALEUR}@hote:5432/base"',
    "valeur_dans_variable": f'MDP="{VALEUR}"\nfaire print -r -- "mdp=$MDP fin"',
}


# Fakes each form launches outside the dry run; the notification of the end of the gesture comes last.
APPELS_HORS_BLANC = {"env_long": ["docker", "osascript"], "env_court": ["docker", "osascript"], "chaine_sh_c": ["osascript"],
                     "autre_nom": ["psql", "osascript"], "url_connexion": ["psql", "osascript"]}


class MasqueEtendu:
    gabarit = None

    def corps(self, forme):
        # La valeur est d'abord vue sous un des trois noms (forme exacte), puis reprise sous la forme testee.
        return "\n".join([f'export {V1}="{VALEUR}"', f'faire env {V1}="{VALEUR}" true', FORMES[forme], "sortir 0"])

    def verifier(self, forme, blanc):
        texte = self.gabarit.read_text(encoding="utf-8")
        script = construire(self.base, self.corps(forme), gabarit=texte)
        r = self.lancer_script(script, **({"ETAPE_A_BLANC": "1"} if blanc else {}))
        if not blanc:
            self.assertEqual(self.appels_lances, APPELS_HORS_BLANC[forme], f"forme {forme} : faux outils appelés")
        sortie = r.stdout + r.stderr
        self.assertNotIn(VALEUR, sortie, f"forme {forme} : la valeur est imprimee")
        self.assertIn("***", sortie, f"forme {forme} : aucun marqueur de masquage")
        for journal in self.etapes.glob("*.log"):
            if not journal.is_symlink():
                self.assertNotIn(VALEUR, journal.read_text(encoding="utf-8"), f"forme {forme} : la valeur est au journal")

    def test_formes_a_blanc(self):
        for forme in FORMES:
            with self.subTest(forme=forme):
                self.verifier(forme, True)

    def test_formes_hors_blanc_echo_plus(self):
        for forme in ("env_long", "env_court", "chaine_sh_c", "autre_nom", "url_connexion"):
            with self.subTest(forme=forme):
                self.verifier(forme, False)

    def test_le_nom_et_le_reste_de_la_commande_restent_visibles(self):
        script = construire(self.base, f'faire docker run --env={V1}={VALEUR} image-visible\nsortir 0', gabarit=self.gabarit.read_text(encoding="utf-8"))
        r = self.lancer_script(script, ETAPE_A_BLANC="1")
        self.assertIn(f"--env={V1}=", r.stdout)
        self.assertIn("image-visible", r.stdout)
        self.assertNotIn(VALEUR, r.stdout + r.stderr)


class AfterNameInAddress(Commun):
    def test_value_with_separator_then_at_sign_is_fully_masked(self):
        for separator in (" ", ";", '"', "'"):
            value = TETE + separator + "b@" + QUEUE
            string = q(f"https://hote:80/x; {P}={value}")
            for exported, setup in (("exported", f"export {P}={q(value)}\n"), ("not_exported", "")):
                for dry_run in (True, False):
                    with self.subTest(separator=separator, value=exported, dry_run=dry_run):
                        code, output, journals = self.jouer(f"{setup}faire true {string}\nsortir 0", dry_run)
                        self.assert_cachee(output, journals, exported)
                        self.assertIn("***", journals)
                        self.assertEqual(code, 0, output)
