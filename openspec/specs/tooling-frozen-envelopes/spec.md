# tooling-frozen-envelopes Specification

## Purpose
Describes the frozen envelopes through which a Claude Code session runs the gestures the author gave it (the image of main's key, the removal of a worktree, the reinstall of a pinned CLI, the start of Colima and the dbtest): each envelope admits a closed list of forms, checks its state before acting, and returns the code of the tool it runs.

## Requirements

### Requirement: The local CI envelope builds the image of main's key only
The system SHALL admit `up` with no argument in the frozen envelope `ci_local.sh`, running the frozen script from the workspace when its `HEAD` is on `main` (design D1, R-20261118-05 (1) and (5), R-20261118-07 G1). It SHALL NOT admit an argument after `up`, build the image of a worktree's key, admit `build`, or pass the frozen script any variable or argument meant to lift its session refusal; the finish-lock refusal (code 7) stays the script's.

#### Scenario: Up on main
- **WHEN** the session calls the envelope with `up` alone and the workspace is on `main`
- **THEN** the frozen copy of the script runs `up` from the workspace and its code is returned as it is

#### Scenario: Up on a worktree refused
- **WHEN** the envelope is called with `up --worktree <folder>` or any other argument after `up`
- **THEN** it exits 96 with `outil figé : argument refusé : up` and nothing is launched

#### Scenario: Workspace off main
- **WHEN** the workspace is on a detached `HEAD` or another branch and the envelope is called with `up`
- **THEN** it exits 95 with `outil figé : up refusé : l'espace de travail n'est pas sur main` and nothing is launched

#### Scenario: Build still refused
- **WHEN** the envelope is called with `build`
- **THEN** it exits 96 with `outil figé : sous-commande refusée : build`

#### Scenario: During a train
- **WHEN** a live finish lock holds another token and the envelope is called with `up` on `main`
- **THEN** the frozen script exits 7 with its own phrase and no image is built

### Requirement: The worktree envelope checks a removal before doing it
The system SHALL admit `remove <branch>` in the frozen envelope `worktree.sh` and run the checks of design D3 in their order, stopping at the first failure with code 95 and its `outil figé : retrait refusé : <raison>` line, or 96 for the branch name (R-20261118-03 (3), R-20261118-05 (4)). It SHALL NOT remove a dirty worktree, remove `main`, or print the branch name.

#### Scenario: Dirty worktree
- **WHEN** the worktree holds an untracked file
- **THEN** the envelope exits 95 with `outil figé : retrait refusé : worktree non propre`, and no tag, patch or deletion is made

#### Scenario: Process in the worktree
- **WHEN** a process has its current folder in the worktree
- **THEN** the envelope exits 95 with `outil figé : retrait refusé : processus actif dans le worktree`

#### Scenario: Train running
- **WHEN** a live finish lock exists
- **THEN** the envelope exits 95 with `outil figé : retrait refusé : fin en cours`

#### Scenario: Main named
- **WHEN** the envelope is called with `remove main`
- **THEN** it exits 96 with `outil figé : argument refusé : branche`

### Requirement: The worktree envelope keeps a verified patch and an archive tag before deleting
The system SHALL, for `remove`, write outside the repository a patch from the merge base with `main` and verify it by its patch identifier when the tip is not in `main`, then set the local tag `archive/<branch>` on the exact tip (R-20261101-100, R-20261118-05 (4)). It SHALL run `git worktree remove` without `--force`, and `git branch -D` only after re-reading that the tag resolves to the tip. It SHALL NOT use `--force`, push anything or delete a remote branch.

#### Scenario: Merged branch removed
- **WHEN** the session removes a clean worktree whose branch tip is in `main`
- **THEN** the tag `archive/<branch>` points to the tip, the worktree and the local branch are gone, and the line is `outil figé : retrait fait (étiquette archive posée, branche déjà dans main)`

#### Scenario: Unmerged branch removed
- **WHEN** the session removes a clean worktree whose tip is not in `main`
- **THEN** a patch file is written and verified, the tag is set, the branch is deleted, and the line is `outil figé : retrait fait (étiquette archive posée, patch vérifié)`

#### Scenario: Patch not verified
- **WHEN** the written patch is missing, empty or has another patch identifier
- **THEN** the envelope exits 95 with `outil figé : retrait refusé : patch non vérifié` and deletes nothing

#### Scenario: Tag on another commit
- **WHEN** `archive/<branch>` already exists on another commit
- **THEN** the envelope exits 95 with `outil figé : retrait refusé : étiquette archive sur un autre sommet` and removes nothing

#### Scenario: Nothing pushed
- **WHEN** a removal succeeds
- **THEN** no remote reference and no remote tag has changed

### Requirement: The gestures envelope reinstalls a pinned CLI only at the pinned version of main
The system SHALL provide a frozen envelope `gestes.sh` whose `cli <name>` reinstalls globally a CLI of its closed list at the version read from `ci/Dockerfile` at the local `main`, then checks the installed version (design D4, R-20261118-03 (4), R-20261118-05 (3)). It SHALL NOT take a version from an argument or the working tree, install a CLI outside the list, install in a project folder, or install during a train.

#### Scenario: Pinned version
- **WHEN** `main` pins a CLI of the list at a version and the session calls `cli <name>`
- **THEN** the global install targets exactly that version, and the line is `outil figé : CLI réinstallée à la version de l'épinglage`

#### Scenario: Working tree ahead of main
- **WHEN** the working tree's `ci/Dockerfile` pins another version than `main`
- **THEN** the version installed is the one of `main`

#### Scenario: Version given as argument or unknown name
- **WHEN** the envelope is called with `cli <name> <version>` or with a name outside the list
- **THEN** it exits 96 with `outil figé : argument refusé : cli` and installs nothing

#### Scenario: Version absent from the pin
- **WHEN** `ci/Dockerfile` of `main` pins no version for the name
- **THEN** it exits 95 with `outil figé : version introuvable dans l'épinglage : rien n'est installé`

#### Scenario: Installed version differs
- **WHEN** the CLI reports another version after the install
- **THEN** it exits 95 with `outil figé : version installée différente de l'épinglage`

#### Scenario: During a train
- **WHEN** a live finish lock exists
- **THEN** it exits 95 with `outil figé : installation refusée : fin en cours` and installs nothing

### Requirement: The gestures envelope starts a stopped Colima without configuration
The system SHALL admit `colima-start` with no argument in `gestes.sh`, running bare `colima start` only when Colima does not answer and returning its code (design D5, R-20261118-03 (5)). It SHALL NOT admit an argument, nor run `colima stop`, `colima delete` or any option of `colima start`.

#### Scenario: Colima stopped
- **WHEN** Colima does not answer and the session calls `colima-start`
- **THEN** `colima start` runs with no argument and its code is returned

#### Scenario: Colima running
- **WHEN** Colima answers
- **THEN** nothing is launched and the envelope exits 0 with `outil figé : colima déjà démarré : rien n'est lancé`

#### Scenario: Option refused
- **WHEN** the envelope is called with `colima-start --cpu 4`
- **THEN** it exits 96 with `outil figé : argument refusé : colima-start` and nothing is launched

### Requirement: The gestures envelope runs the dbtest after the port guard is merged
The system SHALL admit, from slice C3 and only after the merge of `fix/garde-port-url`, `dbtest [--e2e] [--worktree <folder>]` in `gestes.sh`, running `tools/dbtest.sh` and its throwaway database guard in the closed environment of the envelopes, and returning their codes as they are (design D6, R-20261118-03). It SHALL NOT admit another argument nor reach the real database or the rehearsal copy.

#### Scenario: Guard refuses the real port
- **WHEN** the throwaway database settings name the real database's port
- **THEN** the guard refuses before any connection and the envelope returns its code

#### Scenario: During a train
- **WHEN** a live finish lock exists and the session calls `dbtest`
- **THEN** the dbtest's refusal code 3 is returned and no database is started

#### Scenario: Other argument
- **WHEN** the envelope is called with `dbtest --port 1`
- **THEN** it exits 96 with `outil figé : argument refusé : dbtest`

### Requirement: The dbtest envelope runs only files identical to main
The system SHALL run `tools/dbtest.sh`, and `tools/e2e_steps.sh` with `--e2e`, only if each is identical to the file of `main` read through git, one check being shared by both files, and SHALL otherwise exit 95 with nothing launched (design D6, R-20261119-03). It SHALL NOT run a file that differs from `main`, is absent from it or cannot be read through git, nor compare `tools/e2e_steps.sh` without `--e2e`.

#### Scenario: Identical to main
- **WHEN** `tools/dbtest.sh` is identical to the file of `main`
- **THEN** the envelope launches it and returns its code

#### Scenario: dbtest.sh modified
- **WHEN** `tools/dbtest.sh` of the workspace or of the worktree differs from the file of `main`, or is absent from `main`, or cannot be read through git
- **THEN** the envelope exits 95 with `outil figé : dbtest refusé : tools/dbtest.sh n'est pas identique à main` and launches nothing

#### Scenario: e2e_steps.sh modified
- **WHEN** `tools/e2e_steps.sh` differs from the file of `main` and the call carries `--e2e`
- **THEN** the envelope exits 95 with `outil figé : dbtest refusé : tools/e2e_steps.sh n'est pas identique à main` and launches nothing

#### Scenario: e2e_steps.sh modified without --e2e
- **WHEN** `tools/e2e_steps.sh` differs from the file of `main` and the call has no `--e2e`
- **THEN** the envelope does not compare it and launches the dbtest
