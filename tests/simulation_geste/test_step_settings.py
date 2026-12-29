"""Settings of `tools/simulation_geste.py` read from `workshop.json` (B1 to B12). Invented values, temporary tree, fake pgrep and docker: no database, no network.

    python3 -I -m unittest discover -s tests/simulation_geste -p test_step_settings.py -v
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import simulation_geste  # noqa: E402

TOOL = ROOT / "tools" / "simulation_geste.py"
TEMPLATE = ROOT / "tools" / "etapes" / "modele-geste.zsh"
READER = ROOT / "tools" / "workshop_settings.py"
BODY_MARK = "# ===== CORPS DU FICHIER ====="
BLOCK_MARK = "# ===== DEBUT DU BLOC ====="
SHA = "0123456789abcdef0123456789abcdef01234567"
PREFIX = "EXAMPLE_DB_PASSWORD"
NAMES = [PREFIX, PREFIX + "_READER", PREFIX + "_READER_VIEWS"]
VALUES = {"password_prefix": PREFIX,
          "password_variables": NAMES,
          "launcher_process": "ci/start.sh",
          "container_filters": ["example-ci-", "example-test-db"],
          "container_label": "example proof container",
          "rehearsal_script": "rehearse.sh",
          "clearance_tool": "tools/clearance.py",
          "image_file": "compose.yml",
          "throwaway_server": "example-simulation"}
# Names the tool and the template must never hold, kept as (length, SHA-256) so that this repository does not write them.
# To add one: (len(word), sha256(word.encode()).hexdigest()).
BANNED = ((23, "d3d04704b9c6c3aef24be5f153c4be83cd490c8f87043ef792cc3f86e6452446"),
          (7, "cc46ab0f5ab3ba969aa9d46facca29d7dd3be85f8c14782ce45e9ce98e79b341"),
          (11, "8cd40cf837e55164cee759eeb94766f349c163c28052f3ab364b7b3b1a26f32a"),
          (19, "50cd7e54585bec43526f8b183785e4238d6ebc4dd81d87a4268b7495e6f6ddee"),
          (32, "495f29f24904ca7f62e72e6b74b84ce4b24c5b2bc52eabe3616c0f3fdcb977c3"),
          (12, "c98be3f6900d634aa904006136fabc00b1d5fa238d1c09e8a25fd0084e5c01ef"),
          (18, "89e6304c0b495d827ffce1ecec50d37ff433d21d6efd6f04c0b6649e49923746"),
          (14, "b0a8281e9466910e5f09502e5d0d3ca720c7390e160dac5e6f4c38eeed54be54"),
          (22, "bfd88e187cfef8494cad3f7f1b55d54916655c985a98a47abf4e69e8e6f1f3a1"),
          (11, "ed6c006c854d3027157b982746c8b1bf3da0fa0ba76e75399dd51ea3cdab47ac"))
FAKE_CLEARANCE = """import json, sys
from pathlib import Path
with open(Path(__file__).resolve().parent.parent / "clearance.log", "a") as log:
    log.write(json.dumps(sys.argv[1:]) + "\\n")
