"""
Change guard-delegation-migrations-envelope, taches 1.1 a 1.4 : l'ENVELOPPE FIGEE migrer.sh (tools/outils_figes/migrer.sh ; ligne "E migrer.sh" de tools/outils_figes/liste.txt).
Ecrits AVANT le code, depuis la spec et le design D1 a D6 seuls. Jamais la vraie base : un depot jetable, de faux outils (db.py, db_backup.sh, db_restore_test.sh) dans la copie epinglee jetable,
le faux uv du banc ; donnees inventees. Chaque cas est vu rouge pour la bonne raison (migrer.sh absent) avant le code d'Amelia.

INTERFACES SUPPOSEES PAR CE TEST (le design ne les fixe pas ; a arbitrer par Ulysse avant le code, voir le rapport de Penelope) :
  - cle copie_epinglee de dossiers.conf : dossier de la copie epinglee (tools/db.py, tools/db_backup.sh, tools/db_restore_test.sh, db/migrations/) ; cle migrer=actif ;
  - db.py (D7) : pending (lignes "En attente : <nom>") ; migrate --une <nom> ; et, non ecrits par le design, quatre options : applied ("<nom> <sha256 du fichier>" par ligne),
    empreinte-catalogue (un condense), droits-role <role> (une relation par ligne), restaurer <dossier de sauvegarde> (D5 : la restauration) ;
  - verrou <donnees>/gestes-base-reelle.verrou/ (fichier pid), marqueur <donnees>/gestes-base-reelle.99 (release D4, H-6), journal <donnees>/migrer/journal.tsv (D6) ;
  - releve de nuit (H-8, nom a fixer par Janus avant 2.3) : <donnees>/nuit/derniere-verte.json {commit, verdict, suite} ; revue du role de lecture (H-9) : <donnees>/migrer/revue-role/<nom>.md ;
  - poussees.tsv et revue-poussee/<arbre>.json : formats de pousser_main.sh (deja en service).
Les noms de ces reperes sont reunis en constantes en tete : un seul endroit a ajuster si l'arbitrage les change.

    uv run python tests/outils_figes/test_enveloppe_migrer.py
Remplace : rien. Retrait : avec l'enveloppe migrer.sh.
"""
import hashlib
import json
import os
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_outils_figes as base  # noqa: E402

RACINE = base.RACINE
SOURCE = RACINE / "tools" / "outils_figes"
ENVELOPPE = "migrer.sh"
NOM_VERROU = "gestes-base-reelle.verrou"
NOM_99 = "gestes-base-reelle.99"
DOSSIER_NUIT = "nuit"
FICHIER_NUIT = "derniere-verte.json"
DOSSIER_REVUE_ROLE = "migrer/revue-role"
BRUIT = "table flow.issues lignes 424242 adresse 10.9.8.7 mot-de-passe-secret-zz"

SQL_OK = "CREATE TABLE flow.t_exemple (id integer PRIMARY KEY);\n"
DB_PY = '''import json, os, sys
aux = {aux!r}
argv = sys.argv[1:]
def lire(nom, defaut=""):
    p = os.path.join(aux, nom)
    return open(p, encoding="utf-8").read() if os.path.exists(p) else defaut
with open(os.path.join(aux, "appels.jsonl"), "a") as f:
    f.write(json.dumps({{"outil": "db.py", "argv": argv}}) + "\\n")
with open(os.path.join(aux, "ordre.txt"), "a") as f:
    f.write("db " + " ".join(argv[:2]) + "\\n")
if (argv[:1] or [""])[0] not in ("dependances-externes", "role-existe"):
    print({bruit!r})
cmd = argv[0] if argv else ""
if cmd == "pending":
    for l in lire("pending.txt").split():
        print("En attente : " + l)
elif cmd == "applied":
    sys.stdout.write(lire("applied.txt"))
elif cmd == "empreinte-catalogue":
    n = len([l for l in lire("lectures-catalogue.txt").splitlines() if l])
    with open(os.path.join(aux, "lectures-catalogue.txt"), "a") as f:
        f.write("x\\n")
    suite = lire("empreintes.txt", "A\\nA\\n").split()
    print(suite[min(n, len(suite) - 1)])
elif cmd == "droits-role":
    sys.stdout.write(lire("droits-role.txt"))
elif cmd == "role-existe":
    print("non")
elif cmd == "dependances-externes":
    print("0")
elif cmd == "restaurer":
    sys.exit(int(lire("code-restaurer.txt", "0") or 0))
elif cmd == "migrate":
    nom = argv[2]
    codes = json.loads(lire("codes-migrate.json", "{{}}"))
    code = int(codes.get(nom, 0))
    if code == 0:
        with open(os.path.join(aux, "applied.txt"), "a") as f:
            f.write(nom + " " + "0" * 64 + "\\n")
    sys.exit(code)
'''
SH = ('#!/bin/sh\necho "%(nom)s $*" >> "%(aux)s/ordre.txt"\nprintf \'%%s\\n\' "$*" >> "%(aux)s/args-%(nom)s.txt"\n'
      'printf \'%%s\\n\' "$DB_BACKUP_DATE" >> "%(aux)s/date-%(nom)s.txt"\necho "%(bruit)s"\n'
      'c=0; [ -f "%(aux)s/code-%(nom)s.txt" ] && c=$(cat "%(aux)s/code-%(nom)s.txt")\nexit "$c"\n')


def sha(texte):
    return hashlib.sha256(texte.encode("utf-8")).hexdigest()


