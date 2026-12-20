"""
Stratégie de tests, lot 1 (change test-strategy-trunk-push, design D1 à D6 ; R-20261210-72 à -86) : l'ENVELOPPE FIGÉE pousser_main.sh, le tronc direct.

Contrat posé par ce test (tools/outils_figes/pousser_main.sh, à poser sur enveloppe.sh ; ligne `E pousser_main.sh` de tools/outils_figes/liste.txt) :

  Formes uniques : pousser_main.sh <branche> | pousser_main.sh revert <commit : 40 hexadécimaux minuscules> | pousser_main.sh revert-au-vert. Toute autre : 96 « argument refusé : branche|commit ».
  Ordre de la forme poussée, au premier échec l'arrêt, rien n'est fait : empreintes (97) ; clé `trunk` de dossiers.conf = actif, sinon 95 « pas encore en service : trunk non activé » (avant les arguments) ;
  arguments (96) ; verrou de fin vivant et dépôt sur main (95) ; plus de suspension de nuit (voie 1 : jamais 93) ; avance rapide (95 « poussée refusée : pas d'avance rapide (git rebase main) ») ;
  voie protégée (91 « renvoi voie protégée : <n> chemins ») ; route R2 (92 « renvoi en route R2 : <cause> ») ; verdicts de l'arbre exact du sommet (95 « poussée refusée : sélection verte absente pour cet arbre »,
  95 « poussée refusée : revue d'Argus absente ou rouge pour cet arbre ») ; git merge --ff-only <sommet exact> ; git push origin <sommet>:refs/heads/main sans force (refus : 94 « poussée refusée par le dépôt distant :
  main local avancé de <a> à <b> ») ; run_worktree.sh update une fois (ligne « dossier d'exécution : code <n> », l'enveloppe rend 0) ; une ligne dans <donnees>/trunk/poussees.tsv.
  Les contrôles des étapes 7, 8, 9 tournent depuis la COPIE FIGÉE (copie/tools/), sous python3 -I, dépôt = dossier courant = workspace, jamais depuis le dépôt ni la branche. INTERFACES IMPOSÉES PAR CE TEST :
    copie/tools/voie_protegee.py <base>...<sommet> --json       {"format":1,"chemins":[...],"raison":null} ; 0 aucun, 1 des chemins, 2, 4
    copie/tools/sans_code.py <base>...<sommet> --json           {"format":1,"sans_code":bool,"chemins_code":[...],"raison":null} ; 0 sans code, 1 avec code, 2, 4
    copie/tools/route_r2.py <base>...<sommet> --json            {"format":1,"causes":[...],"raison":null} ; 0 aucune, 1 des causes, 2, 4   (mince enveloppe de tools/causes_r2.py : module autonome, design D9)
    copie/tools/copie_epinglee.py dernier-vert --json           {"format":1,"commit":<40 hex>|null,"source":"nuit"|null,"raison":null|texte} ; 0 trouvé, 1 aucun, 2, 4   (change test-strategy-pinned-copy D2)
  Enregistrements lus : <donnees>/selection/<arbre>.json (juge, D5) et <donnees>/revue-poussee/<arbre>.json (Argus, D7) ; aucune marque de nuit ni enregistrement de bissection n'est lu (voie 1, change test-strategy-night-without-freeze : voir test_enveloppes_sans_marque_de_nuit.py).
  Formes revert : voir les classes Revert*. Remplace : rien avant l'activation (le court-circuit part au lot de retrait, R-20261210-76, -86).

    uv run python tests/outils_figes/test_enveloppe_pousser_main.py
"""
import json
import os
import re
import subprocess
import sys
import unittest
from pathlib import Path


def _racine() -> Path:
    if os.environ.get("PMZILLA_RACINE"):
        return Path(os.environ["PMZILLA_RACINE"])
    ici = Path(__file__).resolve()
    if (ici.parents[2] / "tools" / "garde_session.py").is_file():
        return ici.parents[2]
    raise RuntimeError("racine du dépôt introuvable (définir PMZILLA_RACINE)")


RACINE = _racine()
SOURCE = RACINE / "tools" / "outils_figes"
sys.path.insert(0, str(RACINE / "tests" / "outils_figes"))
import test_outils_figes as base  # noqa: E402
import aide_porte_nouvelle as aide  # noqa: E402   # fix/porte-nouvelle : les doublures de refus_tronc.py et le vrai finish_lock.sh, lus en plus dans la copie figée

ENVELOPPE = "pousser_main.sh"
BRANCHE = "feat/zorglub-secret"
SECRET = "zorglub"
NUIT = "2026-12-10"
CORRECTION = "fix/nuit-20261210"
OUTILS_FIGES_COPIE = ("voie_protegee", "sans_code", "route_r2", "copie_epinglee")

