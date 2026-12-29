"""Unit test (R-1045): reading the project bans closes its transaction and keeps the caller's committed SET ROLE.

The fake connection keeps the PostgreSQL rule: a rollback cancels a SET ROLE not yet committed."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import flow_raw  # noqa: E402
import history_store  # noqa: E402


class Rows:
    def fetchall(self):
        return [("SUPX",)]


class TransactionalConnection:
    def __init__(self):
        self.committed_role = "superuser"
        self.role = "superuser"
        self.in_transaction = False
        self.commits = 0

    def execute(self, sql):
        self.in_transaction = True
        if sql.startswith("SET ROLE "):
            self.role = sql.removeprefix("SET ROLE ")
        return Rows()

    def commit(self):
        self.committed_role, self.in_transaction = self.role, False
        self.commits += 1

    def rollback(self):
        self.role, self.in_transaction = self.committed_role, False


class ForbiddenBansKeepRole(unittest.TestCase):
    def test_role_holds_after_reading_the_bans(self):
        for store in (flow_raw.MagasinBase, history_store.MagasinHistorique):
            with self.subTest(store=store.__name__):
                connection = TransactionalConnection()
                connection.execute("SET ROLE pmzilla_flow")
                connection.commit()          # as every caller that reads then writes on the same connection
                self.assertEqual(store(connection).forbidden_bans(), ["SUPX"])
                self.assertEqual(connection.role, "pmzilla_flow")
                self.assertFalse(connection.in_transaction)
                self.assertEqual(connection.commits, 1)    # the reading validates nothing: the only commit is the caller's
