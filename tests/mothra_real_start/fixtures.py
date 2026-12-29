"""Fake lab for tools/mothra_real_start.py (change mothra-real-start, tasks 1.1 to 1.4): fake keychain, Node, npm, uv, Git workspace and
pinned copy in a temporary folder, terminal by a pseudo-terminal. No real database, keychain, names list or npm package is used.

Interface the launcher must offer (the driver below sets these):
  - main(argv: list[str]) -> int ;
  - SECURITY : path of the keychain command (default /usr/bin/security) ;
  - PORT : port of the Mothra server ;
  - STOP_DELAY : seconds before a server that does not stop is killed (default 15) ;
  - today() -> datetime.date : the day, read in UTC, that gives the last closed quarter.
The lab folders come from lab_paths (git repository of the launcher), the flow settings from PMZILLA_LAB_FLOW_CONFIG, else Flux-Lab/flux.yaml.
"""
import json
import os
import pty
import select
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import termios
import time
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
LAUNCHER = "tools/mothra_real_start.py"
PASSWORDS = {"pmzilla-lab-db-pmzilla_mothra_views": "<secret-temoin>", "pmzilla-lab-db-pmzilla_mothra": "<secret-stockage-temoin>"}
KEY = "cle-temoin"
FLUX = """jql_exports:
  first: "project = AAA ORDER BY created"
  second: "project = BBB"
forbidden_projects: [ZZZ]
defect_types: [Bug]
"""

DRIVER = r'''
import datetime, importlib.util, json, os, sys
root, config = sys.argv[1], json.loads(sys.argv[2])
argv = sys.argv[3:]

def hook(event, args):
    if event == "subprocess.Popen":
        exe = str(args[0])
        if os.path.basename(exe) == "security" and not exe.startswith(root):
            raise RuntimeError("test guard: the real keychain is never called")
    if event == "socket.connect":
        address = args[1]
        if isinstance(address, tuple) and address[1] == 5432:
            raise RuntimeError("test guard: the standard database port is never reached")

sys.addaudithook(hook)
sys.path.insert(0, os.path.join(config["workspace"], "tools"))
spec = importlib.util.spec_from_file_location("mothra_real_start", os.path.join(config["workspace"], "${LAUNCHER}"))
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
for name in ("SECURITY", "PORT", "STOP_DELAY"):
    if not hasattr(module, name):
        sys.exit("test interface: missing " + name)
module.SECURITY, module.PORT, module.STOP_DELAY = config["security"], config["port"], 2
day = datetime.date.fromisoformat(config["day"])
module.today = lambda: day
sys.argv = ["mothra_real_start.py", *argv]
sys.exit(module.main(argv))
'''.replace("${LAUNCHER}", LAUNCHER)

FAKE_NODE = r'''
import json, os, signal, socket, sys, time
from pathlib import Path
FAKE = Path(__FAKE__)
behaviour = json.loads((FAKE / "behaviour.json").read_text())
env = dict(os.environ)
passwords = {}
for name, value in env.items():
    if name.endswith("_FILE") and "PASSWORD" in name:
        with open(value) as handle:
            passwords[name] = handle.read().rstrip("\n")
page = Path("../front/dist/index.html")
record = {"argv": sys.argv[1:], "env": env, "passwords": passwords, "pid": os.getpid(), "cwd": os.getcwd(),
          "page": page.read_text() if page.exists() else None}
(FAKE / "server.json").write_text(json.dumps(record))
print("stdout-temoin 4242", flush=True)
for line in behaviour.get("stderr", []):
    print(line, file=sys.stderr, flush=True)
if "exit" in behaviour:
    sys.exit(behaviour["exit"])
if behaviour.get("stubborn"):
    for number in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(number, signal.SIG_IGN)
else:
    for number in (signal.SIGINT, signal.SIGTERM):
        signal.signal(number, lambda *_: sys.exit(0))
if env.get("MOTHRA_DATASET") == "real":
    with open("/dev/tty", "w") as terminal:
        terminal.write("Mothra : http://127.0.0.1:%s/#key=${KEY}\n" % env["MOTHRA_PORT"])
listener = socket.socket()
listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
listener.bind((env.get("MOTHRA_HOST", "127.0.0.1"), int(env["MOTHRA_PORT"])))
listener.listen(20)
(FAKE / "listening").write_text("yes")
while True:
    connection, _ = listener.accept()
    try:
        connection.settimeout(1)
        connection.recv(1000)
        connection.sendall(b"HTTP/1.1 200 OK\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
    except OSError:
        pass
    connection.close()
'''.replace("${KEY}", KEY)

