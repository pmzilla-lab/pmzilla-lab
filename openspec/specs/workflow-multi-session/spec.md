# workflow-multi-session Specification

## Purpose
Let the user pilot several parallel sessions: a read-only status of the worktrees and their features, a freeze check that tells an agent whether a finish is running, guarded handoff notes, the /pilot command that launches nothing, and a tracked preamble that gives agents their standing rules.

## Requirements

### Requirement: The pilot status lists every worktree from Git
The system SHALL provide a pilot tool whose status subcommand lists, from Git at each call, the main checkout and every linked worktree other than the run tree, with the fields of design D2, then the finish lock line and the run tree line. It SHALL exit 0 whenever it can print, 2 on a usage error and 3 outside a clone of the repository. It SHALL NOT keep or read a registry file of sessions, fetch, or write a reference, the index, the configuration or a fingerprint.

#### Scenario: Three worktrees
- **WHEN** the status runs on a repository with a clean worktree, a worktree holding two untracked files and a worktree whose branch is merged into `main`
- **THEN** the output holds one line per worktree with `propre`, `2 fichier(s) modifié(s)` and `fusionnée, à retirer` respectively, and the exit code is 0

#### Scenario: Run tree left out of the list
- **WHEN** a detached run tree exists
- **THEN** it has no worktree line and the output holds `dossier d'exécution : présent`

#### Scenario: Nothing written
- **WHEN** the status has run
- **THEN** the references, the index, the configuration and the fingerprints of the repository are unchanged

#### Scenario: Outside the repository
- **WHEN** the status runs from a folder that is not a clone
- **THEN** it exits 3 with `pilot : dépôt introuvable`

### Requirement: The status links a worktree to its feature offline
The system SHALL give each worktree the link of design D2: `R-<n>` from the branch patterns of the batch, `change <name>` for a change branch, followed by the feature that the reader's snapshot names for that change when it does, and `—` otherwise. It SHALL NOT call the network or `gh`, and SHALL NOT fail when the snapshot is missing or unreadable.

#### Scenario: Framing branch
- **WHEN** a worktree holds the branch `chore/spec-r12`
- **THEN** its link is `R-12`

#### Scenario: Change branch known to the snapshot
- **WHEN** a worktree holds `feat/<change>` and the snapshot holds a feature whose change field is that change
- **THEN** its link is `change <change> (R-<n>)` with that feature

#### Scenario: No snapshot
- **WHEN** no snapshot exists
- **THEN** a change branch shows `change <change>`, other branches show `—`, no `gh` call is made, and the exit code is 0

### Requirement: The status prints no path, file name or process number
The system SHALL name worktrees by their folder relative to the lab folder, dirty files by their count, and busy worktrees by `occupé`, `libre` or `inconnu` from the process listing of the worktree-finishing script. It SHALL NOT print an absolute path, the home folder, a file name of a worktree, a process number or a process command.

#### Scenario: Busy worktree
- **WHEN** the fake listing reports a process whose current folder is inside a worktree
- **THEN** that worktree's line holds `occupé` and the output holds no process number

#### Scenario: Listing impossible
- **WHEN** the listing command is missing or fails
- **THEN** every worktree shows `inconnu` and the exit code is 0

#### Scenario: Paths scanned
- **WHEN** the output of a status on the fixture is scanned
- **THEN** it holds neither the temporary folder's absolute path nor the home folder nor the name of any dirty file

### Requirement: The freeze check tells an agent whether a finish is running
The system SHALL give the pilot tool a freeze check that exits 0 when no live finish lock is held, when the caller carries the lock's token, or when the lock's readable list does not hold the caller's worktree, and 4 when a live lock without the caller's token lists the caller's worktree or holds no readable list. It SHALL NOT create, remove or change the lock, run tests, nor keep a freeze rule of its own beside `freeze_scope()`.

