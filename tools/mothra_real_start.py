# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
"""
PMZilla Lab: one command starts Mothra, on the real database by an option the user types (change mothra-real-start, R-857).

    uv run tools/mothra_real_start.py --vraie-base      the user alone, in the Terminal (refused in a Claude Code session)
    uv run tools/mothra_real_start.py --base-jetable    trial on the throwaway database only

The command checks, builds the front pages, starts the server in the foreground on the loopback address and waits for Ctrl-C.
It applies no migration, starts no database, no collection and no backup, and opens no browser. The server's output is
discarded but for a closed list of lines without any value. The access key goes from the server to the terminal, never through
this launcher; the Jira filters go to the controlling terminal only.

Codes: 0 stopped by the user, 2 usage or malformed identifier, 3 session or trial refused, 4 password missing,
5 build or server failure, 78 not ready, 130 stopped before the server listens.
"""
from __future__ import annotations

import datetime
import getpass
import os
import re
import signal
import socket
import subprocess
import sys
import threading
import time
from contextlib import contextmanager
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import flux_config  # noqa: E402
import lab_paths  # noqa: E402
from yaml_strict import charger  # noqa: E402

SECURITY = "/usr/bin/security"
PORT = 3300
STOP_DELAY = 15.0
START_DELAY = 60.0
STANDARD_DB_PORT = "5432"
SESSION_MARKER = "CLAUDECODE"
REAL, TRIAL = "--vraie-base", "--base-jetable"
USAGE = f"usage : mothra_real_start.py {REAL} | {TRIAL} (exactement une option)"
ROLES = ("pmzilla_mothra_views", "pmzilla_mothra")     # keychain service and variable names follow from the role
BASE_VARIABLES = ("HOME", "PATH", "TMPDIR", "LANG")
# Fictitious names lists and settings of the trial, under the code root. The caller's own variables are never passed on.
TRIAL_LISTS = "mothra/server/test/listes"
TRIAL_FILTER_SETTINGS = {"jql_exports": {"fictif": "project = FICTIF"}, "forbidden_projects": ["SUPX"], "defect_types": ["Bug"]}
SHOWN_LINES = (re.compile(r"mothra: refused \([A-Z_]+\)( [A-Z0-9_]+)?"), re.compile(r"mothra: failed"),
               re.compile(re.escape("Mothra: two teams give the same identifier, the sheet routes are not served.")))
NOTICE = ("Le serveur va lire les vues agrégées et les listes de noms. Ouvrir un écran n'écrit rien dans la base ; les boutons "
          "« enregistrer », « créer », « publier » écrivent. Ne clique pas sur « En faire une fiche ».")
IDENTIFIER = re.compile(r"[a-z0-9][a-z0-9_-]{0,63}")


def today() -> datetime.date:
    return datetime.datetime.now(datetime.timezone.utc).date()


def say(line: str) -> None:
    try:
        print(line, flush=True)
    except OSError:     # the terminal or the journal is gone (terminal closed)
        pass


class Refusal(Exception):
    def __init__(self, code: int, *lines: str):
        super().__init__(*lines)
        self.code, self.lines = code, lines


class Stopped(BaseException):
    """A stop signal received before the server listens."""


class StopSignals:
    """Ctrl-C, termination and closed terminal: raise once, except inside `held` (a process being created, or the server running)."""

    def __init__(self):
        self.received = False
        self.probe = None           # asked at the first signal: the server has its own process group, so it is still running
        self.probed = False
        self._holding = 0

    def install(self) -> None:
        # SIGQUIT too: the server is outside the foreground group and would survive a launcher killed by it.
        for number in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP, signal.SIGQUIT):
            signal.signal(number, self._handle)

    def _handle(self, _number, _frame) -> None:
        first, self.received = not self.received, True
        if first and self.probe:
            self.probed = self.probe()
        if first and not self._holding:
            raise Stopped

    @contextmanager
    def held(self):
        self._holding += 1
        try:
            yield
        finally:
            self._holding -= 1

    def check(self) -> None:
        if self.received:
            raise Stopped


def mode_of(argv: list[str]) -> str:
    if argv in ([REAL], [TRIAL]):
        return argv[0]
    raise Refusal(2, USAGE)


