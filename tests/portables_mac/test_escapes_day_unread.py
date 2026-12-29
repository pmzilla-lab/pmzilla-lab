"""
Refused night settings on a red night: the journal says that the reds were not learnt, not only that the measure was not written.
Without the day, tools/echappements.py is not called: a later push could be green without the escaped suite.

The real functions of tools/portables_mac.sh are read from the script and run with stand-ins for the tools; nothing is written.

    python3 -m unittest discover -s tests/portables_mac -p test_escapes_day_unread.py
"""
import re
import subprocess
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "tools" / "portables_mac.sh"
UNREAD = "échappements : jour de la nuit illisible (réglages de nuit), rouges non appris"


def functions(*names):
    text = SCRIPT.read_text(encoding="utf-8")
    found = []
    for name in names:
        body = re.search(rf"^{name}\(\) \{{.*?(?:^\}}$|\}}$)" if name == "pm_dire" else rf"^{name}\(\) \{{.*?^\}}$", text, re.M | re.S)
        if body is None:
            raise AssertionError(f"{name} not found in {SCRIPT.name}")
        found.append(body.group(0))
    return "\n".join(found)


class RedNightWithoutItsDay(unittest.TestCase):
    def play(self, day_code):
        stand_ins = (f'pm_nt() {{ [ "$1" = jour-de-nuit ] && {{ {day_code}; }}; return 0; }}\n'
                     'pm_ech() { return 0; }\n'
                     'LAB_DATA_FOLDER=/invented PM_ESPACE=/invented PM_JOB=/invented PM_L_ROUGES=alpha PM_L_INSTABLES="" PM_CONNUES=""\n')
        code = functions("pm_dire", "pm_phrase", "pm_nt_jour_de_nuit", "pm_nt_noms", "pm_nt_dire_lignes", "pm_nuit_trunk")
        done = subprocess.run(["/bin/bash", "-c", code + "\n" + stand_ins + "pm_nuit_trunk"], capture_output=True, text=True, timeout=30)
        self.assertEqual(done.returncode, 0, done.stderr)
        return done.stdout

    def test_the_lost_learning_is_said(self):
        output = self.play("return 4")
        self.assertIn("nuit du trunk : mesure non écrite", output)
        self.assertIn(UNREAD, output)

    def test_nothing_is_said_when_the_day_is_read(self):
        self.assertNotIn(UNREAD, self.play("echo 2026-12-26; return 0"))


if __name__ == "__main__":
    unittest.main()
