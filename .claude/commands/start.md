---
description: Starts a job of the work queue (reads its description, creates its branch, runs it as a direct prompt or through /implement), sets its GitHub Status to In progress after the first implementation commit, leaves the feature open and prints the finishing route
argument-hint: "<job id, e.g. R-19>"
allowed-tools: Read, Grep, Glob, Edit, Write, Agent, Bash(git status:*), Bash(git diff:*), Bash(git log:*), Bash(git branch:*), Bash(bash tools/worktree.sh:*), Bash(git add:*), Bash(ls:*), Bash(openspec list:*), Bash(openspec validate:*), Bash(bash tests/run_all.sh:*), Bash(uv run tools/identifiants_personnels.py:*), Bash(uv run --with pyyaml python tools/roadmap.py check:*), Bash(uv run --with pyyaml python tools/roadmap.py show:*)
---

Start the job of the work queue: $ARGUMENTS

Language: this command is written in English, but serve the user in THEIR language (French by default when their request is in French).

## 1. Read and check the job (write nothing yet)

1. Without an identifier, ask for one and do nothing else.
2. Read the queue first: `uv run tools/gh_issue.py list --sortie <file in the scratchpad folder>`; stop on any non-zero code and report its line. Then run `uv run --with pyyaml python tools/roadmap.py check --issues-json <that file>`. If the queue is invalid, report each problem line and stop.
3. Run `uv run --with pyyaml python tools/roadmap.py show <id> --issues-json <that file>`: the feature's Status, blockers, `roadmap` block (estimate, method, model, `conditions`, `change`, `not_before`) and free-text brief. Nothing else is read for the queue: the queue lives in GitHub issues.
4. Refuse to start, and say why, when the feature is unknown or closed, it has an open blocker, its `not_before` date is later than today, it is `In progress` outside the resume case below, or it is `Todo` with the method `openspec` and a `change` named (its spec is not merged yet). Write nothing, on GitHub or in the repository, and print no Status command. Never change a Status or a relation to make it startable.
   Accepted: `Ready`; `Todo` with the method `direct-prompt` (no planned spec); `Todo` with the method `openspec` and no `change` (framing, step 3).
   Exception, the resume of a batch: an `In progress` feature is accepted when the current branch is the one `/batch` names for it (`git branch --show-current`): `chore/r<n>-<slug>` for a `direct-prompt` job, `chore/spec-r<n>` for an `openspec` job without a `change`, `feat/<change>` for an `openspec` job with a `change`, the slug being the one the reader prints. On any other branch an `In progress` feature is still refused. On resume, blockers, `not_before`, conditions and model (steps 4 to 6) are checked as for a `Ready` feature.
5. Non-empty `conditions`: quote them and ask the user to confirm they hold. Start only after an explicit yes.
6. Model: the feature's `model` is the model to work with. If it differs from the session's model, say so and ask the user to switch with `/model <alias>` before going further; `tbd` means the user chooses. This command fixes no model.

## 2. Branch

On resume of a batch feature (step 1.4), skip the branch creation below: the branch exists. A feature already `In progress` keeps its Status: this command does not set the Status again. Steps 3 to 5 still apply.

- If the working tree is not clean, stop and list the files.
- Never write or commit on `main`, and never work on a job in the workspace. Branch name: for a `direct-prompt` job, `chore/<id in lower case>-<short slug of the title>` (for example `chore/r19-pre-tri-robuste`); for an `openspec` job, the branch that `/implement` names.
- **Started from the workspace on `main`** (finish-under-lock D7): create the job's worktree with `bash tools/worktree.sh <branch>` (never `git checkout -b`) and set no Status from the workspace, then stop. Print, labelled as the user's commands: `cd <worktree folder printed by the script> && claude`, then, in that new session, `/start <id>` (the resume below picks it up). Do no work in the worktree from the workspace session and write nothing in the workspace. If the worktree script refuses, report its refusal line and stop without changing the Status.
- **Started in a worktree on the job's branch**: the resume of step 1.4 applies; work there.
- On another branch: ask whether to work on it or to go back to `main` first. Never start a job on the branch of another job without the user's yes.

## 3. Do the job

- **`direct-prompt`**: the feature's free-text brief is the brief. A step the brief marks as needing the user's decision is a stop: present the options and wait.
- **`openspec` with a `change` field**: read `.claude/commands/implement.md` and follow it for that change, every rule included. After each commit that completes a group, run `uv run tools/gh_issue.py sync-tasks <id>` (the user approves each write at the permission prompt).
- **`openspec` without a `change`**: the change does not exist yet. Have it written by the `ada` agent in Change mode (proposal, tasks, delta specs), run `openspec validate --strict` on it, then stop and ask the user to review it. Implementation starts only after their yes, through `.claude/commands/implement.md`. No Status write for this framing: the feature stays `Todo`.