FAKE_NPM = r'''
import json, os, sys, time
from pathlib import Path
FAKE = Path(__FAKE__)
behaviour = json.loads((FAKE / "behaviour.json").read_text())
(FAKE / "npm.json").write_text(json.dumps({"argv": sys.argv[1:], "env": dict(os.environ), "cwd": os.getcwd()}))
time.sleep(behaviour.get("npm_sleep", 0))
if behaviour.get("npm_exit"):
    sys.exit(behaviour["npm_exit"])
base = Path.cwd()
while not (base / "front").is_dir() and base != base.parent:
    base = base.parent
(base / "front" / "dist").mkdir(parents=True, exist_ok=True)
(base / "front" / "dist" / "index.html").write_text("new page")
'''

FAKE_SECURITY = r'''
import json, sys
from pathlib import Path
FAKE = Path(__FAKE__)
behaviour = json.loads((FAKE / "behaviour.json").read_text())
with open(FAKE / "security.log", "a") as log:
    log.write(" ".join(sys.argv[1:]) + "\n")
service = sys.argv[sys.argv.index("-s") + 1]
passwords = __PASSWORDS__
if service in behaviour.get("missing", []) or service not in passwords:
    sys.exit(44)
print(passwords[service])
'''


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def listening(port):
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=1):
            return True
    except OSError:
        return False


class Run:
    """One launcher process with its own controlling terminal; stdout and stderr (the journal of the step file) apart from the terminal."""

    def __init__(self, lab, argv, env, cwd):
        out_r, out_w = os.pipe()
        config = json.dumps({"workspace": str(lab.code_tree or lab.workspace), "security": str(lab.security), "port": lab.port, "day": lab.day})
        command = [sys.executable, str(lab.driver), str(lab.root), config, *argv]
        self.pid, self.master = pty.fork()
        if self.pid == 0:
            try:
                os.close(out_r)
                os.dup2(out_w, 1)
                os.dup2(out_w, 2)
                os.chdir(cwd)
                os.execve(command[0], command, env)
            finally:
                os._exit(127)
        os.close(out_w)
        self.out_fd = out_r
        self.output = b""
        self.terminal = b""
        self.code = None
        self.closed = False

    def pump(self, delay=0.05):
        fds = [fd for fd in (self.out_fd, None if self.closed else self.master) if fd is not None]
        if not fds:
            time.sleep(delay)
            return
        ready, _, _ = select.select(fds, [], [], delay)
        for fd in ready:
            try:
                data = os.read(fd, 65536)
            except OSError:
                data = b""
            if fd == self.out_fd:
                self.output += data
                if not data:
                    os.close(fd)
                    self.out_fd = None
            else:
                self.terminal += data

    def poll(self):
        if self.code is None:
            pid, status = os.waitpid(self.pid, os.WNOHANG)
            if pid:
                self.code = os.waitstatus_to_exitcode(status)
        return self.code

    def wait_for(self, predicate, what, seconds=20):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            self.pump()
            if predicate():
                return
            if self.poll() is not None:
                self.pump()
                if predicate():
                    return
                break
        raise AssertionError("never happened: %s (exit %s)\n%s" % (what, self.code, self.all))

    def wait(self, seconds=30):
        end = time.monotonic() + seconds
        while self.poll() is None:
            if time.monotonic() > end:
                raise AssertionError("still running\n" + self.all)
            self.pump()
        for _ in range(5):
            self.pump()
        return self.code

    def echo_off(self):
        try:
            return not termios.tcgetattr(self.master)[3] & termios.ECHO
        except termios.error:
            return False

    def type(self, text):
        os.write(self.master, text.encode())

    def close_terminal(self):
        os.close(self.master)
        self.closed = True

    @property
    def journal(self):
        return self.output.decode("utf-8", "replace")

    @property
    def tty(self):
        return self.terminal.decode("utf-8", "replace").replace("\r\n", "\n")

    @property
    def all(self):
        return self.journal + self.tty

    def end(self):
        if self.poll() is None:
            try:
                os.killpg(self.pid, signal.SIGKILL)
            except OSError:
                pass
            os.waitpid(self.pid, 0)
        if not self.closed:
            self.close_terminal()


