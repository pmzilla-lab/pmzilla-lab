# tooling-merge-judge Specification

## Purpose

Before each push of code to `main`, the system computes the floor of the selection of a range, adds the judge's ranked suites within a time budget, records per exact tree the selection, its launched or completed verdict and the review of Argus, and keeps these records in the form the push envelope reads.

## Requirements

### Requirement: The floor of the selection is computed by one service function

The system SHALL compute the floor of a range of the target repository, product or workshop, as the union of the selector's suites, the OpenSpec readers when a path is under `openspec/`, the masking suites when a masking path is touched and the always-selected guards, SHALL mark it complete when the selector requires the complete run, SHALL accept a selector and masking check of another folder only in shadow mode, and SHALL print it as JSON.

#### Scenario: Ordinary product range
- **WHEN** a range touches one product file named by one suite
- **THEN** the floor holds that suite and the always-selected guards

#### Scenario: Complete run required
- **WHEN** the selector requires the complete run for a path of the range
- **THEN** the floor is marked complete

#### Scenario: Other tools folder in active mode
- **WHEN** the floor or the combination is asked in active mode with a tools folder other than the target repository's
- **THEN** the request exits with code 2 and nothing is written

#### Scenario: Workshop range
- **WHEN** the checks run with the workshop repository as target
- **THEN** the floor is computed in that repository and its records are written in the workshop's data folder, never in the product's

### Requirement: The judge only adds suites, in a fixed format

The system SHALL read the judge's answer as one JSON object holding the format, the tree and a list of additions, each with a suite, a rank and a reason, SHALL ignore an addition already in the floor, and SHALL never remove a suite of the floor.

#### Scenario: Two additions
- **WHEN** the judge adds two known suites with ranks 1 and 2
- **THEN** the selection is the floor plus those two suites

#### Scenario: Answer trying to remove a suite
- **WHEN** the answer holds a key other than the format, the tree and the additions
- **THEN** the answer is unreadable and the selection is complete

### Requirement: The selection is closed by default

The system SHALL select the complete suite, with the reason `juge illisible : <cause>`, when the judge does not answer, the answer does not parse, names another tree, names an unknown suite or repeats a rank.

#### Scenario: Unknown suite
- **WHEN** the judge adds a suite that the runner does not know
- **THEN** the selection record is complete and names the cause

#### Scenario: No answer
- **WHEN** the judge is unavailable
- **THEN** the selection record is complete

### Requirement: A time budget cuts the last-ranked additions, never the floor

The system SHALL estimate the duration of the selection from the measured median of each suite, counting a suite without median at the per-suite timeout, SHALL cut additions from the highest rank number until the estimate fits the configurable budget, SHALL never cut the floor, and SHALL mark the selection complete when the floor alone exceeds the budget.

#### Scenario: Over the budget with additions
- **WHEN** the floor fits but the floor with three additions does not
- **THEN** additions are cut from the highest rank until it fits and the cut suites are recorded

#### Scenario: Floor over the budget
- **WHEN** the floor alone exceeds the budget
- **THEN** the selection is complete with the reason `plancher au-delà du budget`

### Requirement: Each selection leaves a record and a trace per tree

The system SHALL write one selection record per tree, holding the mode, the verdict, the floor, the additions, the cuts, the suites and the reason, and one trace per tree holding the paths, the reasons of the additions, the estimate, the duration of the passage from the opening to the last verdict, the arrival time of each verdict and the tokens consumed when known, with no secret and no real data.

#### Scenario: Selection written
- **WHEN** a selection is combined for a tree
- **THEN** its record and its trace exist under the data folder, named by the tree

### Requirement: The judge runs in shadow only until 08/01

The system SHALL, before the switchover, write the shadow selection of each first-parent commit merged on `main` with the verdict `non-lancee`, running no suite, requesting no review of Argus and changing no gate of the train, and SHALL, from the switchover until 08/01, keep the judge in shadow mode, the suites of the selection record being the floor alone and the judge's additions and cuts being recorded without gating any push.

#### Scenario: Commit merged by a train
- **WHEN** a train merges a commit while the checks are in shadow
- **THEN** a shadow record exists for that commit's tree, no suite runs, and the train's gate is the same as without the judge