FAUX = '''import json, os, subprocess, sys
aux = {aux!r}
nom = {nom!r}
p = os.path.join(aux, "rep-" + nom + ".json")
rep = json.load(open(p)) if os.path.exists(p) else {defaut!r}
with open(os.path.join(aux, "appels.jsonl"), "a") as f:
    f.write(json.dumps({{"outil": nom, "argv": sys.argv[1:], "cwd": os.path.realpath(os.getcwd()), "isole": bool(sys.flags.isolated)}}) + "\\n")
effet = os.path.join(aux, "effet-" + nom + ".json")
if os.path.exists(effet):   # fenêtre de course : la branche avance pendant le contrôle
    e = json.load(open(effet))
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@x", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@x")
    tip = subprocess.check_output(["git", "-C", e["ws"], "rev-parse", "refs/heads/" + e["branche"]], text=True).strip()
    nouveau = subprocess.check_output(["git", "-C", e["ws"], "commit-tree", "-m", "course", "-p", tip, tip + "^{{tree}}"], text=True, env=env).strip()
    subprocess.check_call(["git", "-C", e["ws"], "update-ref", "refs/heads/" + e["branche"], nouveau])
sys.stdout.write(rep["stdout"])
sys.exit(rep["code"])
'''
CANARI = '''import sys
open({marque!r}, "a").write("lancé depuis le dépôt\\n")
print({sortie!r})
'''
STUB_RUN = '#!/bin/bash\n{ echo "$@"; git -C "$(cd "$(dirname "$0")/.." && pwd)" rev-parse main; } >> "%s"\n[ -f "%s" ] && exit "$(cat "%s")"\nexit 0\n'
# G4 (revue d'Argus tour 3 ; arbitrage d'Ulysse) : l'enveloppe lance run_worktree.sh depuis la COPIE FIGÉE (copie/tools/run_worktree.sh, dépôt de développement = PMZILLA_RUN_DEPOT, jamais le dossier courant), jamais depuis l'arbre de travail de la session.
# Le faux de la copie écrit le journal des appels (aux/run_worktree.txt : « <arguments> » puis main du dépôt courant) et répond 8 à « status » quand aux/derriere existe, sinon 0 ; sinon le code de aux/code-run.txt.
STUB_COPIE = ('#!/bin/bash\nL="%s"\n{ echo "$@"; git -C "$PWD" rev-parse main; } >> "$L"\necho "${PMZILLA_RUN_DEPOT-}" >> "$(dirname "$L")/depot-run.txt"\n'
              'if [ "${1-}" = status ]; then [ -f "$(dirname "$L")/statut" ] && exit "$(cat "$(dirname "$L")/statut")"; [ -f "$(dirname "$L")/derriere" ] && exit 8; exit 0; fi\n[ -f "%s" ] && exit "$(cat "%s")"\nexit 0\n')
VIDE_VOIE = {"code": 0, "stdout": json.dumps({"format": 1, "chemins": [], "raison": None})}
DEFAUTS = {
    "voie_protegee": VIDE_VOIE,
    "route_r2": {"code": 0, "stdout": json.dumps({"format": 1, "causes": [], "raison": None})},
    "sans_code": {"code": 1, "stdout": json.dumps({"format": 1, "sans_code": False, "chemins_code": ["tools/x.py"], "raison": None})},
    "copie_epinglee": {"code": 0, "stdout": json.dumps({"format": 1, "commit": "0" * 40, "source": "nuit", "raison": None})},
}