class Banc(base.Dossier):
    def setUp(self):
        super().setUp()
        self.epinglee = self.base / "epinglee"
        self.fichier_gere = self.aux / "managed-settings.d" / "50-pmzilla-bac-a-sable.json"
        self.ecrire(self.fichier_gere, "{}\n")
        self.ecrire_conf(migrer="actif", copie_epinglee=self.epinglee, bac_a_sable=self.fichier_gere)
        self.contenus = {}        # nom -> texte, les migrations de main
        self.depot()
        self.outils_epingles()
        self.installer()

    # --- construction -------------------------------------------------------------------------------------------------
    def git(self, *args):
        return base.git(*args, cwd=self.workspace)

    def depot(self):
        self.git("init", "-q")
        self.git("symbolic-ref", "HEAD", "refs/heads/main")
        self.git("config", "user.name", "t")
        self.git("config", "user.email", "t@example.org")
        self.git("init", "-q", "--bare", str(self.base / "origine.git"))
        base.git("symbolic-ref", "HEAD", "refs/heads/main", cwd=self.base / "origine.git")
        self.git("remote", "add", "origin", str(self.base / "origine.git"))
        # Numerotation de main : 0001 a 0057 sans trou, tout applique par la base fictive (la premiere en attente est 0058).
        base_ini = [("0001_schemas.sql", "CREATE SCHEMA flow;\n"), ("0002_base.sql", "CREATE TABLE flow.t_base (id integer);\n")]
        base_ini += [(f"{i:04d}_remplissage.sql", f"-- migration {i} fictive\n") for i in range(3, 58)]
        for nom, texte in base_ini:
            self.ecrire(self.workspace / "db" / "migrations" / nom, texte)
            self.contenus[nom] = texte
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "initial")
        self.git("push", "-q", "origin", "main")
        self.ecrire(self.aux / "applied.txt", "".join(f"{n} {sha(t)}\n" for n, t in self.contenus.items()))
        self.copier_migrations()

    def copier_migrations(self):
        """La copie epinglee a les memes fichiers que main (H-3) ; un test la fait differer en ecrivant dedans."""
        dossier = self.epinglee / "db" / "migrations"
        if dossier.exists():
            for p in dossier.glob("*"):
                p.unlink()
        for nom, texte in self.contenus.items():
            self.ecrire(dossier / nom, texte)

    def outils_epingles(self):
        self.ecrire(self.epinglee / "tools" / "db.py", DB_PY.format(aux=str(self.aux), bruit=BRUIT))
        for nom in ("db_backup.sh", "db_restore_test.sh"):
            chemin = self.epinglee / "tools" / nom
            self.ecrire(chemin, SH % {"nom": nom, "aux": str(self.aux), "bruit": BRUIT})
            chemin.chmod(0o755)

    def installer(self, texte=None):
        self.assertTrue((SOURCE / ENVELOPPE).is_file(), f"tools/outils_figes/{ENVELOPPE} est a poser")
        chemin = self.figes / ENVELOPPE
        chemin.write_text((SOURCE / ENVELOPPE).read_text(encoding="utf-8") if texte is None else texte, encoding="utf-8")
        chemin.chmod(0o755)
        self.releve()

    def va(self, *args):
        return self.lance(ENVELOPPE, *args, cwd=self.workspace)

    # --- une migration poussee -----------------------------------------------------------------------------------------
    def migration(self, nom, sql=SQL_OK, pousse=True, revue=True, nuit="vert", en_attente=True, copie=True):
        """Ajoute le fichier a main (et a l'origine), puis, selon les options : la ligne de poussees.tsv, la revue d'Argus, le releve de nuit, la liste en attente et la copie epinglee."""
        avant = self.git("rev-parse", "main")
        self.ecrire(self.workspace / "db" / "migrations" / nom, sql)
        self.contenus[nom] = sql
        self.git("add", "-A")
        self.git("commit", "-q", "-m", nom)
        apres = self.git("rev-parse", "main")
        self.git("push", "-q", "origin", "main")
        arbre = self.git("rev-parse", apres + "^{tree}")
        if pousse:
            self.ajouter(self.donnees / "trunk" / "poussees.tsv", f"2026-12-21T07:00:00Z\tbranche\t{avant}\t{apres}\t{arbre[:12]}\tpoussee\n")
        if revue:
            self.revue_poussee(arbre, "vert")
        if nuit:
            self.nuit(apres, nuit)
        if en_attente:
            self.ajouter(self.aux / "pending.txt", nom + "\n")
        if copie:
            self.copier_migrations()
        return apres

    def revue_poussee(self, arbre, verdict):
        self.ecrire(self.donnees / "revue-poussee" / f"{arbre}.json", json.dumps({"format": 1, "arbre": arbre, "verdict": verdict, "constats": [], "tour": 1}))

    def ajouter(self, chemin, texte):
        chemin.parent.mkdir(parents=True, exist_ok=True)
        with open(chemin, "a", encoding="utf-8") as f:
            f.write(texte)

    def nuit(self, commit, verdict="vert"):
        self.ecrire(self.donnees / DOSSIER_NUIT / FICHIER_NUIT, json.dumps({"commit": commit, "verdict": verdict, "suite": "complete"}))

    def revue_role(self, nom, sommet, verdict="passe", relations="public.schema_migrations", bloquants=0):
        entete = f"revue : forme=role-lecture ; modele=opus ; sommet={sommet} ; verdict={verdict} ; bloquants={bloquants}\n"
        self.ecrire(self.donnees / DOSSIER_REVUE_ROLE / f"{nom}.md", entete + f"relations : {relations}\n")

    # --- lectures --------------------------------------------------------------------------------------------------------
    def appels(self, outil=None):
        p = self.aux / "appels.jsonl"
        tous = [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines()] if p.exists() else []
        return [a for a in tous if outil is None or a["outil"] == outil]

    def ordre(self):
        p = self.aux / "ordre.txt"
        return p.read_text(encoding="utf-8").splitlines() if p.exists() else []

    def sorties(self, r):
        return r.stdout + r.stderr

    def migrate_appeles(self):
        return [a["argv"] for a in self.appels("db.py") if a["argv"][:1] == ["migrate"]]

    def restaurations(self):
        return [a for a in self.appels("db.py") if a["argv"][:1] == ["restaurer"]]

    def journal(self):
        p = self.donnees / "migrer" / "journal.tsv"
        return [l for l in p.read_text(encoding="utf-8").splitlines() if l.strip()] if p.exists() else []

    def rien_modifie(self):
        """Ni sauvegarde, ni restauration a blanc, ni migration, ni restauration : seules les lectures (pending, applied, empreinte) sont permises."""
        ecritures = [l for l in self.ordre() if not l.startswith(("db pending", "db applied", "db empreinte", "db droits"))]
        self.assertEqual(ecritures, [])

    def refus(self, r, code, ligne):
        self.assertEqual(r.returncode, code, self.sorties(r))
        self.assertIn(ligne, self.sorties(r))
        self.rien_modifie()
        self.assertNotIn("424242", self.sorties(r))