#### Scenario: Judge after the switchover and before 08/01
- **WHEN** the switchover has passed and the date is before 08/01
- **THEN** the selection record is in mode `ombre`, its suites are the floor alone, the judge's additions are recorded and none of them is run

#### Scenario: Judge's additions in shadow before a push
- **WHEN** the judge adds two suites to the floor of a tree before 08/01
- **THEN** the green read for the push of that tree depends on the floor's run only

### Requirement: A launched selection is green only on the runner's total line

The system SHALL run exactly the record's suites, the floor alone in shadow mode, SHALL refuse with code 4, the record unchanged, a complete selection or an absent or rejected judge verdict, SHALL write `vert` only when the runner's total line after its start marker reports every suite passed or, for the portable suites left to the local CI, the exact tree's index proof covers them, `rouge` otherwise, never on the exit code alone, and SHALL keep a launched verdict final.

#### Scenario: Exit code zero without the total line
- **WHEN** the runner exits with code 0 but prints no total line
- **THEN** the verdict is `rouge`

#### Scenario: Session split proved by the index proof
- **WHEN** in a session the runner runs the Mac suites of the selection green, prints the green total line and exits with code 10, an index proof of the exact tree covers the portable suites of the selection, and the working tree is unchanged since the opening
- **THEN** the verdict is `vert`

#### Scenario: Session split without the index proof
- **WHEN** the runner exits with code 10 and no single index-proof line of the exact tree covers the portable suites of the selection
- **THEN** the verdict is `rouge`

#### Scenario: Red Mac suite in a session split
- **WHEN** a Mac suite of the selection fails and an index proof of the exact tree covers its portable suites
- **THEN** the verdict is `rouge`

#### Scenario: Session split with the working tree changed
- **WHEN** the runner exits with code 10, the index proof covers the portable suites, and a file of the working tree changed during the run
- **THEN** the verdict is `rouge`

#### Scenario: Selection without a Mac suite
- **WHEN** a selection names no Mac suite, the runner exits with code 10 without a total line, and an index proof of the exact tree covers all its suites
- **THEN** the verdict is `vert`

#### Scenario: Complete selection
- **WHEN** the selection record is complete and its launch is requested
- **THEN** the launch exits with code 4 with `sélection complète : completer après la preuve complète`, no suite is run and the record is unchanged

#### Scenario: Floor launched in shadow mode
- **WHEN** a shadow selection record holds the floor and two additions and is launched
- **THEN** only the suites of the floor are run and the verdict is `vert` only on the runner's total line

#### Scenario: Judge's verdict rejected
- **WHEN** the selection record holds the verdict `rejete` and the launch is requested
- **THEN** the launch exits with code 4 with `sélection : verdict du juge absent ou rejeté` and the record stays `rejete`

#### Scenario: Combination replayed after a red
- **WHEN** a selection was launched red and the combination is replayed
- **THEN** the combination exits with code 4 and the verdict stays `rouge`

### Requirement: The checks of a tree open with a start time and a fingerprint of the working tree

The system SHALL open the checks of a tree by recording the start time, the range, the "without code" result and a fingerprint of the working tree, ignored files included except the listed caches, bytecode folders not being one, SHALL write the bytecode of the tracked Python files before that fingerprint, SHALL count the budget, ten minutes by default, from that opening, and SHALL treat each opening as one passage, a second round of Argus opening a new one.

#### Scenario: Opening
- **WHEN** the checks of a range are opened
- **THEN** an opening record exists for the tree of the tip with its start time and fingerprint

#### Scenario: Suite run under an isolated interpreter
- **WHEN** after the opening of a clean tree a suite imports a module of the repository under `python3 -I` and passes
- **THEN** the fingerprint is unchanged and the launch is green

#### Scenario: Bytecode written after the opening
- **WHEN** a bytecode file is written in the working tree after the opening, outside the launch
- **THEN** the fingerprint differs and the judge's verdict is rejected

#### Scenario: Second round of Argus
- **WHEN** the first review is red and a corrected tree is pushed for checks
- **THEN** a new opening is recorded for the new tree and its budget runs from that opening

### Requirement: Each tree opens once, on a clean tree, with a required data folder

