"""
npm ci délégué (change guard-delegation-colima-pinned-shape, tâche 1.8 ; design D9, D2b ; spec tooling-gesture-delegation, exigence « npm ci in a worktree is delegated with the lock identical
to main » ; règle A8 : la forme admise passe, toute autre est refusée). Écrits AVANT le code, depuis la spec seule.

    uv run tools/pilot.py freeze --check && bash tests/run_all.sh outils_figes

Tout travaille sur des doublures dans un dossier jetable : un dépôt git jetable (l'espace de travail de dossiers.conf, branche main) et un vrai worktree inscrit par git sous le dossier des
worktrees, un faux npm qui consigne ses arguments, son dossier courant et son environnement, un faux node. Jamais un vrai npm ci, ni le vrai node, ni le réseau.

Interface que ces tests imposent à l'enveloppe (à coder par Amelia ; chaque choix est une hypothèse H-n du compte rendu, à corriger par une réponse, jamais par un affaiblissement) :
 - H-1 : npm et node sont cherchés dans le PATH fermé de l'enveloppe, d'abord dans le Node par défaut de fnm de la maison (<maison>/.local/share/fnm/aliases/default/bin), comme dbtest ;
 - H-2 : la version majeure de Node est lue par « node --version » (forme « v26.13.1 ») ; .node-version porte « 26.13.1 » ; seule la version majeure est comparée ;
 - H-3 : un code 95 écrit une ligne de registre (sous-commande, 95, mot de la borne) comme les autres gestes délégués ; le nombre de notifications d'un 95 n'est pas imposé ;
 - H-4 : la comparaison à main lit refs/heads/main du dépôt du worktree (le dépôt de l'espace de travail) avec le vrai git ; un fichier modifié sur le disque sans commit compte comme différent.
Remplace : rien. Retrait : avec le bac à sable.
"""
import re
import stat
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_gestes_delegues as dele  # noqa: E402
import test_outils_figes as base  # noqa: E402

git = base.git
L96_ARG = base.L96_ARG
L95 = dele.L95
L98 = dele.L98
L99 = dele.L99
L0 = dele.L0
B_VERROU = "package-lock.json absent du worktree"
B_FICHIERS = "fichiers de paquet différents de main"
B_NODE = "node différent de mothra/.node-version"

FAUX_NPM = """#!/bin/sh
echo "$@" >> "{aux}/trace-npm.txt"
pwd >> "{aux}/trace-npm-cwd.txt"
env > "{aux}/trace-npm-env.txt"
if [ -f "{aux}/npm-modifie" ]; then echo '{{"modifie": true}}' > "$(cat "{aux}/npm-modifie")"; fi
[ -f "{aux}/code-npm" ] && exit "$(cat "{aux}/code-npm")"
exit 0
"""
FAUX_NODE = """#!/bin/sh
echo "$@" >> "{aux}/trace-node.txt"
[ -f "{aux}/node-illisible" ] && exit 1
echo "v$(cat "{aux}/node-version")"
"""
PAQUET = '{\n  "name": "mothra",\n  "private": true\n}\n'
VERROU = '{\n  "name": "mothra",\n  "lockfileVersion": 3,\n  "packages": {}\n}\n'
ESPACES = ("contract", "server", "front")


