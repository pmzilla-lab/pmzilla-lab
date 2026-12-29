# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
"""
Morning check of the backlog (change workflow-backlog-morning-check, R-1065): compares the tickets of an export with the local
`main`, the local branches and the worktrees of the repository that holds the current folder, and prints one line per gap.

    uv run tools/backlog_gaps.py --issues-json <file> [--previous <file>] [--moved R-<n>]... [--since YYYY-MM-DD]
                                 [--today YYYY-MM-DD] [--json]
    uv run tools/backlog_gaps.py --issues-json tickets.json --previous tickets-yesterday.json

`--issues-json` is the file written by `gh_issue.py list --state all --sortie <file>`; `--previous` the one of the previous morning,
to compare the releases, and `--moved` names a ticket whose change of release was decided. `--since` (the day before today by
default) limits the work without a ticket and the unknown keys. Read-only: it never calls GitHub, writes no file, and reads Git
with `for-each-ref`, `worktree list`, `log`, `ls-tree` and `rev-parse` only.

Exit codes: 0 comparison made, with or without a gap; 2 usage, export missing or malformed; 4 Git unreadable or no local `main`.
"""
import argparse
import datetime
import json
import re
import subprocess
import sys
from collections import namedtuple
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import roadmap_model as rm  # noqa: E402

PREFIX = "backlog : "
USAGE = "usage: --issues-json names a file that is missing or is not the JSON written by the list read"
UNREADABLE = PREFIX + "dépôt Git illisible ; aucune comparaison"
NOT_COMPARED = PREFIX + "releases non comparées, pas d'export précédent"
TIMEOUT = 30
KINDS = ("no_status", "duplicate_key", "delivered_open", "partly_on_main", "behind_branch", "started_without_work",
         "closed_with_branch", "reverted", "release_changed", "unknown_key", "branch_without_ticket", "main_without_ticket")
KEY = re.compile(r"(?<![A-Za-z0-9-])R-(\d+)(?!\d|-\d)")
SUBJECT = re.compile(r"(\w+)(?:\(([^)]+)\))?!?:")
DOC_BRANCH = re.compile(r"doc/\d{4}-\d{2}-\d{2}")
CODE_TYPES = ("feat", "fix", "test")
FIX_TYPES = ("feat", "fix")

Commit = namedtuple("Commit", "sha date subject keys type scope")
Branch = namedtuple("Branch", "name date own worktree")      # own: commits of main..branch, latest first
Facts = namedtuple("Facts", "main branches open_changes changes")      # main: commits latest first
Ticket = namedtuple("Ticket", "number key is_open status release change")


class Unreadable(Exception):
    pass


class UsageError(Exception):
    pass


# --- Git (read only) ------------------------------------------------------------------------------------------------

def git(root, *args):
    try:
        done = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, timeout=TIMEOUT,
                              stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError, UnicodeError):
        raise Unreadable from None
    if done.returncode != 0:
        raise Unreadable
    return done.stdout


def commits(root, span, first_key):
    found = []
    for line in git(root, "log", "--format=%h%x00%cs%x00%s", span, "--").splitlines():
        sha, date, subject = line.split("\0", 2)
        keys = frozenset(f"R-{n}" for n in KEY.findall(subject) if int(n) >= first_key)
        head = SUBJECT.match(subject)
        found.append(Commit(sha, date, subject, keys, head and head.group(1), head and head.group(2)))
    return found


def read_facts(root, first_key):
    git(root, "rev-parse", "--verify", "--quiet", "refs/heads/main")
    held = {line.removeprefix("branch refs/heads/")
            for line in git(root, "worktree", "list", "--porcelain").splitlines() if line.startswith("branch refs/heads/")}
    branches = []
    refs = git(root, "for-each-ref", "--format=%(refname)%00%(committerdate:short)", "refs/heads")
    for line in refs.splitlines():
        ref, date = line.split("\0", 1)
        name = ref.removeprefix("refs/heads/")
        if name == "main" or DOC_BRANCH.fullmatch(name):
            continue
        branches.append(Branch(name, date, commits(root, f"refs/heads/main..{ref}", first_key), name in held))
    opened, changes = set(), set()
    for path in git(root, "ls-tree", "-d", "-r", "--name-only", "refs/heads/main", "--", "openspec/changes").splitlines():
        parts = path.split("/")[2:]
        if len(parts) == 1 and parts[0] != "archive":
            opened.add(parts[0])
            changes.add(parts[0])
        elif len(parts) == 2 and parts[0] == "archive":
            changes.add(re.sub(r"^\d{4}-\d{2}-\d{2}-", "", parts[1]))
    return Facts(commits(root, "refs/heads/main", first_key), branches, opened, changes)