The system SHALL require the data folder variable in every sub-command, SHALL compute the base of the range as the merge base with the local `main`, SHALL open each tree once without rewriting its opening, and SHALL refuse a working tree that differs from `HEAD` on a tracked file.

#### Scenario: Second opening of the same tree
- **WHEN** a tree already opened is opened again
- **THEN** the opening exits with code 4 and its start time and fingerprint are unchanged

#### Scenario: Data folder absent
- **WHEN** the data folder variable is not set
- **THEN** the sub-command exits with code 4 and writes nothing

#### Scenario: Dirty tracked file
- **WHEN** a tracked file differs from `HEAD` at the opening
- **THEN** the opening exits with code 4

### Requirement: A verdict absent at the end of the budget refuses the push

The system SHALL take as the arrival of a verdict the later of the modification and change times of its file, bounded by the present time, SHALL record as `absent` a verdict of the judge or of Argus that has not arrived when the budget ends, and SHALL never let an absent verdict count as green.

#### Scenario: Judge too late
- **WHEN** the judge's answer arrives after the end of the budget
- **THEN** the selection record holds the verdict `absent`, the line `verdict absent au terme du budget : juge` is printed and the push envelope refuses that tree

#### Scenario: Backdated answer
- **WHEN** the judge's answer file is written after the budget and its modification time is set back before the end of the budget
- **THEN** the verdict is `absent`

#### Scenario: Argus too late
- **WHEN** the range holds code and the review of Argus has not arrived at the end of the budget
- **THEN** the review record holds `absent`

### Requirement: The judge's verdict is rejected when the working tree changed during the call

The system SHALL compare the fingerprint of the working tree at the opening with the fingerprint when the judge's answer is combined, and SHALL reject the judge's verdict, with the line `juge : modification hors du fichier de verdict`, when any file of the working tree was changed, added or removed.

#### Scenario: A file written during the call
- **WHEN** a file of the working tree is modified between the opening and the combination
- **THEN** the selection record holds the verdict `rejete` and the combination exits with code 3

#### Scenario: An ignored file written during the call
- **WHEN** a file of an ignored path other than the listed caches is written between the opening and the combination
- **THEN** the selection record holds the verdict `rejete`

#### Scenario: Unchanged working tree
- **WHEN** only the verdict file, outside the repository, was written
- **THEN** the judge's answer is combined

### Requirement: The review of Argus is recorded per tree, two rounds at most

The system SHALL request the review of Argus for bugs, flaws, dead code and weakened guards, SHALL record it per tree and round as green or red with its findings, any red blocking the push of that tree and any green or red being final, SHALL refuse a third round of the branch with code 5 and the line `revue d'Argus : deux tours épuisés`, and SHALL record `sans-objet` for a range without code, never accepted for a range that holds code.

#### Scenario: Red review
- **WHEN** Argus answers red with one finding of a weakened guard
- **THEN** the review record of the tree is red with that finding and the push of that tree is refused

#### Scenario: Red review for dead code
- **WHEN** Argus answers red with one finding of dead code only
- **THEN** the review record of the tree is red and the push of that tree is refused like any other red

#### Scenario: Finding of an unknown nature
- **WHEN** the answer holds a finding whose nature is not bug, flaw, dead code or weakened guard
- **THEN** the review record holds `absent`

#### Scenario: Third round
- **WHEN** two reviews are recorded for trees of the branch and a third is requested
- **THEN** the request exits with code 5 and no review is recorded

#### Scenario: Range without code
- **WHEN** the range touches only paths of the closed "without code" list
- **THEN** no review is requested and the record holds `sans-objet`

#### Scenario: Red review replayed
- **WHEN** a red review is recorded for a tree and the review is requested again for that tree
- **THEN** the request exits with code 4 and the record stays red

#### Scenario: Without-code verdict on a range with code
- **WHEN** a tree recorded `sans-objet` has a range, recomputed from the merge base, that holds code
- **THEN** the review exits with code 4 with `plage avec code : revue requise, rouvrir après rebase`

### Requirement: The rounds of Argus are counted per branch

The system SHALL count the rounds of Argus per branch name in a register outside the repository, which an amend or a rebase does not reset and which never expires, SHALL count the entries written by hand, and SHALL not count an absent verdict as a round.