class Forme(Banc):
    def test_forme_exacte_rien_en_attente_code_0_sans_sauvegarde_cause_aucune(self):
        r = self.va()
        self.assertEqual(r.returncode, 0, self.sorties(r))
        self.assertIn("migrations en attente : 0", self.sorties(r))
        self.rien_modifie()
        champs = [l.split("\t") for l in self.journal()]
        self.assertTrue(any(len(c) == 5 and c[3] == "-" and c[2] == "aucune" for c in champs), self.journal())

    def test_empreinte_differente_code_97_aucun_outil(self):
        chemin = self.figes / ENVELOPPE
        chemin.write_text(chemin.read_text(encoding="utf-8") + "\n# modifie\n", encoding="utf-8")
        r = self.va()
        self.assertEqual(r.returncode, 97, self.sorties(r))
        self.assertIn(ENVELOPPE, self.sorties(r))
        self.assertEqual(self.ordre(), [])

    def test_cle_absente_ou_non_active_code_95_aucun_outil(self):
        for valeur in (None, "inactif"):
            with self.subTest(valeur=valeur):
                options = {} if valeur is None else {"migrer": valeur}
                self.ecrire_conf(copie_epinglee=self.epinglee, bac_a_sable=self.fichier_gere, **options)
                self.releve()
                r = self.va()
                self.assertEqual(r.returncode, 95, self.sorties(r))
                self.assertIn("état refusé : pas encore en service : migrer non activé", self.sorties(r))
                self.assertEqual(self.ordre(), [])

    def test_un_argument_code_96_aucun_outil_la_valeur_n_est_pas_imprimee(self):
        for args in (("zorglub",), ("--dry-run",), ("0058_x", "y")):
            with self.subTest(args=args):
                r = self.va(*args)
                self.assertEqual(r.returncode, 96, self.sorties(r))
                self.assertIn("argument refusé", self.sorties(r))
                self.assertNotIn(args[0], self.sorties(r).replace("argument refusé", ""))
                self.assertEqual(self.ordre(), [])

    def test_marqueur_99_ouvert_code_95_aucun_outil(self):
        self.migration("0058_ok.sql")
        self.ecrire(self.donnees / NOM_99, "")
        r = self.va()
        self.assertEqual(r.returncode, 95, self.sorties(r))
        self.assertIn("état refusé : échec 99 ouvert", self.sorties(r))
        self.assertEqual(self.ordre(), [])

    def test_verrou_tenu_par_un_processus_vivant_code_95_verrou_inchange(self):
        self.migration("0058_ok.sql")
        self.ecrire(self.donnees / NOM_VERROU / "pid", f"{os.getpid()}\n")
        r = self.va()
        self.assertEqual(r.returncode, 95, self.sorties(r))
        self.assertIn("état refusé : verrou posé", self.sorties(r))
        self.assertEqual((self.donnees / NOM_VERROU / "pid").read_text(encoding="utf-8"), f"{os.getpid()}\n")
        self.assertEqual(self.ordre(), [])