class Banc(base.Dossier):
    """Le dossier des outils figés jetable, un dépôt de travail (main, historique, branche), son origine nue, de fausses copies figées des quatre outils de contrôle, un faux run_worktree.sh."""

    def setUp(self):
        super().setUp()
        self.fichier_gere = self.aux / "managed-settings.d" / "50-pmzilla-bac-a-sable.json"
        self.ecrire(self.fichier_gere, "{}\n")
        self.ecrire_conf(trunk="actif", bac_a_sable=self.fichier_gere)
        self.depot()
        self.installer()

    # --- construction -------------------------------------------------------------------------------------------------------------
    def installer(self, texte=None):
        self.assertTrue((SOURCE / ENVELOPPE).is_file(), f"tools/outils_figes/{ENVELOPPE} est à poser")
        chemin = self.figes / ENVELOPPE
        chemin.write_text((SOURCE / ENVELOPPE).read_text(encoding="utf-8") if texte is None else texte, encoding="utf-8")
        chemin.chmod(0o755)
        for nom in OUTILS_FIGES_COPIE:
            self.ecrire(self.figes / "copie" / "tools" / f"{nom}.py", FAUX.format(aux=str(self.aux), nom=nom, defaut=DEFAUTS[nom]))
        self.ecrire(self.figes / "copie" / "tools" / "run_worktree.sh", STUB_COPIE % (self.aux / "run_worktree.txt", self.aux / "code-run.txt", self.aux / "code-run.txt"))
        aide.poser_pousser_main(self)     # fix/porte-nouvelle : refus_tronc.py (doublure) et finish_lock.sh (le vrai) que l'enveloppe lit désormais dans la copie figée ; refait le relevé
        self.releve()

    def git(self, *args):
        return base.git(*args, cwd=self.workspace)

    def commit(self, chemin, texte, message=None):
        self.ecrire(self.workspace / chemin, texte)
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message or chemin)
        return self.git("rev-parse", "HEAD")

    def depot(self):
        """main = c0 (poussé à l'origine), une branche d'avance BRANCHE (un commit), le dépôt revient sur main."""
        self.git("init", "-q")
        self.git("symbolic-ref", "HEAD", "refs/heads/main")
        self.git("config", "user.name", "t")
        self.git("config", "user.email", "t@example.org")
        self.git("init", "-q", "--bare", str(self.base / "origine.git"))
        self.git("remote", "add", "origin", str(self.base / "origine.git"))
        base.git("symbolic-ref", "HEAD", "refs/heads/main", cwd=self.base / "origine.git")   # sans cela, la tête de l'origine est « master » et un clone n'a aucune branche : le banc, pas l'enveloppe, serait refusé
        self.ecrire(self.workspace / "tools" / "run_worktree.sh", STUB_RUN % (self.aux / "run_session.txt", self.aux / "code-run.txt", self.aux / "code-run.txt"))   # le run_worktree.sh de la session : un canari (G4), son journal est run_session.txt
        for nom in OUTILS_FIGES_COPIE:   # l'outil du dépôt ne doit jamais être lancé : un canari qui note son lancement et dit « tout est vert »
            self.ecrire(self.workspace / "tools" / f"{nom}.py", CANARI.format(marque=str(self.aux / "canari.txt"), sortie=DEFAUTS[nom]["stdout"]))
        self.ecrire(self.workspace / "f.txt", "a\nb\nc\n")
        self.c0 = self.commit("README.md", "base\n", "initial")
        self.git("push", "-q", "origin", "main")
        self.git("checkout", "-q", "-b", BRANCHE)
        self.sommet = self.commit("tools/exemple.py", "x = 1\n", "branche")
        self.git("checkout", "-q", "main")
        self.main_avant = self.main()
        self.mettre_a_jour_vert(self.c0)

    def main(self):
        return self.git("rev-parse", "main")

    def origine(self):
        return base.git("rev-parse", "main", cwd=self.base / "origine.git")

    def arbre(self, rev=None):
        return self.git("rev-parse", (rev or self.sommet) + "^{tree}")

    def reponse(self, nom, code=None, stdout=None, **json_):
        rep = dict(DEFAUTS[nom])
        if code is not None:
            rep["code"] = code
        if stdout is not None:
            rep["stdout"] = stdout
        elif json_:
            rep["stdout"] = json.dumps(json_)
        (self.aux / f"rep-{nom}.json").write_text(json.dumps(rep), encoding="utf-8")

    def mettre_a_jour_vert(self, commit):
        self.reponse("copie_epinglee", commit=commit, format=1, source="nuit", raison=None)

    def voie(self, chemins):
        self.reponse("voie_protegee", code=1, format=1, chemins=chemins, raison=None)

    def sans_code(self, vrai):
        self.reponse("sans_code", code=0 if vrai else 1, format=1, sans_code=vrai, chemins_code=[] if vrai else ["tools/x.py"], raison=None)

    def appels(self):
        p = self.aux / "appels.jsonl"
        return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines()] if p.exists() else []

    def appels_run(self):
        p = self.aux / "run_worktree.txt"
        return p.read_text(encoding="utf-8").splitlines() if p.exists() else []

    def ligne_poussees(self):
        p = self.donnees / "trunk" / "poussees.tsv"
        return [l for l in p.read_text(encoding="utf-8").splitlines() if l.strip()] if p.exists() else []

    # --- enregistrements ---------------------------------------------------------------------------------------------------------------
    def selection(self, arbre=None, verdict="vert", mode="actif", suites=("outils_figes",), champ_arbre=None, nom_arbre=None):
        arbre = arbre or self.arbre()
        d = self.donnees / "selection"
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{nom_arbre or arbre}.json").write_text(json.dumps({"format": 1, "arbre": champ_arbre or arbre, "mode": mode, "verdict": verdict, "plancher": list(suites), "ajouts": [],
                                                                  "coupes": [], "suites": list(suites), "complete": False, "raison": None}), encoding="utf-8")

    def revue(self, arbre=None, verdict="vert", champ_arbre=None, nom_arbre=None):
        arbre = arbre or self.arbre()
        d = self.donnees / "revue-poussee"
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{nom_arbre or arbre}.json").write_text(json.dumps({"format": 1, "arbre": champ_arbre or arbre, "verdict": verdict, "constats": [], "tour": 1}), encoding="utf-8")

    def releve_vert(self, arbre=None, verdict="vert"):
        """Le relevé avant poussée de l'arbre exact du sommet (change test-strategy-simple-push, D3 : écrit par la poussée à blanc ; ici posé par le banc)."""
        arbre = arbre or self.arbre()
        d = self.donnees / "ci" / "avant-poussee"
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{arbre}.json").write_text(json.dumps({"format": 1, "arbre": arbre, "base": self.c0, "debut": "2026-12-16T08:00:00Z", "duree_s": 42.5, "gardes": [{"suite": "secret_scan", "code": 0}],
                                                     "produit": {"lancees": ["outils_figes"], "coupees": []}, "masquage": None, "verdict": verdict}), encoding="utf-8")

    def prets(self):
        """[16/12, D4] Les enregistrements verts de l'arbre exact du sommet : le relevé avant poussée et la revue d'Argus (lue seulement si la plage touche la liste sensible). Plus de sélection : le juge est retiré."""
        self.releve_vert()
        self.revue()

    def marque_nuit(self, contenu=None):
        d = self.donnees / "ci"
        d.mkdir(parents=True, exist_ok=True)
        (d / "preuve-nuit-rouge").write_text(contenu or f"{NUIT} rouge {self.main_avant}\n", encoding="utf-8")

    def va(self, *args):
        return self.lance(ENVELOPPE, *args, cwd=self.workspace)

    # --- assertions ---------------------------------------------------------------------------------------------------------------------
    def sortie(self, r):
        return r.stdout + r.stderr

    def refus(self, r, code, phrase=None):
        """Refusé : le code, la phrase, main local et origine inchangés, run_worktree.sh non lancé, aucune ligne au dossier du tronc, aucun nom de branche imprimé."""
        self.assertEqual(r.returncode, code, self.sortie(r))
        if phrase:
            self.assertIn(phrase, self.sortie(r))
        self.assertTrue(r.stderr.strip(), "un refus s'explique")
        self.assertEqual(self.main(), self.main_avant, "main local a bougé")
        self.assertEqual(self.origine(), self.main_avant, "l'origine a bougé")
        # D10 (rattrapage, revue d'Argus tour 2 F3 ; arbitrage d'Ulysse) : le banc laisse le dossier d'exécution à jour (le faux run_worktree.sh répond 0 à « status »). Les appels à run sont donc EXACTEMENT
        # aucun, ou le seul « status » du rattrapage (une lecture, avec le main du moment) : jamais un « update », jamais autre chose. Le retard est testé dans test_enveloppe_pousser_main_rattrapage.py.
        tous = self.appels_run()
        neufs, self._lus_run = tous[getattr(self, "_lus_run", 0):], len(tous)   # un banc peut lancer l'enveloppe plusieurs fois : chaque appel est jugé seul, jamais « ignorer les status »
        self.assertIn(neufs, ([], ["status", self.main_avant]), "run_worktree.sh : autre chose que le seul status du rattrapage")
        self.assertNotIn("poussee", [c for l in self.ligne_poussees() for c in l.split("\t")], "un refus n'écrit jamais la cause « poussee »")   # [16/12, D4] un refus après le verrou de fin écrit une ligne de journal par cause ; son contenu est jugé dans test_enveloppe_pousser_main_allegee.py
        self.assertNotIn(SECRET, self.sortie(r))

    def pousse(self, r):
        self.assertEqual(r.returncode, 0, self.sortie(r))
        self.assertEqual(self.main(), self.sommet)
        self.assertEqual(self.origine(), self.sommet)
        self.assertNotIn(SECRET, self.sortie(r))


