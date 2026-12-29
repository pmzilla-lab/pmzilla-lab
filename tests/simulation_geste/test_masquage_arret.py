"""
red tests written before the fix of the gesture block (modele-geste.zsh). Fake values only.

Contract these tests fix for the block (the sources leave it open):
 - `masquer <arguments…>` puts the masked line in REPLY and returns non-zero when it cannot mask; `faire` calls it, then checks that no known value is left in REPLY;
 - on failure, the command is neither printed nor run, the whole gesture stops with code 7, and the fixed line « masquage impossible : commande non lancée » goes to the journal;
 - the block carries the marker « BLOC-GESTE v2 », and simulation_geste.py refuses (code 3, « hors gabarit ») a gesture whose block is not the template's.

    python3 -I -B -m unittest discover -s tests/simulation_geste -k test_simulation_geste. -k .Declarations. -k .Requetes. -k .ControleAgents. -k .ControleRevue. -k .ControleMotDePasse. -k .ControleRequete. -k .Planifier. -k .Conclure. -k .EchoMasque. -k .MasqueEtenduModele. -k .ValeursModele. -k .ArretModele. -k .BlocModele. -k .TemplateTest. -k .SimulationBloc.test_un_ -k .SimulationBloc.test_le_bloc -k .SimulationBloc.test_redefinition -k .SimulationBloc.test_sortir -k .Refusals. -k .Uses. -k .Blanks. -k .Code. -k .Header. -k .Simulated. -q
"""
import itertools
import os
import re
import shlex
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_simulation_geste as tsg  # noqa: E402

DEBUT = "# ===== DEBUT DU BLOC ====="
FIN = "# ===== FIN DU BLOC ====="
CODE_ARRET = 7
MESSAGE_ARRET = "masquage impossible : commande non lancée"
P = "EXAMPLE_APP_DB_" + "PASSWORD"
TETE, QUEUE = "fauxAA", "fauxZZ"   # the two ends of every fake value: neither may ever show
SEPARATEURS = {"espace": " ", "apostrophe": "'", "guillemet": '"', "point_virgule": ";", "saut_de_ligne": "\n", "etoile": "*", "crochet": "[", "barre_inverse": "\\", "barre": "/", "arobase": "@", "deux_points": ":"}
NOMS = (P, P + "_EXAMPLE_DATA", P + "_EXAMPLE_DATA_VIEWS", P + "_EXAMPLE_PORTAL", P + "_EXAMPLE_PORTAL_VIEWS", P + "_EXAMPLE_METRICS_VIEWS",
        P + "_EXAMPLE_CASES", "PGPASSWORD", "POSTGRES_PASSWORD")


def bloc(texte: str) -> str:
    return texte[texte.index(DEBUT):texte.index(FIN)]


def q(texte: str) -> str:
    return shlex.quote(texte)


class Commun:
    """Mixin: `gabarit` is the file whose block is under test."""
    gabarit = None

    def setUp(self):
        super().setUp()
        binaires = self.base / "bin"
        binaires.mkdir()
        (binaires / "osascript").write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        (binaires / "osascript").chmod(0o755)
        self.binaires = binaires

    def _lancer_geste(self, corps: str, blanc: bool):
        """One run in its own folder, so that several may run at once; no assertion here."""
        dossier = Path(tempfile.mkdtemp(dir=self.base))
        etapes = dossier / "etapes"
        etapes.mkdir()
        script = tsg.construire(dossier, corps, gabarit=self.gabarit.read_text(encoding="utf-8"))
        env = {"HOME": str(self.maison), "PATH": f"{self.binaires}:/usr/bin:/bin", "LANG": "C.UTF-8", "ETAPE_DIR": str(etapes)}
        if blanc:
            env["ETAPE_A_BLANC"] = "1"
        r = subprocess.run([tsg.ZSH, "-f", str(script)], env=env, cwd=self.base, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=30)
        journaux = "".join(j.read_text(encoding="utf-8") for j in sorted(etapes.glob("*.log")) if not j.is_symlink())
        return r.returncode, r.stdout + r.stderr, journaux

    def jouer_tous(self, lancements):
        """(corps, blanc) pairs run side by side (a gesture mostly waits); results in the same order."""
        with ThreadPoolExecutor(max_workers=8) as pool:
            resultats = list(pool.map(lambda lancement: self._lancer_geste(*lancement), lancements))
        for _, _, journaux in resultats:
            self.assertTrue(journaux, "journal du geste introuvable ou vide")
        return resultats

    def jouer(self, corps: str, blanc: bool):
        return self.jouer_tous([(corps, blanc)])[0]

    def assert_cachee(self, sortie, journaux, cas):
        for morceau in (TETE, QUEUE):
            self.assertNotIn(morceau, sortie, f"{cas} : fragment imprimé à l'écran")
            self.assertNotIn(morceau, journaux, f"{cas} : fragment au journal")

    SUITE = "\nfaire print -r -- suite-visible\nsortir 0"

    def verifier_masque(self, corps, blanc, cas):
        self.verifier_resultat(self.jouer(corps + self.SUITE, blanc), cas)

    def verifier_resultat(self, resultat, cas):
        code, sortie, journaux = resultat
        self.assert_cachee(sortie, journaux, cas)
        self.assertIn("***", journaux, f"{cas} : aucun marqueur")
        self.assertEqual(code, 0, f"{cas} : {sortie}")


