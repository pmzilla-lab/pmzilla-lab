"""Values of the relay settings of this project (workshop connection, group 2, step D; design D8).

    python3 -m unittest discover -s tests/relais_session -v
"""
import json
import unittest
from pathlib import Path

SETTINGS = Path(__file__).resolve().parents[2] / "tools" / "hooks" / "session_relay.json"


class ValuesOfTheProject(unittest.TestCase):
    def test_every_value_is_the_one_of_the_identical_version(self):
        self.assertEqual(json.loads(SETTINGS.read_text(encoding="utf-8")), {"folder": "brouillons/relais", "time_zone": "Europe/Paris"})


if __name__ == "__main__":
    unittest.main()