#### Scenario: List and phrases of the check
- **WHEN** the check reads the lock
- **THEN** it reads the lock's list through `freeze_scope()` (change autonomous-trains-merge, design D18), prints `pilot : fin en cours : <n> worktree(s) gelé(s), main, dossier d'exécution et liste prête` of design D19 when a live lock is held but does not list the caller's worktree (R-20261106-13 Q2), and gives with exit 4 the phrase of design D3 naming the branch and the start time

#### Scenario: Wait form and its limits
- **WHEN** the wait form of the check runs
- **THEN** it repeats the check until it is free or the minutes given are spent (exit 4 with its phrase), and minutes outside the range of D3 exit 2

#### Scenario: Stale lock counted as free
- **WHEN** the lock is stale
- **THEN** it counts as free and is reported

#### Scenario: Finish running
- **WHEN** a lock of a live process names a branch, lists the caller's worktree, and the caller has no token
- **THEN** the check exits 4 with `pilot : fin de branche en cours (<branche>, depuis HH:MM)` and the lock is unchanged

#### Scenario: Finish running in other worktrees
- **WHEN** a lock of a live process lists two other worktrees than the caller's, and the caller has no token
- **THEN** the check exits 0 with `pilot : fin en cours : 2 worktree(s) gelé(s), main, dossier d'exécution et liste prête` and the lock is unchanged

#### Scenario: Lock without a readable list
- **WHEN** a lock of a live process holds no readable list and the caller has no token
- **THEN** the check exits 4

#### Scenario: Caller is the finish
- **WHEN** the caller's token equals the lock's token
- **THEN** the check exits 0

#### Scenario: Lock released during the wait
- **WHEN** the wait form runs with a short poll interval and the test removes the lock after two polls
- **THEN** it exits 0 with `pilot : aucune fin de branche en cours`

#### Scenario: Wait spent
- **WHEN** the lock stays held and keeps listing the caller's worktree for the whole wait
- **THEN** it exits 4 with `pilot : fin de branche toujours en cours après <minutes> min`

#### Scenario: Stale lock
- **WHEN** the lock names a process that no longer exists
- **THEN** the check exits 0, the output holds `pilot : verrou de fin périmé, ignoré`, and the lock folder is still there

### Requirement: Handoff notes are one guarded line per worktree
The system SHALL let the pilot tool set or clear one line of at most the length of design D4 for the worktree of a branch, stored owner-only in the common Git folder, shown by the status. The text SHALL pass the write tool's guard first: a finding exits 5 and a guard that cannot run exits 6, nothing written in either case; a branch without a worktree exits 7. It SHALL NOT print the matched value, store a note in a tracked folder, a worktree or the lab data folder, or accept a line break.

#### Scenario: Note set and shown
- **WHEN** a note is set for a worktree's branch
- **THEN** the tool exits 0 with `pilot : note enregistrée` and the next status shows `note : <text>` on that worktree's line

#### Scenario: Sensitive name
- **WHEN** the note holds a name of the fixture sensitive-names list
- **THEN** the tool exits 5 with `pilot : note refusée (nom sensible, identifiant ou clé de ticket)`, writes nothing, and its output does not hold the name

#### Scenario: Guard unavailable
- **WHEN** the sensitive-names list is absent
- **THEN** the tool exits 6 with `pilot : contrôle de la note impossible` and writes nothing

#### Scenario: No worktree
- **WHEN** the branch has no worktree
- **THEN** the tool exits 7 and writes nothing

### Requirement: The pilot tool writes only its notes
The system SHALL keep every subcommand of the pilot tool free of any write other than the notes of design D4. It SHALL NOT commit, create or delete a branch or a worktree, merge, push, call `gh`, create, remove or change the finish lock, run a finishing script or the test runner.

#### Scenario: Forbidden commands
- **WHEN** the tool's text is scanned outside comments
- **THEN** it holds no commit, merge, push, worktree removal, branch deletion, `gh` call, finishing-script launch, runner launch or removal of the lock folder

