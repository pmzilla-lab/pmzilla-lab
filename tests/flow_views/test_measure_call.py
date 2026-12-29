"""
tools/ci_local.sh (function ms_arbre of the measure text) passes `--measure` to masked-cells and masked-cell-keys, only to a tree whose reader declares it (main's may not).

    bash tests/run_all.sh flow_views

The function is extracted from the script and run with a fake `uv` that logs its arguments: no database, no container.
"""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


class MeasureCall(unittest.TestCase):
    def calls(self, reader_text):
        script = (ROOT / "tools" / "ci_local.sh").read_text(encoding="utf-8")
        body = script.split("<<'FIN_MESURE' || true\n", 1)[1].split("\nFIN_MESURE\n", 1)[0]
        with tempfile.TemporaryDirectory() as tmp:
            tree, bin_dir, log = Path(tmp, "tree"), Path(tmp, "bin"), Path(tmp, "log")
            (tree / "tools").mkdir(parents=True)
            (tree / "tools" / "flow_views.py").write_text(reader_text, encoding="utf-8")
            bin_dir.mkdir()
            Path(tmp, "measure.sh").write_text(body, encoding="utf-8")
            fake = bin_dir / "uv"
            fake.write_text('#!/bin/sh\necho "$*" >> "$LOG"\n', encoding="utf-8")
            fake.chmod(0o755)
            env = {**os.environ, "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}", "LOG": str(log)}
            subprocess.run(["bash", "-c", 'source "$1"; ms_arbre "$2"', "_", str(Path(tmp, "measure.sh")), str(tree)], env=env, capture_output=True, check=False)
            return [line for line in log.read_text(encoding="utf-8").splitlines() if "tools/flow_views.py" in line]

    def test_measure_flag_follows_the_reader_of_the_tree(self):
        for reader_text, suffix in (('add_argument("--measure")\n', " --measure"), ("# older reader\n", "")):
            with self.subTest(reader=reader_text):
                calls = self.calls(reader_text)
                self.assertEqual([c.split("tools/flow_views.py ", 1)[1] for c in calls],
                                 [f"--language en masked-cells{suffix}", f"--language en masked-cell-keys{suffix}"])


if __name__ == "__main__":
    unittest.main()