class Activation(Banc):
    def test_cle_absente_refuse_tout_95_avant_les_arguments(self):
        self.ecrire_conf(bac_a_sable=self.fichier_gere)   # sans la clé trunk
        self.releve()
        self.prets()
        for args in ((BRANCHE,), (), ("main",), ("revert", "a" * 40), ("revert-au-vert",), (BRANCHE, "extra")):
            with self.subTest(args=args):
                self.refus(self.va(*args), 95, "pas encore en service : trunk non activé")
        self.assertEqual(self.appels(), [])

    def test_une_autre_valeur_de_la_cle_refuse(self):
        self.prets()
        for valeur in ("oui", "inactif", "ombre", "", "Actif", "actif;"):
            with self.subTest(valeur=valeur):
                self.ecrire_conf(trunk=valeur, bac_a_sable=self.fichier_gere)
                self.releve()
                self.refus(self.va(BRANCHE), 95, "pas encore en service : trunk non activé")

    def test_empreinte_de_l_enveloppe_differente_97_avec_ou_sans_la_cle(self):
        for cle in ("actif", None):
            with self.subTest(cle=cle):
                self.ecrire_conf(trunk=cle, bac_a_sable=self.fichier_gere)
                self.releve()
                chemin = self.figes / ENVELOPPE
                texte = chemin.read_text(encoding="utf-8")
                chemin.write_text(texte + "\n# modifié\n", encoding="utf-8")
                r = self.va(BRANCHE)
                self.assertEqual(r.returncode, 97, self.sortie(r))
                self.assertEqual(self.main(), self.main_avant)
                chemin.write_text(texte, encoding="utf-8")

    def test_un_outil_de_la_copie_figee_modifie_donne_97_et_rien_ne_bouge(self):
        self.prets()
        for nom in OUTILS_FIGES_COPIE:
            with self.subTest(outil=nom):
                chemin = self.figes / "copie" / "tools" / f"{nom}.py"
                texte = chemin.read_text(encoding="utf-8")
                chemin.write_text(texte + "\n# modifié\n", encoding="utf-8")
                r = self.va(BRANCHE)
                self.assertEqual(r.returncode, 97, self.sortie(r))
                self.assertEqual(self.main(), self.main_avant)
                self.assertEqual(self.origine(), self.main_avant)
                chemin.write_text(texte, encoding="utf-8")