### Requirement: The pilot tool speaks French by default and English on request
The system SHALL print the pilot tool's phrases in French by default and in English with the shared language option, every refusal on the error output prefixed with the tool's name, one exit code per outcome as design D2 to D4 list them.

#### Scenario: English check
- **WHEN** the freeze check runs with the English option while a live lock is held
- **THEN** the phrase is in English and the exit code is 4

### Requirement: The /pilot command presents the status and launches nothing
The system SHALL provide a `/pilot` command that runs the pilot status, presents it in the user's language, flags what needs the user as design D8 lists, and gives the finishing command of a worktree whose note says it is ready, labelled as the user's command. Its header SHALL pre-approve only the status and the freeze check. It SHALL NOT run a finishing script, write a note without the user's yes, commit, merge, push, remove a worktree, write to GitHub, or read a note's file.

#### Scenario: Pre-approval
- **WHEN** the header of the command file is read
- **THEN** it pre-approves only the pilot status and the freeze check

#### Scenario: Checked command file
- **WHEN** the workflow command test runs
- **THEN** the `/pilot` file is among the checked command files and names each forbidden action of this requirement

### Requirement: A tracked preamble gives agents their standing rules and commit rule
The system SHALL keep a tracked agent preamble with the standing rules and the commit rule per agent kind of design D9: implementation agents commit on their own branch after a green run and the freeze wait; framing agents never commit, the orchestrating session committing their work after review; review and search agents never commit. It SHALL NOT let any agent run a finishing script, merge, push or remove a worktree, nor hold an absolute path, a user name or any person, team or project name.

#### Scenario: Content
- **WHEN** the preamble is read
- **THEN** it holds the freeze command of design D9 and one commit rule for each agent kind

#### Scenario: No path
- **WHEN** the preamble is scanned
- **THEN** it holds no absolute path and no home-folder form

### Requirement: The agent preamble forbids piped interpreters and file changes by script
The system SHALL make the tracked agent preamble tell every agent to modify files with the Edit tool only (Write only to create a new file) and to run only the commands its definition and prompt allow, read-only searches included (design D12 of change multi-session-piloting). It SHALL forbid changing a file with a script, `sed -i` or a shell redirection.

#### Scenario: Three rules present
- **WHEN** the preamble test reads the preamble
- **THEN** it finds the rule on piping into `python3`, `grep` or `tail` with the test-runner exception for `tail`, the rule on Edit for every file change with `sed -i` and redirections named as forbidden, and the rule on allowed commands

### Requirement: The agent preamble forbids piping into an interpreter or a filter
The system SHALL make the tracked agent preamble forbid piping a command into `python3`, `grep` or `tail` (design D4 of change deny-rules-review), except a `tail` right after the targeted test runner or `unittest`.

#### Scenario: Piping rule present
- **WHEN** the preamble test reads the preamble
- **THEN** it finds the rule on piping into `python3`, `grep` or `tail`, with the exception for a `tail` right after the targeted test runner or `unittest`

### Requirement: The pilot tool is testable without the real workspace
The system SHALL include a Python suite, found by the runner, that exercises the pilot tool on temporary repositories with linked worktrees, a fake snapshot, a fake sensitive-names list and identifiers file, a fake process listing, an injectable clock and poll interval (design D11). It SHALL NOT read the real workspace, the real common Git folder, the real snapshot or the real sensitive-names list.

#### Scenario: Suite run
- **WHEN** the runner runs the pilot suite
- **THEN** every case runs in a temporary folder and the suite reports its count

### Requirement: The preamble and the framing review list carry the deny-rule guard
The system SHALL make the agent preamble tell an agent whose change touches deny rules to declare its rules through a `--json` list function kept green by the shared guard, and the framing agent's "Done" checklist require that list function and the guard in such a change's tasks (design D4 of change deny-rules-review). Both SHALL forbid a `Write(path)` or `NotebookEdit(path)` rule and an empty permission key.

