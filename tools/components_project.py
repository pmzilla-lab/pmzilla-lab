"""Places of this project, read by composants.py."""
from pathlib import Path

INVENTORY = "docs/pmzilla/composants.yaml"
GUIDE = "docs/pmzilla/installation.md"
NODE_VERSION_FILE = "mothra/.node-version"
NODE_COMPONENT = "node-mothra"
NODE_LABEL = "Node de Mothra"
NPM_ROOT = "mothra"
NPM_WORKSPACES = ("contract", "server", "front")
SKILLS_FOLDER = ".claude/skills"
EXTERNAL_MODULE = ".claude/skills/bmad-bmb-setup/assets/module.yaml"
MODULE_SCRIPTS = ("_bmad/scripts", "_bmad/method/scripts")
TEST_LAUNCHER = "tests/run_all.sh"
CI_IMAGE_FILE = "ci/Dockerfile"
INSTALL_SCRIPT = "tools/install_lab.sh"
INSTALL_PREREQUISITES = "tools/install_lab_prereqs.py"
LIBRARY_MODEL = ("tools/pmzilla_lab_library.py", "EMBED_MODEL")
SORTING_MODEL = ("tools/watch_triage.py", "DEFAULT_CONFIG")
PRIVATE_TOOLS = {"build_edition", "publish_edition"}
VARIABLES_PREFIX = "PMZILLA_COMPOSANTS_"
TODAY_VARIABLE = "PMZILLA_LAB_TODAY"
USER_AGENT = "pmzilla-lab-composants"


def data_folder(env) -> Path:
    """The variable PMZILLA_LAB_DATA when it is set, else .pmzilla-lab under the home folder."""
    return Path(env.get("PMZILLA_LAB_DATA") or Path(env.get("HOME") or Path.home()) / ".pmzilla-lab").expanduser()