class Arguments(Banc):
    def test_formes_refusees_96_et_rien_n_est_lance(self):
        self.prets()
        mauvaises = [(), (BRANCHE, "main"), (BRANCHE, "extra"), ("",), ("main",), ("-x",), ("a..b",), ("a b",), ("origin/main",), ("refs/heads/main",), ("$(id)",), ("x;y",),
                     ("inconnue/branche",), ("revert",), ("revert", "abc"), ("revert", "A" * 40), ("revert", "a" * 39), ("revert", "a" * 41), ("revert", "g" * 40), ("revert", "a" * 40, "x"),
                     ("revert-au-vert", "x"), ("revert-au-vert", "a" * 40)]
        for args in mauvaises:
            with self.subTest(args=args):
                self.refus(self.va(*args), 96)
        self.assertEqual(self.appels(), [])

    def test_phrases_des_arguments(self):
        self.assertIn("argument refusé : branche", self.sortie(self.va("-x")))
        self.assertIn("argument refusé : branche", self.sortie(self.va("revert", "abc")))   # [16/12, D4] la forme « revert » est retirée : toute autre forme est refusée comme une branche inconnue (96)

    def test_verrou_de_fin_vivant_95_illisible_95_perime_passe(self):
        self.prets()
        verrou = self.workspace / ".git" / "pmzilla-fin-en-cours"
        verrou.mkdir()
        (verrou / "pid").write_text(str(os.getpid()) + "\n", encoding="utf-8")
        self.refus(self.va(BRANCHE), 95)
        (verrou / "pid").unlink()
        self.refus(self.va(BRANCHE), 95)   # sans pid : échec fermé
        mort = subprocess.Popen(["true"])
        mort.wait()
        (verrou / "pid").write_text(str(mort.pid) + "\n", encoding="utf-8")
        self.pousse(self.va(BRANCHE))

    def test_depot_hors_de_main_95(self):
        self.prets()
        self.git("checkout", "-q", "-b", "autre")
        self.refus(self.va(BRANCHE), 95)
        self.assertEqual(self.git("symbolic-ref", "--short", "HEAD"), "autre")



class Avance(Banc):
    def test_pas_d_avance_rapide_95_et_avant_la_voie_protegee(self):
        self.prets()
        self.voie(["db/migrations/001.sql"])
        self.git("checkout", "-q", "main")
        self.commit("autre.md", "main a avance\n")
        self.git("push", "-q", "origin", "main")
        self.main_avant = self.main()
        r = self.va(BRANCHE)
        self.refus(r, 95, "poussée refusée : pas d'avance rapide (git rebase main)")
        self.assertEqual([a["outil"] for a in self.appels()], [], "aucun contrôle ne tourne avant l'avance rapide")