# --- Export ---------------------------------------------------------------------------------------------------------

def read_export(path):
    """(date, tickets) of the JSON of the list read; features and ideas only."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        date, issues = data["date"], data["issues"]
        datetime.date.fromisoformat(date)
        tickets = []
        for issue in issues:
            labels = issue.get("labels") or []
            key = rm.parse_marker(issue.get("body") or "")
            feature = key is not None and rm.parse_key(key)[0] == "feature"
            if not (feature or rm.LABEL_FEATURE in labels or rm.LABEL_IDEA in labels):
                continue
            try:
                change = rm.parse_block(issue.get("body") or "").get("change") if feature else None
            except rm.BlockError:
                change = None
            tickets.append(Ticket(int(issue["number"]), key if feature else None, issue["state"] == "open",
                                  issue.get("status") or None, (issue.get("milestone") or {}).get("title"), change))
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        raise UsageError from None
    return date, tickets


# --- Comparison (pure) ----------------------------------------------------------------------------------------------

def key_number(key):
    return int(key[2:])


def gap(kind, key=None, number=None, status=None, sha=None, branch=None, before=None, after=None, text=""):
    return {"kind": kind, "key": key, "number": number, "status": status, "sha": sha, "branch": branch, "from": before,
            "to": after, "text": text}


def name_links(branch, key_changes):
    """Keys the name of a branch links it to: an `r<n>` token, or a last segment that is a change of the ticket."""
    tokens = set(re.split(r"[^A-Za-z0-9]+", branch.name.lower()))
    last = branch.name.rsplit("/", 1)[-1]
    return {key for key, changes in key_changes.items() if f"r{key_number(key)}" in tokens or last in changes}


def ticket_changes(tickets, facts):
    """{key: names of its changes}: the one of its block and the scopes of its commits that are change names."""
    every = facts.main + [c for b in facts.branches for c in b.own]
    found = {}
    for t in tickets:
        if t.key:
            found.setdefault(t.key, set()).update([t.change] if t.change else [])
            found[t.key].update(c.scope for c in every if t.key in c.keys and c.scope in facts.changes)
    return found


def status_gap(ticket, facts, open_branches, changes):
    """The first status gap of one ticket, or None."""
    key, status = ticket.key, ticket.status
    on_main = [c for c in facts.main if key in c.keys]
    label = f"{key} (#{ticket.number})"

    def make(kind, text, sha=None):
        return gap(kind, key, ticket.number, status, sha, open_branches[0].name if open_branches else None,
                   text=f"{label} : {text}")

    if ticket.is_open:
        if status == rm.WAITING:
            return None
        if on_main and not open_branches:
            sha = on_main[0].sha
            if not changes & facts.open_changes:
                if status in (rm.BACKLOG, rm.TODO, rm.SPEC, rm.CODE, rm.REVIEW):
                    return make("delivered_open", f"{status}, tout est sur main ({sha})", sha)
            elif status in (rm.BACKLOG, rm.TODO, rm.SPEC, rm.CODE):
                return make("partly_on_main", f"{status}, une partie est sur main ({sha}), aucune branche ouverte", sha)
        if open_branches:
            if status in (rm.BACKLOG, rm.TODO):
                return make("behind_branch", f"{status}, branche ouverte")
            if status == rm.SPEC and any(c.type in CODE_TYPES and (not c.keys or key in c.keys)
                                         for b in open_branches for c in b.own):
                return make("behind_branch", f"{rm.SPEC}, la branche porte du code")
        elif not on_main and status in (rm.SPEC, rm.CODE, rm.REVIEW):
            return make("started_without_work", f"{status}, ni branche ni commit sur main")
        return None
    if any(key in c.keys for b in open_branches for c in b.own):
        return make("closed_with_branch", "fermé, branche encore ouverte")
    if on_main and on_main[0].subject.startswith("Revert "):
        return make("reverted", "fermé, son dernier commit sur main est une annulation", on_main[0].sha)
    return None


def release_gaps(tickets, previous, moved):
    before = {t.number: t.release for t in previous}
    for t in tickets:
        old = before.get(t.number)
        if not t.is_open or old is None or t.key in moved or rm.same_release(old, t.release):
            continue
        was, now = rm.release_name(old), rm.release_name(t.release)
        label = f"{t.key} (#{t.number})" if t.key else f"#{t.number}"
        yield gap("release_changed", t.key, t.number, t.status, before=was, after=now,
                  text=f"{label} : release changée sans décision, {was} -> {now or 'aucune'}")


def compare(tickets, facts, since, previous=None, moved=()):
    """The gaps between the tickets and the facts of Git, in the order of the output."""
    changes = ticket_changes(tickets, facts)
    links = {b.name: set().union(*(c.keys for c in b.own)) | (name_links(b, changes) if b.own or b.worktree else set())
             for b in facts.branches}
    by_key = {}
    for t in tickets:
        if t.key:
            by_key.setdefault(t.key, []).append(t)
    gaps = [gap("no_status", t.key, t.number, text=f"#{t.number} : sans statut")
            for t in tickets if t.is_open and not t.status]
    for key, same in by_key.items():
        opened = sorted((t for t in same if t.is_open), key=lambda t: t.number)
        if len(opened) > 1:
            numbers = ", ".join(f"#{t.number}" for t in opened)
            gaps.append(gap("duplicate_key", key, text=f"{key} : clé portée par {len(opened)} tickets ouverts ({numbers})"))
            continue
        branches = [b for b in facts.branches if key in links[b.name]]
        found = status_gap(opened[0] if opened else same[0], facts, branches, changes[key])
        if found:
            gaps.append(found)
    if previous is not None:
        gaps += release_gaps(tickets, previous, set(moved))

    every = facts.main + [c for b in facts.branches for c in b.own]
    unknown = {}
    for c in sorted((c for c in every if c.date >= since), key=lambda c: c.date, reverse=True):
        for key in c.keys - by_key.keys():
            unknown.setdefault(key, c.sha)
    gaps += [gap("unknown_key", key, sha=sha, text=f"{key} : clé absente du tableau ({sha})") for key, sha in unknown.items()]
    gaps += [gap("branch_without_ticket", branch=b.name, text=f"branche {b.name} : aucun ticket")
             for b in facts.branches if not links[b.name] and (b.worktree or (b.own and b.date >= since))]
    loose = [c.sha for c in facts.main if c.date >= since and not c.keys and c.type in FIX_TYPES]
    if loose:
        gaps.append(gap("main_without_ticket", sha=loose[0],
                        text=f"main : {len(loose)} commit(s) de code sans ticket ({', '.join(loose)})"))

    def order(g):
        number = key_number(g["key"]) if g["key"] else g["number"] or 0
        return (KINDS.index(g["kind"]), number, g["number"] or 0, g["branch"] or "")
    return sorted(gaps, key=order)


# --- Command line ---------------------------------------------------------------------------------------------------

class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise UsageError


def parse_args(argv):
    parser = Parser(description="Gaps between the tickets and the real work (read only).")
    parser.add_argument("--issues-json", required=True)
    parser.add_argument("--previous")
    parser.add_argument("--moved", action="append", default=[])
    parser.add_argument("--since", type=datetime.date.fromisoformat)
    parser.add_argument("--today", type=datetime.date.fromisoformat)
    parser.add_argument("--json", action="store_true")
    return parser.parse_args(argv)


def run(argv):
    args = parse_args(argv)
    today = args.today or datetime.date.today()
    since = (args.since or today - datetime.timedelta(days=1)).isoformat()
    date, tickets = read_export(args.issues_json)
    previous = None
    if args.previous and Path(args.previous).exists():
        previous = read_export(args.previous)[1]
    root = git(Path.cwd(), "rev-parse", "--show-toplevel").strip()
    try:
        settings = rm.parse_settings((Path(root) / rm.SETTINGS_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        settings = {}
    gaps = compare(tickets, read_facts(root, settings.get("first_key_number", 1)), since, previous, args.moved)
    stale = date != today.isoformat()
    if args.json:
        shown = [{k: v for k, v in g.items() if k != "text"} for g in gaps]
        print(json.dumps({"date": date, "stale": stale, "count": len(gaps), "gaps": shown}, ensure_ascii=False))
        return
    print(f"{PREFIX}tickets lus le {date}" + (", export d'un autre jour" if stale else ""))
    if previous is None:
        print(NOT_COMPARED)
    for g in gaps:
        print(f"{PREFIX}écart : {g['text']}")
    print(f"{PREFIX}{len(gaps)} écart(s)" if gaps else f"{PREFIX}aucun écart")


def main(argv=None):
    try:
        run(argv)
    except UsageError:
        print(USAGE, file=sys.stderr)
        return 2
    except Unreadable:
        print(UNREADABLE, file=sys.stderr)
        return 4
    return 0


if __name__ == "__main__":
    sys.exit(main())
