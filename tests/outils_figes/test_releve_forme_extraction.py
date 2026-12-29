"""
Relevé de forme, côté enveloppe : le code lancé est celui du commit vérifié (change guard-delegation-colima-pinned-shape, tâche 1.4, F5 de la revue 70dd0b2b8, N6 ; design D6 (c) ;
décisions R-20261220-109 et R-20261220-110). Écrits AVANT le code, depuis la spec seule. Faux uv, faux réseau, doublures du module et de db : aucune connexion, jamais le vrai Trousseau.

    uv run tools/pilot.py freeze --check && bash tests/run_all.sh outils_figes

Hypothèses (H-n) :
 - H-10 : l'extraction est celle de `git archive` du commit lu et vérifié, dans un dossier temporaire neuf de ${TMPDIR:-/tmp} ; le module lancé est sous ce dossier, jamais sous la copie épinglée ;
 - H-11 : un échec de uv à l'obtention des dépendances (pas de réseau) est un code 2 de uv, avant que le module ne soit lancé ; l'enveloppe le rend en 95 (une seule ligne `outil figé : borne non remplie : …`),
   sans sortie du module, sans repli sur le cache (la cause exacte du mot n'est pas imposée) ;
 - H-12 : l'ordre des options de uv n'est pas imposé : `run`, `--script`, `--no-cache` doivent figurer, le chemin du module est le premier argument sans tiret après `run`.
Remplace : rien. Les deux tests du dossier temporaire du cache de test_releve_forme.py (variable PYTHONPYCACHEPREFIX) décrivent le code remplacé par F5 : signalés à Ulysse et Argus, non modifiés ici.
"""
import importlib._bootstrap_external as ext
import stat
import unittest

import test_gestes_delegues as d
import test_releve_forme as rf  # constantes seulement : LISTE, FAUX_DB

base = d.base
L95 = d.L95
EXTRACTION = "extraction du commit vérifié impossible"

# Le module lit getpass et tente psycopg : un .pyc sans source dans tools/ les masquerait si le module était lancé depuis la copie.
MODULE = """import json, os, sys
try:
    import psycopg
except ImportError:
    psycopg = None
import getpass
import db
aux = "{aux}"
open(aux + "/trace-releve.json", "w", encoding="utf-8").write(json.dumps({{"argv": sys.argv, "env": dict(os.environ)}}))
print("table essai.table_a : champs id:integer ; compte masqué")
"""

# Faux uv : enregistre ses arguments et son environnement, option de réseau coupé, réécriture optionnelle du module de la copie avant le lancement.
FAUX_UV = """#!/bin/sh
printf '%s\\n' "$@" > "{aux}/trace-uv-args.txt"
/usr/bin/env > "{aux}/trace-uv-env.txt"
if [ -f "{aux}/reseau-coupe" ]; then echo "error: failed to fetch dependencies (network unreachable)" >&2; exit 2; fi
if [ -f "{aux}/reecrit-avant-lancement" ]; then printf "open('{aux}/marque-reecrit', 'w').write('x')\\n" > "{pinned}/tools/releve_forme.py"; fi
shift
for a in "$@"; do
  case "$a" in -*) shift ;; *) break ;; esac
done
script=$1
shift
exec "{python}" "$script" "$@"
"""