#### Scenario: Preamble line
- **WHEN** the preamble test reads the preamble
- **THEN** it finds the deny-rule line naming `Write(path)` and `NotebookEdit(path)` as forbidden and `Edit(path)` as the rule for writing

#### Scenario: Framing checklist
- **WHEN** the framing agent's definition is read
- **THEN** its "Done" checklist holds the deny-rule point

### Requirement: The gestures given to the session go through their way only
The system SHALL state, in `docs/pmzilla/orchestration.md` section 17, the six gestures given to the session by R-20261118-03, each with its way (design D1 to D6) and register line, and the gestures that stay with the author, only after the merge of the code that makes each possible. The text SHALL NOT give a gesture to an agent, allow a gesture by a direct command, or lift anything beyond R-20261118-03 and R-20261118-05.

#### Scenario: Gestures listed
- **WHEN** the pilot suite reads section 17 of the orchestration document
- **THEN** it finds the bullet of the given gestures with its register lines and the list of the gestures that stay with the author

#### Scenario: Agents unchanged
- **WHEN** the agent preamble is read after the merge of the text slice
- **THEN** it still says that no agent removes a worktree or runs a finishing script

#### Scenario: Gesture before its code
- **WHEN** the code of a gesture is not merged on `main`
- **THEN** section 17 does not list that gesture as given

### Requirement: Progressive autonomy of a given gesture
The system SHALL apply progressive autonomy to each given gesture (design D8, R-20261118-03, R-20261102-69): ten passes without incident allow a proposal for its next step, at a release framing only; an incident gives it back to the author at once until the next release. The session SHALL NOT propose a step earlier, keep using a gesture after an incident, or change the list outside a release framing except for that return.

#### Scenario: Incident
- **WHEN** a pass of a given gesture ends with a code that design D8 counts as an incident
- **THEN** the session stops using its way, the gesture is listed with the author's gestures, and it stays there until the next release framing

#### Scenario: Ten passes without incident
- **WHEN** a given gesture reaches ten passes without incident
- **THEN** it may be proposed for its next step at the next release framing, and not before

#### Scenario: Key phrases of the rule
- **WHEN** the pilot suite reads the bullet of section 17
- **THEN** it holds `ten passes without incident` and `given back to the author until the next release`

### Requirement: The simulation prints four checks of the causes of the 14/12 failures
The system SHALL make `tools/simulation_geste.py`, once its static check has passed, print after the dry run four check lines in the order `agents`, `revue`, `mot de passe`, `requête`, each `vert`, `rouge` or `sans objet` (design D1 of workflow-gesture-simulation-checks), and exit 1 when one is red. The checks SHALL NOT write outside a temporary folder nor print a password.

#### Scenario: Four lines in a fixed order
- **WHEN** a script built from the template, with no `BR`, `TIP`, `db_rehearsal.sh up` or `REQ_` assignment, is simulated while no `run_all.sh` process and no proof or test-database container runs
- **THEN** the output holds, in this order, `contrôle agents : vert`, `contrôle revue : sans objet (aucune branche déclarée)`, `contrôle mot de passe : sans objet (aucune copie de répétition)`, `contrôle requête : sans objet (aucune requête déclarée)`, then `simulation : verte`, and the exit code is 0

#### Scenario: A red check makes the simulation red
- **WHEN** the dry run is green and exactly two checks are red
- **THEN** the last line is `simulation : rouge (2 contrôle(s) rouge(s))` and the exit code is 1

#### Scenario: Refusal before the run prints no check
- **WHEN** the static check refuses the script with code 3
- **THEN** no `contrôle` line is printed and the exit code is 3

### Requirement: The agents check reads the runs in progress
The system SHALL make the `agents` check red when a process whose command line holds `tests/run_all.sh` runs, or a proof or test-database container runs, or Docker is unreachable, and green otherwise (design D2).

#### Scenario: A run_all of an agent is running
- **WHEN** `pgrep -f` finds a `tests/run_all.sh` process at the time of the simulation
- **THEN** the line is `contrôle agents : rouge (run_all en cours)`