def guard(mode: str, env) -> str:
    """Session and database guards, before anything is read. Returns the database port."""
    if mode == REAL:
        if "DBTEST_PORT" in env:
            raise Refusal(2, USAGE, "une base jetable est déclarée (DBTEST_PORT) : option contradictoire")
        if SESSION_MARKER in env:
            raise Refusal(3, "refusé dans une session Claude Code")
        return env.get("PMZILLA_LAB_DB_PORT") or STANDARD_DB_PORT
    declared = env.get("DBTEST_PORT", "")
    if (not re.fullmatch(r"[1-9][0-9]{0,4}", declared) or declared == STANDARD_DB_PORT
            or env.get("PMZILLA_LAB_DB_PORT", declared) != declared):
        raise Refusal(3, "essai refusé : base jetable seulement")
    return declared


def git(folder: Path, *args: str) -> str | None:
    env = {name: os.environ[name] for name in BASE_VARIABLES if name in os.environ}
    result = subprocess.run(["git", "--no-optional-locks", "-C", str(folder), *args], capture_output=True, text=True, env=env,
                            stdin=subprocess.DEVNULL)
    return result.stdout if result.returncode == 0 else None


def read_bytes(path: Path) -> bytes | None:
    try:
        return path.read_bytes()
    except OSError:
        return None


def workspace_problems(workspace: Path) -> list[str]:
    """Branch, cleanliness, and the tools and Mothra code identical to the pinned copy."""
    problems = []
    if (git(workspace, "symbolic-ref", "--short", "-q", "HEAD") or "").strip() != "main":
        problems.append("l'espace de travail n'est pas sur la branche main")
    status = git(workspace, "status", "--porcelain", "-z", "--no-renames", "--untracked-files=all")
    dirty = {entry[3:] for entry in (status or "").split("\0") if entry}
    if status is None or dirty:
        problems.append("l'espace de travail a des modifications")
    # The environment cannot move the pinned copy: an empty mapping ignores its override.
    pinned = lab_paths.pinned_tree(workspace, {})
    tracked = git(workspace, "ls-files", "-z", "--", "tools", "mothra")
    compared = [(workspace / name, pinned / name) for name in (tracked or "").split("\0") if name and name not in dirty]
    if tracked is None or any(read_bytes(mine) is None or read_bytes(mine) != read_bytes(theirs) for mine, theirs in compared):
        problems.append("le code diffère de la copie épinglée")
    return problems


def port_is_used() -> bool:
    with socket.socket() as probe:
        probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            probe.bind(("127.0.0.1", PORT))
        except OSError:
            return True
    return listening()


def listening() -> bool:
    try:
        with socket.create_connection(("127.0.0.1", PORT), timeout=1):
            return True
    except OSError:
        return False