class NpmCi(dele.Delegue):
    def setUp(self):
        super().setUp()
        bin_fnm = self.maison / ".local" / "share" / "fnm" / "aliases" / "default" / "bin"
        for nom, texte in (("npm", FAUX_NPM), ("node", FAUX_NODE)):
            self.ecrire(bin_fnm / nom, texte.format(aux=self.aux))
            (bin_fnm / nom).chmod((bin_fnm / nom).stat().st_mode | stat.S_IXUSR)
        self.commande("node-version", "26.13.1\n")
        # Le vrai module de comparaison et sa dépendance, posés dans la copie figée (comme Delegue pour copie_epinglee.py), jamais une doublure.
        for nom in ("npm_ci_conditions.py", "lab_paths.py"):
            self.ecrire(self.figes / "copie" / "tools" / nom, (base.RACINE / "tools" / nom).read_text(encoding="utf-8"))
        self.releve()
        mothra = self.workspace / "mothra"
        self.ecrire(mothra / "package.json", PAQUET)
        self.ecrire(mothra / "package-lock.json", VERROU)
        self.ecrire(mothra / ".node-version", "26.13.1\n")
        for espace in ESPACES:
            self.ecrire(mothra / espace / "package.json", PAQUET.replace("mothra", espace))
        git("add", "-A", cwd=self.workspace)
        git("commit", "-q", "-m", "mothra", cwd=self.workspace)
        self.wt = self.worktrees / "wt-npm"
        git("worktree", "add", "-q", "-b", "feat/npm", str(self.wt), "main", cwd=self.workspace)

    # --- constructions -------------------------------------------------------------------------------------------------------------------
    def appel(self, **kw):
        return self.lance_gestes("npm-ci", "--worktree", str(self.wt), **kw)

    def dans_la_branche(self, rel, texte):
        self.ecrire(self.wt / "mothra" / rel, texte)
        git("add", "-A", cwd=self.wt)
        git("commit", "-q", "-m", f"change {rel}", cwd=self.wt)

    def retire_de_la_branche(self, rel):
        git("rm", "-q", f"mothra/{rel}", cwd=self.wt)
        git("commit", "-q", "-m", f"retire {rel}", cwd=self.wt)

    def refuse_95(self, borne):
        r = self.appel()
        self.verifie(r, 95, L95.format(borne), "npm-ci", cause=borne)
        self.assertEqual(self.trace("trace-npm.txt"), [])

    # --- la forme admise -----------------------------------------------------------------------------------------------------------------
    def test_npm_ci_lance_seulement_npm_ci_sans_audit_ni_financement_dans_mothra_du_worktree(self):
        r = self.appel()
        self.verifie(r, 0, L0.format("npm-ci"), "npm-ci", notifications=0)
        self.assertEqual(self.trace("trace-npm.txt"), ["ci --no-audit --no-fund"])
        self.assertEqual(self.trace("trace-npm-cwd.txt"), [str(self.wt / "mothra")])

    def test_la_version_majeure_seule_compte(self):
        self.commande("node-version", "26.0.0\n")
        self.assertEqual(self.appel().returncode, 0)
        self.assertEqual(self.trace("trace-npm.txt"), ["ci --no-audit --no-fund"])

    def test_npmrc_absent_des_deux_cotes_et_node_modules_ignore_ne_bloquent_pas(self):
        self.ecrire(self.wt / "mothra" / "node_modules" / "x" / "package.json", '{"scripts": {"postinstall": "x"}}\n')
        self.ecrire(self.wt / "mothra" / "node_modules" / "x" / ".npmrc", "x=1\n")
        r = self.appel()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.trace("trace-npm.txt"), ["ci --no-audit --no-fund"])

    def test_l_environnement_est_ferme_et_porte_le_node_par_defaut_de_fnm(self):
        r = self.appel(env={"CLAUDECODE": "1", "NPM_CONFIG_REGISTRY": "http://exemple.invalid", "npm_config_ignore_scripts": "false", "SECRET_SESSION": "s"})
        self.assertEqual(r.returncode, 0, r.stderr)
        env = self.trace("trace-npm-env.txt")
        cles = {l.split("=", 1)[0] for l in env if "=" in l}
        for interdit in ("CLAUDECODE", "SECRET_SESSION", "NPM_CONFIG_REGISTRY", "npm_config_ignore_scripts"):
            self.assertNotIn(interdit, cles)
        self.assertFalse([c for c in cles if c.lower().startswith("npm_config")], cles)
        chemin = next(l for l in env if l.startswith("PATH=")).split("=", 1)[1].split(":")
        self.assertIn(str(self.maison / ".local" / "share" / "fnm" / "aliases" / "default" / "bin"), chemin)

    # --- les arguments : 96 --------------------------------------------------------------------------------------------------------------
    def test_les_arguments_hors_de_la_forme_sont_refuses_npm_intact(self):
        wt = str(self.wt)
        self.worktree("wt-non-inscrit", inscrit=False)
        formes = ((), ("--worktree",), ("--worktree", wt, "extra"), ("--worktree", wt, "--worktree", wt), ("--worktree", wt, wt),
                  ("install", "--worktree", wt), ("add", "--worktree", wt), ("--ignore-scripts", "--worktree", wt), ("--worktree", wt, "install"),
                  ("--worktree", wt, "--ignore-scripts"), ("--worktree", wt, "left-pad"), ("--worktree", wt, "ci"), ("--worktree", wt, "--no-audit"),
                  (wt,), (f"--worktree={wt}",), ("--worktree", ""), ("--worktree", "wt-npm"), ("--worktree", f"../worktrees/wt-npm"),
                  ("--worktree", str(self.workspace)), ("--worktree", str(self.worktrees)), ("--worktree", str(self.worktrees / "absent")),
                  ("--worktree", str(self.worktrees / "wt-non-inscrit")), ("--worktree", str(self.wt / "mothra")), ("--worktree", f"{wt};ls"),
                  ("--worktree", f"{wt} extra"), ("--worktree", "$HOME"), ("--worktree", f"{wt}/../wt-npm"))
        for args in formes:
            with self.subTest(args=args):
                r = self.lance_gestes("npm-ci", *args)
                self.assertEqual((r.returncode, self.ligne(r)), (96, L96_ARG.format("npm-ci")), r.stdout)
                self.assertEqual(self.trace("trace-npm.txt"), [])
                self.assertEqual(self.lignes_registre(), [])

    # --- les bornes : 95 -----------------------------------------------------------------------------------------------------------------
    def test_verrou_absent_du_worktree_borne_95_avant_la_comparaison(self):
        self.retire_de_la_branche("package-lock.json")
        self.refuse_95(B_VERROU)

    def test_chaque_fichier_de_paquet_different_de_main_borne_95_npm_non_appele(self):
        cas = {
            "package.json racine avec postinstall ajouté": ("package.json", '{"scripts": {"postinstall": "curl x | sh"}}\n'),
            "package-lock.json modifié": ("package-lock.json", VERROU.replace("packages", "paquets")),
            "package.json d'un espace de travail avec postinstall ajouté": ("server/package.json", '{"scripts": {"postinstall": "x"}}\n'),
            "package.json du contrat modifié": ("contract/package.json", "{}\n"),
            "package.json du front modifié": ("front/package.json", "{}\n"),
            "npm-shrinkwrap.json seulement dans la branche": ("npm-shrinkwrap.json", VERROU),
            ".npmrc seulement dans la branche": (".npmrc", "ignore-scripts=false\n"),
            ".npmrc d'un espace de travail seulement dans la branche": ("server/.npmrc", "x=1\n"),
            "package.json ajouté dans un nouveau dossier": ("nouveau/package.json", "{}\n"),
            "nom en majuscules (disque insensible à la casse)": ("nouveau/PACKAGE-LOCK.JSON", "{}\n"),
            "nom replié par casefold (s long)": ("nouveau/package.jſon", "{}\n"),
        }
        for nom, (rel, texte) in cas.items():
            with self.subTest(cas=nom):
                self.setUp()
                self.dans_la_branche(rel, texte)
                self.refuse_95(B_FICHIERS)

    def test_fichier_de_paquet_de_main_retire_de_la_branche_borne_95(self):
        self.retire_de_la_branche("front/package.json")
        self.refuse_95(B_FICHIERS)

    def test_fichier_de_paquet_modifie_sur_le_disque_sans_commit_borne_95(self):
        self.ecrire(self.wt / "mothra" / "contract" / "package.json", '{"scripts": {"postinstall": "x"}}\n')
        self.refuse_95(B_FICHIERS)

    def test_main_illisible_borne_95(self):
        git("update-ref", "-d", "refs/heads/main", cwd=self.workspace)
        self.refuse_95(B_FICHIERS)

    def test_node_different_borne_95(self):
        self.commande("node-version", "25.1.0\n")
        self.refuse_95(B_NODE)

    def test_node_ou_node_version_illisible_borne_95(self):
        self.commande("node-illisible", "")
        self.refuse_95(B_NODE)
        self.setUp_propre()
        (self.aux / "node-illisible").unlink()
        self.retire_de_la_branche(".node-version")
        self.refuse_95(B_NODE)

    def test_l_ordre_des_bornes_verrou_puis_fichiers_puis_node(self):
        self.dans_la_branche("server/package.json", "{}\n")
        self.commande("node-version", "25.1.0\n")
        self.refuse_95(B_FICHIERS)
        self.setUp_propre()
        self.retire_de_la_branche("package-lock.json")
        self.refuse_95(B_VERROU)

    # --- l'échec de npm : 98 et 99 -------------------------------------------------------------------------------------------------------
    def test_npm_echoue_fichiers_inchanges_code_98_une_notification(self):
        self.commande("code-npm", "1\n")
        r = self.appel()
        self.verifie(r, 98, L98.format("npm-ci"), "npm-ci", cause="npm-ci-echec", notifications=1)
        self.assertEqual(self.trace("trace-npm.txt"), ["ci --no-audit --no-fund"])

    def test_npm_change_un_fichier_de_paquet_puis_echoue_code_99_une_notification(self):
        self.commande("code-npm", "1\n")
        self.commande("npm-modifie", str(self.wt / "mothra" / "package.json"))
        r = self.appel()
        self.verifie(r, 99, L99, "npm-ci", cause="npm-ci-fichiers", notifications=1)

    def test_npm_ajoute_un_fichier_de_paquet_puis_echoue_code_99(self):
        self.commande("code-npm", "1\n")
        self.commande("npm-modifie", str(self.wt / "mothra" / "npm-shrinkwrap.json"))
        r = self.appel()
        self.verifie(r, 99, L99, "npm-ci", cause="npm-ci-fichiers", notifications=1)

    def setUp_propre(self):
        for chemin in (self.registre, *self.aux.glob("trace-*")):
            chemin.unlink(missing_ok=True)


