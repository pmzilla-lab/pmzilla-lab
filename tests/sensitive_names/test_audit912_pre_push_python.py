"""Audit R-912, B4: the pre-push hook takes no python3 from the PATH.

    bash tests/run_all.sh sensitive_names
"""
import re
import unittest
from pathlib import Path

HOOK = Path(__file__).resolve().parents[2] / "tools" / "hooks" / "pre-push"


class AbsoluteInterpreter(unittest.TestCase):
    def test_no_bare_python3_is_run(self):
        bare = [number for number, line in enumerate(HOOK.read_text(encoding="utf-8").splitlines(), 1)
                if not line.lstrip().startswith("#") and re.search(r"(?:^|[|;&(])\s*python3\s", line)]
        self.assertEqual(bare, [])


if __name__ == "__main__":
    unittest.main()
