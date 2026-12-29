"""
Acceptance tests of the morning check of the backlog (change workflow-backlog-morning-check, capability workflow-backlog-check, R-1065):
one test per scenario of the spec. A temporary Git repository and an invented export; no network, no GitHub.

    uv run --with pyyaml python -W ignore -m unittest discover -s tests/backlog_gaps
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "tools"))
import roadmap_model as rm  # noqa: E402

OUTIL = RACINE / "tools" / "backlog_gaps.py"
TODAY, YESTERDAY = "2027-03-10", "2027-03-09"
USAGE = "usage: --issues-json names a file that is missing or is not the JSON written by the list read"
UNREADABLE = "backlog : dépôt Git illisible ; aucune comparaison"
GAP = "backlog : écart : "
NOT_COMPARED = "backlog : releases non comparées, pas d'export précédent"
SENTINEL = "SENTINELLE"
READS = {"for-each-ref", "worktree", "log", "ls-tree", "rev-parse"}      # design D2


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        self.repo = self.tmp / "repo"
        self.export = self.tmp / "issues.json"
        self.issues = []
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        self.env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.invalid",
                        GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.invalid", GIT_CEILING_DIRECTORIES=str(self.tmp))
        self.repo.mkdir()
        self.git("init", "-q", "-b", "main")
        settings = self.repo / "tools" / "roadmap_settings.yaml"
        settings.parent.mkdir()
        settings.write_text("current_release: Golem\ntickets_repository: owner-x/repo-y\nfirst_key_number: 814\n", encoding="utf-8")
        self.git("add", "-A")
        self.commit("chore: base", day="2027-01-01")

    # repository
    def git(self, *args, cwd=None, env=None):
        done = subprocess.run(["git", *args], cwd=cwd or self.repo, env=env or self.env, capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, f"{args}: {done.stderr}")
        return done.stdout.strip()

    def commit(self, subject, day=YESTERDAY, body=None, cwd=None):
        env = dict(self.env, GIT_AUTHOR_DATE=f"{day}T12:00:00", GIT_COMMITTER_DATE=f"{day}T12:00:00")
        self.git("commit", "-q", "--allow-empty", "-m", subject, *(("-m", body) if body else ()), cwd=cwd, env=env)
        return self.git("rev-parse", "--short", "HEAD", cwd=cwd)

    def branch(self, name, *subjects, day=YESTERDAY):
        self.git("checkout", "-q", "-b", name, "main")
        for subject in subjects:
            self.commit(subject, day=day)
        self.git("checkout", "-q", "main")

    def worktree(self, name, *subjects):
        folder = self.tmp / ("wt-" + name.replace("/", "-"))
        self.git("worktree", "add", "-q", "-b", name, str(folder), "main")
        for subject in subjects:
            self.commit(subject, cwd=folder)
        return folder

    def change(self, name, archived=False):
        parts = ("openspec", "changes", "archive", f"{YESTERDAY}-{name}") if archived else ("openspec", "changes", name)
        folder = self.repo.joinpath(*parts)
        folder.mkdir(parents=True)
        (folder / "proposal.md").write_text("# invented\n", encoding="utf-8")
        self.git("add", "-A")
        self.commit(f"docs({name}): proposal", day="2027-01-02")

    # export
    def ticket(self, n, status, number=50, state="open", change=None, title="Travail", release="Golem"):
        block = {"id": f"R-{n}", "theme": "outillage", "estimate": "1h", "method": "openspec", "model": "sonnet", "conditions": ""}
        if change:
            block["change"] = change
        self.issues.append({"number": number, "title": rm.feature_title(n, title), "body": rm.marker(f"R-{n}") + "\n" + rm.render_block(block),
                            "state": state, "reason": "completed" if state == "closed" else "",
                            "labels": [rm.LABEL_FEATURE], "milestone": {"title": release, "state": "open"} if release else None, "parent": None,
                            "blocked_by": [], "status": status})

    def previous(self):
        """Keeps the tickets written so far as the export of the previous morning, then empties the list for the day."""
        file = self.tmp / "previous.json"
        file.write_text(json.dumps({"date": YESTERDAY, "issues": self.issues, "milestones": {}}), encoding="utf-8")
        self.issues = []
        return ("--previous", str(file))

    def same_as_previous(self):
        file = self.tmp / "previous.json"
        file.write_text(json.dumps({"date": YESTERDAY, "issues": self.issues, "milestones": {}}), encoding="utf-8")
        return ("--previous", str(file))

    def write_export(self, date=TODAY):
        self.export.write_text(json.dumps({"date": date, "issues": self.issues, "milestones": {"Golem": "open"}}), encoding="utf-8")

    # command
    def check(self, *args, cwd=None, env=None, export=None):
        if export is None:
            export = self.export
            if not export.exists():
                self.write_export()
        done = subprocess.run([sys.executable, str(OUTIL), "--issues-json", str(export), "--today", TODAY, *args],
                              cwd=cwd or self.repo, env=env or self.env, capture_output=True, text=True, timeout=60)
        return done.returncode, done.stdout, done.stderr

    def gaps(self, *args, **kwargs):
        """The gap lines, without their prefix, once the code, the first line and the last one are right. Without --previous,
        the second line says that the releases are not compared."""
        code, out, err = self.check(*args, **kwargs)
        self.assertEqual(code, 0, out + err)
        lines = out.splitlines()
        self.assertEqual(lines[0], f"backlog : tickets lus le {TODAY}")
        found = lines[1:-1]
        if "--previous" not in args:
            self.assertEqual(found[:1], [NOT_COMPARED])
            found = found[1:]
        self.assertEqual(lines[-1], f"backlog : {len(found)} écart(s)" if found else "backlog : aucun écart")
        for line in found:
            self.assertTrue(line.startswith(GAP), line)
        return [line[len(GAP):] for line in found]


class ReadsOnly(Base):
    def one_gap(self):
        self.ticket(900, rm.TODO)
        self.worktree("feat/export", "feat(export): start (R-900)")
        return ["R-900 (#50) : To do, branche ouverte"]

    def test_launched_from_a_worktree(self):
        expected = self.one_gap()
        self.assertEqual(self.gaps(), expected)
        self.assertEqual(self.gaps(cwd=self.tmp / "wt-feat-export"), expected)

    def test_read_only(self):
        self.one_gap()
        self.write_export()
        fakes = self.tmp / "fakes"
        fakes.mkdir()
        log = self.tmp / "calls.log"
        for name, real in (("git", shutil.which("git")), ("gh", None)):
            fake = fakes / name
            run = f"os.execv({real!r}, [{real!r}, *sys.argv[1:]])" if real else "sys.exit(1)"
            fake.write_text(f"#!{sys.executable}\nimport json, os, sys\n"
                            f"open({str(log)!r}, 'a').write(json.dumps([{name!r}, *sys.argv[1:]]) + '\\n')\n{run}\n", encoding="utf-8")
            fake.chmod(0o755)
        env = dict(self.env, PATH=f"{fakes}{os.pathsep}{self.env['PATH']}", PMZILLA_GH=str(fakes / "gh"))

        def state():
            return {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(self.tmp.rglob("*"))
                    if p.is_file() and p != log and fakes not in p.parents}

        before = state()
        self.assertEqual(len(self.gaps(env=env)), 1)
        self.assertEqual(state(), before)
        calls = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
        self.assertEqual([c for c in calls if c[0] == "gh"], [])
        self.assertTrue(calls, "Git was not reached through PATH: the calls cannot be checked")
        for call in calls:
            args = call[1:]
            while args and args[0].startswith("-"):
                args = args[2:] if args[0] in ("-C", "-c") else args[1:]
            self.assertIn(args[0], READS, call)
            if args[0] == "worktree":
                self.assertEqual(args[1], "list", call)

    def test_export_of_another_day(self):
        self.ticket(900, rm.TODO)
        self.write_export(YESTERDAY)
        code, out, err = self.check()
        self.assertEqual(code, 0, out + err)
        self.assertEqual(out.splitlines(), [f"backlog : tickets lus le {YESTERDAY}, export d'un autre jour", NOT_COMPARED,
                                            "backlog : aucun écart"])


class Keys(Base):
    def test_register_identifier_is_not_a_key(self):
        self.worktree("feat/export", "docs: apply R-20270301-12")
        self.assertEqual(self.gaps(), ["branche feat/export : aucun ticket"])

    def test_longer_number_is_not_the_key(self):
        self.ticket(900, rm.TODO)
        self.ticket(9001, rm.DELIVERED, number=51, state="closed")
        self.commit("feat(export): add the file (R-9001)")
        self.assertEqual(self.gaps(), [])

    def test_key_of_the_former_queue(self):
        self.commit("feat(export): add the file (R-65)")
        found = self.gaps()
        self.assertEqual([line for line in found if "R-65" in line], [])

    def test_key_in_the_body_only(self):
        self.ticket(900, rm.CODE)
        self.commit("docs: a note", body="Depends on R-900.")
        self.assertEqual(self.gaps(), ["R-900 (#50) : Code, ni branche ni commit sur main"])

    def test_one_branch_for_two_tickets(self):
        self.ticket(900, rm.CODE)
        self.ticket(901, rm.CODE, number=51)
        self.branch("feat/export", "feat(export): one (R-900)", "feat(export): two (R-901)")
        self.assertEqual(self.gaps(), [])

    def test_branch_named_after_its_ticket(self):
        self.ticket(900, rm.CODE)
        self.worktree("feat/r900-export")
        self.assertEqual(self.gaps(), [])


class LeftBehind(Base):
    def on_main(self, status, archived):
        self.ticket(900, status, change="export")
        self.change("export", archived=archived)
        return self.commit("feat(export): add the file (R-900)")

    def test_everything_on_main(self):
        sha = self.on_main(rm.REVIEW, archived=True)
        self.assertEqual(self.gaps(), [f"R-900 (#50) : Review, tout est sur main ({sha})"])

    def test_pushed_by_the_author_outside_the_script(self):
        self.ticket(900, rm.REVIEW, change="export")
        self.change("export", archived=True)
        self.branch("feat/export", "feat(export): add the file (R-900)")
        self.git("merge", "-q", "--ff-only", "feat/export")      # a plain fast-forward by hand, no record of the push script
        self.git("branch", "-q", "-d", "feat/export")
        sha = self.git("rev-parse", "--short", "main")
        self.assertEqual(self.gaps(), [f"R-900 (#50) : Review, tout est sur main ({sha})"])

    def test_change_still_open_on_main(self):
        sha = self.on_main(rm.CODE, archived=False)
        self.assertEqual(self.gaps(), [f"R-900 (#50) : Code, une partie est sur main ({sha}), aucune branche ouverte"])

    def test_review_waiting_for_the_archive(self):
        self.on_main(rm.REVIEW, archived=False)
        self.assertEqual(self.gaps(), [])

    def test_ticket_on_main_and_in_a_second_branch(self):
        self.on_main(rm.CODE, archived=False)
        self.branch("feat/export-2", "feat(export): second part (R-900)")
        self.assertEqual(self.gaps(), [])


class BehindItsBranch(Base):
    def test_worktree_open_on_a_ticket_to_do(self):
        self.ticket(900, rm.TODO)
        self.worktree("feat/export", "docs: proposal (R-900)")
        self.assertEqual(self.gaps(), ["R-900 (#50) : To do, branche ouverte"])

    def test_code_written_in_status_spec(self):
        self.ticket(900, rm.SPEC)
        self.branch("feat/export", "test(export): red tests (R-900)")
        self.assertEqual(self.gaps(), ["R-900 (#50) : Spec, la branche porte du code"])

    def test_code_with_its_branch(self):
        self.ticket(900, rm.CODE)
        self.branch("feat/export", "feat(export): add the file (R-900)")
        self.assertEqual(self.gaps(), [])


class StartedWithoutWork(Base):
    def test_code_without_branch_or_commit(self):
        self.ticket(900, rm.CODE)
        self.assertEqual(self.gaps(), ["R-900 (#50) : Code, ni branche ni commit sur main"])


class ClosedWithWorkLeft(Base):
    def reverted(self):
        self.ticket(900, rm.DELIVERED, state="closed")
        self.commit("feat(export): add the file (R-900)")
        self.commit('Revert "feat(export): add the file (R-900)"')

    def test_closed_with_a_branch(self):
        self.ticket(900, rm.DELIVERED, state="closed")
        self.branch("feat/export", "feat(export): add the file (R-900)")
        self.assertEqual(self.gaps(), ["R-900 (#50) : fermé, branche encore ouverte"])

    def test_delivery_reverted(self):
        self.reverted()
        self.assertEqual(self.gaps(), ["R-900 (#50) : fermé, son dernier commit sur main est une annulation"])

    def test_reverted_then_applied_again(self):
        self.reverted()
        self.commit("feat(export): add the file again (R-900)")
        self.assertEqual(self.gaps(), [])


class WithoutATicket(Base):
    def test_worktree_without_a_ticket(self):
        self.worktree("feat/export")
        self.assertEqual(self.gaps(), ["branche feat/export : aucun ticket"])

    def test_old_branch_without_a_ticket(self):
        self.branch("test/trial", "test: a trial", day="2027-01-05")
        self.assertEqual(self.gaps(), [])

    def test_urgent_fix_without_a_ticket(self):
        shas = [self.commit("fix(export): first"), self.commit("fix(export): second")]
        found = self.gaps()
        self.assertIn(found, [[f"main : 2 commit(s) de code sans ticket ({a}, {b})"] for a, b in (shas, shas[::-1])])

    def test_unknown_key(self):
        sha = self.commit("feat(export): add the file (R-999)")
        self.assertEqual(self.gaps(), [f"R-999 : clé absente du tableau ({sha})"])

    def test_documentation_branch_of_the_day(self):
        self.worktree(f"doc/{TODAY}")
        self.assertEqual(self.gaps(), [])


class ReleaseChanged(Base):
    def moved(self, before, after, status=rm.TODO):
        self.ticket(900, status, release=before)
        args = self.previous()
        self.ticket(900, status, release=after)
        return args

    def test_release_changed_without_a_decision(self):
        args = self.moved("Leviathan", "Golem")
        self.assertEqual(self.gaps(*args), ["R-900 (#50) : release changée sans décision, Leviathan -> Golem"])

    def test_release_changed_by_a_decision(self):
        args = self.moved("Leviathan", "Golem")
        self.assertEqual(self.gaps(*args, "--moved", "R-900"), [])

    def test_first_release(self):
        args = self.moved(None, "Golem")
        self.assertEqual(self.gaps(*args), [])

    def test_release_lost_on_the_way_back_to_backlog(self):
        args = self.moved("Golem", None, status=rm.BACKLOG)
        self.assertEqual(self.gaps(*args), ["R-900 (#50) : release changée sans décision, Golem -> aucune"])

    def test_display_number_of_the_release(self):
        args = self.moved("Leviathan", "02 Leviathan")
        self.assertEqual(self.gaps(*args), [])

    def test_no_previous_export(self):
        self.ticket(900, rm.CODE)
        expected = ["R-900 (#50) : Code, ni branche ni commit sur main"]
        self.assertEqual(self.gaps(), expected)
        code, out, err = self.check("--previous", str(self.tmp / "absent.json"))
        self.assertEqual(code, 0, out + err)
        self.assertEqual(out.splitlines()[1:], [NOT_COMPARED, GAP + expected[0], "backlog : 1 écart(s)"])


class MalformedTickets(Base):
    def test_ticket_without_a_status(self):
        self.ticket(900, None, number=60)
        self.assertEqual(self.gaps(), ["#60 : sans statut"])

    def test_same_key_on_two_open_tickets(self):
        self.ticket(900, rm.TODO, number=50)
        self.ticket(900, rm.TODO, number=51)
        self.commit("feat(export): add the file (R-900)")
        self.assertEqual(self.gaps(), ["R-900 : clé portée par 2 tickets ouverts (#50, #51)"])


class WaitingForTheAuthor(Base):
    def test_waiting_with_everything_on_main(self):
        self.ticket(900, rm.WAITING, change="export")
        self.change("export", archived=True)
        self.commit("feat(export): add the file (R-900)")
        self.assertEqual(self.gaps(), [])
        _, out, _ = self.check("--json")
        self.assertNotIn(rm.WAITING, out)


class Output(Base):
    def two_gaps(self):
        self.ticket(900, rm.CODE)
        self.ticket(901, rm.CODE, number=51)
        return [f"R-{n} (#{i}) : Code, ni branche ni commit sur main" for n, i in ((900, 50), (901, 51))]

    def test_two_gaps(self):
        expected = self.two_gaps()
        args = self.same_as_previous()
        self.assertEqual(self.gaps(*args), expected)
        self.assertEqual(len(self.check(*args)[1].splitlines()), 4)

    def test_no_gap(self):
        self.ticket(900, rm.TODO)
        args = self.same_as_previous()
        self.assertEqual(self.gaps(*args), [])
        self.assertEqual(len(self.check(*args)[1].splitlines()), 2)

    def test_same_state_twice(self):
        self.two_gaps()
        first, second = self.check(), self.check()
        self.assertEqual(first[0], 0, first[1] + first[2])
        self.assertEqual(first, second)

    def test_no_title_shown(self):
        self.ticket(900, rm.TODO, title=f"Travail {SENTINEL}")
        self.branch("feat/export", f"feat(export): {SENTINEL} (R-900)")
        self.assertEqual(self.gaps(), ["R-900 (#50) : To do, branche ouverte"])
        code, out, err = self.check("--json")
        self.assertEqual(code, 0, out + err)
        self.assertNotIn(SENTINEL, out + err)
        data = json.loads(out)
        self.assertEqual(set(data), {"date", "stale", "count", "gaps"})
        self.assertEqual((data["date"], data["stale"], data["count"], len(data["gaps"])), (TODAY, False, 1, 1))
        gap = data["gaps"][0]
        self.assertEqual(set(gap), {"kind", "key", "number", "status", "sha", "branch", "from", "to"})
        self.assertEqual((gap["kind"], gap["key"], gap["number"], gap["status"]), ("behind_branch", "R-900", 50, rm.TODO))


class NeverBlocks(Base):
    def test_gaps_found(self):
        for n, number in ((900, 50), (901, 51), (902, 52)):
            self.ticket(n, rm.CODE, number=number)
        self.assertEqual(len(self.gaps()), 3)      # gaps() requires code 0

    def test_export_missing(self):
        malformed = self.tmp / "other.json"
        malformed.write_text('{"nothing": 1}', encoding="utf-8")
        for export in (self.tmp / "absent.json", malformed):
            with self.subTest(export=export.name):
                code, out, err = self.check(export=export)
                self.assertEqual(code, 2, out + err)
                self.assertIn(USAGE, out + err)
                self.assertNotIn(GAP, out)

    def test_git_unreadable(self):
        outside = self.tmp / "outside"
        outside.mkdir()
        code, out, err = self.check(cwd=outside)
        self.assertEqual(code, 4, out + err)
        self.assertIn(UNREADABLE, out + err)


if __name__ == "__main__":
    unittest.main()