class Eligibilite(Banc):
    def test_migration_eligible_appliquee_sauvegarde_puis_restauration_a_blanc_puis_une_seule(self):
        self.migration("0058_ok.sql")
        r = self.va()
        self.assertEqual(r.returncode, 0, self.sorties(r))
        self.assertIn("appliquées : 1", self.sorties(r))
        ecritures = [l.split()[0] for l in self.ordre() if l.split()[0] != "db" or l.split()[1] == "migrate"]
        self.assertEqual(ecritures, ["db_backup.sh", "db_restore_test.sh", "db"], self.ordre())
        self.assertEqual(self.migrate_appeles(), [["migrate", "--une", "0058_ok.sql"]])
        restaure = (self.aux / "args-db_restore_test.sh.txt").read_text(encoding="utf-8")
        self.assertIn("--backup", restaure)
        self.assertIn("--migrations-attente", restaure)
        self.assertIn("0058_ok", restaure)
        date = (self.aux / "date-db_backup.sh.txt").read_text(encoding="utf-8").strip()
        self.assertRegex(date, r"^\d{4}-\d{2}-\d{2}-migrer\d{4}$", "DB_BACKUP_DATE=<date>-migrer<HHMM> (D4)")

    def test_non_poussee_par_pousser_main_95_aucune_sauvegarde(self):
        self.migration("0058_ok.sql", pousse=False)
        self.refus(self.va(), 95, "état refusé : migration non poussée par pousser_main.sh : 0058_ok")

    def test_une_ligne_dont_la_cause_n_est_pas_poussee_ne_compte_pas(self):
        c = self.migration("0058_ok.sql", pousse=False)
        arbre = self.git("rev-parse", c + "^{tree}")
        self.ajouter(self.donnees / "trunk" / "poussees.tsv", f"2026-12-21T07:00:00Z\tbranche\t{c}\t{c}\t{arbre[:12]}\trevert\n")
        self.refus(self.va(), 95, "migration non poussée par pousser_main.sh : 0058_ok")

    def test_revue_d_argus_absente_95_aucune_sauvegarde(self):
        self.migration("0058_ok.sql", revue=False)
        self.refus(self.va(), 95, "état refusé : revue d'Argus absente : 0058_ok")

    def test_revue_d_argus_rouge_95_aucune_sauvegarde(self):
        c = self.migration("0058_ok.sql", revue=False)
        self.revue_poussee(self.git("rev-parse", c + "^{tree}"), "rouge")
        self.refus(self.va(), 95, "état refusé : revue d'Argus absente : 0058_ok")

    def test_nuit_verte_absente_95_aucune_sauvegarde(self):
        self.migration("0058_ok.sql", nuit=None)
        self.refus(self.va(), 95, "état refusé : nuit verte absente : 0058_ok")

    def test_nuit_rouge_95(self):
        self.migration("0058_ok.sql", nuit="rouge")
        self.refus(self.va(), 95, "état refusé : nuit verte absente : 0058_ok")

    def test_nuit_verte_d_un_commit_qui_ne_contient_pas_la_migration_95(self):
        self.migration("0058_ok.sql", nuit=None)
        self.nuit(self.git("rev-parse", "main~1"), "vert")
        self.refus(self.va(), 95, "état refusé : nuit verte absente : 0058_ok")

    def test_origin_main_different_de_main_95_rien_n_est_fait(self):
        self.migration("0058_ok.sql")
        self.git("commit", "-q", "--allow-empty", "-m", "main local avance seul")
        r = self.va()
        self.assertEqual(r.returncode, 95, self.sorties(r))
        self.rien_modifie()

    def test_rien_en_attente_aucune_sauvegarde_code_0(self):
        r = self.va()
        self.assertEqual(r.returncode, 0, self.sorties(r))
        self.assertIn("migrations en attente : 0", self.sorties(r))
        self.rien_modifie()


class AutresDifferences(Banc):
    def test_fichier_applique_dont_le_contenu_a_change_95(self):
        self.ecrire(self.aux / "applied.txt", "".join(f"{n} {'f' * 64 if n == '0001_schemas.sql' else sha(t)}\n" for n, t in self.contenus.items()))
        self.migration("0058_ok.sql")
        self.refus(self.va(), 95, "état refusé : différence dans db/migrations : 0001_schemas")

    def test_fichier_applique_absent_de_main_95(self):
        self.ajouter(self.aux / "applied.txt", f"0100_fantome.sql {'a' * 64}\n")
        self.migration("0058_ok.sql")
        self.refus(self.va(), 95, "état refusé : différence dans db/migrations : 0100_fantome")

    def test_copie_epinglee_differente_de_main_95(self):
        self.migration("0058_ok.sql")
        self.ecrire(self.epinglee / "db" / "migrations" / "0002_base.sql", "CREATE TABLE flow.t_base (id bigint);\n")
        self.refus(self.va(), 95, "état refusé : copie épinglée différente de main pour db/migrations")

    def test_nom_hors_gabarit_95(self):
        self.migration("hors_gabarit.sql")
        r = self.va()
        self.assertEqual(r.returncode, 95, self.sorties(r))
        self.assertIn("différence dans db/migrations", self.sorties(r))
        self.rien_modifie()

    def test_trou_dans_la_numerotation_du_depot_95(self):
        """Les fichiers de db/migrations doivent se suivre sans trou depuis 0001 : 0059 manque."""
        self.migration("0058_ok.sql")
        self.migration("0060_trou.sql")
        r = self.va()
        self.assertEqual(r.returncode, 95, self.sorties(r))
        self.assertIn("différence dans db/migrations", self.sorties(r))
        self.rien_modifie()

    def test_trou_entre_la_base_et_le_depot_95(self):
        """Le depot se suit sans trou, mais la base n'a applique que jusqu'a 0056 : la premiere en attente (0058) n'est pas la plus haute appliquee + 1."""
        lignes = [l for l in (self.aux / "applied.txt").read_text(encoding="utf-8").splitlines() if not l.startswith("0057_")]
        self.ecrire(self.aux / "applied.txt", "\n".join(lignes) + "\n")
        self.migration("0058_ok.sql")
        r = self.va()
        self.assertEqual(r.returncode, 95, self.sorties(r))
        self.assertIn("différence dans db/migrations", self.sorties(r))
        self.rien_modifie()

    def test_en_attente_plus_ancienne_qu_une_appliquee_95(self):
        self.ajouter(self.aux / "applied.txt", f"0059_x.sql {'b' * 64}\n")
        self.contenus["0059_x.sql"] = "CREATE TABLE flow.t_x (id integer);\n"
        self.migration("0058_ok.sql")
        r = self.va()
        self.assertEqual(r.returncode, 95, self.sorties(r))
        self.rien_modifie()