class VoieProtegee(Banc):
    """[16/12, change test-strategy-simple-push, D4, D5] La plage qui touche la liste sensible n'est plus renvoyée en 91 vers fusionner_protegee.sh (retirée) : elle exige la revue d'Argus verte de l'arbre exact (95, « chemin sensible sans revue d'Argus verte »).
    Les appels depuis la copie figée, le doute qui refuse et l'ordre avec la route R2 sont gardés ; le 91 est celui, réduit, de refus_tronc (test_enveloppe_pousser_main_voie91.py)."""
    SANS_REVUE = "pousser_main : chemin sensible sans revue d'Argus verte pour l'arbre"

    def test_chemins_sensibles_sans_revue_95_phrase_et_appel_depuis_la_copie_figee(self):
        self.releve_vert()
        self.voie(["db/migrations/001.sql", "tools/flow_views.py"])
        self.refus(self.va(BRANCHE), 95, self.SANS_REVUE)
        appel = [a for a in self.appels() if a["outil"] == "voie_protegee"][0]
        self.assertTrue(appel["isole"], "sous python3 -I")
        self.assertEqual(Path(appel["cwd"]).resolve(), self.workspace.resolve())
        self.assertRegex(appel["argv"][0], r"^(main|[0-9a-f]{40})\.\.\." + self.sommet + "$")
        self.assertIn("--json", appel["argv"])
        self.assertFalse((self.aux / "canari.txt").exists(), "l'outil du dépôt a été lancé au lieu de la copie figée")

    def test_calcul_impossible_ou_illisible_refuse_95_et_rien_n_est_pousse(self):
        self.prets()
        cas = {"code 4": dict(code=4, stdout=json.dumps({"format": 1, "chemins": None, "raison": "liste illisible"})),
               "code 2": dict(code=2, stdout=""), "sortie vide": dict(code=0, stdout=""), "sortie non JSON": dict(code=0, stdout="pas du json"),
               "raison présente": dict(code=0, stdout=json.dumps({"format": 1, "chemins": [], "raison": "impossible"})),
               "code 0 mais chemins": dict(code=0, stdout=json.dumps({"format": 1, "chemins": ["a"], "raison": None})),
               "format inconnu": dict(code=0, stdout=json.dumps({"format": 2, "chemins": [], "raison": None}))}
        for nom, rep in cas.items():
            with self.subTest(cas=nom):
                self.reponse("voie_protegee", **rep)
                self.refus(self.va(BRANCHE), 95, "classement de la plage impossible")      # le doute refuse (avant : 91)

    def test_la_route_r2_passe_avant_la_voie_et_le_releve(self):
        self.voie(["tools/flow_views.py"])
        self.reponse("route_r2", code=1, format=1, causes=["règle deny retirée : x"], raison=None)
        self.refus(self.va(BRANCHE), 92)   # ni relevé ni revue enregistrés : la route R2 refuse la première

    def test_hors_de_la_voie_la_poussee_continue(self):
        self.prets()
        self.pousse(self.va(BRANCHE))


class RouteR2(Banc):
    def test_cause_92_phrase_et_appel_depuis_la_copie_figee(self):
        self.prets()
        self.reponse("route_r2", code=1, format=1, causes=["règle deny retirée : Bash(dd:*)"], raison=None)
        self.refus(self.va(BRANCHE), 92, "renvoi en route R2 : règle deny retirée : Bash(dd:*)")
        appel = [a for a in self.appels() if a["outil"] == "route_r2"][0]
        self.assertTrue(appel["isole"])
        self.assertEqual(Path(appel["cwd"]).resolve(), self.workspace.resolve())
        self.assertRegex(appel["argv"][0], r"\.\.\." + self.sommet + "$")
        self.assertFalse((self.aux / "canari.txt").exists())

    def test_calcul_impossible_ou_illisible_92(self):
        self.prets()
        cas = {"code 4": dict(code=4, stdout=json.dumps({"format": 1, "causes": None, "raison": "illisible"})), "sortie vide": dict(code=0, stdout=""),
               "non JSON": dict(code=0, stdout="x"), "raison présente": dict(code=0, stdout=json.dumps({"format": 1, "causes": [], "raison": "impossible"}))}
        for nom, rep in cas.items():
            with self.subTest(cas=nom):
                self.reponse("route_r2", **rep)
                self.refus(self.va(BRANCHE), 92)

    def test_la_route_r2_passe_avant_les_verdicts(self):
        self.reponse("route_r2", code=1, format=1, causes=["crochet changé ou retiré : PreToolUse"], raison=None)
        self.refus(self.va(BRANCHE), 92)


