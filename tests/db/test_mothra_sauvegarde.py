"""
Le schéma mothra dans la sauvegarde et la restauration (R-20261118-28 (8)). Test STATIQUE : il lit les migrations, les deux scripts et la
documentation d'installation, sans base ni Docker.

Une restauration par schéma (DROP SCHEMA … CASCADE dans le conteneur jetable, puis pg_restore) n'est sûre que si aucun objet d'un autre schéma
ne dépend de mothra, et si mothra ne dépend d'aucun autre : le test échoue en NOMMANT la table dès qu'une migration lui donne une clé
étrangère hors de mothra. Il garde aussi que la procédure documentée restaure mothra, comme le script de restauration.

    uv run python -W ignore -m unittest discover -s tests/db -p "test_mothra_sauvegarde.py" -q
"""
from __future__ import annotations

import re
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
MIGRATIONS = RACINE / "db" / "migrations"
INSTALLATION = RACINE / "docs" / "pmzilla" / "installation.md"
SCHEMAS_SAUVEGARDES = "knowledge cases flow flow_app mothra"


def sans_commentaires(sql: str) -> str:
    return "\n".join(re.sub(r"--.*$", "", ligne) for ligne in sql.splitlines())


def references_hors_de_mothra(migrations: list[str]) -> list[str]:
    """Cibles de REFERENCES, dans une instruction qui touche une table mothra.*, qui ne sont pas dans le schéma mothra."""
    fautives = []
    for sql in map(sans_commentaires, migrations):
        for instruction in sql.split(";"):
            if not re.search(r"\bmothra\.[a-z_]+", instruction, flags=re.I):
                continue
            for m in re.finditer(r"REFERENCES\s+([A-Za-z0-9_.\"]+)", instruction, flags=re.I):
                cible = m.group(1).strip('"').lower()
                if not cible.startswith("mothra."):
                    fautives.append(cible)
    return sorted(set(fautives))


def references_vers_mothra_depuis_ailleurs(migrations: list[str]) -> list[str]:
    """Instructions qui créent ou modifient une table d'un autre schéma avec un REFERENCES mothra.*."""
    fautives = []
    for sql in map(sans_commentaires, migrations):
        for instruction in sql.split(";"):
            if not re.search(r"REFERENCES\s+\"?mothra\"?\.", instruction, flags=re.I):
                continue
            cible = re.search(r"(?:CREATE\s+TABLE|ALTER\s+TABLE)\s+(?:IF\s+NOT\s+EXISTS\s+|ONLY\s+)?([A-Za-z0-9_.\"]+)", instruction, flags=re.I)
            if cible and not cible.group(1).strip('"').lower().startswith("mothra."):
                fautives.append(cible.group(1))
    return sorted(set(fautives))


AUTRES_SCHEMAS = r"\b(?:knowledge|cases|flow|quality|public)\.[A-Za-z_]+"


def vues_croisees(migrations: list[str]) -> list[str]:
    """Vues qui franchissent la frontière de mothra : une vue d'un autre schéma qui lit mothra.*, ou une vue de mothra qui lit un autre schéma."""
    fautives = []
    for sql in map(sans_commentaires, migrations):
        for instruction in sql.split(";"):
            vue = re.search(r"CREATE\s+(?:OR\s+REPLACE\s+)?(?:MATERIALIZED\s+)?VIEW\s+(?:IF\s+NOT\s+EXISTS\s+)?([A-Za-z0-9_.\"]+)([\s\S]*)", instruction, flags=re.I)
            if not vue:
                continue
            nom = vue.group(1).strip('"').lower()
            corps = vue.group(2)
            if nom.startswith("mothra."):
                if re.search(AUTRES_SCHEMAS, corps, flags=re.I):
                    fautives.append(f"{nom} lit un autre schéma")
            elif re.search(r"\bmothra\.[A-Za-z_]+", corps, flags=re.I):
                fautives.append(f"{nom} lit mothra")
    return sorted(set(fautives))


def migrations_reelles() -> list[str]:
    return [f.read_text(encoding="utf-8") for f in sorted(MIGRATIONS.glob("*.sql"))]


