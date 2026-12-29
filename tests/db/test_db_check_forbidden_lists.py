"""tools/db.py verifier-liste-interdite : comparaison des listes des projets interdits au réglage, sur une fausse connexion (aucune base).

The rehearsal case (last class) runs the command for real on a throwaway database migrated from 0054 with an invented setting (skipped without it).
"""
import contextlib
import io
import os
import secrets
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import db  # noqa: E402
import test_db as base  # noqa: E402

SETTING = ("FICTA", "FICTB")


class FakeConnection:
    def __init__(self, flow, quality):
        self.tables = {"flow": flow, "quality": quality}
        self.statements = []

    def execute(self, query, params=None):
        text = query if isinstance(query, str) else query.as_string(None)
        self.statements.append(text)
        self.rows = [(p,) for p in next((v for s, v in self.tables.items() if f'"{s}".' in text), ())]
        return self

    def fetchall(self):
        return self.rows

    def close(self):
        pass


@unittest.skipIf(db.psycopg is None, "psycopg absent")
class TestCheckForbiddenLists(unittest.TestCase):
    def run_command(self, flow, quality, setting=SETTING):
        connection = FakeConnection(flow, quality)
        out = io.StringIO()
        with mock.patch.object(db, "lire_liste_interdite", return_value=setting), \
                mock.patch.object(db, "connect", return_value=connection), contextlib.redirect_stdout(out):
            code = db.main(["verifier-liste-interdite"])
        return code, out.getvalue(), connection

    def test_identical_lists_code_0_counts_only_read_only(self):
        code, out, connection = self.run_command(["FICTB", "FICTA"], ["FICTA", "FICTB"])
        self.assertEqual(code, 0, out)
        self.assertNotIn("FICT", out)
        self.assertEqual(connection.statements[0], "SET TRANSACTION READ ONLY")

    def test_missing_extra_or_different_row_code_1(self):
        full = ["FICTA", "FICTB"]
        for other in ([], ["FICTA"], full + ["FICTC"], ["FICTA", "FICTC"], ["ficta", "FICTB"]):
            for flow, quality in ((other, full), (full, other)):
                with self.subTest(flow=flow, quality=quality):
                    code, out, _ = self.run_command(flow, quality)
                    self.assertEqual(code, 1, out)
                    self.assertNotIn("FICT", out.upper().replace("FORBIDDEN", ""))

    def test_case_duplicates_of_the_setting_count_once(self):
        code, out, _ = self.run_command(["FICTA"], ["FICTA"], setting=("FICTA", "ficta "))
        self.assertEqual(code, 0, out)


class TestCheckForbiddenListsOnThrowawayDatabase(unittest.TestCase):
    """Throwaway database pmzilla_test_<hex>, dropped on cleanup in every case."""

    def setUp(self):
        if not base.BASE_DISPONIBLE:
            self.skipTest(base.MESSAGE_SAUT)
        self.temp = tempfile.TemporaryDirectory()
        self.folder = Path(self.temp.name)
        self.name = "pmzilla_test_" + secrets.token_hex(6)
        self.opened = []
        self.admin = db.connect(base.URL_BASE, password=base.MOT_DE_PASSE, autocommit=True)
        self.addCleanup(self._drop)
        self.admin.execute(f'CREATE DATABASE "{self.name}"')

    def _drop(self):
        for conn in self.opened:
            with contextlib.suppress(Exception):
                conn.close()
        with contextlib.suppress(Exception):
            self.admin.execute(f'DROP DATABASE IF EXISTS "{self.name}" WITH (FORCE)')
        self.admin.close()
        self.temp.cleanup()

    def filled_flow_tables(self, c):
        tables = c.execute("SELECT tablename FROM pg_tables WHERE schemaname = 'flow' ORDER BY 1").fetchall()
        filled = {f"flow.{t}" for (t,) in tables if c.execute(f'SELECT EXISTS (SELECT 1 FROM flow."{t}")').fetchone()[0]}
        c.commit()
        return filled

    def test_rehearsal_check_accepts_only_lists_identical_to_the_setting(self):
        invented, extra = ("ZZQA", "ZZQB"), "ZZQC"
        setting = self.folder / "flux-invented.yaml"
        setting.write_text("forbidden_projects:\n" + "".join(f"  - {p}\n" for p in invented), encoding="utf-8")
        migrations = db.lister_migrations(db.DOSSIER_MIGRATIONS)
        c = db.connect(base.url_vers(self.name), password=base.MOT_DE_PASSE)
        self.opened.append(c)
        with mock.patch.dict(os.environ, {"PMZILLA_LAB_FLOW_CONFIG": str(setting)}):
            self.assertTrue(db.lire_liste_interdite() == invented, "the invented setting is not the one read")
            db.migrer(c, [m for m in migrations if m.numero <= 54])
            c.commit()
            db.migrer(c, migrations)
            c.commit()
        env = dict(os.environ) | {db.VARIABLE_URL: base.url_vers(self.name), db.VARIABLE_MOT_DE_PASSE: base.MOT_DE_PASSE,
                                  db.VARIABLE_SECURITY: "/usr/bin/false", "PMZILLA_LAB_FLOW_CONFIG": str(setting)}
        self.assertNotEqual(urlsplit(env[db.VARIABLE_URL]).port, db.PORT_STANDARD, "the throwaway port must not be the standard one")
        env.pop("PMZILLA_LAB_DB_PORT", None)  # as in the rehearsal, the copy port differs from the configured real one

        def check(expected_code):
            run = subprocess.run([sys.executable, str(ROOT / "tools" / "db.py"), "verifier-liste-interdite"], cwd=ROOT, env=env,
                                 capture_output=True, text=True, check=False)
            self.assertEqual(run.returncode, expected_code, f"code {run.returncode}, expected {expected_code}")
            output = (run.stdout + run.stderr).casefold()
            shown = sum(p.casefold() in output for p in (*invented, extra))
            self.assertEqual(shown, 0, f"{shown} project name(s) in the output")

        with self.subTest("identical lists"):
            check(0)
        with self.subTest("only forbidden_projects is non-empty in flow"):
            self.assertEqual(self.filled_flow_tables(c), {"flow.forbidden_projects"})
        changes = {"one row more": ("INSERT INTO {}.forbidden_projects (project) VALUES (%s)", (extra,)),
                   "one row less": ("DELETE FROM {}.forbidden_projects WHERE project = %s", (invented[1],)),
                   "one row different": ("UPDATE {}.forbidden_projects SET project = %s WHERE project = %s", (extra, invented[1]))}
        for schema in ("flow", "quality"):
            for label, (query, params) in changes.items():
                with self.subTest(schema=schema, change=label):
                    self.assertEqual(c.execute(query.format(schema), params).rowcount, 1)
                    c.commit()
                    try:
                        check(1)
                    finally:
                        c.execute(f"DELETE FROM {schema}.forbidden_projects")
                        for project in invented:
                            c.execute(f"INSERT INTO {schema}.forbidden_projects (project) VALUES (%s)", (project,))
                        c.commit()
        with self.subTest("restored lists"):
            check(0)


if __name__ == "__main__":
    unittest.main()