CLASSEMENT = (
    # (cas, sql, cause attendue ou None quand la spec ne fixe que le code 91)
    ("vue refusée", "CREATE OR REPLACE VIEW flow.v_exemple AS SELECT 1 AS un;\n", None),
    ("vue masquée accordée", "GRANT SELECT ON flow.v_teams TO r;\n", "vue masquée"),
    ("identifiant de masquage", "CREATE FUNCTION flow.masque_n() RETURNS int LANGUAGE sql AS 'SELECT 5';\n", "masquage"),
    ("table brute accordée", "GRANT SELECT ON flow.issues TO r;\n", "table brute"),
    ("projet interdit", "ALTER TABLE flow.forbidden_projects ADD COLUMN c text;\n", None),
    ("schéma quality", "ALTER TABLE quality.t ADD COLUMN c text;\n", "schéma quality"),
    ("garde Jira", "UPDATE flow.t_exemple SET c = 'GARDE_JIRA';\n", None),
    ("CASCADE", "DROP TABLE flow.t_exemple CASCADE;\n", None),
    ("hors liste", "CREATE EXTENSION IF NOT EXISTS pg_trgm;\n", None),
)


class Classement91(Banc):
    def test_chaque_protection_reste_au_geste_de_l_auteur_rien_n_est_fait(self):
        for nom, sql, cause in CLASSEMENT:
            with self.subTest(cas=nom):
                self.setUp()
                self.migration("0058_x.sql", sql)
                r = self.va()
                self.assertEqual(r.returncode, 91, self.sorties(r))
                self.assertIn("geste de l'auteur : ", self.sorties(r))
                self.assertIn("0058_x", self.sorties(r))
                if cause:
                    self.assertIn(f"geste de l'auteur : {cause} : 0058_x", self.sorties(r))
                self.rien_modifie()

    def test_fichier_illisible_non_utf8_91(self):
        self.migration("0058_x.sql", SQL_OK, copie=False, en_attente=True)
        mauvais = b"\xff\xfe\x00 pas de l'utf-8\n"
        (self.workspace / "db" / "migrations" / "0058_x.sql").write_bytes(mauvais)
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "illisible")
        self.git("push", "-q", "origin", "main")
        c = self.git("rev-parse", "main")
        arbre = self.git("rev-parse", c + "^{tree}")
        self.ajouter(self.donnees / "trunk" / "poussees.tsv", f"2026-12-21T07:00:00Z\tbranche\t{c}~1\t{c}\t{arbre[:12]}\tpoussee\n")
        self.revue_poussee(arbre, "vert")
        self.nuit(c)
        self.copier_migrations()
        (self.epinglee / "db" / "migrations" / "0058_x.sql").write_bytes(mauvais)
        r = self.va()
        self.assertEqual(r.returncode, 91, self.sorties(r))
        self.rien_modifie()

    def test_l_en_tete_schema_touche_ne_decide_jamais(self):
        self.migration("0058_x.sql", "-- Schéma touché : flow seulement\nGRANT SELECT ON flow.issues TO r;\n")
        r = self.va()
        self.assertEqual(r.returncode, 91, self.sorties(r))
        self.rien_modifie()


class RoleDeLecture(Banc):
    NOM = "0058_releve_ro_role.sql"

    def vrai_sql(self):
        return (RACINE / "db" / "migrations" / "0057_releve_ro_role.sql").read_text(encoding="utf-8")

    def pose(self, sql):
        return self.migration(self.NOM, sql)

    def test_avec_la_revue_d_argus_elle_passe_et_va_jusqu_a_la_sauvegarde(self):
        sql = self.vrai_sql()
        self.pose(sql)
        self.revue_role(self.NOM[:-4], sha(sql))
        self.ecrire(self.aux / "droits-role.txt", "public.schema_migrations\n")
        r = self.va()
        self.assertEqual(r.returncode, 0, self.sorties(r))
        self.assertIn("appliquées : 1", self.sorties(r))
        self.assertTrue((self.aux / "args-db_backup.sh.txt").exists(), "la sauvegarde a eu lieu")

    def test_revue_d_un_autre_contenu_91(self):
        sql = self.vrai_sql()
        self.pose(sql)
        self.revue_role(self.NOM[:-4], sha(sql + "-- autre"))
        r = self.va()
        self.assertEqual(r.returncode, 91, self.sorties(r))
        self.assertIn("geste de l'auteur : rôle de lecture non vérifié : 0058_releve_ro_role", self.sorties(r))
        self.rien_modifie()

    def test_sans_revue_91(self):
        self.pose(self.vrai_sql())
        r = self.va()
        self.assertEqual(r.returncode, 91, self.sorties(r))
        self.assertIn("rôle de lecture non vérifié", self.sorties(r))
        self.rien_modifie()

    def test_verdict_autre_que_passe_91(self):
        sql = self.vrai_sql()
        self.pose(sql)
        self.revue_role(self.NOM[:-4], sha(sql), verdict="refuse")
        r = self.va()
        self.assertEqual(r.returncode, 91, self.sorties(r))
        self.assertIn("rôle de lecture non vérifié", self.sorties(r))
        self.rien_modifie()

    def test_une_autre_relation_listee_par_la_revue_91(self):
        sql = self.vrai_sql()
        self.pose(sql)
        self.revue_role(self.NOM[:-4], sha(sql), relations="public.schema_migrations, flow.v_teams")
        r = self.va()
        self.assertEqual(r.returncode, 91, self.sorties(r))
        self.assertIn("rôle de lecture non vérifié", self.sorties(r))
        self.rien_modifie()

    def test_un_droit_hors_de_l_exception_91_meme_avec_une_revue_qui_le_liste(self):
        sql = self.vrai_sql() + "GRANT SELECT ON flow.v_teams TO pmzilla_releve_ro;\n"
        self.pose(sql)
        self.revue_role(self.NOM[:-4], sha(sql), relations="public.schema_migrations, flow.v_teams")
        r = self.va()
        self.assertEqual(r.returncode, 91, self.sorties(r))
        self.assertRegex(self.sorties(r), r"geste de l'auteur : (vue masquée|vue refusée|table brute) : 0058_releve_ro_role")
        self.rien_modifie()

    def test_droits_du_role_differents_de_la_revue_apres_application_restaure_98_ou_99(self):
        sql = self.vrai_sql()
        self.pose(sql)
        self.revue_role(self.NOM[:-4], sha(sql))
        self.ecrire(self.aux / "droits-role.txt", "public.schema_migrations\nflow.issues\n")
        r = self.va()
        self.assertIn(r.returncode, (98, 99), self.sorties(r))
        self.assertEqual(len(self.restaurations()), 1, "la restauration a été lancée")


