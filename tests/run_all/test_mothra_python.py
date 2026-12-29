"""
Tâche 16.6 de mothra-local-accounts (R-20261116-04, design L14 « Interpreter of the test suites ») : le lanceur tests/run_all.sh fournit
MOTHRA_PYTHON à la suite npm de Mothra, qui lance le serveur. Sur le Mac, c'est le chemin résolu de l'interpréteur de uv ; dans le conteneur de la
CI locale, celui de l'image ; jamais cherché dans PATH, jamais sous une racine refusée, jamais en dessous de 3.10. Une valeur impossible rend la
suite rouge (échec nommé), jamais sautée, et aucun autre interpréteur n'est choisi à sa place.

Faux espace de travail, faux Node, faux npm (qui note MOTHRA_PYTHON), faux uv, faux uname et faux interpréteurs : aucun vrai Node, aucun réseau.
Le code serveur qui lit MOTHRA_PYTHON n'existe pas encore (tâche 16.4) : ces tests ne vérifient que ce que le lanceur fournit.
"""
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import test_run_all as base

RUN_ALL = base.RUN_ALL
DEPOT = RUN_ALL.parents[1]

# Faux npm de la classe SuiteNpm, plus la ligne qui note MOTHRA_PYTHON (« ABSENT » quand elle n'est pas posée).
FAUX_NPM = base.FAUX_NPM.replace('echo "args=$*"', 'echo "args=$*"\n  echo "mothra_python=${MOTHRA_PYTHON-ABSENT}"', 1)
FAUX_UV = '#!/bin/bash\nif [ "$1 $2" = "python find" ]; then printf "%s\\n" "${FAUX_UV_PYTHON-}"; exit "${FAUX_UV_CODE:-0}"; fi\nexit 3\n'
FAUX_UNAME = '#!/bin/bash\n[ "$1" = "-s" ] && echo "${FAUX_UNAME:-Darwin}"\nexit 0\n'
FAUX_PYTHON = '#!/bin/bash\nexit "${FAUX_INTERP_CODE:-0}"\n'   # l'interpréteur factice : le contrôle de version lui passe -I -c et lit le code de sortie
FAUX_PYTHON_TEMOIN = '#!/bin/bash\ntouch "${TEMOIN:?}"\nexit 0\n'   # l'interpréteur factice qui prouve qu'il a été exécuté : il écrit le fichier témoin