class Verdicts(Banc):
    """[16/12, D4] Plus de sélection ni de « sans code » : retirés avec le juge (cas retirés : sélection absente, non verte, d'un autre arbre, illisible, lien symbolique ; « sans code » vrai, en échec ; ordre sélection avant revue).
    Restent, adaptés à la plage sensible, les cas de la revue d'Argus de l'arbre exact et la course."""
    REV = "pousser_main : chemin sensible sans revue d'Argus verte pour l'arbre"

    def setUp(self):
        super().setUp()
        self.releve_vert()
        self.voie(["tools/flow_views.py"])        # plage sensible : la revue est exigée

    def test_plage_sensible_sans_revue_ou_revue_non_verte_95(self):
        self.refus(self.va(BRANCHE), 95, self.REV)
        for verdict in ("rouge", "absent", "sans-objet", "", "Vert"):
            with self.subTest(verdict=verdict):
                self.revue(verdict=verdict)
                self.refus(self.va(BRANCHE), 95, self.REV)

    def test_revue_d_un_autre_arbre_ou_illisible_95(self):
        self.revue(arbre="c" * 40)
        self.refus(self.va(BRANCHE), 95, self.REV)
        self.revue(champ_arbre="c" * 40)
        self.refus(self.va(BRANCHE), 95, self.REV)
        (self.donnees / "revue-poussee" / f"{self.arbre()}.json").write_text("{x", encoding="utf-8")
        self.refus(self.va(BRANCHE), 95, self.REV)

    def test_une_revue_verte_suffit_pour_une_plage_sensible_et_une_revue_rouge_n_empeche_pas_une_plage_ordinaire(self):
        self.revue()
        self.pousse(self.va(BRANCHE))

    def test_une_revue_rouge_n_empeche_pas_une_plage_ordinaire(self):
        self.reponse("voie_protegee", **VIDE_VOIE)
        self.revue(verdict="rouge")
        self.pousse(self.va(BRANCHE))

    def test_la_course_la_branche_avance_pendant_les_controles(self):
        """Le relevé et la revue sont ceux de l'arbre du sommet lu au départ : main ne prend jamais le sommet arrivé après le contrôle."""
        self.prets()
        (self.aux / "effet-voie_protegee.json").write_text(json.dumps({"ws": str(self.workspace), "branche": BRANCHE}), encoding="utf-8")   # [16/12] « sans_code » n'est plus lancé : la voie l'est, après la route R2
        r = self.va(BRANCHE)
        nouveau = self.git("rev-parse", BRANCHE)
        self.assertNotEqual(nouveau, self.sommet, "la course n'a pas eu lieu")
        self.assertIn(self.main(), (self.main_avant, self.sommet), self.sortie(r))
        self.assertNotEqual(self.main(), nouveau)
        self.assertIn(self.origine(), (self.main_avant, self.sommet))
        self.assertNotEqual(self.origine(), nouveau)


class Poussee(Banc):
    def test_succes_avance_rapide_push_run_une_fois_et_une_ligne_de_registre(self):
        self.prets()
        r = self.va(BRANCHE)
        self.pousse(r)
        self.assertEqual(self.git("rev-list", "--merges", "main"), "", "aucun commit de fusion")
        self.assertEqual(self.appels_run(), ["status", self.main_avant, "update", self.sommet], "le rattrapage (status), puis update une fois, après la fusion")
        self.assertIn("dossier d'exécution : code 0", self.sortie(r))
        lignes = self.ligne_poussees()
        self.assertEqual(len(lignes), 1, lignes)
        champs = lignes[0].split("\t")
        self.assertEqual(len(champs), 8, champs)      # [16/12, D4] date, forme, main avant, main après, arbre court, cause, durée du relevé, durée de l'enveloppe
        self.assertTrue(champs[0].strip() and champs[1].strip())
        self.assertNotIn("revert", champs[1])
        self.assertEqual(champs[2:4], [self.main_avant, self.sommet])
        self.assertEqual(champs[5], "poussee")
        self.assertTrue(self.arbre().startswith(champs[4]))
        self.assertNotIn(SECRET, lignes[0])
        self.assertEqual([a["outil"] for a in self.appels()].count("voie_protegee"), 1)

    def test_le_code_du_dossier_d_execution_est_imprime_et_l_enveloppe_rend_0(self):
        self.prets()
        (self.aux / "code-run.txt").write_text("7\n", encoding="utf-8")
        r = self.va(BRANCHE)
        self.pousse(r)
        self.assertIn("dossier d'exécution : code 7", self.sortie(r))

    def test_aucune_ligne_ne_nomme_la_branche_dans_aucun_refus(self):
        for prepare in (lambda: None, self.prets):
            prepare()
            self.assertNotIn(SECRET, self.sortie(self.va(BRANCHE)))
            self.git("checkout", "-q", "main")
            self.git("reset", "-q", "--hard", self.main_avant)
            self.base_git_origine_reset()

    def base_git_origine_reset(self):
        base.git("update-ref", "refs/heads/main", self.main_avant, cwd=self.base / "origine.git")

    def test_refus_du_depot_distant_94(self):
        self.prets()
        hook = self.base / "origine.git" / "hooks" / "pre-receive"
        hook.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
        hook.chmod(0o755)
        r = self.va(BRANCHE)
        self.assertEqual(r.returncode, 94, self.sortie(r))
        m = re.search(r"poussée refusée par le dépôt distant : main local avancé de ([0-9a-f]{7,40}) à ([0-9a-f]{7,40})", self.sortie(r))
        self.assertIsNotNone(m, self.sortie(r))
        self.assertTrue(self.main_avant.startswith(m.group(1)) and self.sommet.startswith(m.group(2)), m.groups())
        self.assertEqual(self.main(), self.sommet, "l'avance locale reste et est rapportée")
        self.assertEqual(self.origine(), self.main_avant)
        self.assertEqual(self.appels_run(), ["status", self.main_avant])   # le rattrapage seul : la poussée refusée ne met rien à jour
        self.assertEqual(self.ligne_poussees(), [])
        self.assertNotIn(SECRET, self.sortie(r))

    def test_jamais_de_coup_de_force_un_main_distant_avance_est_refuse_et_garde(self):
        self.prets()
        clone = self.base / "clone"
        base.git("clone", "-q", str(self.base / "origine.git"), str(clone), cwd=self.base)
        (clone / "ailleurs.md").write_text("autre\n", encoding="utf-8")
        base.git("add", "-A", cwd=clone)
        base.git("commit", "-q", "-m", "distant avance", cwd=clone, env_extra={})
        base.git("push", "-q", "origin", "HEAD:refs/heads/main", cwd=clone)
        distant = self.origine()
        r = self.va(BRANCHE)
        self.assertEqual(r.returncode, 94, self.sortie(r))
        self.assertEqual(self.origine(), distant, "un push forcé aurait écrasé le main distant")
        self.assertNotIn(SECRET, self.sortie(r))


