"""
Relevé de forme, côté enveloppe : `releve-forme <nom>` (change guard-delegation-colima-pinned-shape, tâche 1.4 pour ce qui ne demande pas de base, 1.5 ; design D1, D2b, D6 ; règle A8).
Écrits AVANT le code, depuis la spec seule. Le module de lecture et la liste sont des doublures placées dans la copie épinglée jetable : aucune connexion n'est ouverte.

    uv run tools/pilot.py freeze --check && bash tests/run_all.sh outils_figes

Interface imposée (hypothèses H-n du compte rendu) :
 - H-6 : l'enveloppe lit la liste <copie épinglée>/tools/releves_forme.txt (jamais celle de l'espace de travail) : un relevé par ligne, des champs séparés par des tabulations :
   nom, capacité, schéma, table, filtre (colonne:<colonne du projet> ou jointure:<colonne>=<table>.<clé>:<colonne du projet>) ; le nom est le premier champ ;
 - H-7 : le module <copie épinglée>/tools/releve_forme.py est lancé avec le nom pour seul argument ; ses codes : 0 fait, 20 liste des projets interdits illisible, 21 table sans filtre,
   22 connexion ou requête en échec ; l'enveloppe les rend en 0, 95, 95 et 98 ; tout autre code non nul rend 98 (releve-echec) ; rien du module n'est imprimé quand son code n'est pas 0.
Remplace : rien. Retrait : avec le bac à sable.
"""
import importlib._bootstrap_external as ext
import stat
import sys
import unittest

import test_gestes_delegues as d

base = d.base
RACINE = base.RACINE
L95 = d.L95
L96_ARG = d.L96_ARG
BORNE_LISTE = "liste des relevés illisible depuis la copie épinglée"
BORNE_INTERDITS = "liste des projets interdits illisible"
BORNE_DEPENDANCES = "module non lancé ou usage refusé"  # F5, H-11, N9 : le code 2 de uv (dépendances non obtenues) ou le CODE_USAGE = 2 du module, indiscernables ; rien n'est lu dans les deux cas
BORNE_FILTRE = "table sans filtre du projet interdit"
LISTE = "forme-essai\tcapacité-essai\tessai\ttable_a\tcolonne:projet\nforme-essai\tcapacité-essai\tessai\ttable_b\tjointure:a_id=table_a.id:projet\nautre-forme\tcapacité-essai\tessai\ttable_c\tcolonne:projet\n"
FAUX_MODULE = """import json, os, sys
import db
aux = "{aux}"
dossier = os.path.dirname(os.path.dirname(os.path.abspath(sys.argv[0])))
open(aux + "/trace-releve.json", "w", encoding="utf-8").write(json.dumps({{"argv": [os.path.abspath(sys.argv[0])] + sys.argv[1:], "env": dict(os.environ), "prefixe_existe": os.path.isdir(dossier),
                                                                          "sans_octets": sys.flags.dont_write_bytecode}}))
print("table essai.table_a : champs id:integer ; compte masqué")
fichier = aux + "/code-releve"
sys.exit(int(open(fichier).read()) if os.path.exists(fichier) else 0)
"""


# Faux uv de F5 (spec c614941bc, D6 c) : `uv run [options] --script <module> <nom>` ; les options (--no-cache, --script) sont sautées, le premier argument sans tiret est le module.
FAUX_UV = """#!/bin/sh
shift
for a in "$@"; do
  case "$a" in -*) shift ;; *) break ;; esac
done
script=$1
shift
exec "{python}" "$script" "$@"
"""

FAUX_DB = "# doublure du module de connexion : importée par le faux module, sert à la preuve du .pyc planté\n"