class Sauvegarde(Banc):
    def test_sauvegarde_en_echec_95_ni_restauration_a_blanc_ni_migration(self):
        self.migration("0058_ok.sql")
        self.ecrire(self.aux / "code-db_backup.sh.txt", "1")
        r = self.va()
        self.assertEqual(r.returncode, 95, self.sorties(r))
        self.assertIn("état refusé : sauvegarde vérifiée absente", self.sorties(r))
        self.assertFalse((self.aux / "args-db_restore_test.sh.txt").exists())
        self.assertEqual(self.migrate_appeles(), [])

    def test_restauration_a_blanc_en_echec_95_aucune_migration(self):
        self.migration("0058_ok.sql")
        self.ecrire(self.aux / "code-db_restore_test.sh.txt", "1")
        r = self.va()
        self.assertEqual(r.returncode, 95, self.sorties(r))
        self.assertIn("état refusé : sauvegarde vérifiée absente", self.sorties(r))
        self.assertEqual(self.migrate_appeles(), [])


class UneParUne(Banc):
    def deux(self):
        self.migration("0058_a.sql")
        self.migration("0059_b.sql", "CREATE TABLE flow.t_b (id integer);\n")

    def test_deux_migrations_sont_appliquees_une_par_une_dans_l_ordre(self):
        self.deux()
        r = self.va()
        self.assertEqual(r.returncode, 0, self.sorties(r))
        self.assertIn("appliquées : 2", self.sorties(r))
        self.assertEqual(self.migrate_appeles(), [["migrate", "--une", "0058_a.sql"], ["migrate", "--une", "0059_b.sql"]])

    def test_la_seconde_echoue_restauration_prouvee_98_aucune_troisieme(self):
        self.deux()
        self.migration("0060_c.sql", "CREATE TABLE flow.t_c (id integer);\n")
        self.ecrire(self.aux / "codes-migrate.json", json.dumps({"0059_b.sql": 1}))
        self.ecrire(self.aux / "empreintes.txt", "A\nA\n")
        r = self.va()
        self.assertEqual(r.returncode, 98, self.sorties(r))
        self.assertIn("migration en échec : 0059_b ; sauvegarde restaurée", self.sorties(r))
        self.assertEqual([m[2] for m in self.migrate_appeles()], ["0058_a.sql", "0059_b.sql"], "la troisième n'est jamais lancée")
        self.assertEqual(len(self.restaurations()), 1)
        self.assertFalse((self.donnees / NOM_99).exists())

    def test_restauration_non_prouvee_99_marqueur_pose_verrou_garde_puis_95_ensuite(self):
        self.migration("0058_a.sql")
        self.ecrire(self.aux / "codes-migrate.json", json.dumps({"0058_a.sql": 1}))
        self.ecrire(self.aux / "empreintes.txt", "A\nB\n")
        r = self.va()
        self.assertEqual(r.returncode, 99, self.sorties(r))
        self.assertIn("restauration non prouvée : geste de l'auteur", self.sorties(r))
        self.assertTrue((self.donnees / NOM_99).exists())
        self.assertTrue((self.donnees / NOM_VERROU).exists(), "le verrou est gardé")
        avant = len(self.ordre())
        r2 = self.va()
        self.assertEqual(r2.returncode, 95, self.sorties(r2))
        self.assertIn("échec 99 ouvert", self.sorties(r2))
        self.assertEqual(len(self.ordre()), avant)

    def test_restauration_qui_echoue_99(self):
        self.migration("0058_a.sql")
        self.ecrire(self.aux / "codes-migrate.json", json.dumps({"0058_a.sql": 1}))
        self.ecrire(self.aux / "code-restaurer.txt", "1")
        r = self.va()
        self.assertEqual(r.returncode, 99, self.sorties(r))
        self.assertTrue((self.donnees / NOM_99).exists())