def last_closed_quarter(day: datetime.date) -> tuple[datetime.date, datetime.date]:
    """First day of the last closed quarter and first day after it."""
    end = datetime.date(day.year, 3 * ((day.month - 1) // 3) + 1, 1)
    start = datetime.date(end.year - (end.month == 1), (end.month - 4) % 12 + 1, 1)
    return start, end


def jira_filters(settings: dict, day: datetime.date) -> list[tuple[str, str]] | None:
    """The three Jira filters of the comparison, or None when a setting is missing or unreadable."""
    named = settings.get("jql_exports")
    queries = list(named.values()) if isinstance(named, dict) else [] if named else [settings.get("jql_export")]
    forbidden = flux_config.forbidden_list(settings)
    types = settings.get("defect_types")
    if not queries or not all(isinstance(q, str) for q in queries) or forbidden is None:
        return None
    queries = [re.sub(r"(?is)(^|\s)order\s+by\s[^\"']*$", "", q).strip() for q in queries]
    if not all(queries) or not isinstance(types, list) or not types:
        return None
    if not all(isinstance(t, str) and t.strip() and '"' not in t and "\\" not in t for t in types):
        return None

    def quoted(values):
        return ", ".join(f'"{value.strip()}"' for value in values)

    head = "(" + " OR ".join(f"({q})" for q in queries) + f") AND project not in ({quoted(forbidden)}) AND "
    start, end = last_closed_quarter(day)
    created = f'created >= "{start}" AND created < "{end}"'
    resolved = f'statusCategory = Done AND resolved >= "{start}" AND resolved < "{end}"'
    return [("2a, défauts créés", f"{head}issuetype in ({quoted(types)}) AND {created}"),
            ("2b, défauts terminés", f"{head}issuetype in ({quoted(types)}) AND {resolved}"),
            ("2c, stories et tâches terminées", f"{head}issuetype in ({quoted(('Story', 'Task'))}) AND {resolved}")]


def read_filters(path: Path) -> list[tuple[str, str]] | None:
    """Filters from the flow settings. Nothing of the reader (message, trace, value) is ever shown."""
    try:
        return jira_filters(flux_config.to_internal(charger(path.read_text(encoding="utf-8"), "flux.yaml")), today())
    except (Exception, SystemExit):
        return None


def show_on_terminal(filters: list[tuple[str, str]]) -> None:
    try:
        with open("/dev/tty", "w", encoding="utf-8") as terminal:
            terminal.write("Filtres Jira à coller tels quels :\n" + "".join(f"  {name} :\n{text}\n" for name, text in filters))
    except OSError:     # no controlling terminal: shown nowhere else
        pass


def find_python() -> str | None:
    try:
        found = subprocess.run(["uv", "python", "find", "--system"], capture_output=True, text=True, cwd="/")
    except OSError:
        return None
    return os.path.realpath(found.stdout.strip()) if found.returncode == 0 and found.stdout.strip() else None


def ask_identifier() -> str:
    try:
        identifier = getpass.getpass("identifiant de l'administrateur (Entrée : aucun) : ")
    except EOFError:
        identifier = ""
    if identifier and not IDENTIFIER.fullmatch(identifier):
        raise Refusal(2, "identifiant mal formé")
    return identifier


def end_process(process: subprocess.Popen) -> None:
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=STOP_DELAY)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


def build_pages(signals: StopSignals, code: Path, node_bin: Path, base: dict) -> None:
    env = {**base, "PATH": f"{node_bin}{os.pathsep}{base.get('PATH', '')}"}
    process = None
    try:
        with signals.held():
            process = subprocess.Popen([str(node_bin / "npm"), "run", "build"], cwd=code / "mothra", env=env,
                                       stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        signals.check()
        result = process.wait()
    finally:
        if process is not None:
            end_process(process)
    time.sleep(0.1)     # a Ctrl-C reaches the build and this launcher together
    signals.check()
    if result != 0:
        raise Refusal(5, "construction des pages en échec")


def read_passwords(mode: str, env) -> dict[str, str]:
    passwords = {}
    for role in ROLES:
        name, service = f"PMZILLA_LAB_DB_PASSWORD_{role.upper()}", f"pmzilla-lab-db-{role}"
        if mode == TRIAL:
            value = env.get(name, "")
        else:
            found = subprocess.run([SECURITY, "find-generic-password", "-s", service, "-w"], capture_output=True, text=True)
            value = found.stdout.rstrip("\n") if found.returncode == 0 else ""
        if not value:
            raise Refusal(4, "mot de passe absent du Trousseau")
        passwords[name] = value
    return passwords


def forward_lines(stream) -> None:
    for raw in stream:
        line = raw.decode("utf-8", "replace").rstrip("\r\n")
        if any(pattern.fullmatch(line) for pattern in SHOWN_LINES):
            say(line)


def run_server(signals: StopSignals, code: Path, node: Path, env: dict, passwords: dict[str, str]) -> int:
    """Passwords by inherited descriptors, never in the environment nor in a file.

    The server keeps the controlling terminal (same session) but has its own process group: Ctrl-C reaches the launcher alone, which
    reads whether the server listens before it forwards the stop.
    """
    descriptors = []
    signals.probe = listening
    with signals.held():
        try:
            for name, value in passwords.items():
                read_end, write_end = os.pipe()
                descriptors.append(read_end)
                os.write(write_end, value.encode())
                os.close(write_end)
                env[f"{name}_FILE"] = f"/dev/fd/{read_end}"
            signals.check()
            server = subprocess.Popen([str(node), "src/main.ts"], cwd=code / "mothra/server", env=env, pass_fds=descriptors,
                                      stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, process_group=0)
        finally:
            for descriptor in descriptors:
                os.close(descriptor)
        reader = threading.Thread(target=forward_lines, args=(server.stderr,), daemon=True)
        ready = False
        try:
            reader.start()
            deadline = time.monotonic() + START_DELAY
            while server.poll() is None and not signals.received:
                if not ready:
                    ready = listening()
                    if not ready and time.monotonic() > deadline:
                        raise Refusal(5, "serveur non prêt dans le délai")
                time.sleep(0.1)
            ready = ready or signals.probed
        finally:
            end_process(server)
            reader.join(timeout=2)
    if not signals.received:
        raise Refusal(5, "serveur arrêté sans demande de ta part")
    if not ready:
        raise Stopped
    say("Mothra est arrêté.")
    return 0


def start(argv: list[str], signals: StopSignals) -> int:
    env = dict(os.environ)
    mode = mode_of(argv)
    db_port = guard(mode, env)
    for name in ("GIT_DIR", "GIT_COMMON_DIR", "GIT_WORK_TREE"):
        os.environ.pop(name, None)
    code = lab_paths.code_root(__file__)
    problems = []
    if mode == REAL:
        # The real form runs the workspace; a trial runs the code under review.
        launched = code
        code = lab_paths.content_root({}, code)
        problems += workspace_problems(code)
        # The modules loaded come from the launcher's tree: only the workspace (compared above) and the pinned copy itself are accepted.
        if launched not in (code, lab_paths.pinned_tree(code, {}).resolve()):
            problems.append("le lanceur ne vient pas de l'espace de travail")
    if not (code / "mothra/node_modules/.package-lock.json").is_file():
        problems.append("dépendances de mothra absentes")
    try:
        version = (code / "mothra/.node-version").read_text(encoding="utf-8").strip().lstrip("v")
    except OSError:
        version = ""
    node_bin = Path.home() / ".local/share/fnm/node-versions" / f"v{version}" / "installation/bin"
    if not version or not all(os.access(node_bin / name, os.X_OK) for name in ("node", "npm")):
        problems.append("Node de mothra/.node-version absent chez fnm")
    python = find_python()
    if python is None:
        problems.append("aucun interpréteur Python trouvé par uv")
    if port_is_used():
        problems.append("le port est déjà utilisé")
    if mode == REAL:
        filters = read_filters(flux_config.settings_path(env))
        lists = code / "Flux-Lab"
        names = lists / "noms-sensibles.txt", lists / "equipes-lisibles.yaml"
    else:
        lists = code / TRIAL_LISTS
        filters = jira_filters(TRIAL_FILTER_SETTINGS, today())
        names = lists / "noms-sensibles.txt", lists / "equipes-lisibles.yaml"
    if filters is None:
        problems.append("réglages de flux incomplets")
    if problems:
        raise Refusal(78, *(f"pas encore prêt : {problem}" for problem in problems))

    say(NOTICE)
    identifier = ask_identifier()
    if not identifier:
        say("démarrage sans administrateur")
    base = {name: env[name] for name in BASE_VARIABLES if name in env}
    build_pages(signals, code, node_bin, base)
    passwords = read_passwords(mode, env)

    server_env = {**base,
                  "MOTHRA_DATASET": "real" if mode == REAL else "synthetic",
                  "MOTHRA_HOST": "127.0.0.1", "MOTHRA_PORT": str(PORT),
                  "MOTHRA_DB_HOST": "127.0.0.1", "MOTHRA_DB_NAME": "pmzilla", "PMZILLA_LAB_DB_PORT": db_port,
                  "MOTHRA_SHOW_TEAM_NAMES": "false", "MOTHRA_PYTHON": python,
                  "MOTHRA_SENSITIVE_NAMES_FILE": str(names[0]), "MOTHRA_TEAM_NAMES_FILE": str(names[1])}
    if identifier:
        server_env["MOTHRA_ADMIN_USER"] = identifier
    if mode == TRIAL:
        server_env["DBTEST_PORT"] = db_port
        if SESSION_MARKER in env:       # present even empty: the server's own session refusals stay active
            server_env[SESSION_MARKER] = "1"
    show_on_terminal(filters)
    return run_server(signals, code, node_bin / "node", server_env, passwords)


def main(argv: list[str]) -> int:
    if argv in (["--help"], ["-h"]):
        say(USAGE)
        return 0
    signals = StopSignals()
    try:
        signals.install()
        return start(argv, signals)
    except Refusal as refusal:
        for line in refusal.lines:
            say(line)
        return refusal.code
    except (Stopped, KeyboardInterrupt):
        say("arrêté avant le démarrage")
        return 130
    except (Exception, SystemExit):     # an exception message may carry a path, a name or a value: none is shown
        say("arrêt : erreur inattendue (détail non affiché)")
        return 5


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