#### Scenario: Rounds after an amend
- **WHEN** two reviews are recorded for the branch, then the branch is amended and a review of the new tree is requested
- **THEN** the request exits with code 5

#### Scenario: Absent verdict
- **WHEN** one review is green and one is recorded absent for the branch
- **THEN** a further review is admitted as the second round

### Requirement: The checks never call a billed API

The system SHALL obtain the verdicts of the judge and of Argus only from the answer files written by the agents of Janus's session, SHALL hold no API key, no SDK import and no network call in the launcher, and SHALL record a verdict that does not arrive within the passage as `absent`, never replaced by another call.

#### Scenario: Source of the launcher
- **WHEN** the source of the launcher and of the "without code" function is read
- **THEN** it holds no API key, no SDK import and no network import

#### Scenario: Quota reached
- **WHEN** the judge's answer file does not appear before the end of the passage
- **THEN** the selection record holds `absent` and no other call is made

### Requirement: "Without code" is a closed list read by one service function

The system SHALL classify a range as without code only when every path matches a line of the closed list read at the local `main`, SHALL count any other path, tests included, and any unknown path as code, SHALL count every path as code when the list cannot be read, and SHALL print the result as JSON.

#### Scenario: Test file in a documentation range
- **WHEN** a range touches a documentation file and a test file
- **THEN** the range holds code and the test file is listed among the code paths

#### Scenario: List widened by the branch
- **WHEN** the branch adds a prefix to the list and touches a path under that prefix only
- **THEN** the range holds code, because the list is read at the local `main`

#### Scenario: Unreadable list
- **WHEN** the list cannot be read
- **THEN** the listing exits with code 4 and its callers treat every path as code

### Requirement: A complete selection is recorded from the complete proof of its exact tree, without running anything

The system SHALL provide a form of the launcher that runs nothing and records a complete, not launched selection `vert` only when the complete proof of its exact tree (three container phases and the Mac pass) is recorded green and the working tree is that of the opening, `rouge` when the last container pass of that tree is red, and otherwise exits with code 4 writing nothing.

#### Scenario: Complete selection proved green
- **WHEN** a complete selection of a tree is not launched, the container proof of that tree holds the phases portable, base and e2e, the Mac pass of that tree is recorded, and the working tree is unchanged since the opening
- **THEN** the form exits with code 0, the record holds `vert`, `complete` stays true and `suites` lists the suites known at the tip

#### Scenario: Complete selection with a red pass
- **WHEN** the last container pass of the tree is recorded red, even if an older green proof line of that tree exists
- **THEN** the form exits with code 1 and the record holds `rouge`

#### Scenario: Proof of another tree
- **WHEN** the only green complete proof recorded is that of another tree
- **THEN** the form exits with code 4 with `preuve complète absente pour cet arbre` and the record is unchanged

#### Scenario: Proof without the Mac pass
- **WHEN** the container proof of the tree is green and no Mac pass is recorded for that tree
- **THEN** the form exits with code 4 and the record is unchanged

#### Scenario: Working tree changed since the opening
- **WHEN** a file of the working tree was changed after the opening
- **THEN** the form exits with code 4 with `arbre de travail changé depuis l'ouverture : rien écrit` and the record is unchanged

#### Scenario: Selection not complete
- **WHEN** the selection record of the tree is not complete
- **THEN** the form exits with code 4 with `rien à compléter : pas de sélection complète non lancée`

### Requirement: A recorded complete selection lists its suites and stays final

The system SHALL write in a complete selection recorded by that form the list of the suites known at its tip, SHALL keep its verdict final, and SHALL keep the record in the form that the push envelope reads.

#### Scenario: Verdict already recorded
- **WHEN** the complete selection of the tree already holds `vert` or `rouge` and the form is requested again
- **THEN** the form exits with code 4 and the verdict is unchanged

#### Scenario: Record read by the push envelope
- **WHEN** the form has recorded `vert` for a tree
- **THEN** the record check of the push envelope accepts that record as a green selection whose suites are listed

#### Scenario: Nothing is run
- **WHEN** the source of the form is read
- **THEN** it starts no runner and no container and imports no network module