class ReleveForme(d.Delegue):
    def setUp(self):
        super().setUp()
        # D6, revue b7d57ded8 F4 : l'enveloppe refuse une copie épinglée non propre ou hors de main ; la doublure est donc COMMITÉE sur main (la copie est au sommet de main), propre.
        git = base.git
        git("checkout", "-q", "--detach", self.c3, cwd=self.pinned)
        self.ecrire(self.pinned / ".gitignore", "__pycache__/\n")
        self.ecrire(self.pinned / "tools" / "releves_forme.txt", LISTE)
        self.ecrire(self.pinned / "tools" / "releve_forme.py", FAUX_MODULE.format(aux=self.aux))
        self.ecrire(self.pinned / "tools" / "db.py", FAUX_DB)
        self.ecrire(self.pinned / "tools" / "releve_forme.py.lock", "version = 1\n")  # N12 : le verrou est commité avec le module
        git("add", "-A", cwd=self.pinned)
        git("commit", "-q", "-m", "releve", cwd=self.pinned)
        git("merge", "-q", "--ff-only", git("rev-parse", "HEAD", cwd=self.pinned), cwd=self.workspace)
        # une liste différente dans l'espace de travail (la branche de travail) : un nom qui n'y figure que là reste refusé
        self.ecrire(self.workspace / "tools" / "releves_forme.txt", LISTE + "seulement-en-branche\tc\ts\tt\tcolonne:p\n")
        uv = self.maison / ".local" / "bin" / "uv"
        self.ecrire(uv, FAUX_UV.format(python=sys.executable))
        uv.chmod(uv.stat().st_mode | stat.S_IXUSR)

    def lance_releve(self, *args, **kw):
        return self.lance_gestes("releve-forme", *args, **kw)

    def test_un_releve_nomme_est_lance_depuis_la_copie_epinglee_avec_le_nom_seul(self):
        r = self.lance_releve("forme-essai")
        self.verifie(r, 0, d.L0.format("releve-forme"), "releve-forme", notifications=1)
        self.assertIn("table essai.table_a", r.stdout)
        trace = base.json.loads((self.aux / "trace-releve.json").read_text(encoding="utf-8"))
        self.assertEqual(trace["argv"][1:], ["forme-essai"])
        # F5 : le module tourne depuis l'extraction du commit vérifié, jamais depuis la copie épinglée
        self.assertFalse(base.Path(trace["argv"][0]).resolve().is_relative_to(self.pinned.resolve()), trace["argv"][0])
        self.assertNotIn("CLAUDECODE", trace["env"])

    def test_un_nom_hors_de_la_liste_de_la_copie_epinglee_96_aucune_connexion(self):
        for nom in ("seulement-en-branche", "inconnu", "forme"):
            with self.subTest(nom=nom):
                r = self.lance_releve(nom)
                self.assertEqual((r.returncode, self.ligne(r)), (96, L96_ARG.format("releve-forme")), r.stdout)
                self.assertFalse((self.aux / "trace-releve.json").exists())

    def test_la_forme_du_nom_et_le_nombre_d_arguments_96(self):
        for args in ((), ("forme-essai", "autre-forme"), ("Forme-essai",), ("forme_essai",), ("forme essai",), ("",), ("-forme",), ("forme-essai;ls",), ("../forme-essai",), ("forme-essai\n",)):
            with self.subTest(args=args):
                r = self.lance_releve(*args)
                self.assertEqual((r.returncode, self.ligne(r)), (96, L96_ARG.format("releve-forme")), r.stdout)
                self.assertFalse((self.aux / "trace-releve.json").exists())

    def test_la_liste_absente_ou_illisible_de_la_copie_epinglee_95_aucune_connexion(self):
        (self.pinned / "tools" / "releves_forme.txt").unlink()
        r = self.lance_releve("forme-essai")
        self.verifie(r, 95, L95.format(BORNE_LISTE), "releve-forme", cause=BORNE_LISTE, notifications=1)
        self.assertFalse((self.aux / "trace-releve.json").exists())
        self.registre.unlink()
        (self.aux / "trace-osascript.txt").unlink()
        (self.pinned / "tools" / "releves_forme.txt").mkdir()          # un dossier : illisible
        r = self.lance_releve("forme-essai")
        self.assertEqual((r.returncode, self.ligne(r)), (95, L95.format(BORNE_LISTE)), r.stdout)
        self.assertFalse((self.aux / "trace-releve.json").exists())

    def test_les_codes_du_module_sont_traduits_et_rien_n_est_imprime_en_cas_de_refus(self):
        lignes = ((20, 95, L95.format(BORNE_INTERDITS), BORNE_INTERDITS), (21, 95, L95.format(BORNE_FILTRE), BORNE_FILTRE),
                  (22, 98, d.L98.format("releve-forme"), "releve-echec"), (1, 98, d.L98.format("releve-forme"), "releve-echec"),
                  (2, 95, L95.format(BORNE_DEPENDANCES), BORNE_DEPENDANCES), (255, 98, d.L98.format("releve-forme"), "releve-echec"))
        for code_module, code, ligne, mot in lignes:
            with self.subTest(code_module=code_module):
                for chemin in (self.registre, *self.aux.glob("trace-*")):
                    chemin.unlink(missing_ok=True)
                self.commande("code-releve", f"{code_module}\n")
                r = self.lance_releve("forme-essai")
                self.verifie(r, code, ligne, "releve-forme", cause=mot, notifications=1)
                self.assertEqual(r.stdout, "")

    # --- D6, revue b7d57ded8 F4 et Q-F4a : la copie épinglée doit être propre et sur main avant que rien n'en soit lu ou lancé ----------------------------------------------------
    def refus_copie(self, r, cause):
        self.verifie(r, 95, L95.format(cause), "releve-forme", cause=cause, notifications=1)
        self.assertEqual(r.stdout, "")
        self.assertEqual(r.stderr.count("\n"), 1, r.stderr)
        self.assertFalse((self.aux / "trace-releve.json").exists(), "le module de la copie a été lancé")

    def test_un_fichier_suivi_modifie_apres_son_commit_95_le_module_n_est_pas_lance(self):
        for fichier in ("releve_forme.py", "db.py", "releves_forme.txt"):
            with self.subTest(fichier=fichier):
                for chemin in (self.registre, *self.aux.glob("trace-*")):
                    chemin.unlink(missing_ok=True)
                cible = self.pinned / "tools" / fichier
                ancien = cible.read_text(encoding="utf-8")
                cible.write_text(ancien + "\n# modifié après le commit\n", encoding="utf-8")
                self.refus_copie(self.lance_releve("forme-essai"), "copie épinglée non propre")
                cible.write_text(ancien, encoding="utf-8")

    def test_un_fichier_suivi_modifie_dans_l_index_seulement_95(self):
        cible = self.pinned / "tools" / "db.py"
        cible.write_text(FAUX_DB + "# indexé\n", encoding="utf-8")
        base.git("add", "tools/db.py", cwd=self.pinned)
        self.refus_copie(self.lance_releve("forme-essai"), "copie épinglée non propre")

    def test_un_fichier_non_suivi_ajoute_95_le_module_n_est_pas_lance(self):
        self.ecrire(self.pinned / "tools" / "flux_config.py", "# ajouté sans commit\n")
        self.refus_copie(self.lance_releve("forme-essai"), "copie épinglée non propre")

    def test_une_copie_propre_dont_la_tete_n_est_pas_sur_main_95(self):
        self.ecrire(self.pinned / "tools" / "autre.py", "# commit hors de main\n")
        base.git("add", "-A", cwd=self.pinned)
        base.git("commit", "-q", "-m", "hors main", cwd=self.pinned)
        self.refus_copie(self.lance_releve("forme-essai"), "copie épinglée hors de main")

    def test_une_copie_propre_dont_la_tete_est_un_ancetre_de_main_est_admise(self):
        self.ecrire(self.workspace / "f9.txt", "9\n")
        base.git("add", "-A", cwd=self.workspace)
        base.git("commit", "-q", "-m", "main avance", cwd=self.workspace)
        r = self.lance_releve("forme-essai")
        self.verifie(r, 0, d.L0.format("releve-forme"), "releve-forme", notifications=1)

    def test_pyc_plante_ignore_par_git_jamais_lu_cache_dans_un_dossier_temporaire_retire(self):
        marque = self.aux / "marque-pyc"
        source = self.pinned / "tools" / "db.py"
        etat = source.stat()
        code = compile(f"open({str(marque)!r}, 'w').write('x')\n", str(source), "exec")
        pyc = self.pinned / "tools" / "__pycache__" / f"db.{sys.implementation.cache_tag}.pyc"
        pyc.parent.mkdir(exist_ok=True)
        pyc.write_bytes(ext._code_to_timestamp_pyc(code, int(etat.st_mtime), etat.st_size & 0xFFFFFFFF))
        self.assertEqual(base.git("status", "--porcelain", cwd=self.pinned), "", "le .pyc planté doit être ignoré par git")
        avant = sorted(p.relative_to(self.pinned).as_posix() for p in self.pinned.rglob("*") if ".git" not in p.relative_to(self.pinned).parts[:1])
        r = self.lance_releve("forme-essai")
        self.verifie(r, 0, d.L0.format("releve-forme"), "releve-forme", notifications=1)
        self.assertFalse(marque.exists(), "le .pyc planté a été chargé")
        self.assertIn("table essai.table_a", r.stdout)
        apres = sorted(p.relative_to(self.pinned).as_posix() for p in self.pinned.rglob("*") if ".git" not in p.relative_to(self.pinned).parts[:1])
        self.assertEqual(apres, avant, "un fichier est apparu dans la copie épinglée")
        trace = base.json.loads((self.aux / "trace-releve.json").read_text(encoding="utf-8"))
        # F5 (spec c614941bc, D6 c) : le module tourne depuis l'extraction du commit vérifié, hors de la copie
        script = base.Path(trace["argv"][0]).resolve()
        self.assertTrue(script.is_absolute(), script)
        self.assertFalse(str(script).startswith(str(self.pinned.resolve())), f"le module tourne depuis la copie épinglée : {script}")
        dossier = script.parents[1]
        self.assertTrue(trace["prefixe_existe"], "le dossier d'extraction n'existait pas pendant le lancement")
        self.assertEqual(trace["sans_octets"], 1)
        self.assertFalse(dossier.exists(), "le dossier temporaire de l'enveloppe n'est pas retiré")

    def test_le_dossier_temporaire_du_cache_est_retire_meme_quand_le_module_echoue(self):
        self.commande("code-releve", "22\n")
        r = self.lance_releve("forme-essai")
        self.assertEqual(r.returncode, 98, r.stdout)
        script = base.Path(base.json.loads((self.aux / "trace-releve.json").read_text(encoding="utf-8"))["argv"][0]).resolve()
        self.assertFalse(str(script).startswith(str(self.pinned.resolve())), script)
        self.assertFalse(script.parents[1].exists(), "le dossier temporaire de l'enveloppe n'est pas retiré")

    def test_jamais_le_code_99_une_lecture_n_a_rien_a_restaurer(self):
        for code_module in (1, 20, 21, 22, 124):
            with self.subTest(code_module=code_module):
                self.commande("code-releve", f"{code_module}\n")
                self.assertNotEqual(self.lance_releve("forme-essai").returncode, 99)


