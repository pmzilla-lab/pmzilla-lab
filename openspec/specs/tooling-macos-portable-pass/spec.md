# tooling-macos-portable-pass Specification

## Purpose

A nightly pass, run by launchd outside any session, that replays the portable suites of the test launcher on the Mac in a throwaway tree when `main` has moved since the last green pass, relaunches red suites once, records one result line per launch, and blocks nothing: the session reads the result and acts only on a confirmed red.

## Requirements

### Requirement: The portable pass of the Mac runs only outside a session
The system SHALL run the portable pass of the Mac (`tools/portables_mac.sh`) only outside a Claude Code session, launched by the author's launchd job or by the author in his Terminal. It SHALL NOT run when the session marker variable is present: it exits 3 with the phrase of design "Exit codes, messages and labels" and writes nothing.

#### Scenario: Launched in a session
- **WHEN** the script starts with the session marker variable present
- **THEN** it prints `portables_mac : session Claude Code, lancement refusé`, exits 3 and writes no file

### Requirement: The job refuses its test variables under launchd
When it runs under launchd (`XPC_SERVICE_NAME` equal to the job's label), the system SHALL refuse a launch where a test variable of design D11 is present: exit 6, nothing written. It SHALL NOT let a test variable replace the train detector, the morning guard, the launcher, the interval or the ceiling of a launch started by launchd.

#### Scenario: Fake detector left in the job's environment
- **WHEN** launchd starts the job with `PORTABLES_MAC_LECTEUR` set
- **THEN** the script prints `portables_mac : variable de test posée sous launchd, lancement refusé`, exits 6 and writes no file

### Requirement: The job holds a lock of its own with a stale rule
The system SHALL hold a lock of the job in its folder while a launch runs, and SHALL refuse a second launch while that lock is held by a live process (exit 5, nothing written). It SHALL treat the lock as stale when its process is dead or it has no readable pid for more than ten seconds, remove it and go on; it SHALL NOT refuse a launch on a stale lock.

#### Scenario: Two launches
- **WHEN** the script starts while a live launch holds the job's lock
- **THEN** it prints `portables_mac : une autre passe est en cours` and exits 5

#### Scenario: Lock left by a restart of the Mac
- **WHEN** the job's lock holds the pid of a dead process
- **THEN** the script prints `portables_mac : verrou de la passe périmé, retiré` and goes on

### Requirement: The pass runs only when main moved since the last green pass
The system SHALL start a pass only when the commit of the local `main` differs from the `sommet` of the last line of verdict `vert` of the result file; no other verdict counts as green. When they are equal it SHALL append one line of verdict `inchangé`, print the skip line and exit 0. It SHALL NOT run the suites again on a commit already passed green.

#### Scenario: Main unchanged
- **WHEN** the local `main` equals the `sommet` of the last `vert` line
- **THEN** the script prints `portables_mac : main inchangé depuis la dernière passe verte : rien à faire`, appends an `inchangé` line with no suite and exits 0

#### Scenario: A red pass on the same commit
- **WHEN** the lines for the current `main` have verdicts `rouge non reproduit` or `rouge confirmé` and none is `vert`
- **THEN** the script runs a pass

### Requirement: The pass reads the train detector as it really freezes
The system SHALL detect a train by the existing reader `tools/finish_lock.py refuse --protected` on the workspace's Git common folder and root, run from the workspace with the real lab folders, without a finish lock token or a maximum age of the lock. It SHALL count exit 4, any other non-zero exit and a workspace head on a work branch as a train. It SHALL NOT name or read the lock folder itself, nor change the reader.

#### Scenario: Workspace on a work branch
- **WHEN** the reader exits 0 while the workspace's head is a work branch
- **THEN** the script counts a train in progress and waits

#### Scenario: Stale finish lock
- **WHEN** the reader exits 0 on a stale lock and the workspace is on `main`
- **THEN** the script counts no train

### Requirement: The pass waits before it starts while a train or the morning guard runs
The system SHALL wait before preparing a pass, asking again every five minutes, while the train detector counts a train or `tools/morning_state.sh runner`, run with the real data folder, exits other than 0, and SHALL print the matching waiting line once per waiting period. It SHALL NOT start a pass while either says busy.

#### Scenario: A train holds the lock at 04:30
- **WHEN** the reader exits 4 at 04:30, then 0 an hour later
- **THEN** the script prints `portables_mac : attente : train en cours` once, prepares nothing during the hour, then starts the pass

#### Scenario: The watch runs
- **WHEN** `tools/morning_state.sh runner` exits 1
- **THEN** the script prints `portables_mac : attente : veille ou sauvegarde du matin en cours` once and starts nothing until it exits 0

### Requirement: The pass never runs beside a train
During the preparation and the pass, the system SHALL read the train detector every five minutes, each step and the launcher in their own process group; on a train it SHALL stop the step or TERM that group, remove the tree, write no line, wait, then restart from the beginning, once per launch; at a second interruption, an `impossible` line, step `train`. It SHALL NOT let a step or the launcher run while the detector counts a train.

#### Scenario: A train starts during the pass
- **WHEN** the reader turns to 4 during the first run
- **THEN** the launcher receives TERM, no `vert` line is written, the tree is removed, and the pass restarts after the reader exits 0

#### Scenario: Two trains in one launch
- **WHEN** a train interrupts the restarted pass too
- **THEN** the script appends a line of verdict `impossible` with step `train`

### Requirement: The wait is capped
The system SHALL end the waiting of a launch six hours after the launch, the default maximum age of the finish lock, by appending a line of verdict `impossible`, step `attente`, and exiting 0. It SHALL NOT wait beyond that ceiling, whatever the detector or the morning guard answers.

#### Scenario: A detector that never answers free
- **WHEN** the reader exits 2 at every reading for six hours
- **THEN** the script appends an `impossible` line with step `attente` and exits 0

### Requirement: The pass runs in a throwaway tree with lab folders of its own
The system SHALL run each pass in a throwaway tree of the job's folder (an archive of the local `main`, a one-commit repository, an offline `npm ci --ignore-scripts` for `mothra`), with the five lab variables of design D3 inside the job's folder, and SHALL remove the tree after the pass or an interruption. It SHALL NOT write the references, the workspace's Git common folder, the lab's data, worktrees, run or context folders.

#### Scenario: Real places untouched
- **WHEN** a pass ends, green or red
- **THEN** the four places of the throwaway trial, the run tree and the context folder hold the same entries as before it, and the throwaway tree no longer exists

### Requirement: A failed step gives an impossible line
The system SHALL append a line of verdict `impossible`, with its step and no suite counted, when the archive, the one-commit repository or the offline `npm ci` fails, in each case of step `lanceur` of design D6, or under the two previous requirements. It SHALL NOT run suites after a failed preparation step, nor give `vert` to a first run that exits 0 with no suite run.

#### Scenario: Offline npm ci fails
- **WHEN** the offline `npm ci` fails
- **THEN** the script runs no suite, appends an `impossible` line with step `npm` and prints `portables_mac : passe impossible : npm`

#### Scenario: First run exits 1 with no readable red name
- **WHEN** the first run exits 1 and the verdict column of its lines in the job's durations file names no red suite
- **THEN** the script makes no relaunch, appends an `impossible` line with step `lanceur` and prints `portables_mac : passe impossible : lanceur (code 1)`

#### Scenario: Relaunch exits 1 with no name red twice
- **WHEN** the relaunch exits 1 and no red name of the first run is red again in the lines of the relaunch in the job's durations file
- **THEN** the verdict is not `rouge non reproduit`: the script appends an `impossible` line with step `lanceur` and prints `portables_mac : passe impossible : lanceur (code 1)`

#### Scenario: Relaunch with no durations line
- **WHEN** the relaunch exits 0 or 1 and the job's durations file holds no line for it
- **THEN** no name is counted, the script appends an `impossible` line with step `lanceur` and prints `portables_mac : passe impossible : lanceur (code <c>)`, `<c>` being the relaunch's exit

#### Scenario: First run exits 0 with no suite run
- **WHEN** the first run exits 0 and the job's durations file holds for it no line other than `preparation`
- **THEN** the script appends an `impossible` line with step `lanceur` and 0 in `suites`, never a `vert` line, and prints `portables_mac : passe impossible : lanceur (code 0)`

### Requirement: The pass runs the launcher's portable set under a closed environment
The system SHALL run `bash tests/run_all.sh --portable` in the throwaway tree with `RUN_ALL_SUITE_TIMEOUT=1800`, under the closed environment of design D3. It SHALL NOT hold or pass a list of suites of its own, and SHALL NOT pass the session marker, a finish lock token, a maximum age of the lock, a base variable, a test variable of the job or a secret, nor read the Keychain.

#### Scenario: Environment of the launcher
- **WHEN** a fake launcher records its arguments and environment
- **THEN** it receives `--portable`, `RUN_ALL_SUITE_TIMEOUT=1800`, the five lab variables inside the job's folder, and none of the excluded variables

### Requirement: Suites slow on the Mac are named apart, not counted red
The system SHALL name in the column `lentes` every suite whose line of the first run in the job's durations file has a duration over 900 s, ignoring the lines of the relaunch. It SHALL NOT count such a suite red when it passes.

#### Scenario: A suite of 1000 s
- **WHEN** a suite passes in 1000 s at the first run
- **THEN** it is named in `lentes`, the verdict stays `vert` if no suite is red, and the pass line counts one slow suite

### Requirement: Red suites are relaunched once
When the first run exits 1, the system SHALL relaunch once by `bash tests/run_all.sh <names>` the red suites of the job's durations file, each by its failed tests when the launcher named them, by its suite name otherwise (design D3 of change test-runner-rerun-failed-only), and set the verdict per suite by design D5 of change portable-suites-macos-nightly. It SHALL NOT relaunch twice, nor relaunch a green suite or a test green at the first run.

#### Scenario: Only the failed test is relaunched
- **WHEN** the Python suite `a` is red at the first run and the first run's output holds `run_all : tests en échec : a : test_m.C.t2`
- **THEN** the fake launcher of the relaunch receives the single argument `a--test_m--C--t2`

#### Scenario: Red not reproduced
- **WHEN** the suite `a` is red at the first run and its relaunched test passes
- **THEN** the verdict is `rouge non reproduit` and `a` is named in `rouges_non_reproduites`

#### Scenario: Red confirmed
- **WHEN** the suite `a` is red at the first run and its relaunched test fails again
- **THEN** the verdict is `rouge confirmé` and `a` is named in `rouges_confirmees`

#### Scenario: Shell suite relaunched whole
- **WHEN** the shell suite `s` is red at the first run
- **THEN** the fake launcher of the relaunch receives `s`

### Requirement: Each launch that ends appends one result line without output or path
The system SHALL append, for each launch that ends, one line of the ten columns of design D6 to the job's result file (mode 600, header once). The line SHALL NOT hold an output of a suite, a path or an environment value. A line that cannot be written gives exit 4; a launch refused with exit 2, 3, 5 or 6 SHALL NOT write a line.

#### Scenario: Green pass
- **WHEN** a pass of 118 suites ends green
- **THEN** one line is appended with verdict `vert`, 118 in `suites`, the archived commit in `sommet`, an empty `etape` and three empty name columns, and the script exits 0

### Requirement: The launchd template follows the other templates and is installed by the author
The system SHALL provide `tools/com.pmzilla.portables-mac.plist` with the tokens `__HOME__` and `__LAB__`, one `StartCalendarInterval` at 04:30, and `EnvironmentVariables` holding only a `PATH` that gives the fnm Node folder, `uv` and `npm`. It SHALL NOT carry a path of the account in clear, `RunAtLoad`, `KeepAlive`, `StartInterval`, nor an excluded variable of design D9. No session SHALL install or load it.

#### Scenario: Template read
- **WHEN** the suite parses the template
- **THEN** it finds the two tokens, one calendar entry at 04:30, `PATH` alone in the environment covering Node, `uv` and `npm`, and none of the excluded keys

### Requirement: A red of the Mac blocks no train
The system SHALL keep the result of the pass outside every decision of the trains: no train, automatic pass, registration or proof SHALL read the result file, and a red of the Mac SHALL NOT move a suite to `tests/suites_mac.txt`.

#### Scenario: Confirmed red at night
- **WHEN** the last pass is `rouge confirmé` and a branch is registered
- **THEN** the automatic pass treats the branch as it would without the job

### Requirement: The session reads the result and acts on a confirmed red
The session SHALL read the result file at each daily point and window, and SHALL signal first a last line `rouge confirmé` or `impossible`, a last line older than 48 hours, or one suite `rouge non reproduit` in the last two passes that ran (unstable). A confirmed red SHALL open a `fix/` branch the same day, from an Opus diagnosis; one touching a frozen envelope, a guard or a `sensible` tool SHALL go to the author before any fix. Untested until implemented.

#### Scenario: Confirmed red read in the morning
- **WHEN** the last line has verdict `rouge confirmé`
- **THEN** the daily point opens with the suites named, and a `fix/` branch is opened that day

#### Scenario: Quiet main
- **WHEN** `main` did not move for three nights and the job wrote an `inchangé` line each night
- **THEN** the session signals no pass older than 48 hours

#### Scenario: Red touching a frozen envelope
- **WHEN** the confirmed red suite tests a frozen envelope
- **THEN** the session writes a question for the author and starts no correction before his answer

### Requirement: The heavy proof replays only the failed tests of its red suites
When the container phase or the Mac phase of the heavy proof ends red, the system SHALL replay once, in that phase, the relaunch names of design D3 of change test-runner-rerun-failed-only built from that phase's output; a replayed suite still red SHALL be named in `suites_rouges` of the heavy-proof line, and one green at the replay in `instables`. It SHALL NOT replay `base`, `e2e` or `mecanique`, replay twice, or name a test in a column of the line.

#### Scenario: Container replay by test
- **WHEN** the container phase is red for the suite `a` and its output holds `run_all : tests en échec : a : test_m.C.t2`
- **THEN** the fake container command of the replay receives `run --travail a--test_m--C--t2`

#### Scenario: Still red after the replay
- **WHEN** the replay's output names `a` among the suites in failure
- **THEN** the heavy-proof line has verdict `rouge`, `a` in `suites_rouges` and nothing in `instables`

#### Scenario: Green at the replay
- **WHEN** the replay of `a--test_m--C--t2` is green
- **THEN** the heavy-proof line names `a` in `instables` and not in `suites_rouges`

#### Scenario: Base phase red
- **WHEN** the container phase is red in its base phase
- **THEN** no replay runs and `base` is in `suites_rouges`

### Requirement: A test the relaunch cannot replay counts red
The system SHALL count a red suite as green at the relaunch only when the relaunch ran and its durations file holds a green line for that suite; in every other case the suite SHALL stay red (design D7 of change test-runner-rerun-failed-only, Q29). It SHALL NOT name such a suite in `rouges_non_reproduites` or `instables`.

#### Scenario: portables_mac replayed by test
- **WHEN** the container phase of the heavy proof is red for the suite `portables_mac` and its output holds `run_all : tests en échec : portables_mac : test_passe.Isolement.test_rien_ne_change_dans_les_lieux_surveilles_ni_dans_l_arbre_d_execution_et_le_contexte`
- **THEN** the fake container command of the replay receives `run --travail portables_mac--test_passe--Isolement--test_rien_ne_change_dans_les_lieux_surveilles_ni_dans_l_arbre_d_execution_et_le_contexte` and the log holds `portables_mac : rejeu par test : portables_mac (1 test(s))`

#### Scenario: Replay refused by the name rule
- **WHEN** the container phase is red for the suite `a`, its output holds `run_all : tests en échec : a : test_m.C.t2`, and the fake container command of the replay exits 2 without running any suite
- **THEN** the heavy-proof line has verdict `rouge`, `a` in `suites_rouges` and nothing in `instables`

#### Scenario: Suite absent from the replay
- **WHEN** the container phase is red for the suite `a` and the replay exits 0 with a durations file that holds no line for `a`
- **THEN** the heavy-proof line names `a` in `suites_rouges` and not in `instables`

#### Scenario: Relaunch unknown to the launcher
- **WHEN** the suite `a` is red at the first run of the portable pass and the fake launcher of the relaunch exits 5
- **THEN** the verdict is `rouge confirmé` and `a` is named in `rouges_confirmees`, not in `rouges_non_reproduites`

### Requirement: The relaunch is announced suite by suite
Before a relaunch or a replay, the system SHALL print one line per red suite: `portables_mac : rejeu par test : <suite> (<n> test(s))` when it is relaunched by test, `portables_mac : rejeu de la suite entière : <suite>` otherwise (design D4 of change test-runner-rerun-failed-only). It SHALL NOT print a test identifier in these lines.

#### Scenario: Relaunch announced
- **WHEN** the Python suite `a` is relaunched by two tests and the shell suite `s` whole
- **THEN** the log holds `portables_mac : rejeu par test : a (2 test(s))` and `portables_mac : rejeu de la suite entière : s`

### Requirement: Each line of the pass's log carries its local time
The system SHALL start every line printed through `pm_dire` with the local time read when it is printed, in the form `AAAA-MM-JJTHH:MM:SS` followed by one space, the phrase after it unchanged (design D5 of change test-runner-rerun-failed-only, R-20261214-28). It SHALL NOT change the text of a phrase, nor add the prefix to the lines of `resultats.tsv` or `preuve-lourde.tsv`.

#### Scenario: Timestamped line
- **WHEN** the phrase `inchange` is printed during a test
- **THEN** the line is `<t> portables_mac : main inchangé depuis la dernière passe verte : rien à faire`, `<t>` matching `[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}` and lying between the test's start and end