# faire of BLOC-GESTE v1, kept word for word but for its two names: whatever it masked must stay masked
ANCIEN = r'''ANCIENS=()
ancien() {
  local a n v s ligne
  for n in EXAMPLE_APP_DB_PASSWORD EXAMPLE_APP_DB_PASSWORD_EXAMPLE_DATA EXAMPLE_APP_DB_PASSWORD_EXAMPLE_DATA_VIEWS; do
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
        cas, lancements = [], []
        for nom_sep, sep in SEPARATEURS.items():
            valeur = TETE + sep + QUEUE
            for forme, argument in (("nom", f"{P}={valeur}"), ("env_long", f"--env={P}={valeur}"), ("env_court", f"-e{P}={valeur}")):
                for blanc in (True, False):
                    cas.append((nom_sep, forme, blanc))
                    lancements.append((f"faire true {q(argument)} image-visible" + self.SUITE, blanc))
                    lancements.append((f"faire true {q(argument)} image-visible\nsortir 0", blanc))
        resultats = iter(self.jouer_tous(lancements))
        for nom_sep, forme, blanc in cas:
            masque, (_, sortie, _) = next(resultats), next(resultats)
            with self.subTest(separateur=nom_sep, forme=forme, blanc=blanc):
                self.verifier_resultat(masque, f"{nom_sep}/{forme}")
                self.assertIn("image-visible", sortie, "l'argument suivant reste visible")

    def test_valeur_presente_dans_l_environnement_et_reprise_seule(self):
        valeurs = {nom_sep: q(TETE + sep + QUEUE) for nom_sep, sep in SEPARATEURS.items()}
        resultats = self.jouer_tous([(f"export {P}={v}\nfaire true {P}={v}\nfaire true {v}" + self.SUITE, True) for v in valeurs.values()])
        for nom_sep, resultat in zip(valeurs, resultats):
            with self.subTest(separateur=nom_sep):
                self.verifier_resultat(resultat, nom_sep)

    def test_nom_au_milieu_d_une_chaine_masque_ou_refus(self):
        chaines = {nom_sep: q(f"export {P}={TETE}{sep}{QUEUE}; echo fait") for nom_sep, sep in SEPARATEURS.items()}
        resultats = self.jouer_tous([(f"faire sh -c {chaine}\nsortir 0", True) for chaine in chaines.values()])
        for nom_sep, (code, sortie, journaux) in zip(chaines, resultats):
            with self.subTest(separateur=nom_sep):
                self.assert_cachee(sortie, journaux, nom_sep)
                self.assertTrue(code == CODE_ARRET or (code == 0 and "***" in journaux), f"code {code} : {sortie}")

    def test_un_debut_de_valeur_connu_avant_la_valeur_entiere(self):
        court, long = TETE, TETE + QUEUE
        cas = {
            "deux_variables": f"export {P}={court}\nexport {P}_EXAMPLE_DATA={long}\nfaire true {long}",
            "deux_appels": f"faire true {P}={court}\nfaire true {P}={long}",
            "meme_appel": f"faire true {P}={court} {P}_EXAMPLE_DATA={long}",
            "fragment_vu_dans_une_chaine": f"export {P}_EXAMPLE_DATA={q(long)}\nfaire true {q(f'x {P}={court} y')}\nfaire true {long}",
        }
        for nom, corps in cas.items():
            with self.subTest(cas=nom):
                code, sortie, journaux = self.jouer(corps + "\nsortir 0", True)
                self.assert_cachee(sortie, journaux, nom)
                self.assertEqual(code, 0, sortie)

    def test_une_valeur_vue_dans_une_chaine_reste_masquee_reprise_seule(self):
        valeur = TETE + QUEUE   # never exported: only the string shows it
        cas = []
        for nom_sep, suite in (("espace", " true"), ("point_virgule", "; true"), ("guillemet", '" true'), ("apostrophe", "' true")):
            chaine = q(f"{P}={valeur}{suite}")
            corps_par_moment = {"meme_appel": f"faire true {chaine} {valeur}", "appel_suivant": f"faire true {chaine}\nfaire true {valeur}"}
            cas += [(nom_sep, moment, blanc, corps) for moment, corps in corps_par_moment.items() for blanc in (True, False)]
        resultats = self.jouer_tous([(corps + "\nsortir 0", blanc) for _, _, blanc, corps in cas])
        for (nom_sep, moment, blanc, _), (code, sortie, journaux) in zip(cas, resultats):
            with self.subTest(separateur=nom_sep, moment=moment, blanc=blanc):
                self.assert_cachee(sortie, journaux, f"{nom_sep}/{moment}")
                self.assertIn("***", journaux)
                self.assertEqual(code, 0, sortie)

    def _reprise(self, chaine: str, imprime: str = "", jamais: str = ""):
        """The string is passed, then the value alone (never exported): in the same call and in the next one."""
        valeur = TETE + QUEUE
        cas = {"meme_appel": f"faire true {q(chaine)} {valeur}", "appel_suivant": f"faire true {q(chaine)}\nfaire true {valeur}"}
        lancements = [(moment, blanc, corps) for moment, corps in cas.items() for blanc in (True, False)]
        resultats = self.jouer_tous([(corps + "\nsortir 0", blanc) for _, blanc, corps in lancements])
        for (moment, blanc, _), (code, sortie, journaux) in zip(lancements, resultats):
            with self.subTest(chaine=chaine, moment=moment, blanc=blanc):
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
                       f"https://hote:80/x; {P}_EXAMPLE_DATA={valeur} ssh u@hote",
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
        cas = {"environnement": f"export {P}={court}\nexport {P}_EXAMPLE_DATA={long}\nfaire true {long}",
               "arguments": f"faire true {P}={court} {P}_EXAMPLE_DATA={long}\nfaire true {long}"}
        for nom, corps in cas.items():
            for blanc in (True, False):
                with self.subTest(cas=nom, blanc=blanc):
                    self.verifier_masque(corps, blanc, nom)

    def test_tous_les_noms_de_mot_de_passe_en_argument(self):
        resultats = self.jouer_tous([(f"faire true {nom}={TETE}{QUEUE}" + self.SUITE, True) for nom in NOMS])
        for nom, resultat in zip(NOMS, resultats):
            with self.subTest(nom=nom):
                self.verifier_resultat(resultat, nom)

    def test_tous_les_noms_de_mot_de_passe_lus_dans_l_environnement(self):
        resultats = self.jouer_tous([(f"export {nom}={TETE}{QUEUE}\nfaire true {TETE}{QUEUE}" + self.SUITE, True) for nom in NOMS])
        for nom, resultat in zip(NOMS, resultats):
            with self.subTest(nom=nom):
                self.verifier_resultat(resultat, nom)

    def test_mot_de_passe_d_une_adresse_de_connexion(self):
        cas = [(schema, nom_sep, f"{schema}://utilisateur:{TETE}{sep}{QUEUE}@hote-visible:5432/base")
               for schema in ("postgresql", "postgres", "postgresql+psycopg")
               for nom_sep, sep in (("aucun", ""), ("espace", " "), ("point_virgule", ";"), ("guillemet", '"'), ("apostrophe", "'"))]
        resultats = self.jouer_tous([(f"faire true {q(adresse)}" + self.SUITE, True) for _, _, adresse in cas])
        for (schema, nom_sep, _), resultat in zip(cas, resultats):
            with self.subTest(schema=schema, separateur=nom_sep):
                self.verifier_resultat(resultat, f"{schema}/{nom_sep}")

    def test_une_variable_de_chemin_reste_visible(self):
        code, sortie, _ = self.jouer(f"export {P}_EXAMPLE_PORTAL_FILE=/tmp/chemin-visible\nfaire true {P}_EXAMPLE_PORTAL_FILE=/tmp/chemin-visible\nsortir 0", True)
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
        cas, lancements = [], []
        for echec, redefinition in ECHECS.items():
            for appel, forme in APPELS.items():
                for blanc in (True, False):
                    lance, apres = self.base / f"lance-{len(cas)}", self.base / f"apres-{len(cas)}"
                    corps = "\n".join([f"export {P}={TETE}{QUEUE}", redefinition, forme.format(lance=q(str(lance)), valeur=TETE + QUEUE),
                                       f": > {q(str(apres))}", "sortir 0"])
                    cas.append((echec, appel, blanc, lance, apres))
                    lancements.append((corps, blanc))
        for (echec, appel, blanc, lance, apres), (code, sortie, journaux) in zip(cas, self.jouer_tous(lancements)):
            with self.subTest(echec=echec, appel=appel, blanc=blanc):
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


class ValeursModele(Valeurs, tsg.AvecDossier):
    gabarit = tsg.GABARIT


class ArretModele(Arret, tsg.AvecDossier):
    gabarit = tsg.GABARIT


class BlocModele(Bloc, tsg.AvecDossier):
    gabarit = tsg.GABARIT


FONCTIONS = ("faire", "masquer", "masquer_ou_arreter", "arreter", "connues", "ecrire", "fin")   # written here: a name dropped by the tool must redden


class SimulationBloc(tsg.AvecDossier):
    def _simuler(self, texte: str):
        chemin = self.base / "geste.zsh"
        chemin.write_text(texte, encoding="utf-8")
        return self.simuler(chemin)

    def _geste(self, nouveau_bloc: str) -> str:
        texte = tsg.construire(self.base, "faire true\nsortir 0").read_text(encoding="utf-8")
        return texte.replace(bloc(texte), nouveau_bloc)

    def test_un_bloc_qui_n_est_pas_celui_du_gabarit_est_refuse(self):
        actuel = bloc(tsg.GABARIT.read_text(encoding="utf-8"))
        ancien = actuel[:actuel.index("SECRETS=()")] if "SECRETS=()" in actuel else actuel[:actuel.index("faire() {")]
        cas = {
            "faire_ancien_sans_masquage": ancien + 'faire() {\n  print -r -- "+ $*"\n  "$@"\n}\n',
            "une_ligne_modifiee": actuel.replace("code=1\n", "code=1 \n:\n", 1),
            "marqueur_recopie_sans_le_bloc": DEBUT + " (marqueur : BLOC-GESTE v2)\nsortir() { exit \"$1\"; }\nfaire() { \"$@\" }\n",
        }
        for nom, nouveau in cas.items():
            with self.subTest(cas=nom):
                texte = self._geste(nouveau)
                self.assertNotEqual(bloc(texte), actuel)
                r = self._simuler(texte)
                self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
                self.assertIn("hors gabarit", r.stdout)
                self.assertNotIn("à blanc :", r.stdout, "le geste refusé ne doit pas être joué")

    def test_le_bloc_du_gabarit_est_admis(self):
        r = self._simuler(self._geste(bloc(tsg.GABARIT.read_text(encoding="utf-8"))))
        self.assertNotIn("hors gabarit", r.stdout)
        self.assertIn("à blanc : true", r.stdout)

    def _refuse(self, ligne: str):
        texte = tsg.construire(self.base, ligne + "\nfaire true\nsortir 0").read_text(encoding="utf-8")
        r = self._simuler(texte)
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertIn("hors gabarit", r.stdout)
        self.assertNotIn("à blanc :", r.stdout, "le geste refusé ne doit pas être joué")

    def test_redefinition_en_tete_de_ligne_refusee(self):
        for nom in FONCTIONS:
            for ligne in (f'{nom}() {{ "$@"; }}', f'function {nom} {{ "$@"; }}'):
                with self.subTest(ligne=ligne):
                    self._refuse(ligne)

    def test_redefinition_ailleurs_dans_la_ligne_refusee(self):
        for nom in FONCTIONS:
            for ligne in (f'x=1; {nom}() {{ "$@"; }}', f'if true; then {nom}() {{ "$@"; }}; fi', f"functions[{nom}]='\"$@\"'", f"x=1; functions[{nom}]='\"$@\"'"):
                with self.subTest(ligne=ligne):
                    self._refuse(ligne)

    def test_sortir_et_avant_fin_restent_redefinissables(self):
        for ligne in ('sortir() { code="$1"; exit "$1"; }', 'avant_fin() { print -r -- fin; }'):
            with self.subTest(ligne=ligne):
                r = self._simuler(tsg.construire(self.base, ligne + "\nfaire true\nsortir 0").read_text(encoding="utf-8"))
                self.assertNotIn("hors gabarit", r.stdout)
                self.assertIn("à blanc : true", r.stdout)


if __name__ == "__main__":
    unittest.main()
