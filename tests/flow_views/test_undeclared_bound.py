"""The session reader stops on a column that BORNES does not declare (Argus review P3 of masking-optional): an unknown bound is never
taken as (0, False), which would let the masking check pass wrongly. Unit test, invented names."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import flow_views as fv  # noqa: E402


class UndeclaredBoundStopsTheRead(unittest.TestCase):
    def test_a_declared_column_returns_its_bounds(self):
        self.assertEqual(fv._borne("v_team_blocked_share", "blocked"), (0, True))

    def test_an_undeclared_column_stops(self):
        with self.assertRaises(KeyError):
            fv._borne("v_team_blocked_share", "invented_column")

    def test_an_undeclared_view_stops(self):
        with self.assertRaises(KeyError):
            fv._borne("v_invented_view", "blocked")


if __name__ == "__main__":
    unittest.main()