**Status `In progress`.** After the first implementation commit on the job's branch, when the feature is not yet `In progress`, run `uv run tools/gh_issue.py status <id> "In progress"` once (the user approves it at the permission prompt): never before that commit, never again (`docs/pmzilla/orchestration.md`, section 12). Report the line the tool prints about the release: `moved R-<n> and <k> sub-issue(s) to <milestone>` or `no current release; milestone unchanged`. On exit 7 with `current release <name> is not an open milestone; nothing was sent`, report it and stop: the user fixes the setting. Never move a milestone yourself and never edit `tools/roadmap_settings.yaml`.

Permanent rules, for every method:

- Tests first, then code. While working, run only the suites touched, quietly, with the dependencies of `tests/run_all.sh`.
- Before each commit: apply the commit rule of `/implement` (`implement.md`: identifier scan, suites touched green, `git commit` alone, no `NAME=value` before it). Never set `PMZILLA_AFTER_COMMIT`; the variables a commit needs come from the session's environment (worktree script `tools/worktree.sh`). One commit per coherent unit, with its documentation in the same commit.
- A test that needs the network and fails: do not work around it; stop and give the user the exact command for their Terminal, without a pipe.
- Roles, never names: write no person's, team's or project's name in any file.

## 4. Leave the feature open

1. When the work is committed and green, list the paths changed on the branch since its merge base with `main` (`git diff --name-only main...HEAD`, which compares against that merge base) and check them against the include and template rules of `edition/manifest.yaml`. When at least one changed path enters the edition, name those paths and propose the label `edition:public`; after the user's yes, your hand-over carries `public edition: label accepted`, and the orchestrating session passes `--edition-public` with its `close-feature --after-merge`; after a no, `public edition: label declined`. Otherwise say that no path of the edition changed; the hand-over carries `public edition: no path changed`. This command passes no option and runs no `gh_issue.py close-feature`: the feature stays `In progress` until it reaches main through pousser_main.sh, when the orchestrating session closes it (`docs/pmzilla/orchestration.md`, section 12).
2. Name, for information only, the features that this later closing will unblock; ask no one to set them `Ready`, and set no Status for them.
3. A job left unfinished (user step pending, decision awaited): say what remains.

## 5. Hand over

One single final message: what was done, by commit; what remains and why; the line `public edition: …` of step 4; the commands reserved to the user; then the finishing route, for every job (`docs/pmzilla/orchestration.md`, section 17, and the rules R1 to R3 of `docs/pmzilla/regles-processus.md`), by kind of branch. The branch is handed to Janus (local run before the push, the review of Argus first for a sensitive path, then `pousser_main.sh`); a branch that touches `.claude/` or a `CLAUDE.md` waits for the author's gesture (route R2, code 92). Run none of it.

## GitHub write without an answer

When a `tools/gh_issue.py` command ends with exit code 8 (state unknown): stop, show the user the check command the tool printed, and make no further GitHub write until the user has checked. Never say the write was not sent, and never run it again before the check.

## Never

- Read or write GitHub other than through `tools/gh_issue.py`; use any `gh` command, a read included; pre-approve either in a header.
- Push or merge (rule B1 of `docs/pmzilla/regles-processus.md`): the push of `main` is Janus's, through the frozen envelopes.
- Use `--no-verify` or the owner bypass variable (`PMZILLA_SKIP_GREEN_CHECK`).
- Change a rank, an estimate, a model or a dependency, or start a job the checks of step 1 refuse.
- Edit `CLAUDE.md`, unless the job says so and the posture evaluation cost was announced and accepted.
- Launch anything reserved to the user: the list is `CLAUDE.md`, "Commands the user alone runs", which prevails over this reminder; among them the real Jira tools (`history_jira.py`, `export_jira_api.py`), `flow_import.py`, `flow_compare.py` and the database scripts (`db.py` and the others of that list). Also reserved: the indexer `pmzilla_lab_library.py` (`index`, `rename-collection`, `probe`, `status`), any calculation with the database as source (`--source db`), any database client (`psql`, `docker exec`), book conversion, sorting and indexing, the posture evaluation set (announce its cost and wait).
- Read the content folders (`Bibliotheque-*`, `Watch-Lab`, `Watch-Excluded`), the closed paths of `Flux-Lab/` (`CLAUDE.md`, "Closed and readable paths"), the database backups or the journal.