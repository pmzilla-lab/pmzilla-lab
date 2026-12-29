"""Audit R-912, C-I5: a failed read does not repeat the text of the driver. Fake connection, no database.

    bash tests/run_all.sh flow_store
"""
import sys
import unittest
from pathlib import Path
from unittest import mock
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import flow_store  # noqa: E402

SENTINEL = "SENTINEL-ROW-VALUE"


class Failure(Exception):
    pass


class Connection:
    def execute(self, *args):
        raise RuntimeError("driver detail " + SENTINEL)

    def close(self):
        pass


class DriverText(unittest.TestCase):
    def test_the_message_holds_no_driver_text(self):
        with mock.patch.object(flow_store, "interdits_des_reglages", lambda s: ()), \
                mock.patch.object(flow_store, "fuseau_export", lambda s: ZoneInfo("Europe/Paris")), \
                mock.patch.object(flow_store, "ouvrir", Connection), mock.patch.object(flow_store, "_erreur", lambda: Failure):
            with self.assertRaises(Failure) as raised:
                flow_store._lire({}, "SELECT 1")
        self.assertNotIn(SENTINEL, str(raised.exception))


if __name__ == "__main__":
    unittest.main()
