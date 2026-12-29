# workflow-backlog-check Specification

## Purpose
A read-only morning check that compares the tickets of the work queue, read from an export, with the local `main`, the branches and the worktrees, and prints one line per gap for the morning report. It corrects nothing and blocks nothing. The designs cited here are those of the change `workflow-backlog-morning-check`.

## Requirements

### Requirement: The check reads an export and the local repository only
The system SHALL compare the tickets of an export file with the local `main`, the local branches and the worktrees of the repository, through read-only Git commands without fetch. It SHALL NOT call GitHub, write a file, or change a ticket, a branch or a worktree.

#### Scenario: Launched from a worktree
- **WHEN** the check runs from a worktree of the repository
- **THEN** it gives the same lines as from the workspace

#### Scenario: Read-only
- **WHEN** the check runs with a fake `gh` and a fake Git that record their calls
- **THEN** `gh` is never called and every Git call is one of the read commands of design D2

#### Scenario: Export of another day
- **WHEN** today is 2027-03-10 and the export is dated 2027-03-09
- **THEN** the first line is `backlog : tickets lus le 2027-03-09, export d'un autre jour`, and the comparison is made

Source: author's decision of 2026-12-25 (backlog mechanics, slice 1); tests/backlog_gaps/test_backlog_gaps.py

### Requirement: Work is linked to its ticket by key
The system SHALL link a commit to the tickets whose keys its subject carries, and a branch to its tickets through its own commits or its name (design D2). It SHALL ignore a key below the first number of the ticket repository.

#### Scenario: Register identifier is not a key
- **WHEN** the only commit of a branch has the subject `docs: apply R-20270301-12`
- **THEN** no ticket is linked to that branch by this commit

#### Scenario: Longer number is not the key
- **WHEN** a commit of `main` carries `R-9001` and the ticket `R-900` is `To do`
- **THEN** no gap is given for `R-900`

#### Scenario: Key of the former queue
- **WHEN** the first number is 814 and a commit of `main` carries `R-65`
- **THEN** no line names `R-65`

#### Scenario: Key in the body only
- **WHEN** a commit of `main` carries `R-900` in its body and not in its subject
- **THEN** the commit is not linked to `R-900`

#### Scenario: One branch for two tickets
- **WHEN** a branch has one commit with `(R-900)` and one with `(R-901)`, and both tickets are `Code`
- **THEN** no gap is given for either ticket

#### Scenario: Branch named after its ticket
- **WHEN** the worktree of `feat/r900-export` has no own commit and `R-900` is `Code`
- **THEN** no gap is given for `R-900` nor for the branch

Source: author's decision of 2026-12-25 (backlog mechanics, slice 1); tests/backlog_gaps/test_backlog_gaps.py

### Requirement: Work on main with a ticket left behind is a gap
The system SHALL report an open ticket that has no open branch and whose work is on `main`: everything there with a status before Delivered, or a part there with a status before Review.