sys.exit(1 if sys.argv[1] == "masking-range" else 0)
"""
FAKE_PGREP = """#!/bin/sh
printf '%s\\n' "$@" > "$FAKE_DIR/pgrep.args"
if [ -s "$FAKE_DIR/pgrep.out" ]; then cat "$FAKE_DIR/pgrep.out"; exit 0; fi
exit 1
"""
FAKE_DOCKER = """#!/bin/sh
{ for a in "$@"; do printf '%s\\t' "$a"; done; echo; } >> "$FAKE_DIR/docker.log"
[ "$1" = ps ] && [ -f "$FAKE_DIR/docker.ps" ] && cat "$FAKE_DIR/docker.ps"
exit 0
"""


def header(prefix=PREFIX, names=NAMES):
    return f"STEP_PASSWORD_PREFIX=({prefix}); STEP_PASSWORD_NAMES=({' '.join(names)})"


def step_text(body, line=None, template=TEMPLATE):
    """A step file built from the template: `line` is the filled header (None: the expected one, "": no header)."""
    head = template.read_text(encoding="utf-8").split(BODY_MARK)[0]
    before, block = head.split(BLOCK_MARK, 1)
    before = "".join(l for l in before.splitlines(True) if not l.startswith("STEP_PASSWORD_"))
    line = header() if line is None else line
    before = before.replace('ETAPE_NOM="modele-geste"', 'ETAPE_NOM="essai"') + (line + "\n" if line else "")
    return before + BLOCK_MARK + block + BODY_MARK + "\n" + body.rstrip("\n") + "\n"


class SettingsTree(unittest.TestCase):
    """One temporary tree per class (tool, template, reader, fake clearance tool); `workshop.json` and the fakes are reset per test."""

    @classmethod
    def setUpClass(cls):
        cls._tree = tempfile.TemporaryDirectory()
        cls.tree = Path(os.path.realpath(cls._tree.name)) / "tree"
        (cls.tree / "tools" / "etapes").mkdir(parents=True)
        for source in (TOOL, READER, TEMPLATE):
            shutil.copy(source, cls.tree / source.relative_to(ROOT))
        (cls.tree / "tools" / "clearance.py").write_text(FAKE_CLEARANCE, encoding="utf-8")
        (cls.tree / "compose.yml").write_text("services:\n  db:\n    image: example/db:1\n", encoding="utf-8")

    @classmethod
    def tearDownClass(cls):
        cls._tree.cleanup()

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.work = Path(os.path.realpath(directory.name))
        (self.work / "bin").mkdir()
        for name, text in (("pgrep", FAKE_PGREP), ("docker", FAKE_DOCKER)):
            (self.work / "bin" / name).write_text(text, encoding="utf-8")
            (self.work / "bin" / name).chmod(0o755)
        self.settings_path = self.tree / "workshop.json"
        self.settings_path.unlink(missing_ok=True)
        (self.tree / "clearance.log").unlink(missing_ok=True)
        self.settings(VALUES)

    def settings(self, values):
        self.settings_path.unlink(missing_ok=True)
        self.settings_path.write_text(json.dumps({"simulation_geste": values}), encoding="utf-8")

    def run_tool(self, *arguments):
        env = {"PATH": f"{self.work / 'bin'}:{os.environ.get('PATH', '')}", "HOME": str(self.work), "LANG": "C.UTF-8", "FAKE_DIR": str(self.work)}
        return subprocess.run([sys.executable, "-I", str(self.tree / "tools" / "simulation_geste.py"), *arguments], env=env, cwd=self.work,
                              capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=60)

    def step(self, body="faire true\nsortir 0", line=None):
        path = self.work / "step.zsh"
        path.write_text(step_text(body, line), encoding="utf-8")
        return str(path)

    def assert_setting_refused(self, key, path=None):
        result = self.run_tool(path or self.step())
        self.assertEqual((result.returncode, result.stdout), (2, f"simulation : réglage absent ou illisible : {key}\n"), result.stderr)

    def control(self, result, name):
        found = [l for l in result.stdout.split("\n") if l.startswith(f"contrôle {name} : ")]
        self.assertEqual(len(found), 1, result.stdout + result.stderr)
        return found[0]

    def docker_calls(self):
        log = self.work / "docker.log"
        return [l.rstrip("\t").split("\t") for l in log.read_text(encoding="utf-8").splitlines()] if log.exists() else []


class Refusals(SettingsTree):
    def test_each_missing_key_is_named(self):
        for key in VALUES:
            with self.subTest(key=key):
                self.settings({k: v for k, v in VALUES.items() if k != key})
                self.assert_setting_refused(key)

    def test_each_wrong_value_is_refused(self):
        cases = []
        for key in ("password_prefix", "launcher_process", "container_label", "rehearsal_script", "clearance_tool", "image_file", "throwaway_server"):
            cases += [(key, ""), (key, "  "), (key, "-x"), (key, ["x"]), (key, 1)]
        for key in ("password_variables", "container_filters"):
            cases += [(key, []), (key, [""]), (key, ["  "]), (key, "x"), (key, [1])]
        cases += [("container_filters", ["example-ci-", "-x"]), ("password_prefix", "1ABC"), ("password_prefix", "A-B"),
                  ("password_variables", [PREFIX + "-X"]), ("password_variables", [PREFIX, PREFIX]), ("password_variables", ["OTHER_NAME"]),
                  ("password_variables", ["-x"])]
        for key in ("clearance_tool", "image_file"):
            cases += [(key, "/etc/example"), (key, "../example"), (key, "tools/../example")]
        cases += [("throwaway_server", "Example"), ("throwaway_server", "a b"), ("throwaway_server", "_x")]
        for key, value in cases:
            with self.subTest(key=key, value=value):
                self.settings({**VALUES, key: value})
                self.assert_setting_refused(key)

    def test_missing_or_unreadable_file(self):
        with self.subTest(case="absent"):
            self.settings_path.unlink()
            self.assert_setting_refused("workshop.json")
        for name, text in (("bad JSON", "{not json"), ("key twice", '{"simulation_geste": {}, "simulation_geste": {}}')):
            with self.subTest(case=name):
                self.settings_path.write_text(text, encoding="utf-8")
                self.assert_setting_refused("workshop.json")
        with self.subTest(case="link"):
            self.settings(VALUES)
            real = self.work / "elsewhere.json"
            real.write_text(self.settings_path.read_text(encoding="utf-8"), encoding="utf-8")
            self.settings_path.unlink()
            self.settings_path.symlink_to(real)
            self.assert_setting_refused("workshop.json")
        with self.subTest(case="reader absent"):
            self.settings(VALUES)
            reader = self.tree / "tools" / "workshop_settings.py"
            reader.unlink()
            self.addCleanup(shutil.copy, READER, reader)
            self.assert_setting_refused("tools/workshop_settings.py")

    def test_settings_are_read_before_the_step_file(self):
        self.settings({k: v for k, v in VALUES.items() if k != "image_file"})
        self.assert_setting_refused("image_file", str(self.work / "no-such-file.zsh"))

    def test_usage_comes_before_settings(self):
        self.settings_path.unlink()
        for arguments in ((), ("a", "b"), ("--help",)):
            with self.subTest(arguments=arguments):
                result = self.run_tool(*arguments)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "usage : simulation_geste.py <fichier d'étape zsh>\n")


class Uses(SettingsTree):
    def test_launcher_process_from_settings(self):
        (self.work / "pgrep.out").write_text("4242\n", encoding="utf-8")
        result = self.run_tool(self.step())
        self.assertEqual((self.work / "pgrep.args").read_text(encoding="utf-8").split("\n")[:2], ["-f", "ci/start.sh"])
        self.assertEqual(self.control(result, "agents"), "contrôle agents : rouge (start en cours)")

    def test_container_filters_from_settings(self):
        (self.work / "docker.ps").write_text("example-ci-1\n", encoding="utf-8")
        result = self.run_tool(self.step())
        listings = [c for c in self.docker_calls() if c[0] == "ps"]
        self.assertEqual(listings, [["ps", "--filter", "name=example-ci-", "--filter", "name=example-test-db", "--format", "{{.Names}}"]])
        self.assertEqual(self.control(result, "agents"), "contrôle agents : rouge (example proof container en cours)")

    def test_rehearsal_script_is_literal(self):
        result = self.run_tool(self.step('faire bash /pin/rehearse.sh up\nsortir 0'))
        self.assertIn("rouge", self.control(result, "mot de passe"))
        result = self.run_tool(self.step('faire bash /pin/rehearseXsh up\nsortir 0'))
        self.assertEqual(self.control(result, "mot de passe"), "contrôle mot de passe : sans objet (aucune copie de répétition)")

    def test_password_control_uses_the_settings(self):
        line = f'faire env {NAMES[0]}=x {NAMES[2]}=x bash /pin/rehearse.sh up'
        path = self.step(line + "\nsortir 0")
        number = 1 + Path(path).read_text(encoding="utf-8").split("\n").index(line)
        self.assertEqual(self.control(self.run_tool(path), "mot de passe"), f"contrôle mot de passe : rouge (ligne {number} : {NAMES[1]} absente)")

    def test_clearance_image_and_server_from_settings(self):
        result = self.run_tool(self.step(f'BR="feat/example"\nTIP="{SHA}"\nREQ_A="SELECT 1"\nsortir 0'))
        self.assertEqual(self.control(result, "revue"), "contrôle revue : vert (clearance admise)", result.stdout)
        log = self.tree / "clearance.log"
        self.assertEqual([json.loads(l)[0] for l in log.read_text(encoding="utf-8").splitlines()], ["masking-range", "clearance"])
        runs = [c for c in self.docker_calls() if c[0] == "run"]
        self.assertEqual(len(runs), 1, result.stdout)
        name = runs[0][runs[0].index("--name") + 1]
        self.assertRegex(name, r"^example-simulation-\d+-\d+$")
        self.assertEqual(runs[0][runs[0].index("--label") + 1], "example-simulation=1")
        self.assertEqual(runs[0][-1], "example/db:1")
        self.assertIn(["rm", "-f", "-v", name], self.docker_calls())


class Blanks(SettingsTree):
    def test_blank_or_control_character_is_refused(self):
        forms = {"leading space": lambda v: " " + v,
                 "trailing space": lambda v: v + " ",
                 "leading tab": lambda v: "\t" + v,
                 "trailing tab": lambda v: v + "\t",
                 "inner tab": lambda v: v[:1] + "\t" + v[1:],
                 "leading newline": lambda v: "\n" + v,
                 "trailing newline": lambda v: v + "\n",
                 "inner newline": lambda v: v[:1] + "\n" + v[1:],
                 "trailing carriage return": lambda v: v + "\r"}
        path = self.step()
        for key, value in VALUES.items():
            for name, form in forms.items():
                # In a list, the last entry only is spoiled: every entry has to be checked, not the first one.
                wrong = value[:-1] + [form(value[-1])] if isinstance(value, list) else form(value)
                with self.subTest(key=key, form=name):
                    self.settings({**VALUES, key: wrong})
                    self.assert_setting_refused(key, path)


class Code(unittest.TestCase):
    def test_controls_require_settings(self):
        with self.assertRaises(TypeError):
            simulation_geste.controle_agents("", "")
        with self.assertRaises(TypeError):
            simulation_geste.controle_mot_de_passe(["echo a"])

    def test_no_product_name_in_code(self):
        for source in (TOOL, TEMPLATE):
            text = source.read_text(encoding="utf-8")
            for length, digest in BANNED:
                with self.subTest(source=source.name, word=digest[:12]):
                    found = {text[i:i + length] for i in range(len(text) - length + 1) if sha256(text[i:i + length].encode()).hexdigest() == digest}
                    self.assertFalse(found, f"{sorted(found)} is still in {source.name}")


if __name__ == "__main__":
    unittest.main()