class MothraPython(unittest.TestCase):
    def setUp(self):
        # Hors de /tmp (dans le dossier personnel de l'exécutant, effacé en fin de test) : sinon, dans le conteneur, la racine « /tmp » refuserait
        # tout interpréteur factice et masquerait les autres racines par défaut.
        self.racine = Path(tempfile.mkdtemp(prefix=".pmzilla-mothra-", dir=Path.home())).resolve()
        self.addCleanup(shutil.rmtree, self.racine, True)
        self.bin = self.racine / "faux-bin"
        self.bin.mkdir()
        # Le python3 de tête de PATH relaie vers le vrai (le lanceur s'en sert pour ses propres outils) : il n'est jamais la valeur de MOTHRA_PYTHON.
        vrai_python = shutil.which("python3")
        for nom, texte in (("node", base.FAUX_NODE), ("npm", FAUX_NPM), ("uv", FAUX_UV), ("uname", FAUX_UNAME),
                           ("python3", f'#!/bin/bash\nexec {vrai_python} "$@"\n')):
            (self.bin / nom).write_text(texte)
            (self.bin / nom).chmod(0o755)
        self.journal = self.racine / "npm-journal"
        self.sortie_npm = self.racine / "npm-sortie"
        self.sortie_npm.write_text(base.TAP_DEUX_SAUTS)
        (self.racine / "tests").mkdir()
        base.SuiteNpm.espace(self)
        # Un interpréteur factice hors de toute racine refusée, et un dossier qui, lui, est refusé (racines données au lanceur par la variable de test).
        self.hors = self.racine / "hors"
        self.hors.mkdir()
        self.interp = self.hors / "python"
        self.interp.write_text(FAUX_PYTHON)
        self.interp.chmod(0o755)
        self.refuse = self.racine / "refuse"
        self.refuse.mkdir()
        self.autre_refuse = self.racine / "autre-refuse"
        self.autre_refuse.mkdir()

    def lancer(self, **variables):
        env = {k: v for k, v in os.environ.items() if k not in ("PMZILLA_ENTREES_JUGE_CHANGEES", "PMZILLA_NO_EVALS", "DBTEST_PORT", "MOTHRA_PYTHON")
               and not k.startswith(("PMZILLA_LAB_DB_", "MOTHRA_DB_"))}
        env.update({"RUN_ALL_ROOT": str(self.racine), "RUN_ALL_DEPS": "", "RUN_ALL_SUITES_NPM": base.SUITES_NPM,
                    "RUN_ALL_FOURNIR_MOTHRA_PYTHON": "1",
                    "RUN_ALL_RACINES_REFUSEES": f"{self.refuse}:{self.autre_refuse}",
                    "FAUX_UV_PYTHON": str(self.interp),
                    "PATH": f"{self.bin}{os.pathsep}{env['PATH']}", "FAUX_NPM_JOURNAL": str(self.journal),
                    "FAUX_NPM_SORTIE": str(self.sortie_npm)}, **variables)
        return subprocess.run(["bash", str(RUN_ALL), "mothra"], env=env, capture_output=True, text=True, timeout=120,
                              stdin=subprocess.DEVNULL, cwd=self.racine)

    def valeur_vue_par_npm(self):
        lignes = self.journal.read_text().splitlines() if self.journal.exists() else []
        valeurs = [l[len("mothra_python="):] for l in lignes if l.startswith("mothra_python=")]
        return valeurs[0] if valeurs else None

    def assertRouge(self, resultat, motif):
        self.assertEqual(resultat.returncode, 1, resultat.stdout)
        self.assertRegex(resultat.stdout, r"mothra \(npm\)\s+\? tests · ÉCHEC")   # rouge, jamais sautée
        self.assertIn("échec nommé : MOTHRA_PYTHON : ", resultat.stdout)
        self.assertRegex(resultat.stdout, motif)
        self.assertIsNone(self.valeur_vue_par_npm(), "npm test ne doit pas être lancé")

    # --- fournie sur le Mac et dans le conteneur
    def test_mac_la_valeur_est_le_chemin_resolu_de_l_interpreteur_de_uv(self):
        lien = self.hors / "lien-python"
        lien.symlink_to(self.interp)
        resultat = self.lancer(FAUX_UV_PYTHON=str(lien))
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        self.assertEqual(self.valeur_vue_par_npm(), str(self.interp.resolve()))

    def test_conteneur_la_valeur_est_l_interpreteur_de_l_image(self):
        resultat = self.lancer(FAUX_UNAME="Linux", FAUX_UV_PYTHON="", RUN_ALL_PYTHON_IMAGE=str(self.interp))
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        self.assertEqual(self.valeur_vue_par_npm(), str(self.interp.resolve()))

    def test_conteneur_l_interpreteur_de_l_image_est_celui_de_ci_dockerfile(self):
        script = RUN_ALL.read_text()
        self.assertIn("/usr/local/bin/python3", script)
        dockerfile = (DEPOT / "ci" / "Dockerfile").read_text()
        self.assertRegex(dockerfile, r'ln -s "\$\(.*uv python find\)" /usr/local/bin/python3')

    def test_une_valeur_heritee_de_l_appelant_n_est_pas_reprise(self):
        resultat = self.lancer(MOTHRA_PYTHON="/usr/bin/python3")
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        self.assertEqual(self.valeur_vue_par_npm(), str(self.interp.resolve()))

    # --- jamais cherché dans PATH
    def test_jamais_cherche_dans_path(self):
        resultat = self.lancer(FAUX_UV_PYTHON="")   # uv ne trouve rien ; python3 est pourtant en tête de PATH
        self.assertRouge(resultat, r"MOTHRA_PYTHON : [^\n]*introuvable")
        self.assertNotIn(str(self.bin / "python3"), resultat.stdout)

    def test_conteneur_jamais_cherche_dans_path(self):
        resultat = self.lancer(FAUX_UNAME="Linux", RUN_ALL_PYTHON_IMAGE=str(self.hors / "absent"))
        self.assertRouge(resultat, r"MOTHRA_PYTHON : [^\n]*introuvable")

    def test_la_valeur_n_est_pas_celle_de_path(self):
        resultat = self.lancer()
        self.assertNotEqual(self.valeur_vue_par_npm(), str(self.bin / "python3"))
        self.assertEqual(resultat.returncode, 0, resultat.stdout)

    # --- les racines refusées
    def test_valeur_sous_une_racine_refusee(self):
        for racine in (self.refuse, self.autre_refuse):
            with self.subTest(racine=racine.name):
                self.journal.unlink(missing_ok=True)
                dedans = racine / "python"
                dedans.write_text(FAUX_PYTHON)
                dedans.chmod(0o755)
                self.assertRouge(self.lancer(FAUX_UV_PYTHON=str(dedans)), r"MOTHRA_PYTHON : [^\n]*racine refusée")

    def test_lien_hors_racine_qui_pointe_sous_une_racine_refusee_est_refuse(self):
        cible = self.refuse / "python"
        cible.write_text(FAUX_PYTHON)
        cible.chmod(0o755)
        lien = self.hors / "lien-vers-la-racine"
        lien.symlink_to(cible)
        self.assertRouge(self.lancer(FAUX_UV_PYTHON=str(lien)), r"racine refusée")

    def test_lien_sous_une_racine_refusee_qui_pointe_hors_racine_est_accepte(self):
        lien = self.refuse / "lien-vers-hors"
        lien.symlink_to(self.interp)
        resultat = self.lancer(FAUX_UV_PYTHON=str(lien))
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        self.assertEqual(self.valeur_vue_par_npm(), str(self.interp.resolve()))

    def test_conteneur_valeur_sous_une_racine_refusee(self):
        dedans = self.refuse / "python"
        dedans.write_text(FAUX_PYTHON)
        dedans.chmod(0o755)
        self.assertRouge(self.lancer(FAUX_UNAME="Linux", RUN_ALL_PYTHON_IMAGE=str(dedans)), r"racine refusée")

    def test_racines_par_defaut_le_dossier_temporaire_et_la_racine_du_depot_sont_refuses(self):
        # Sans la variable de test, les racines sont celles de L14 : la racine du dépôt (ici la fausse racine) et les dossiers temporaires.
        # L'interpréteur factice est sous le dossier temporaire de ce test : refusé.
        env = {"RUN_ALL_RACINES_REFUSEES": ""}
        resultat = self.lancer(**env)
        self.assertRouge(resultat, r"racine refusée")

    def test_une_racine_absente_ne_refuse_rien(self):
        resultat = self.lancer(RUN_ALL_RACINES_REFUSEES=f"{self.racine / 'n-existe-pas'}:{self.refuse}")
        self.assertEqual(resultat.returncode, 0, resultat.stdout)

    # --- version, existence, droit d'exécution
    def test_interpreteur_sous_3_10_rend_la_suite_rouge_sans_autre_choix(self):
        self.assertRouge(self.lancer(FAUX_INTERP_CODE="1"), r"MOTHRA_PYTHON : [^\n]*3\.10")

    def test_conteneur_interpreteur_de_l_image_sous_3_10(self):
        self.assertRouge(self.lancer(FAUX_UNAME="Linux", RUN_ALL_PYTHON_IMAGE=str(self.interp), FAUX_INTERP_CODE="1"), r"3\.10")

    def test_le_controle_de_version_compare_la_paire_a_3_10(self):
        script = RUN_ALL.read_text()
        self.assertRegex(script, r"sys\.version_info\s*>=\s*\(3,\s*10\)")

    def test_valeur_relative_ou_absente_ou_sans_droit_d_execution(self):
        sans_droit = self.hors / "sans-droit"
        sans_droit.write_text(FAUX_PYTHON)
        sans_droit.chmod(0o644)
        for nom, valeur in (("relative", "python"), ("absente", str(self.hors / "absent")), ("sans-droit", str(sans_droit)), ("dossier", str(self.hors))):
            with self.subTest(cas=nom):
                self.journal.unlink(missing_ok=True)
                self.assertRouge(self.lancer(FAUX_UV_PYTHON=valeur), r"MOTHRA_PYTHON : ")

    def test_uv_en_echec_est_rouge(self):
        self.assertRouge(self.lancer(FAUX_UV_CODE="2", FAUX_UV_PYTHON=str(self.interp)), r"introuvable")

    # --- la suite n'est jamais sautée, aucune écriture hors du lanceur
    def test_rouge_jamais_sautee(self):
        resultat = self.lancer(FAUX_UV_PYTHON="")
        self.assertNotIn("saut : ", resultat.stdout)
        self.assertIn("1 suite(s) en échec : mothra", resultat.stdout)

    # --- réserves de la revue de la tâche 16.6 : la sonde de version vient après les racines, la raison de chaque contrôle,
    # --- chaque racine par défaut une à une, le chemin de l'image vérifié contre ci/Dockerfile
    def interpreteur(self, chemin, texte=FAUX_PYTHON):
        chemin.parent.mkdir(parents=True, exist_ok=True)
        chemin.write_text(texte)
        chemin.chmod(0o755)
        return chemin

    def dossier_temporaire(self, dans=None):
        dossier = Path(tempfile.mkdtemp(prefix=".pmzilla-mothra-", dir=dans or Path.home())).resolve()
        self.addCleanup(shutil.rmtree, dossier, True)
        return dossier

    def lancer_racines_par_defaut(self, interp, **variables):
        # Sans la liste de test, ce sont les racines de L14 ; TMPDIR de l'appelant est un dossier à part, pour qu'une seule racine refuse à la fois.
        return self.lancer(FAUX_UV_PYTHON=str(interp), RUN_ALL_RACINES_REFUSEES="", **variables)

    def code_de_la_fonction(self):
        script = RUN_ALL.read_text()
        debut = script.index("fournir_mothra_python() {")
        fin = script.index("\n}\n", debut)
        lignes = [re.sub(r"\s#.*$", "", l) for l in script[debut:fin].splitlines() if not l.lstrip().startswith("#")]
        return "\n".join(lignes)

    def test_aucun_fichier_sous_une_racine_refusee_n_est_execute(self):
        temoin = self.racine / "temoin"
        # Contrôle de la méthode : un interpréteur accepté est bien exécuté par la sonde de version, donc le témoin existe alors.
        accepte = self.interpreteur(self.hors / "python-temoin", FAUX_PYTHON_TEMOIN)
        resultat = self.lancer(FAUX_UV_PYTHON=str(accepte), TEMOIN=str(temoin))
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        self.assertTrue(temoin.exists(), "la sonde de version doit exécuter l'interpréteur accepté")
        dedans = self.interpreteur(self.refuse / "python-temoin", FAUX_PYTHON_TEMOIN)
        lien = self.hors / "lien-temoin"
        lien.symlink_to(dedans)
        for nom, variables in (("mac", {"FAUX_UV_PYTHON": str(dedans)}), ("lien", {"FAUX_UV_PYTHON": str(lien)}),
                               ("conteneur", {"FAUX_UNAME": "Linux", "RUN_ALL_PYTHON_IMAGE": str(dedans)})):
            with self.subTest(cas=nom):
                temoin.unlink(missing_ok=True)
                self.journal.unlink(missing_ok=True)
                self.assertRouge(self.lancer(TEMOIN=str(temoin), **variables), r"MOTHRA_PYTHON : [^\n]*racine refusée")
                self.assertFalse(temoin.exists(), "un fichier sous une racine refusée ne doit jamais être exécuté (la sonde de version vient après les racines)")

    def test_la_raison_de_chaque_controle(self):
        sans_droit = self.interpreteur(self.hors / "sans-droit")
        sans_droit.chmod(0o644)
        cas = (("relative", "python", r"MOTHRA_PYTHON : chemin non absolu"),
               ("absente", str(self.hors / "absent"), r"MOTHRA_PYTHON : interpréteur introuvable \(chemin absent\)"),
               ("sans-droit", str(sans_droit), r"MOTHRA_PYTHON : pas un fichier exécutable"),
               ("dossier", str(self.hors), r"MOTHRA_PYTHON : pas un fichier exécutable"),
               ("vide", "", r"MOTHRA_PYTHON : interpréteur introuvable \(aucune valeur trouvée"))
        for nom, valeur, motif in cas:
            with self.subTest(cas=nom):
                self.journal.unlink(missing_ok=True)
                self.assertRouge(self.lancer(FAUX_UV_PYTHON=valeur), motif)
        self.journal.unlink(missing_ok=True)
        self.assertRouge(self.lancer(FAUX_INTERP_CODE="1"), r"MOTHRA_PYTHON : version sous 3\.10")
        self.journal.unlink(missing_ok=True)
        self.assertRouge(self.lancer(FAUX_UV_PYTHON=str(self.refuse / "python")), r"MOTHRA_PYTHON : interpréteur introuvable \(chemin absent\)")

    def test_racine_par_defaut_la_racine_du_depot(self):
        tmp_appelant = self.dossier_temporaire()
        self.assertRouge(self.lancer_racines_par_defaut(self.interp, TMPDIR=str(tmp_appelant)), r"racine refusée")

    def test_racine_par_defaut_le_dossier_temporaire_de_l_appelant(self):
        tmp_appelant = self.dossier_temporaire()
        interp = self.interpreteur(tmp_appelant / "python")
        self.assertRouge(self.lancer_racines_par_defaut(interp, TMPDIR=str(tmp_appelant)), r"racine refusée")

    def test_racines_par_defaut_tmp_et_private_tmp(self):
        for nom in ("/tmp", "/private/tmp"):
            if not os.path.isdir(nom):
                continue
            with self.subTest(racine=nom):
                self.journal.unlink(missing_ok=True)
                dedans = self.interpreteur(self.dossier_temporaire(dans=nom) / "python")
                tmp_appelant = self.dossier_temporaire()
                self.assertRouge(self.lancer_racines_par_defaut(dedans, TMPDIR=str(tmp_appelant)), r"racine refusée")

    def test_racines_par_defaut_la_maison_n_est_jamais_lue_par_home(self):
        # HOME pointe sur un faux dossier personnel qui contient PMZilla-Lab/workspace : les racines du lab viennent du compte, jamais de HOME.
        faux_home = self.dossier_temporaire()
        interp = self.interpreteur(faux_home / "PMZilla-Lab" / "workspace" / "python")
        tmp_appelant = self.dossier_temporaire()
        resultat = self.lancer_racines_par_defaut(interp, TMPDIR=str(tmp_appelant), HOME=str(faux_home))
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        self.assertEqual(self.valeur_vue_par_npm(), str(interp.resolve()))

    def test_racines_par_defaut_la_liste_du_code(self):
        code = self.code_de_la_fonction()
        self.assertNotIn("HOME", code, "le dossier du compte ne se lit jamais par HOME")
        self.assertIn("~$nom_compte", code)
        for dossier in ("workspace", "worktrees", "brouillons", "etapes"):
            self.assertIn(f'"$maison/PMZilla-Lab/{dossier}"', code)
        for racine in ('"$RACINE"', "/tmp /private/tmp", '"${TMPDIR:-/tmp}"', '"${RUN%/*}"'):
            self.assertIn(racine, code)

    def test_conteneur_le_chemin_de_l_image_est_celui_de_ci_dockerfile_par_assertion(self):
        dans_le_script = re.findall(r"^\s*brut=(/[^\s;]+)", RUN_ALL.read_text() + "\n" + (DEPOT / "tools" / "suite_engine.sh").read_text(), re.M)
        self.assertEqual(len(dans_le_script), 1, "une seule constante d'interpréteur d'image attendue dans le lanceur")
        dans_le_dockerfile = re.findall(r'^RUN ln -s "\$\(.*uv python find\)" (/\S+)(?:\s+&&.*)?\s*$', (DEPOT / "ci" / "Dockerfile").read_text(), re.M)
        self.assertEqual(len(dans_le_dockerfile), 1, "une seule ligne de ci/Dockerfile fixe l'interpréteur de l'image")
        self.assertEqual(dans_le_script, dans_le_dockerfile)

    # --- l'en-tête du lanceur (orchestration, section 16)
    def test_l_entete_dit_remplace_et_retrait(self):
        script = RUN_ALL.read_text()
        bloc = [l for l in script.splitlines() if l.startswith("#") and "MOTHRA_PYTHON" in l]
        self.assertTrue(bloc, "l'en-tête doit décrire MOTHRA_PYTHON")
        debut = script.index(bloc[0])
        paragraphe = script[debut:debut + 6000]
        self.assertRegex(paragraphe, r"Remplace : ")
        self.assertRegex(paragraphe, r"Retrait : ")


if __name__ == "__main__":
    unittest.main()