class Journal(Banc):
    def test_une_migration_appliquee_deux_lignes_de_cinq_champs(self):
        self.migration("0058_ok.sql")
        self.assertEqual(self.va().returncode, 0)
        lignes = self.journal()
        self.assertEqual(len(lignes), 2, lignes)
        for l in lignes:
            champs = l.split("\t")
            self.assertEqual(len(champs), 5, l)
            self.assertRegex(champs[0], r"^\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2}")
            self.assertRegex(champs[1], r"^\d+$")
            self.assertTrue(champs[2].strip())
            self.assertRegex(champs[4], r"^\d+(\.\d+)?$")
        self.assertEqual([l.split("\t")[3] for l in lignes].count("0058_ok"), 1)

    def test_aucune_sortie_d_outil_ni_sql_ni_compte_ni_adresse_nulle_part(self):
        self.migration("0058_ok.sql")
        r = self.va()
        tout = self.sorties(r) + "\n".join(self.journal())
        for interdit in ("flow.issues", "424242", "10.9.8.7", "mot-de-passe-secret-zz", "CREATE TABLE", "t_exemple"):
            self.assertNotIn(interdit, tout)

    def test_le_journal_d_un_refus_ne_porte_pas_non_plus_de_sortie_d_outil(self):
        self.migration("0058_x.sql", "GRANT SELECT ON flow.issues TO r;\n")
        r = self.va()
        tout = self.sorties(r) + "\n".join(self.journal())
        for interdit in ("424242", "10.9.8.7", "GRANT SELECT", "mot-de-passe-secret-zz"):
            self.assertNotIn(interdit, tout)


# ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
# Corrections apres la revue d'Argus (brief du 21/12, points 1, 2 et 4). Aucun cas existant n'est modifie. Les deux releves utilisent les lectures de db.py de l'implementation en cours :
#   - "db.py role-existe <role>" : "oui" ou "non" ; "db.py dependances-externes --schema <s>..." : un nombre (0 : aucune dependance hors des schemas nommes).
# Les cas sont ecrits depuis les arbitrages (R-20261221-24 pour le point 4) : ils ne fixent ni la cause imprimee d'un 91, ni le choix 91 ou restauration pour un role preexistant.
# ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
DB_PY_CORR = DB_PY.replace(
    'elif cmd == "droits-role":\n    sys.stdout.write(lire("droits-role.txt"))',
    'elif cmd == "droits-role":\n    sys.stdout.write(lire("droits-role.txt"))\n'
    'elif cmd == "role-existe":\n    print("non" if os.path.exists(os.path.join(aux, "role-absent-avant.txt")) else "oui")\n'
    'elif cmd == "dependances-externes":\n    print((lire("dependances.txt").strip() or "0"))',
)  # le bruit est deja retenu pour ces deux lectures par DB_PY
assert "print({bruit!r})" in DB_PY_CORR
assert "role-existe" in DB_PY_CORR and "dependances-externes" in DB_PY_CORR


class BancCorrections(Banc):
    def outils_epingles(self):
        self.ecrire(self.epinglee / "tools" / "db.py", DB_PY_CORR.format(aux=str(self.aux), bruit=BRUIT))
        for nom in ("db_backup.sh", "db_restore_test.sh"):
            chemin = self.epinglee / "tools" / nom
            self.ecrire(chemin, SH % {"nom": nom, "aux": str(self.aux), "bruit": BRUIT})
            chemin.chmod(0o755)

    def revue_role(self, nom, sommet, verdict="passe", relations="public.schema_migrations", bloquants=0):
        """Le dossier de la revue du role est lu dans l'enveloppe elle-meme (variable dossier_revue_role) : le choix de son emplacement n'est pas fixe ici."""
        m = re.search(r'^dossier_revue_role="\$donnees/([^"]+)"', (SOURCE / ENVELOPPE).read_text(encoding="utf-8"), re.M)
        self.assertIsNotNone(m, "dossier_revue_role est defini dans migrer.sh")
        entete = f"revue : forme=role-lecture ; modele=opus ; sommet={sommet} ; verdict={verdict} ; bloquants={bloquants}\n"
        self.ecrire(self.donnees / m.group(1) / f"{nom}.md", entete + f"relations : {relations}\n")

    def rien_ecrit(self):
        lectures = ("db pending", "db applied", "db empreinte", "db droits", "db role", "db dependances")
        self.assertEqual([l for l in self.ordre() if not l.startswith(lectures)], [])


class RoleCreeParCetAppel(BancCorrections):
    """Point 1 : --role-cree seulement si cet appel a cree le role ; un role preexistant n'est jamais supprime par restaurer."""
    NOM = "0058_releve_ro_role.sql"
    ROLE = "pmzilla_releve_ro"

    def pose(self, **options):
        sql = (RACINE / "db" / "migrations" / "0057_releve_ro_role.sql").read_text(encoding="utf-8")
        self.migration(self.NOM, sql)
        self.revue_role(self.NOM[:-4], sha(sql))
        self.ecrire(self.aux / "droits-role.txt", "public.schema_migrations\n")
        self.ecrire(self.aux / "empreintes.txt", "A\nA\n")

    def jamais_role_cree(self):
        for a in self.restaurations():
            self.assertNotIn("--role-cree", a["argv"])
            self.assertNotIn(self.ROLE, a["argv"])

    def test_role_preexistant_et_migration_en_echec_restaurer_ne_recoit_pas_le_role(self):
        self.pose()   # pas de role-absent-avant.txt : le role existe avant l'appel
        self.ecrire(self.aux / "codes-migrate.json", json.dumps({self.NOM: 1}))
        r = self.va()
        self.assertIn(r.returncode, (91, 98), self.sorties(r))
        self.jamais_role_cree()

    def test_role_preexistant_et_droits_differents_de_la_revue_restaurer_ne_recoit_pas_le_role(self):
        self.pose()
        self.ecrire(self.aux / "droits-role.txt", "public.schema_migrations\nflow.issues\n")
        r = self.va()
        self.assertIn(r.returncode, (91, 98), self.sorties(r))
        self.jamais_role_cree()

    def test_role_absent_avant_l_appel_et_migration_en_echec_restaurer_recoit_le_role(self):
        self.pose()
        self.ecrire(self.aux / "role-absent-avant.txt", "")
        self.ecrire(self.aux / "codes-migrate.json", json.dumps({self.NOM: 1}))
        r = self.va()
        self.assertEqual(r.returncode, 98, self.sorties(r))
        argv = self.restaurations()[0]["argv"]
        self.assertIn("--role-cree", argv)
        self.assertEqual(argv[argv.index("--role-cree") + 1], self.ROLE)