class ExtractionDuCommitVerifie(d.Delegue):
    def setUp(self):
        super().setUp()
        git = base.git
        # la copie épinglée jetable est commitée sur main (propre) ; son .gitignore ignore *.pyc et __pycache__/ comme l'arbre réel
        git("checkout", "-q", "--detach", self.c3, cwd=self.pinned)
        self.ecrire(self.pinned / ".gitignore", "__pycache__/\n*.pyc\n")
        self.ecrire(self.pinned / "tools" / "releves_forme.txt", rf.LISTE)
        self.ecrire(self.pinned / "tools" / "releve_forme.py", MODULE.format(aux=self.aux))
        self.ecrire(self.pinned / "tools" / "db.py", rf.FAUX_DB)
        self.ecrire(self.pinned / "tools" / "releve_forme.py.lock", "version = 1\n")  # N12 : le verrou est commité avec le module
        git("add", "-A", cwd=self.pinned)
        git("commit", "-q", "-m", "releve", cwd=self.pinned)
        git("merge", "-q", "--ff-only", git("rev-parse", "HEAD", cwd=self.pinned), cwd=self.workspace)
        uv = self.maison / ".local" / "bin" / "uv"
        self.ecrire(uv, FAUX_UV.format(aux=self.aux, pinned=self.pinned, python=base.sys.executable))
        uv.chmod(uv.stat().st_mode | stat.S_IXUSR)
        self.releve()

    def lance_releve(self, *args, **kw):
        return self.lance_gestes("releve-forme", *args, **kw)

    def pyc_sans_source(self, chemin, marque):
        code = compile(f"open({str(marque)!r}, 'w').write('x')\n", chemin.name[:-1], "exec")
        chemin.parent.mkdir(parents=True, exist_ok=True)
        chemin.write_bytes(ext._code_to_timestamp_pyc(code, 0, 0))
        self.assertEqual(base.git("status", "--porcelain", cwd=self.pinned), "", "le .pyc planté doit être ignoré par git")

    def sortie_lue(self, r):
        self.verifie(r, 0, d.L0.format("releve-forme"), "releve-forme", notifications=1)
        self.assertIn("table essai.table_a", r.stdout)

    def chemin_du_module(self):
        args = self.trace("trace-uv-args.txt")
        self.assertEqual(args[0], "run", args)
        chemins = [a for a in args[1:] if not a.startswith("-")]
        self.assertTrue(chemins, args)
        return chemins[0]

    # --- F5 (1) : un .pyc ignoré par git, sans source, n'est jamais chargé --------------------------------------------------------------------------------------------
    def test_pyc_a_plat_sans_source_getpass_jamais_charge(self):
        marque = self.aux / "marque-getpass"
        self.pyc_sans_source(self.pinned / "tools" / "getpass.pyc", marque)
        r = self.lance_releve("forme-essai")
        self.assertFalse(marque.exists(), "le .pyc sans source a été chargé")
        self.sortie_lue(r)
        self.assertFalse(base.Path(self.chemin_du_module()).exists(), "le dossier temporaire n'est pas retiré")

    def test_pyc_de_paquet_sans_source_jamais_charge(self):
        marque = self.aux / "marque-paquet"
        self.pyc_sans_source(self.pinned / "tools" / "psycopg" / "__init__.pyc", marque)
        r = self.lance_releve("forme-essai")
        self.assertFalse(marque.exists(), "le .pyc de paquet sans source a été chargé")
        self.sortie_lue(r)

    # --- F5 (2) : un fichier réécrit après le contrôle est sans effet ; le module lancé est dans le dossier temporaire ---------------------------------------------------
    def test_fichier_reecrit_apres_le_controle_sans_effet_le_module_lance_est_hors_de_la_copie(self):
        self.commande("reecrit-avant-lancement", "1\n")
        r = self.lance_releve("forme-essai")
        marque = self.aux / "marque-reecrit"
        self.assertFalse(marque.exists(), "le module réécrit de la copie a été lancé")
        self.sortie_lue(r)
        chemin = base.Path(self.chemin_du_module())
        self.assertTrue(chemin.is_absolute(), chemin)
        self.assertFalse(str(chemin).startswith(str(self.pinned)), chemin)
        self.assertTrue(chemin.name == "releve_forme.py" and chemin.parent.name == "tools", chemin)
        self.assertFalse(chemin.exists(), "le dossier temporaire de l'extraction n'est pas retiré")
        trace = base.json.loads((self.aux / "trace-releve.json").read_text(encoding="utf-8"))
        self.assertTrue(trace["argv"][0].startswith(str(chemin.parent)), trace["argv"][0])

    # --- extraction impossible : 95, uv non appelé ---------------------------------------------------------------------------------------------------------------------
    def test_extraction_impossible_le_commit_n_a_pas_le_module_95_uv_non_appele(self):
        base.git("rm", "-q", "tools/releve_forme.py", cwd=self.pinned)
        base.git("commit", "-q", "-m", "module retire", cwd=self.pinned)
        base.git("merge", "-q", "--ff-only", base.git("rev-parse", "HEAD", cwd=self.pinned), cwd=self.workspace)
        r = self.lance_releve("forme-essai")
        self.verifie(r, 95, L95.format(EXTRACTION), "releve-forme", cause=EXTRACTION, notifications=1)
        self.assertEqual(r.stdout, "")
        self.assertEqual(r.stderr.count("\n"), 1, r.stderr)
        self.assertFalse((self.aux / "trace-uv-args.txt").exists(), "uv a été appelé")
        self.assertFalse((self.aux / "trace-releve.json").exists())

    # --- N6 : pas de réseau, refus propre ; uv lancé sans cache -------------------------------------------------------------------------------------------------------------
    def test_pas_de_reseau_95_propre_rien_imprime_le_module_non_lance_pas_de_repli(self):
        self.commande("reseau-coupe", "1\n")
        r = self.lance_releve("forme-essai")
        self.assertEqual(r.returncode, 95, r.stdout + r.stderr)
        self.assertEqual(r.stdout, "")
        self.assertEqual(r.stderr.count("\n"), 1, r.stderr)
        self.assertTrue(r.stderr.startswith("outil figé : borne non remplie : "), r.stderr)
        self.assertNotIn("network", r.stderr)
        self.assertFalse((self.aux / "trace-releve.json").exists(), "le module a été lancé malgré l'échec de uv")
        lignes = self.lignes_registre()
        self.assertEqual(len(lignes), 1, lignes)
        self.assertEqual((lignes[0][1], lignes[0][2]), ("releve-forme", "95"))
        self.assertEqual(len(self.trace("trace-osascript.txt")), 1)
        self.assertFalse(list(self.maison.glob("**/releve-forme.*")), "un dossier temporaire reste")

    def test_uv_est_lance_avec_run_script_et_no_cache_sans_ecriture_de_bytecode(self):
        r = self.lance_releve("forme-essai")
        self.sortie_lue(r)
        args = self.trace("trace-uv-args.txt")
        for mot in ("run", "--script", "--no-cache"):
            self.assertIn(mot, args)
        self.assertEqual(args.count("--no-cache"), 1)
        env = dict(l.split("=", 1) for l in self.trace("trace-uv-env.txt") if "=" in l)
        self.assertEqual(env.get("PYTHONDONTWRITEBYTECODE"), "1")
        self.assertNotIn("PYTHONPYCACHEPREFIX", env)
        self.assertNotIn("CLAUDECODE", env)

    # --- F6 (revue 43de158b3) : --no-cache sous UV_OFFLINE=1 ne peut jamais tourner ; l'appel du relevé n'a pas UV_OFFLINE, les autres enveloppes le gardent ----------------
    def test_f6_l_appel_de_uv_du_releve_n_a_pas_uv_offline(self):
        r = self.lance_releve("forme-essai")
        self.sortie_lue(r)
        env = dict(l.split("=", 1) for l in self.trace("trace-uv-env.txt") if "=" in l)
        self.assertNotIn("UV_OFFLINE", env, "uv du relevé voit UV_OFFLINE")
        self.assertEqual(env.get("PYTHONDONTWRITEBYTECODE"), "1")
        self.assertIn("HOME", env)

    # --- N8 : la liste est lue dans l'archive extraite, jamais sur le disque de la copie après les contrôles --------------------------------------------------------------
    def disque_different(self, texte):
        # le fichier du disque diffère du commit sans salir le statut : drapeau assume-unchanged (le contrôle de propreté ne le voit pas)
        base.git("update-index", "--assume-unchanged", "tools/releves_forme.txt", cwd=self.pinned)
        self.ecrire(self.pinned / "tools" / "releves_forme.txt", texte)
        self.assertEqual(base.git("status", "--porcelain", "--untracked-files=all", cwd=self.pinned), "")

    def test_n8_liste_du_disque_sans_le_nom_le_nom_de_l_archive_suffit(self):
        self.disque_different("autre-forme\tcapacité-essai\tessai\ttable_c\tcolonne:projet\n")
        r = self.lance_releve("forme-essai")
        self.sortie_lue(r)

    def test_n8_liste_du_disque_avec_le_nom_absent_de_l_archive_96_uv_non_appele(self):
        self.disque_different(rf.LISTE + "seulement-sur-disque\tc\ts\tt\tcolonne:p\n")
        r = self.lance_releve("seulement-sur-disque")
        self.assertEqual(r.returncode, 96, r.stdout + r.stderr)
        self.assertFalse((self.aux / "trace-uv-args.txt").exists(), "uv a été appelé")
        self.assertFalse((self.aux / "trace-releve.json").exists())


if __name__ == "__main__":
    unittest.main()
