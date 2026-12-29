"""Values of this project for the components watch (workshop connection, group 2, step F; design D4).

    python3 -m unittest discover -s tests/composants -p test_components_project_values.py
"""
import importlib.util
import unittest
from pathlib import Path

MODULE = Path(__file__).resolve().parents[2] / "tools" / "components_project.py"

EXPECTED = {
    "INVENTORY": "docs/pmzilla/composants.yaml",
    "GUIDE": "docs/pmzilla/installation.md",
    "NODE_VERSION_FILE": "mothra/.node-version",
    "NODE_COMPONENT": "node-mothra",
    "NODE_LABEL": "Node de Mothra",
    "NPM_ROOT": "mothra",
    "NPM_WORKSPACES": ("contract", "server", "front"),
    "SKILLS_FOLDER": ".claude/skills",
    "EXTERNAL_MODULE": ".claude/skills/bmad-bmb-setup/assets/module.yaml",
    "MODULE_SCRIPTS": ("_bmad/scripts", "_bmad/method/scripts"),
    "TEST_LAUNCHER": "tests/run_all.sh",
    "CI_IMAGE_FILE": "ci/Dockerfile",
    "INSTALL_SCRIPT": "tools/install_lab.sh",
    "INSTALL_PREREQUISITES": "tools/install_lab_prereqs.py",
    "LIBRARY_MODEL": ("tools/pmzilla_lab_library.py", "EMBED_MODEL"),
    "SORTING_MODEL": ("tools/watch_triage.py", "DEFAULT_CONFIG"),
    "PRIVATE_TOOLS": {"build_edition", "publish_edition"},
    "VARIABLES_PREFIX": "PMZILLA_COMPOSANTS_",
    "TODAY_VARIABLE": "PMZILLA_LAB_TODAY",
    "USER_AGENT": "pmzilla-lab-composants",
}


def load():
    spec = importlib.util.spec_from_file_location("components_project_of_the_project", MODULE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class ValuesOfTheProject(unittest.TestCase):
    def test_every_value_is_the_one_of_the_identical_version(self):
        module = load()
        self.assertEqual({name: getattr(module, name, None) for name in EXPECTED}, EXPECTED)

    def test_the_data_folder_is_the_variable_then_the_folder_of_the_home(self):
        module = load()
        self.assertEqual(module.data_folder({"PMZILLA_LAB_DATA": "/invented/data", "HOME": "/invented/home"}), Path("/invented/data"))
        self.assertEqual(module.data_folder({"HOME": "/invented/home"}), Path("/invented/home/.pmzilla-lab"))


if __name__ == "__main__":
    unittest.main()