#### Scenario: A proof container is running
- **WHEN** no `run_all.sh` process runs and `docker ps` lists a container named like a proof or the test database
- **THEN** the line is `contrôle agents : rouge (conteneur de preuve ou de dbtest en cours)`

#### Scenario: Docker unreachable
- **WHEN** `docker ps` fails
- **THEN** the line is `contrôle agents : rouge (Docker injoignable)`

### Requirement: The review check reads the masking clearance in the register
The system SHALL, for a body that declares `BR` and `TIP` as literal assignments, read the masking range `main...<TIP>` and, when it holds masking paths, the masking clearance of `<BR>` at `<TIP>` through `tools/clearance_masquage.py`, read-only, and print the line of design D3 for each case.

#### Scenario: Review missing from the register
- **WHEN** the range holds a masking path and the register holds no admitted clearance line for that branch at that tip
- **THEN** the line is `contrôle revue : rouge (clearance non admise : revue d'Argus absente du registre)`

#### Scenario: Review present in the register
- **WHEN** the range holds a masking path and the register admits the clearance for that branch at that tip
- **THEN** the line is `contrôle revue : vert (clearance admise)`

#### Scenario: No masking path
- **WHEN** the range holds no masking path
- **THEN** the line is `contrôle revue : sans objet (aucun chemin de masquage)` and the clearance is not read

#### Scenario: Branch or tip not literal
- **WHEN** the body assigns `TIP` from a command substitution, or assigns only one of `BR` and `TIP`
- **THEN** the line is `contrôle revue : rouge (BR et TIP littéraux attendus)`

### Requirement: The password check reads the call of the rehearsal copy
The system SHALL check, on each logical body line that runs `db_rehearsal.sh up` inside `faire`, that every password variable `tools/db_rehearsal.sh up` requires is assigned in prefix on that line with a non-empty value text, and print the line of design D4; the tool's list of these variables SHALL equal the list `tools/db_rehearsal.sh` requires.

#### Scenario: Password variables missing on the rehearsal copy
- **WHEN** line 12 of the script runs `faire bash "$PIN/tools/db_rehearsal.sh" up` with no prefix assignment
- **THEN** the line is `contrôle mot de passe : rouge (ligne 12 : <first required variable> absente)`

#### Scenario: Every variable passed
- **WHEN** every `db_rehearsal.sh up` line assigns each required variable to `"$MDP_REP"` in prefix
- **THEN** the line is `contrôle mot de passe : vert`

#### Scenario: Empty assignment
- **WHEN** a required variable is assigned `""` in prefix
- **THEN** the check is red and names that variable

### Requirement: The query check plans every declared query on a throwaway server
The system SHALL plan with `EXPLAIN` the literal value of every `REQ_` assignment of the body on an empty throwaway PostgreSQL server that has no published port and no volume and is removed at every exit of the tool, and print the line of design D5. It SHALL NOT reach the real database nor the rehearsal copy.

#### Scenario: Mistyped query
- **WHEN** a `REQ_` query is refused by PostgreSQL with an `ERROR` line
- **THEN** the line is `contrôle requête : rouge (<NOM> : <that ERROR line>)`

#### Scenario: Valid queries
- **WHEN** two `REQ_` queries are planned without error
- **THEN** the line is `contrôle requête : vert (2 requête(s))`

#### Scenario: Query not literal
- **WHEN** a `REQ_` value holds `$` or a backquote
- **THEN** the line is `contrôle requête : rouge (<NOM> non littérale)` and no server is started

#### Scenario: Server unavailable
- **WHEN** Docker is unreachable or the throwaway server is not ready within its limit
- **THEN** the line is `contrôle requête : rouge (serveur jetable indisponible)`

#### Scenario: Throwaway server removed after an interruption
- **WHEN** the tool is interrupted while the throwaway server runs
- **THEN** no container with the tool's label remains