class Independance(unittest.TestCase):
    def test_aucune_table_de_mothra_ne_depend_d_un_autre_schema(self):
        self.assertEqual(references_hors_de_mothra(migrations_reelles()), [])

    def test_aucune_table_d_un_autre_schema_ne_depend_de_mothra(self):
        self.assertEqual(references_vers_mothra_depuis_ailleurs(migrations_reelles()), [])

    def test_le_detecteur_voit_une_reference_hors_de_mothra_et_vers_mothra(self):
        base = "CREATE TABLE mothra.a (id int PRIMARY KEY);\nCREATE TABLE mothra.b (a int REFERENCES mothra.a (id));\n"
        self.assertEqual(references_hors_de_mothra([base]), [])
        self.assertEqual(references_hors_de_mothra([base + "ALTER TABLE mothra.b ADD FOREIGN KEY (a) REFERENCES flow.issues (id);\n"]), ["flow.issues"])
        self.assertEqual(references_vers_mothra_depuis_ailleurs([base + "CREATE TABLE flow.c (a int REFERENCES mothra.a (id));\n"]), ["flow.c"])
        self.assertEqual(references_vers_mothra_depuis_ailleurs([base]), [])

    def test_aucune_vue_ne_franchit_la_frontiere_de_mothra(self):
        self.assertEqual(vues_croisees(migrations_reelles()), [])

    def test_le_detecteur_de_vues_voit_les_deux_sens_et_ignore_les_commentaires(self):
        sain = "CREATE VIEW mothra.v AS SELECT id FROM mothra.a;\nCREATE VIEW flow.w AS SELECT id FROM flow.issues;\n"
        self.assertEqual(vues_croisees([sain]), [])
        self.assertEqual(vues_croisees([sain + "CREATE OR REPLACE VIEW flow.x AS SELECT * FROM mothra.a;\n"]), ["flow.x lit mothra"])
        self.assertEqual(vues_croisees([sain + "CREATE VIEW mothra.y AS SELECT * FROM flow.issues;\n"]), ["mothra.y lit un autre schéma"])
        self.assertEqual(vues_croisees([sain + "-- CREATE VIEW flow.z AS SELECT * FROM mothra.a;\n"]), [])

    def test_la_migration_de_mothra_existe_et_cree_le_schema(self):
        sql = sans_commentaires("\n".join(migrations_reelles()))
        self.assertRegex(sql, r"CREATE\s+SCHEMA\s+IF\s+NOT\s+EXISTS\s+mothra\b")


class Documentation(unittest.TestCase):
    texte = INSTALLATION.read_text(encoding="utf-8")

    def section_restauration(self) -> str:
        debut = self.texte.index("### 14.2 Restore the database")
        return self.texte[debut:self.texte.index("### 14.3 ", debut)]

    def test_la_restauration_reelle_restaure_mothra(self):
        self.assertIn(f"for s in {SCHEMAS_SAUVEGARDES}; do", self.section_restauration())

    def test_la_boucle_de_restauration_nomme_les_memes_schemas_que_le_script(self):
        script = (RACINE / "tools" / "db_backup.sh").read_text(encoding="utf-8")
        defaut = re.search(r'^SCHEMAS="\$\{DB_BACKUP_SCHEMAS:-([a-z_ ]+)\}"$', script, flags=re.M).group(1)
        self.assertEqual(defaut, SCHEMAS_SAUVEGARDES)

    def test_la_description_de_la_sauvegarde_cite_mothra_et_son_dump(self):
        section = self.section_restauration()
        self.assertIn("`mothra.dump`", section)
        self.assertIn("`mothra`", section)
        self.assertNotIn("one complete `pg_dump` per schema for three of them", section)
        self.assertNotIn("restores the three `.dump` files", section)

    def test_la_liste_des_schemas_de_la_base_cite_mothra(self):
        self.assertNotIn("It has four schemas (`knowledge`, `cases`, `flow`, `quality`)", self.texte)
        self.assertIn("`knowledge`, `cases`, `flow`, `mothra`, `quality`", self.texte)
        self.assertNotIn("the four schemas (`knowledge`, `cases`, `flow`, `quality`)", self.section_restauration())


if __name__ == "__main__":
    unittest.main()
