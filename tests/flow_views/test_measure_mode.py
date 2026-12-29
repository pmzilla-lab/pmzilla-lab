"""
Measure-only mode of tools/flow_views.py (`--measure` on `masked-cells` and `masked-cell-keys`; change masking-optional, author's decision of 23/12): the masking gate measures
v_team_open_age and v_team_blocked_share, refused to sessions, on a throwaway database only.

    bash tests/run_all.sh flow_views

The only authority is the mark of the database itself (tools/db.py, marque_jetable_lue), never the option nor a variable. The real check runs here on a fake connection: no database,
synthetic rows only. Written before the code (red: `--measure` does not exist, argparse exits 2).
"""
import contextlib
import io
import os
import re
import sys
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "tools"))
import flow_views as fv  # noqa: E402
from test_cles_masquees import BASE_JETABLE, LIGNE_CLE, VARIABLES  # noqa: E402
from test_masked_cells import GROS, IDENTIFIANTS, NOM_DISTINCTIF, PETIT, lecture  # noqa: E402

MEASURED = ("v_team_open_age", "v_team_blocked_share")
STILL_REFUSED = ("v_team_fix_version_lag", "v_team_jira_ids", "v_teams", "quality_by_product", "v_version_quality_photo")
PASSWORD_VARIABLE = fv.db.variable_du_role(fv.ROLE)
ENV = {**BASE_JETABLE, PASSWORD_VARIABLE: "synthetic"}
COUNT_LINES = (re.compile(r"^view \w+, column \w+: \d+ masked cells out of \d+$"),
               re.compile(r"^view \w+: \d+ masked cells out of \d+, \d+ of them one unit wide$"),
               re.compile(r"^view \w+: \d+ created-defects cells masked alone by the week chain, \d+ of them one unit wide$"),
               re.compile(r"^\w+: refused, masking not guaranteed$"))


ROWS = {      # test_masked_cells.py has no rows for these two views: a large cell and a small one each, synthetic
    "v_team_open_age": [(NOM_DISTINCTIF, "Done", "0-7", GROS), (NOM_DISTINCTIF, "Open", "0-7", PETIT)],
    "v_team_blocked_share": [(NOM_DISTINCTIF, date(2026, 4, 1), GROS, 457, 50.1), (NOM_DISTINCTIF, date(2026, 7, 1), GROS, PETIT, 0.2)],
}


def rows(view, *args, **kwargs):
    columns, others = lecture()(view)
    return columns, ROWS.get(view, others)


def database(mark):
    """A fake `db.connect`: the mark query returns one row ("present"), none ("absent"), or the connection fails ("unreadable")."""
    if mark == "unreadable":
        return mock.Mock(side_effect=OSError("synthetic failure"))
    connection = mock.MagicMock()
    connection.__enter__.return_value = connection
    connection.execute.return_value.fetchall.return_value = [(1,)] if mark == "present" else []
    return mock.Mock(return_value=connection)


def run(argv, mark, env=None):
    """fv.main in English with the given environment and database mark; returns (code, stdout, stderr, fake view reader)."""
    out, err = io.StringIO(), io.StringIO()
    clean = {k: v for k, v in os.environ.items() if k not in VARIABLES and not k.startswith(fv.db.VARIABLE_MOT_DE_PASSE)}
    clean.update(ENV if env is None else env)
    reader = mock.Mock(side_effect=rows)
    with mock.patch.dict(os.environ, clean, clear=True), mock.patch.object(fv, "seuil_configure", return_value=fv.PLANCHER), \
            mock.patch.object(fv.db, "connect", database(mark)), mock.patch.object(fv, "lire", reader), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = fv.main(["--language", "en", *argv])
        except SystemExit as stop:
            code = stop.code
    return code, out.getvalue(), err.getvalue(), reader


class MeasureMode(unittest.TestCase):
    def test_refused_without_the_throwaway_mark(self):
        """Mark absent or unreadable, or the standard port even with a mark: code 9, nothing printed, no view read."""
        standard = {"DBTEST_PORT": "5432", "PMZILLA_LAB_DB_PORT": "5432", PASSWORD_VARIABLE: "synthetic"}
        no_password = dict(BASE_JETABLE)      # the mark cannot be read at all
        cases = (("mark absent", "absent", None), ("mark unreadable", "unreadable", None), ("mark unreadable, no password", "present", no_password),
                 ("standard port", "present", standard))
        for command in ("masked-cells", "masked-cell-keys"):
            for name, mark, env in cases:
                with self.subTest(command=command, case=name):
                    code, out, err, reader = run([command, "--measure"], mark, env)
                    self.assertEqual(code, fv.CODE_CLES_HORS_BASE_DE_TEST, err)
                    self.assertEqual(out, "")
                    self.assertTrue(err.strip())
                    reader.assert_not_called()

    def test_outside_the_mode_the_refusal_is_whole_and_the_mode_prints_counts_and_fingerprints_only(self):
        # outside the mode, on a marked throwaway database too: both views stay refused to sessions
        for command in ("masked-cells", "masked-cell-keys"):
            code, out, _, _ = run([command], "present")
            self.assertEqual(code, fv.CODE_MASQUAGE_NON_GARANTI)
            for view in MEASURED:
                self.assertIn(f"{view}: refused, masking not guaranteed", out.splitlines())
                self.assertNotRegex(out, rf"(view|cle) {view}\b")
        for view in MEASURED:
            code, out, _, _ = run(["show", view], "present")
            self.assertEqual((code, out), (fv.CODE_MASQUAGE_NON_GARANTI, ""))
            code, out, _, _ = run(["show", view, "--measure"], "present")
            self.assertEqual((code, out), (2, ""), "show has no measure mode")

        # in the mode: counts for the two views, the five other refused views stay refused
        code, counts, err, _ = run(["masked-cells", "--measure"], "present")
        self.assertEqual(code, fv.CODE_MASQUAGE_NON_GARANTI, err)
        for line in counts.splitlines():
            self.assertTrue(any(pattern.match(line) for pattern in COUNT_LINES), line)
        refused = {line.split(":")[0] for line in counts.splitlines() if ": refused" in line}
        self.assertEqual(refused, set(STILL_REFUSED))

        # fingerprints for the two views, and as many as the counts (what tools/ci_local.sh checks before printing a measure)
        code, keys, err, _ = run(["masked-cell-keys", "--measure"], "present")
        self.assertEqual(code, fv.CODE_MASQUAGE_NON_GARANTI, err)
        for line in keys.splitlines():
            self.assertTrue(LIGNE_CLE.match(line) or COUNT_LINES[-1].match(line), line)
        for view in MEASURED:
            total = re.search(rf"^view {view}: (\d+) masked cells out of (\d+),", counts, re.M)
            self.assertIsNotNone(total, view)
            states = [m.group(4) for m in map(LIGNE_CLE.match, keys.splitlines()) if m and m.group(1) == view]
            self.assertTrue(states, view)
            self.assertEqual((states.count("masquee"), len(states)), (int(total.group(1)), int(total.group(2))), view)
        for view in STILL_REFUSED:
            self.assertNotIn(f"cle {view} ", keys)

        # never a row: no name, no identifier, no count value of the synthetic rows
        printed = re.sub(r"[0-9a-f]{64}", "", counts + keys)
        for forbidden in (NOM_DISTINCTIF, *IDENTIFIANTS, str(GROS), "457", "50.1", "0-7", "2026-04-01"):
            self.assertNotIn(forbidden, printed)


if __name__ == "__main__":
    unittest.main()