class Lab(unittest.TestCase):
    maxDiff = None
    code_tree = None      # the tree the launcher is run from; the workspace when None

    def setUp(self):
        self.assertTrue((REPO / LAUNCHER).is_file(), "%s is not written yet (change mothra-real-start)" % LAUNCHER)
        self.root = Path(tempfile.mkdtemp(prefix="mrs-")).resolve()
        self.addCleanup(shutil.rmtree, self.root, ignore_errors=True)
        self.home = self.root / "home"
        self.fake = self.root / "fake"
        self.bin = self.root / "bin"
        self.lab = self.home / "PMZilla-Lab"
        self.workspace = self.lab / "workspace"
        self.pinned = self.lab / "copie-epinglee"
        self.port = free_port()
        self.day = "2026-12-28"
        for folder in (self.fake, self.bin, self.workspace):
            folder.mkdir(parents=True)
        self.behave()
        self.addCleanup(self.stop_server)
        self.build_workspace()
        self.security = self.script(self.bin / "security", FAKE_SECURITY)
        node_version = (REPO / "mothra/.node-version").read_text().strip().lstrip("v")
        node_bin = self.home / ".local/share/fnm/node-versions" / ("v" + node_version) / "installation/bin"
        node_bin.mkdir(parents=True)
        self.script(node_bin / "node", FAKE_NODE)
        self.script(node_bin / "npm", FAKE_NPM)
        self.script(self.bin / "npm", FAKE_NPM)
        self.script(self.bin / "node", FAKE_NODE)
        self.script(self.bin / "uv", "print(%r)\n" % os.path.realpath(sys.executable))
        for name in ("docker", "colima", "open"):
            self.script(self.bin / name, "from pathlib import Path\n(Path(__FAKE__) / %r).write_text('called')\n" % (name + ".called"))
        self.driver = self.root / "driver.py"
        self.driver.write_text(DRIVER)

    def script(self, path, body):
        text = body.replace("__FAKE__", repr(str(self.fake))).replace("__PASSWORDS__", repr(PASSWORDS))
        path.write_text("#!%s\n%s" % (sys.executable, text))
        path.chmod(0o755)
        return path

    def behave(self, **behaviour):
        (self.fake / "behaviour.json").write_text(json.dumps(behaviour))

    def git(self, *args):
        subprocess.run(["git", "-C", str(self.workspace), "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c",
                        "core.hooksPath=/dev/null", "-c", "commit.gpgsign=false", *args], check=True, capture_output=True)

    def put(self, relative, text):
        path = self.workspace / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def build_workspace(self):
        shutil.copytree(REPO / "tools", self.workspace / "tools", ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copytree(REPO / "mothra/server/src", self.workspace / "mothra/server/src")
        shutil.copytree(REPO / "mothra/server/test/listes", self.workspace / "mothra/server/test/listes")
        for name in ("mothra/.node-version", "mothra/package.json", "mothra/package-lock.json", "tests/mothra_donnees/reglages_fictifs.yaml"):
            (self.workspace / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(REPO / name, self.workspace / name)
        self.put(".gitignore", "node_modules/\nFlux-Lab/\ndist/\n__pycache__/\n")
        self.put("mothra/front/package.json", "{}\n")
        self.put("mothra/node_modules/.package-lock.json", "{}\n")
        self.put("mothra/front/dist/index.html", "old page")
        self.put("Flux-Lab/flux.yaml", FLUX)
        self.put("Flux-Lab/noms-sensibles.txt", "nom-fictif\n")
        self.put("Flux-Lab/equipes-lisibles.yaml", "teams: []\n")
        subprocess.run(["git", "init", "-q", "-b", "main", str(self.workspace)], check=True, capture_output=True)
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "fake workspace")
        shutil.copytree(self.workspace, self.pinned, ignore=shutil.ignore_patterns("node_modules", "Flux-Lab"))

    def environment(self, **extra):
        env = {"HOME": str(self.home), "PATH": "%s:/usr/bin:/bin" % self.bin, "TMPDIR": str(self.root), "LANG": "en_US.UTF-8",
               "PYTHONDONTWRITEBYTECODE": "1"}
        env.update(extra)
        return env

    def trial_environment(self, **extra):
        env = self.environment(DBTEST_PORT=str(self.trial_port()), PMZILLA_LAB_DB_PORT=str(self.trial_port()),
                               PMZILLA_LAB_DB_PASSWORD_PMZILLA_MOTHRA_VIEWS="<secret-temoin>",
                               PMZILLA_LAB_DB_PASSWORD_PMZILLA_MOTHRA="<secret-stockage-temoin>")
        env.update(extra)
        return env

    def trial_port(self):
        if not hasattr(self, "_trial_port"):
            self._trial_port = free_port()
        return self._trial_port

    def start(self, argv, env=None, cwd=None):
        run = Run(self, argv, env if env is not None else self.environment(), str(cwd or self.workspace))
        self.addCleanup(run.end)
        return run

    def type_identifier(self, run, identifier):
        run.wait_for(run.echo_off, "the identifier asked without echo")
        run.type(identifier + "\n")

    def serve(self, argv=("--vraie-base",), identifier="admin-a", env=None, cwd=None):
        """Starts and waits until the fake server listens."""
        for name in ("server.json", "listening"):
            (self.fake / name).unlink(missing_ok=True)
        run = self.start(list(argv), env, cwd)
        self.type_identifier(run, identifier)
        run.wait_for(lambda: (self.fake / "listening").exists(), "the server listening")
        return run

    def stop(self, run):
        run.type("\x03")
        return run.wait()

    def record(self, name):
        path = self.fake / name
        return json.loads(path.read_text()) if path.exists() else None

    def alive(self, pid):
        try:
            os.kill(pid, 0)
            return True
        except OSError:
            return False

    def stop_server(self):
        record = self.record("server.json") if self.fake.exists() else None
        if record and self.alive(record["pid"]):
            os.kill(record["pid"], signal.SIGKILL)

    def assert_nothing_opened(self):
        self.assertFalse((self.fake / "security.log").exists(), "a password was read")
        self.assertIsNone(self.record("server.json"), "a server was started")
        self.assertFalse(listening(self.port))

    def assert_refused(self, argv, code, text=None, env=None):
        run = self.start(argv, env)
        self.assertEqual(run.wait(), code, run.all)
        if text:
            self.assertIn(text, run.all)
        self.assert_nothing_opened()
        return run

    def written_files(self):
        """Every file of the fake lab that a start may have written: the inputs of the test are left out."""
        skipped = (self.fake, self.bin, self.home / ".local", self.workspace / "Flux-Lab", self.workspace / ".git", self.pinned,
                   self.workspace / "tools", self.workspace / "mothra/server", self.driver)
        for path in self.root.rglob("*"):
            if path.is_file() and not any(path == s or s in path.parents for s in skipped):
                yield path