class DependancesHorsDesSchemasSauvegardes(BancCorrections):
    """Point 2 : avant toute application, le releve des objets hors des schemas sauvegardes qui dependent d'un schema sauvegarde ; s'il y en a : 91 avant toute ecriture."""

    def test_une_dependance_arrete_en_91_avant_la_sauvegarde_et_avant_toute_migration(self):
        self.migration("0058_ok.sql")
        self.ecrire(self.aux / "dependances.txt", "3\n")
        r = self.va()
        self.assertEqual(r.returncode, 91, self.sorties(r))
        self.assertIn("geste de l'auteur", self.sorties(r))
        self.rien_ecrit()
        self.assertEqual(self.migrate_appeles(), [])
        self.assertEqual(self.restaurations(), [])
        self.assertNotIn("424242", self.sorties(r))

    def test_le_releve_est_lu_avant_la_sauvegarde(self):
        self.migration("0058_ok.sql")
        self.assertEqual(self.va().returncode, 0)
        ordre = self.ordre()
        lectures = [i for i, l in enumerate(ordre) if l.startswith("db dependances")]
        sauvegarde = [i for i, l in enumerate(ordre) if l.startswith("db_backup.sh")]
        self.assertTrue(lectures, "le releve des dependances est lu : " + repr(ordre))
        self.assertLess(lectures[0], sauvegarde[0])

    def test_aucune_dependance_la_migration_passe(self):
        self.migration("0058_ok.sql")
        self.ecrire(self.aux / "dependances.txt", "0\n")
        r = self.va()
        self.assertEqual(r.returncode, 0, self.sorties(r))
        self.assertIn("appliquées : 1", self.sorties(r))


class Base54(BancCorrections):
    """Une base appliquee seulement jusqu'a 0054 : 0055, 0056 et 0057 sont en attente (nommees par R-20261221-24)."""
    NOMS = ("0055_forbidden_project_lock.sql", "0056_flow_t3_suites_trimestres.sql", "0057_releve_ro_role.sql")

    def depot(self):
        self.git("init", "-q")
        self.git("symbolic-ref", "HEAD", "refs/heads/main")
        self.git("config", "user.name", "t")
        self.git("config", "user.email", "t@example.org")
        self.git("init", "-q", "--bare", str(self.base / "origine.git"))
        base.git("symbolic-ref", "HEAD", "refs/heads/main", cwd=self.base / "origine.git")
        self.git("remote", "add", "origin", str(self.base / "origine.git"))
        ini = [("0001_schemas.sql", "CREATE SCHEMA flow;\n"), ("0002_base.sql", "CREATE TABLE flow.t_base (id integer);\n")]
        ini += [(f"{i:04d}_remplissage.sql", f"-- migration {i} fictive\n") for i in range(3, 55)]
        for nom, texte in ini:
            self.ecrire(self.workspace / "db" / "migrations" / nom, texte)
            self.contenus[nom] = texte
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "initial")
        self.git("push", "-q", "origin", "main")
        self.ecrire(self.aux / "applied.txt", "".join(f"{n} {sha(t)}\n" for n, t in self.contenus.items()))
        self.copier_migrations()

    def pose(self, noms):
        for k, nom in enumerate(noms):
            self.migration(nom, f"CREATE TABLE flow.t_n{k} (id integer);\n", revue=False)


class AdmissionNommee(Base54):
    """Point 4 : 0055, 0056 et 0057 sont admises sans verdict d'Argus de poussee (liste fermee de ces trois noms) ; toute autre migration suit la regle."""

    def test_les_trois_nommees_sans_revue_de_poussee_sont_appliquees(self):
        self.pose(self.NOMS)
        r = self.va()
        self.assertEqual(r.returncode, 0, self.sorties(r))
        self.assertIn("appliquées : 3", self.sorties(r))
        self.assertEqual([m[2] for m in self.migrate_appeles()], list(self.NOMS))

    def test_un_autre_nom_au_numero_0056_sans_revue_reste_refuse_95(self):
        self.pose(("0055_forbidden_project_lock.sql", "0056_autre_nom.sql"))
        r = self.va()
        self.assertEqual(r.returncode, 95, self.sorties(r))
        self.assertIn("état refusé : revue d'Argus absente : 0056_autre_nom", self.sorties(r))
        self.rien_ecrit()

    def test_une_migration_au_dela_de_0057_sans_revue_reste_refusee_95(self):
        self.pose(self.NOMS + ("0058_ok.sql",))
        r = self.va()
        self.assertEqual(r.returncode, 95, self.sorties(r))
        self.assertIn("état refusé : revue d'Argus absente : 0058_ok", self.sorties(r))
        self.rien_ecrit()

    def test_la_liste_est_fermee_sur_le_nom_complet_et_pas_sur_le_numero_seul(self):
        self.pose(("0055_forbidden_project_lock_bis.sql",))
        r = self.va()
        self.assertEqual(r.returncode, 95, self.sorties(r))
        self.assertIn("revue d'Argus absente : 0055_forbidden_project_lock_bis", self.sorties(r))
        self.rien_ecrit()


if __name__ == "__main__":
    unittest.main()
