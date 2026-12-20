---
description: Implements an OpenSpec change task by task on its own branch (tests first, one commit per group, no push, no merge)
argument-hint: "<change name>"
model: sonnet
allowed-tools: Read, Grep, Glob, Edit, Write, Agent, Bash(git status:*), Bash(git diff:*), Bash(git log:*), Bash(git branch:*), Bash(git add:*), Bash(ls:*), Bash(openspec list:*), Bash(bash tests/run_all.sh:*), Bash(uv run tools/identifiants_personnels.py:*)
---

Implement the OpenSpec change: $ARGUMENTS

Recommended model: frame and specify on Opus, then `/model sonnet` in the same session to execute while the context is useful (the header sets Sonnet).

Language: this command is written in English, but serve the user in THEIR language (French by default when their request is in French).

## Start

1. Read `openspec/changes/<change>/` (proposal, design, tasks, delta specs). If the folder does not exist, or the change is archived (it sits under `openspec/changes/archive/`), say so, name the change and write nothing.
   Review point: check that the proposal has the section "What Mothra will consume" and that the design leaves no business logic only in the formatting of a command's output. If not, say so to the user before the first commit; do not invent the section.
2. If the current branch is `main` in the workspace, refuse (finish-under-lock D18): write nothing and change no Status; print, labelled as the user's commands, `bash tools/worktree.sh feat/<change>` (a branch whose last name segment is the change name), then `cd <worktree folder printed by the script> && claude` and `/implement <change>` in that new session; then stop. Never write or commit on `main`.
3. Follow `tasks.md` in order. Its section "Order, commits and parallel work" decides the commits and what may run in parallel: launch agents in ONE message and only for work on distinct files; edit shared files (installation guide, the shell list of the runner, the settings file) yourself, one group at a time.

## Permanent rules

- Tests first, then code. While working, run only the suites touched, quietly and stopping at the first failure, with the dependencies of `tests/run_all.sh`.
- Before each commit: run `uv run tools/identifiants_personnels.py` on the files you wrote; stage files by name; commit only when the suites touched are green, with `git commit` alone (no `NAME=value` before it). The pre-commit hook keeps only the fast checks (names and secrets, format) (R-20261212-70). Never set `PMZILLA_AFTER_COMMIT`; the variables a commit needs come from the session's environment (worktree script `tools/worktree.sh`). One commit per coherent unit, with its documentation in the same commit (rule P1 of `docs/pmzilla/regles-processus.md`).
- If a commit stumbles on a test that needs the network, do not work around it: stop and give the user the exact command to run in their Terminal, without a pipe.
- Tick a task only when the suite it names passes in the current state. A task that names no suite stays unticked, with the short reason given by the user (a user step, a manual check). Never tick on your own judgement. A task is one or more commits, its box ticked in the last one (rule W14 of `docs/pmzilla/regles-processus.md`).
- When a change is implemented in parallel branches, no group branch modifies openspec/changes/<change>/; the last branch, or a specification branch, ticks the boxes, carries the design amendments and archives the change, as for mothra-slices.
- Roles, never names: write no person's, team's or project's name in any file.

## Stop and hand over to the user (print the command and its purpose, run nothing)

- Any launch against the real Jira: `history_jira.py` (test, collect, check with a key), `export_jira_api.py` (diagnose, fields, export).
- `flow_import.py`, `flow_compare.py`, the database scripts (`db.py` and the others of the list) and every other command of `CLAUDE.md`, "Commands the user alone runs" (the list, which prevails over this reminder); the indexer `pmzilla_lab_library.py` (`index`, `rename-collection`, `probe`, `status`), any calculation with the database as source (`--source db`), any database client (`psql`, `docker exec`).
- Book conversion, sorting by domain and indexing; edits of the settings file that the change assigns to the user.
- The posture evaluation set: announce its cost first and run nothing until the user agrees.

## Never

- Push or merge (rule B1 of `docs/pmzilla/regles-processus.md`): the push of `main` is Janus's, through the frozen envelopes.
- Use `--no-verify` or the owner bypass variable (`PMZILLA_SKIP_GREEN_CHECK`).
- Edit `CLAUDE.md`, unless the change's tasks say so and the evaluation cost was announced and accepted (rules R2 and B6 of `docs/pmzilla/regles-processus.md`).
- Read the content folders (`Bibliotheque-*`, `Watch-Lab`, `Watch-Excluded`), the closed paths of `Flux-Lab/` (`CLAUDE.md`, "Closed and readable paths"), the database backups or the journal.

## End

One single final message: tasks ticked by group with their suite, remaining tasks and why, then the finishing route, not run, by rule R2 of `docs/pmzilla/regles-processus.md`: the branch is handed to Janus (local run before the push, the review of Argus first for a sensitive path, then `pousser_main.sh`); a branch that touches `.claude/` or a `CLAUDE.md` waits for the author's gesture (route R2, code 92).