class CodeEtListeDuRelevé(unittest.TestCase):
    """Le module, la liste et leur structure dans le dépôt (tâche 2.3) : rouges tant qu'ils n'existent pas."""

    def test_le_module_de_lecture_et_la_liste_existent(self):
        for chemin in ("tools/releve_forme.py", "tools/releves_forme.txt"):
            self.assertTrue((RACINE / chemin).is_file(), chemin)

    def test_la_liste_est_vide_avec_son_en_tete_et_la_structure_du_filtre(self):
        self.assertTrue((RACINE / "tools" / "releves_forme.txt").is_file(), "tools/releves_forme.txt absente")
        texte = (RACINE / "tools" / "releves_forme.txt").read_text(encoding="utf-8")
        commentaires = [l for l in texte.splitlines() if l.startswith("#")]
        self.assertTrue(commentaires, "pas d'en-tête")
        self.assertRegex("\n".join(commentaires), r"(?i)filtre")
        self.assertRegex("\n".join(commentaires), r"(?i)projet interdit")
        for ligne in texte.splitlines():
            if ligne.strip() and not ligne.startswith("#"):
                champs = ligne.split("\t")
                self.assertEqual(len(champs), 5, ligne)
                self.assertRegex(champs[0], r"^[a-z0-9-]+$")
                self.assertRegex(champs[4], r"^(colonne:[a-z_]+|jointure:[a-z_]+=[a-z_.]+:[a-z_]+)$")

    def test_le_module_passe_par_le_module_de_connexion_et_n_ouvre_aucun_autre_client(self):
        self.assertTrue((RACINE / "tools" / "releve_forme.py").is_file(), "tools/releve_forme.py absent")
        source = (RACINE / "tools" / "releve_forme.py").read_text(encoding="utf-8")
        self.assertRegex(source, r"(?m)^(import db\b|from db import)")
        self.assertNotRegex(source, r"(?m)^\s*(import|from)\s+(psycopg|sqlalchemy|subprocess)\b")
        self.assertNotRegex(source, r"(?i)find-generic-password")


if __name__ == "__main__":
    unittest.main()