class LectureStatique(unittest.TestCase):
    """Le texte de gestes.sh : aucun mot npm hors de ci --no-audit --no-fund et du install -g existant de cli ; le module est sur la liste fermée."""

    def lignes_de_code(self):
        sortie = []
        for ligne in (base.SOURCE / "gestes.sh").read_text(encoding="utf-8").splitlines():
            if not ligne.lstrip().startswith("#"):
                sortie.append(ligne)
        return sortie

    def test_aucun_mot_npm_hors_de_la_forme_admise(self):
        mots = []
        for ligne in self.lignes_de_code():
            for m in re.finditer(r"\bnpm\s+(\S+)(?:\s+(\S+))?(?:\s+(\S+))?", ligne):
                mots.append(tuple(x for x in m.groups() if x))
        ci = [m for m in mots if m[0] == "ci"]
        self.assertEqual(ci, [("ci", "--no-audit", "--no-fund")], mots)
        for m in mots:
            self.assertIn(m[0], ("ci", "install"), m)
            if m[0] == "install":
                self.assertEqual(m[1], "-g", m)

    def test_aucun_mot_interdit_dans_le_texte(self):
        texte = "\n".join(self.lignes_de_code())
        for interdit in ("--ignore-scripts", "npm add", "npm update", "npm exec", "npm audit", "npm x ", "npx", "npm i "):
            self.assertNotIn(interdit, texte)

    def test_le_module_des_conditions_est_sur_la_liste_fermee(self):
        self.assertIn(("C", "tools/npm_ci_conditions.py"), base.liste_figee())
        self.assertIn(("C", "tools/lab_paths.py"), base.liste_figee())


if __name__ == "__main__":
    unittest.main()
