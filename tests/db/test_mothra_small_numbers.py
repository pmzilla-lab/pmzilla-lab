"""
Tests of the migration of the small numbers setting (change masking-optional, task 7.1, design D6).

    bash tools/dbtest.sh db        (author's pass: the modules of tests/db are not run by a session)

The migration is found by its suffix, never by its number. The tests without database (class NoDatabase) read the file. The others use a migrated
throwaway database and are skipped without one (DBTEST_PORT). Invented values only.
"""
import unittest

from test_db import db          # noqa: E402
from test_mothra_schema import BaseJetable, ROLE, errors   # noqa: E402

SUFFIX = "_mothra_small_numbers.sql"
OTHER_ROLES = ("pmzilla_flow_views", "pmzilla_quality_views", "pmzilla_flow", "pmzilla_mothra_views")
INSERT = "INSERT INTO mothra.small_numbers (enabled, threshold, changed_on) VALUES (%s, %s, current_date)"


def the_migration():
    found = [m for m in db.lister_migrations() if m.nom.endswith(SUFFIX)]
    return found[0] if len(found) == 1 else None


class NoDatabase(unittest.TestCase):
    def test_one_migration_of_the_mothra_schema_that_writes_no_row(self):
        migration = the_migration()
        self.assertIsNotNone(migration, f"exactly one migration *{SUFFIX} is expected")
        text = migration.chemin.read_text(encoding="utf-8")
        self.assertRegex(text.splitlines()[0], r"^-- Schéma touché : mothra")
        code = "\n".join(line.split("--", 1)[0] for line in text.splitlines())
        self.assertNotRegex(code, r"(?im)^\s*(INSERT\s+INTO|UPDATE\s|DELETE\s|COPY\s)")   # no row: masking is off by default
        self.assertNotRegex(code, r"(?i)\bPASSWORD\b|\b(CREATE|DROP)\s+(ROLE|SCHEMA)\b|\bPUBLIC\b\s*;")


class WithDatabase(BaseJetable):
    def test_no_row_after_the_migration(self):
        c = self.conn()
        self.assertEqual(self.execute(c, ROLE, "SELECT count(*) FROM mothra.small_numbers").fetchone()[0], 0)

    def test_bounds_from_2_to_20_checked_by_the_database(self):
        c = self.conn()
        for number in (1, 21, 0, -3, None):
            with self.assertRaises((errors.CheckViolation, errors.NotNullViolation), msg=str(number)):
                self.execute(c, ROLE, INSERT, (True, number))
        self.execute(c, ROLE, INSERT, (True, 2))
        self.execute(c, ROLE, "UPDATE mothra.small_numbers SET threshold = 20")
        for number in (1, 21):
            with self.assertRaises(errors.CheckViolation, msg=str(number)):
                self.execute(c, ROLE, "UPDATE mothra.small_numbers SET threshold = %s", (number,))

    def test_one_row_at_most(self):
        c = self.conn()
        self.execute(c, ROLE, INSERT, (True, 5))
        with self.assertRaises((errors.UniqueViolation, errors.CheckViolation)):
            self.execute(c, ROLE, INSERT, (False, 7))
        self.execute(c, ROLE, "UPDATE mothra.small_numbers SET enabled = false, threshold = 7")
        self.assertEqual(self.execute(c, ROLE, "SELECT enabled, threshold FROM mothra.small_numbers").fetchall(), [(False, 7)])

    def test_the_storage_role_alone_reads_and_writes(self):
        c = self.conn()
        for role in OTHER_ROLES:
            self.refuse(c, role, "SELECT * FROM mothra.small_numbers")
            with self.assertRaises(errors.InsufficientPrivilege, msg=role):
                self.execute(c, role, INSERT, (True, 5))


if __name__ == "__main__":
    unittest.main()
