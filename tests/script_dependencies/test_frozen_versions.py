"""Frozen versions (change workflow-freeze-versions, R-823): the project Python is one exact release and the test runner's
extra packages are pinned at versions of the lock files. Reads files only: no network, no uv.

The failure messages are in French, like the rest of the suite (design D4).
"""
import re
import shlex
import tempfile
import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
# declared exceptions (design D2): pinned exactly, but not held to the lock versions (both end with the Python 3.15 ticket)
EXCEPTIONS = frozenset({"pymupdf4llm", "pymupdf"})
RUNNER_LINE = re.compile(r'^DEPS="\$\{RUN_ALL_DEPS-(.*)\}"[ \t]*$', re.M)


def check_python(root: Path) -> str | None:
    """Failure message, or None when .python-version holds one exact final release."""
    path = root / ".python-version"
    value = path.read_text(encoding="utf-8").strip() if path.is_file() else None
    if value is not None and re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", value):
        return None
    return f".python-version : version exacte attendue (x.y.z), lu : {'absent' if value is None else value}"


def _name(requirement: str) -> str:
    return re.sub(r"[-_.]+", "-", re.split(r"[\[<>=!~ ;@]", requirement, maxsplit=1)[0]).lower()


def locked_versions(root: Path) -> dict[str, set[str]]:
    held: dict[str, set[str]] = {}
    for lock in sorted((root / "tools").glob("*.py.lock")):
        for package in tomllib.loads(lock.read_text(encoding="utf-8")).get("package", []):
            if "version" in package:
                held.setdefault(_name(package["name"]), set()).add(package["version"])
    return held


def check_runner(root: Path, exceptions: frozenset[str] = EXCEPTIONS) -> list[str]:
    """Failure messages; empty when every package of the runner's line is pinned as the spec asks."""
    runner = root / "tests" / "run_all.sh"
    line = RUNNER_LINE.search(runner.read_text(encoding="utf-8")) if runner.is_file() else None
    words = shlex.split(line.group(1)) if line else []
    requirements = [words[i + 1] for i, word in enumerate(words[:-1]) if word == "--with"]
    if not requirements:
        return ["tests/run_all.sh : ligne DEPS introuvable"]
    names = [_name(r) for r in requirements]
    pins = [re.fullmatch(r"[A-Za-z0-9._-]+(?:\[[A-Za-z0-9._,-]+\])?==([0-9]+(?:\.[0-9]+)*(?:\.?(?:post)[0-9]+)?)", r)
            for r in requirements]
    messages = []
    unpinned = [name for name, pin in zip(names, pins) if not pin]
    if unpinned:
        messages.append(f"DEPS : version exacte attendue : {', '.join(unpinned)}")
    twice = sorted({name for name in names if names.count(name) > 1})
    if twice:
        messages.append(f"DEPS : paquet en double : {', '.join(twice)}")
    held = locked_versions(root)
    for name, pin in zip(names, pins):
        if pin and name not in exceptions and name in held and pin.group(1) not in held[name]:
            messages.append(f"DEPS : version absente des verrous : {name} {pin.group(1)} (verrous : {', '.join(sorted(held[name]))})")
    return messages


class Tree(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        (self.root / "tools").mkdir()
        (self.root / "tests").mkdir()

    def version(self, text: str):
        (self.root / ".python-version").write_text(text, encoding="utf-8")

    def runner(self, *requirements: str):
        options = " ".join(f'--with "{r}"' for r in requirements)
        (self.root / "tests" / "run_all.sh").write_text(f'#!/bin/bash\nDEPS="${{RUN_ALL_DEPS-{options}}}"\n', encoding="utf-8")

    def lock(self, script: str, **packages: str):
        body = "".join(f'[[package]]\nname = "{n}"\nversion = "{v}"\n\n' for n, v in packages.items())
        (self.root / "tools" / f"{script}.py.lock").write_text("version = 1\n\n" + body, encoding="utf-8")


class ProjectPythonIsOneExactRelease(Tree):
    def test_exact_release(self):
        self.version("3.12.4\n")
        self.assertIsNone(check_python(self.root))

    def test_series_instead_of_a_release(self):
        self.version("3.12\n")
        self.assertEqual(check_python(self.root), ".python-version : version exacte attendue (x.y.z), lu : 3.12")

    def test_pre_release(self):
        self.version("3.13.0rc1\n")
        self.assertIn("3.13.0rc1", check_python(self.root) or "")

    def test_version_file_empty(self):
        self.version("")
        self.assertIn(".python-version", check_python(self.root) or "")

    def test_version_file_absent(self):
        self.assertEqual(check_python(self.root), ".python-version : version exacte attendue (x.y.z), lu : absent")

    def test_the_repository(self):
        self.assertIsNone(check_python(ROOT))


class RunnerPackagesArePinnedAtLockedVersions(Tree):
    def two_locks(self):
        self.lock("one", alpha="1.2.0")
        self.lock("two", alpha="1.3.0")

    def test_pins_held_by_the_locks(self):
        self.two_locks()
        self.runner("alpha==1.2.0")
        self.assertEqual(check_runner(self.root), [])

    def test_bound_instead_of_an_exact_version(self):
        self.two_locks()
        for requirement in ("alpha", "alpha<2", "alpha==1.*"):
            with self.subTest(requirement):
                self.runner(requirement)
                self.assertEqual(check_runner(self.root), ["DEPS : version exacte attendue : alpha"])

    def test_extra_in_brackets(self):
        self.lock("one", beta="2.0.1")
        self.runner("beta[fast]==2.0.1")
        self.assertEqual(check_runner(self.root), [])

    def test_package_pinned_twice(self):
        self.two_locks()
        self.runner("alpha==1.2.0", "alpha==1.3.0")
        self.assertEqual(check_runner(self.root), ["DEPS : paquet en double : alpha"])

    def test_version_that_no_lock_holds(self):
        self.two_locks()
        self.runner("alpha==1.4.0")
        self.assertEqual(check_runner(self.root), ["DEPS : version absente des verrous : alpha 1.4.0 (verrous : 1.2.0, 1.3.0)"])

    def test_declared_exception(self):
        self.lock("one", gamma="2.1.0")
        self.runner("gamma==1.9.0")
        self.assertEqual(check_runner(self.root, frozenset({"gamma"})), [])
        self.runner("gamma<2")
        self.assertEqual(check_runner(self.root, frozenset({"gamma"})), ["DEPS : version exacte attendue : gamma"])

    def test_edition_without_the_private_locks(self):
        self.lock("one", alpha="1.2.0")
        self.runner("delta==4.0.0")
        self.assertEqual(check_runner(self.root), [])

    def test_runner_line_not_found(self):
        (self.root / "tests" / "run_all.sh").write_text("#!/bin/bash\n", encoding="utf-8")
        self.assertEqual(check_runner(self.root), ["tests/run_all.sh : ligne DEPS introuvable"])

    def test_the_repository(self):
        self.assertEqual(check_runner(ROOT), [])


if __name__ == "__main__":
    unittest.main()
