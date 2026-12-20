# posture-evals-automation Specification

## Purpose

Describes the on-demand automation script that replays the evaluation set on the committed state, optionally refreshes the README and installation guide, and notifies the user.

## Requirements

### Requirement: Optional documentation update
The system SHALL, with the documentation option, run the update-readme instruction in a non-interactive session carrying the run summary (without the instruction file's header). It SHALL NOT push: the README commit stays local and the author's branch finish pushes (no session pushes; decision of the author, 2026-10-21, point 4). The script SHALL contain no push command outside its comments.

#### Scenario: Documentation option
- WHEN started with the option, on a branch that tracks a remote and is ahead of it
- THEN the evaluation set runs, a session starts with the summary in the prompt and the instruction body, nothing is pushed (the remote is unchanged), and the output says the commit stays local

Source: tests/evals_auto/test_evals_auto.sh

### Requirement: Refusal when documentation files are dirty
The system SHALL refuse the documentation update, giving the reason "uncommitted changes", when the README or the installation guide has uncommitted changes, SHALL still run the evaluation set, and SHALL start no session. Without the option, such changes SHALL NOT interfere.

#### Scenario: README modified
- WHEN the option is used with a modified README
- THEN the reason is shown, no session starts and the evaluation set still ran

#### Scenario: Installation guide modified
- WHEN the guide has uncommitted changes
- THEN the update is refused likewise

#### Scenario: No option
- WHEN there is no option, with modified files
- THEN the run proceeds without that message

Source: tests/evals_auto/test_evals_auto.sh

### Requirement: Option handling
The system SHALL refuse an unknown option with exit code 2 and no call, and SHALL print a help text describing the documentation option with exit code 0 and no call.

#### Scenario: Unknown option
- WHEN started with an unknown option
- THEN exit code is 2 and nothing is invoked

#### Scenario: Help
- WHEN started with the help flag
- THEN exit code is 0, the documentation option is described and nothing is invoked

Source: tests/evals_auto/test_evals_auto.sh

### Requirement: Default automatic run without a page
The system SHALL, with no option, replay the evaluation set on the committed state, start no model session for documentation, push nothing, build no dashboard or page, and release its lock at the end.

Source: tests/evals_auto/test_evals_auto.sh

#### Scenario: No option
- **WHEN** the script is started without options
- **THEN** it exits with success, replays on the committed state, calls no dashboard tool, makes no documentation session, does not try to push, and the lock is released

### Requirement: One run at a time, with a re-run request
The system SHALL allow only one automatic run at a time; a concurrent start SHALL record a re-run request and exit without replaying the evaluation set, notifying, or releasing the lock of the run in progress. The running one SHALL run again at its end when requested.

Source: tools/evals_auto.sh; tests/evals_auto/test_evals_auto.sh (re-run requested during a run)

#### Scenario: Concurrent start
- **WHEN** a run is in progress
- **THEN** the new start records the re-run request, says that a re-run is requested, exits successfully, does not play the evaluation set, sends no notification, and the lock of the run in progress stays in place

#### Scenario: Re-run at the end
- **WHEN** a re-run is requested while the evaluation set is playing
- **THEN** the run announces the re-run, plays the evaluation set a second time and no third time, clears the request, and releases the lock

### Requirement: Prerequisite and notifications
The system SHALL check that the embedding service is up before running and, if not, postpone the run with a notification and SHALL NOT play the evaluation set; it SHALL notify the summary at the end, or an error notification when no summary was produced.

Source: tools/evals_auto.sh; tests/evals_auto/test_evals_auto.sh

#### Scenario: Service down
- **WHEN** the embedding service does not answer
- **THEN** the run is postponed with its reason in the output, the evaluation set is not played, exactly one notification (the postponement) is sent, the exit code is non-zero, and the lock is released

#### Scenario: No summary
- **WHEN** the evaluation run produces no summary
- **THEN** the output says the run has no summary, exactly one "error" notification refers to the log, and the lock is released

### Requirement: Night job template
The system SHALL provide a launchd template for the evaluation night job that runs the night tool's pass from the run tree once a day at a configurable time outside the portable-suites slot, with PATH as its only environment variable, a dedicated log, and no secret or session variable.

#### Scenario: Template keys
- **WHEN** the template is read
- **THEN** it runs the pass subcommand of the night tool from the run tree, has one calendar time, sets only PATH, and holds no secret

### Requirement: Refusal in a session
The system SHALL refuse every subcommand of the night tool except the target list and the report inside a Claude Code session, with exit code 6 and before any action, call or write.

#### Scenario: Pass started in a session
- **WHEN** the pass is started with the session marker set, even empty
- **THEN** exit code is 6, the refusal message is printed and no replay, notification or write happens

### Requirement: Target selection
The system SHALL select targets through one list function, in text and JSON: the branches of the train-ready list, in registration order, whose tip changes an evaluated path against main and whose tip fingerprint has no evaluation record. A pass SHALL evaluate the first target only and SHALL never evaluate main.

#### Scenario: Two candidates
- **WHEN** two registered branches change evaluated paths and neither fingerprint has a record
- **THEN** the list gives both in registration order and the pass evaluates the first one only

#### Scenario: Fingerprint already evaluated
- **WHEN** a record, even failing, carries the fingerprint of a branch tip
- **THEN** that branch is not a target

### Requirement: Nothing to evaluate
The system SHALL, when there is no target, make no paid call, send no notification, record the night as "nothing to evaluate" and exit 0.

#### Scenario: Empty selection
- **WHEN** the pass finds no target
- **THEN** exit code is 0, the replay is not started and the report says nothing to evaluate

### Requirement: Once a night
The system SHALL run at most one pass per night. The pass SHALL claim the night under a lock before its first paid call; a start while a pass is running or after the claim SHALL exit 5 without any call. Once the replay has started, every outcome (exit codes 0, 1 and 4) SHALL consume the night and record the tip fingerprint as tried.

#### Scenario: Second start
- **WHEN** a pass already ran this night and the job starts again
- **THEN** exit code is 5 and the replay is not started

#### Scenario: Start while a pass is running
- **WHEN** the job starts while another pass holds the lock
- **THEN** exit code is 5 and no paid call is made

#### Scenario: Replay without summary consumes the night
- **WHEN** the replay of a target ends without a summary
- **THEN** the night is consumed and, the next night, the same tip is not a target

### Requirement: Night window
The system SHALL define a night from a configurable start hour to a configurable end hour, identified by the date of the evening it starts; a start outside that window SHALL exit 3 without any call and without consuming the night.

#### Scenario: Start outside the night window
- **WHEN** the job starts outside the night window
- **THEN** exit code is 3, no call is made and the night is not consumed

### Requirement: Prerequisites postpone the pass
The system SHALL check the embedding service and the model command before any paid call and, when one is missing, SHALL postpone the pass with exit code 3, one notification and a blocking report line, without consuming the night.

#### Scenario: Embedding service down
- **WHEN** the embedding service does not answer
- **THEN** exit code is 3, the replay is not started, one notification is sent and the next night may pass

### Requirement: Ceiling per pass
The system SHALL run the replay under a ceiling equal to the total cost of the last complete night pass that was not an overrun, increased by a configurable margin, or, without such a pass, the provisional ceiling recorded at installation; it SHALL refuse the pass with exit code 1 when no ceiling is readable.

#### Scenario: Ceiling from the last pass
- **WHEN** the last complete pass cost a known total
- **THEN** the replay receives that total increased by the margin as its budget

### Requirement: Overrun stops and alerts
The system SHALL, when the replay stops on its budget, exit 4, send one notification, write a blocking report line and arm a stop; while the stop is armed, every pass SHALL exit 7 without any call until the author lifts it with the lift subcommand outside a session. A pass whose final total exceeds its ceiling, complete or not, SHALL be an overrun (exit 4, stop armed, blocking report line) and SHALL never be the base of a later ceiling.

#### Scenario: Last case crosses the ceiling
- **WHEN** the last case and its judgment bring the final total above the ceiling and the replay completes
- **THEN** exit code is 4, a stop is armed, the report line is blocking and the next ceiling is not derived from this pass

#### Scenario: Overrun
- **WHEN** the replay reports a budget stop
- **THEN** exit code is 4, a stop is armed and the next night's pass exits 7

#### Scenario: Lift
- **WHEN** the author runs the lift subcommand outside a session
- **THEN** the stop is removed and the next night may pass

### Requirement: Morning report
The system SHALL give, read-only, in text and JSON, the outcome of the last night: target, tip, fingerprint, passed and total cases, total cost and ceiling, armed stop, and whether the outcome is blocking. A failure without summary SHALL be blocking, with one notification and exit code 1.

#### Scenario: Pass done
- **WHEN** the last night evaluated a branch
- **THEN** the report gives one line with the branch, short tip, passed over total, cost and ceiling, and the JSON is not blocking

#### Scenario: Replay without summary
- **WHEN** the replay produced no summary
- **THEN** the pass exits 1, sends one notification and the report line is blocking

### Requirement: Installation in one command
The system SHALL install the job with one author command outside a session: prerequisites first (a missing one prints `pas encore prêt` with what is missing, exits 9, modifies nothing); then it writes and loads the job, records the provisional ceiling and probes the job in its launchd context with one minimal model call, exiting 1 when the probe fails or times out. The job SHALL delete without any call a probe request older than the probe wait delay.

#### Scenario: Missing prerequisite
- **WHEN** the run tree lacks the night tool
- **THEN** exit code is 9, the message names what is missing and no file is written and no job is loaded

#### Scenario: Stale probe request
- **WHEN** the job starts and finds a probe request older than the probe wait delay
- **THEN** the request is deleted and no probe call is made

#### Scenario: Probe passes
- **WHEN** prerequisites are met and the job answers the probe
- **THEN** exit code is 0, the job is loaded and the provisional ceiling is recorded

## Open questions

1. The automatic run is triggered from a commit hook only on request; the hook itself is outside this capability's files.