class Texte(unittest.TestCase):
    def setUp(self):
        self.assertTrue((SOURCE / ENVELOPPE).is_file(), f"tools/outils_figes/{ENVELOPPE} est à poser")
        self.texte = (SOURCE / ENVELOPPE).read_text(encoding="utf-8")
        self.code = "\n".join(l for l in self.texte.splitlines() if not l.lstrip().startswith("#"))

    def test_dans_la_liste_fermee_avec_ses_dependances(self):
        lignes = [l.strip() for l in (SOURCE / "liste.txt").read_text(encoding="utf-8").splitlines()]
        self.assertIn(f"E {ENVELOPPE}", lignes)
        for outil in ("voie_protegee", "sans_code", "route_r2", "copie_epinglee"):
            self.assertIn(f"C tools/{outil}.py", lignes, outil)

    def test_ne_force_jamais_et_ne_fusionne_qu_en_avance_rapide(self):
        for interdit in ("--force", "--no-verify", "sh -c", "eval ", "reset --hard", "git branch -D", "--delete", "push -f", "push --mirror", "--tags", "--force-with-lease", "+refs/", "--no-ff"):
            self.assertNotIn(interdit, self.code, interdit)
        for ligne in self.code.splitlines():
            if re.search(r"\bmerge\b", ligne) and "git" in ligne:
                self.assertIn("--ff-only", ligne, ligne)
        pousses = [l for l in self.code.splitlines() if re.search(r"\bpush\b", l) and "git" in l]
        self.assertTrue(pousses, "l'enveloppe pousse main")
        for l in pousses:
            self.assertIn(":refs/heads/main", l, l)
            self.assertIn("origin", l, l)

    def test_la_relance_sous_env_i_les_empreintes_et_python_isole(self):
        self.assertIn("exec /usr/bin/env -i", self.texte)
        self.assertRegex(self.code, r"fige_verifier\s+pousser_main\.sh\s+enveloppe\.sh\s+dossiers\.conf")
        self.assertRegex(self.code, r"python3?\s+-I")

    def test_syntaxe_bash_et_pas_de_bashismes_recents(self):
        r = subprocess.run(["/bin/bash", "-n", str(SOURCE / ENVELOPPE)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        for interdit in ("mapfile", "readarray", "declare -A", ",,}", "^^}"):
            self.assertNotIn(interdit, self.code, interdit)

    def test_aucune_ligne_d_impression_ne_reprend_la_branche(self):
        for ligne in self.code.splitlines():
            if re.search(r"\b(printf|echo|fige_dire|fige_etat_refuse|fige_refuse)\b", ligne):
                self.assertNotRegex(ligne, r"\$\{?branche\b", ligne)






if __name__ == "__main__":
    unittest.main()
