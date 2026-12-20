---
description: Prepares one worktree and one session launch per independent ready feature of a milestone (reads the batch through the queue reader, creates the worktrees after the user's yes, sets no Status, starts no session)
argument-hint: "<milestone, e.g. v1.4>"
allowed-tools: Bash(uv run --with pyyaml python tools/roadmap.py check:*), Bash(uv run --with pyyaml python tools/roadmap.py batch:*), Bash(bash tools/worktree.sh:*), Bash(git status:*), Bash(git rev-parse:*)
---

Prepare a batch of the work queue, milestone: $ARGUMENTS

Language: this command is written in English, but serve the user in THEIR language (French by default when their request is in French). Translate the enumerated values for display (`Ready` is "prêt", `In progress` is "en cours"); identifiers, branches, commands and paths stay as they are.

This command prepares and stops. It creates worktrees; it sets no Status and never runs a job, a session or a finishing script.

## 1. Read and check (write nothing yet)

1. Without a milestone, ask for one and run nothing else.
2. Run `git rev-parse --abbrev-ref HEAD`. If the branch is not `main`, say that `/batch` runs on `main` only and stop: run neither the reader nor the worktree script, write nothing. Never fetch or pull; if the user needs the latest changes, tell them to bring `main` up to date themselves.
3. Run `git status` and, if the working tree is not clean, list the files and stop.
4. Read the queue first: `uv run tools/gh_issue.py list --sortie <file in the scratchpad folder>`; stop on any non-zero code and report its line. Then run `uv run --with pyyaml python tools/roadmap.py check --issues-json <that file>`. If the queue is invalid, report each problem line and stop.
5. Run `uv run --with pyyaml python tools/roadmap.py batch --milestone <milestone> --issues-json <that file>`. Exit codes: 1 the queue is invalid (report each problem line, stop); 2 usage, an unknown or closed milestone, or a missing milestone (report the line, stop); 5 `GitHub unreachable; a batch needs a live read` (report it and propose nothing: never start from a snapshot). The reader prints French lines prefixed `roadmap : `: header, current release, `retenues`, `écartées`, `fichiers partagés`.
6. Stop, writing nothing, when the reader prints `release courante : aucune` (say that the current-release setting is empty; the user fixes it, you never edit `tools/roadmap_settings.yaml`) or when no feature is retained.

## 2. Propose, and wait for one yes

Present the result in the user's language: the retained features (identifier, title, method, branch, launch model, session kind `cadrage` = framing or `exécution` = execution, due date), the `fichiers inconnus` flags (their independence is not checked), the shared files with the features that cite them, the features set aside with their reason (common files with another feature, one `en cours` included, or change not found), and the non-empty conditions, quoted.

Ask one yes. The user may remove features in the answer. A feature with non-empty conditions is started only when the yes confirms them; otherwise drop it from the batch. Nothing is written, no worktree, before the yes; and this command sends no GitHub write at all.

## 3. Prepare each kept feature, in rank order

For each kept feature, with the branch the reader printed (never a new slug):

1. Run `bash tools/worktree.sh <branch>`. Keep the folder it prints.
2. Set no Status: each kept feature keeps its Status until the first implementation commit of its session, which sets `In progress` and moves the feature and its sub-issues into the current release (`docs/pmzilla/orchestration.md`, section 12).

Failures:

| Event | What you do |
|---|---|
| worktree script exits 4 (folder exists, branch open elsewhere) | set the feature aside, say why, send no GitHub write for it, go on with the next one |
| worktree script exits 2, 3 or 5 | stop the batch; list the worktrees created so far |

Never create two worktrees for one feature.

## GitHub write without an answer

When a `tools/gh_issue.py` command ends with exit code 8 (state unknown): stop the whole batch, show the user the check command the tool printed, and make no further GitHub write until the user has checked. Never say the write was not sent, and never run it again before the check.

## 4. Hand over

One single final message, then one block per started feature:

- the feature (identifier, title), the folder, the branch, the launch model and the session kind;
- the launch command, to type in the Terminal: `cd <folder> && claude --model <alias> "<prompt>"`, and the prompt alone, to paste if needed. Launch model and prompt follow the reader's line: framing (`openspec` without change, branch `chore/spec-r<n>`): `opus` and the framing prompt `Frame R-<n> as an OpenSpec change with the ada agent: proposal, design, tasks, delta specs and fiche-decisions.md with an empty decision column; run openspec validate --strict; commit on this branch; do not push.`; execution: the model the reader printed (`sonnet` for an `openspec` feature with a change, the feature's model for `direct-prompt`, `sonnet` when `tbd`) and the prompt `/start R-<n>`;
- the finishing route (`docs/pmzilla/orchestration.md`, section 17, and the rules R1 to R3 of `docs/pmzilla/regles-processus.md`): the branch is handed to Janus (local run before the push, the review of Argus first for a sensitive path, then `pousser_main.sh`); a branch that touches `.claude/` or a `CLAUDE.md` waits for the author's gesture (route R2, code 92).

Then list the features set aside or dropped and why, and the worktrees left for the user to keep or remove. Never run a launch command or a finishing command.

## Never

- Launch a session or `claude`.
- Open a Terminal.
- Merge, or push.
- Push or merge (rule B1 of `docs/pmzilla/regles-processus.md`): the push of `main` is Janus's, through the frozen envelopes.
- Remove a worktree or a branch.
- Read or write GitHub other than through `tools/gh_issue.py`, or with any `gh` command; pre-approve either in a header.
- Set a Status (`In progress` comes from the first implementation commit of each session, never from this command, and never `Ready`); change a rank, an estimate, a model, a dependency, a condition or a milestone; edit `tools/roadmap_settings.yaml`.
- Start a feature the reader did not retain, or one the user removed.
- Use `--no-verify` or the owner bypass variable (`PMZILLA_SKIP_GREEN_CHECK`).
- Launch anything reserved to the user: the list is `CLAUDE.md`, "Commands the user alone runs", which prevails over this reminder; among them the real Jira tools (`history_jira.py`, `export_jira_api.py`), `flow_import.py`, `flow_compare.py` and the database scripts (`db.py` and the others of that list). Also reserved: the indexer `pmzilla_lab_library.py` (`index`, `rename-collection`, `probe`, `status`), any calculation with the database as source (`--source db`), any database client (`psql`, `docker exec`), book conversion, sorting and indexing, the posture evaluation set (announce its cost and wait).
- Read the content folders (`Bibliotheque-*`, `Watch-Lab`, `Watch-Excluded`), the closed paths of `Flux-Lab/` (`CLAUDE.md`, "Closed and readable paths"), the database backups or the journal.
- Write a person's, team's or project's name in your answer.