#### Scenario: Everything on main
- **WHEN** `R-900` (#50) is `Review`, a commit of `main` carries its key, its change is archived on `main` and no branch is open for it
- **THEN** the output holds `backlog : écart : R-900 (#50) : Review, tout est sur main (<sha>)`

#### Scenario: Pushed by the author outside the script
- **WHEN** the same commit reached `main` by a push made without the push script
- **THEN** the same line is given

#### Scenario: Change still open on main
- **WHEN** `R-900` (#50) is `Code`, commits of `main` carry its key, its change is not archived and no branch is open for it
- **THEN** the output holds `backlog : écart : R-900 (#50) : Code, une partie est sur main (<sha>), aucune branche ouverte`

#### Scenario: Review waiting for the archive
- **WHEN** the same ticket is `Review`
- **THEN** no gap is given for it

#### Scenario: Ticket on main and in a second branch
- **WHEN** `R-900` is `Code`, a first part is on `main` and a second branch carries its key
- **THEN** no gap is given for it

Source: author's decision of 2026-12-25 (backlog mechanics, slice 1); tests/backlog_gaps/test_backlog_gaps.py

### Requirement: A status behind its branch is a gap
The system SHALL report an open ticket in Backlog or To do that has an open branch, and a ticket in Spec whose branch holds a code commit.

#### Scenario: Worktree open on a ticket to do
- **WHEN** `R-900` (#50) is `To do` and a worktree is open on a branch whose commit carries its key
- **THEN** the output holds `backlog : écart : R-900 (#50) : To do, branche ouverte`

#### Scenario: Code written in status Spec
- **WHEN** `R-900` (#50) is `Spec` and its branch holds a commit `test(export): red tests (R-900)`
- **THEN** the output holds `backlog : écart : R-900 (#50) : Spec, la branche porte du code`

#### Scenario: Code with its branch
- **WHEN** `R-900` is `Code` and its branch is open
- **THEN** no gap is given for it

Source: author's decision of 2026-12-25 (backlog mechanics, slice 1); tests/backlog_gaps/test_backlog_gaps.py

### Requirement: A started ticket without work is a gap
The system SHALL report a ticket in Spec, Code or Review that has neither an open branch nor a commit on `main`.

#### Scenario: Code without branch or commit
- **WHEN** `R-900` (#50) is `Code`, no branch is open for it and no commit of `main` carries its key
- **THEN** the output holds `backlog : écart : R-900 (#50) : Code, ni branche ni commit sur main`

Source: author's decision of 2026-12-25 (backlog mechanics, slice 1); tests/backlog_gaps/test_backlog_gaps.py

### Requirement: A closed ticket with work left is a gap
The system SHALL report a closed ticket, delivered or dropped, that still has a branch with own commits carrying its key, or whose latest commit on `main` is a revert.

#### Scenario: Closed with a branch
- **WHEN** `R-900` (#50) is closed and a branch has an own commit that carries its key
- **THEN** the output holds `backlog : écart : R-900 (#50) : fermé, branche encore ouverte`

#### Scenario: Delivery reverted
- **WHEN** `R-900` (#50) is closed and the latest commit of `main` with its key has the subject `Revert "feat(export): add the file (R-900)"`
- **THEN** the output holds `backlog : écart : R-900 (#50) : fermé, son dernier commit sur main est une annulation`

#### Scenario: Reverted then applied again
- **WHEN** after that revert, a commit `feat(export): add the file again (R-900)` reached `main`
- **THEN** no gap is given for it

Source: author's decision of 2026-12-25 (backlog mechanics, slice 1); tests/backlog_gaps/test_backlog_gaps.py

### Requirement: Work without a ticket is listed
The system SHALL list each worktree branch, and each local branch changed in the recent window, that is linked to no key; the code commits of `main` in that window without a key, in one line; and each key of that window that no ticket carries. It SHALL ignore a documentation branch named after a day (`doc/YYYY-MM-DD`).

#### Scenario: Worktree without a ticket
- **WHEN** a worktree is open on `feat/export` and neither its name nor its commits link it to a ticket
- **THEN** the output holds `backlog : écart : branche feat/export : aucun ticket`

#### Scenario: Old branch without a ticket
- **WHEN** today is 2027-03-10, and `test/trial` has no worktree and its last commit is of 2027-01-05
- **THEN** no line names `test/trial`

#### Scenario: Urgent fix without a ticket
- **WHEN** today is 2027-03-10 and two commits `fix(export): ...` without a key reached `main` on 2027-03-09
- **THEN** one line says `main : 2 commit(s) de code sans ticket` with their two short identifiers

#### Scenario: Unknown key
- **WHEN** a commit of `main` of the day before carries `R-999` and no ticket of the export has that key
- **THEN** the output holds `backlog : écart : R-999 : clé absente du tableau (<sha>)`

#### Scenario: Documentation branch of the day
- **WHEN** a worktree is open on `doc/2027-03-10`
- **THEN** no line names it

Source: author's decision of 2026-12-25 (backlog mechanics, slice 1); tests/backlog_gaps/test_backlog_gaps.py

### Requirement: A release changed without a decision is a gap
The system SHALL, given the export of the previous morning, report each open ticket whose release differs from the one it had there, unless the caller names the ticket as moved by a decision. A first release given to a ticket without one SHALL NOT be a gap; a release lost SHALL be one, in Backlog too.

#### Scenario: Release changed without a decision
- **WHEN** `R-900` (#50) is in `Leviathan` in the previous export and in `Golem` in the export of the day
- **THEN** the output holds `backlog : écart : R-900 (#50) : release changée sans décision, Leviathan -> Golem`

#### Scenario: Release changed by a decision
- **WHEN** the same change is read and the check runs with `--moved R-900`
- **THEN** no gap is given for its release

#### Scenario: First release
- **WHEN** `R-900` has no release in the previous export and is in `Golem` in the export of the day
- **THEN** no gap is given for its release

#### Scenario: Release lost on the way back to Backlog
- **WHEN** `R-900` (#50) was in `Golem` and is now in Backlog without a release
- **THEN** the output holds `backlog : écart : R-900 (#50) : release changée sans décision, Golem -> aucune`

#### Scenario: Display number of the release
- **WHEN** the release of `R-900` reads `Leviathan` in the previous export and `02 Leviathan` in the export of the day
- **THEN** no gap is given for its release

#### Scenario: No previous export
- **WHEN** the check runs without a previous export, or the file named does not exist
- **THEN** it prints `backlog : releases non comparées, pas d'export précédent`, makes the other comparisons and exits 0

Source: author's decision of 2026-12-25 (milestones, point 5); tests/backlog_gaps/test_backlog_gaps.py

### Requirement: A malformed ticket is listed
The system SHALL list each open ticket without a status, and each key carried by several open tickets. It SHALL give no other gap for a duplicated key.

#### Scenario: Ticket without a status
- **WHEN** the open ticket #60 has no status in the export
- **THEN** the output holds `backlog : écart : #60 : sans statut`

#### Scenario: Same key on two open tickets
- **WHEN** #50 and #51 are open with the key `R-900`, and a commit of `main` carries it
- **THEN** the only line on `R-900` is `backlog : écart : R-900 : clé portée par 2 tickets ouverts (#50, #51)`

Source: author's decision of 2026-12-25 (backlog mechanics, slice 1); tests/backlog_gaps/test_backlog_gaps.py

### Requirement: A ticket waiting for the author is left alone
The system SHALL give no gap on the status of a ticket that waits for the author, whatever Git shows. It SHALL NOT print the name of that status.

#### Scenario: Waiting with everything on main
- **WHEN** `R-900` waits for the author and all its work is on `main`
- **THEN** no gap is given for it

Source: author's decision of 2026-12-25 (backlog mechanics, slice 1); tests/backlog_gaps/test_backlog_gaps.py

### Requirement: The output gives one line per gap and their number
The system SHALL print the date of the export, one line per gap in the order of design D3, then the number of gaps; and the same content as JSON on request. It SHALL NOT print a title, a body, an author or the subject of a commit.

#### Scenario: Two gaps
- **WHEN** `R-900` and `R-901` each have one gap and the export of the previous morning is given
- **THEN** the output has four lines, `R-900` before `R-901` within a kind, and ends with `backlog : 2 écart(s)`

#### Scenario: No gap
- **WHEN** every ticket agrees with the repository and the export of the previous morning is given
- **THEN** the output has two lines and ends with `backlog : aucun écart`

#### Scenario: Same state twice
- **WHEN** the check runs twice on the same export and the same repository
- **THEN** both outputs are identical

#### Scenario: No title shown
- **WHEN** the title of a ticket and the subject of its commit each hold a sentinel word
- **THEN** the sentinel appears neither in the lines nor in the JSON

Source: author's decision of 2026-12-25 (backlog mechanics, slice 1); tests/backlog_gaps/test_backlog_gaps.py

### Requirement: The check never blocks
The system SHALL exit 0 once the comparison is made, whatever the number of gaps, 2 on a wrong usage or an unusable export (the one of the previous morning included, when its file exists), and 4 when Git cannot be read. No push, run or hook SHALL call it.

#### Scenario: Gaps found
- **WHEN** the check finds three gaps
- **THEN** it exits 0

#### Scenario: Export missing
- **WHEN** the export file does not exist or is not the JSON of the list read
- **THEN** it exits 2 with the usage line and gives no gap

#### Scenario: Git unreadable
- **WHEN** the current folder is in no Git repository
- **THEN** it exits 4 with `backlog : dépôt Git illisible ; aucune comparaison`

Source: author's decision of 2026-12-25 (backlog mechanics, slice 1); tests/backlog_gaps/test_backlog_gaps.py
