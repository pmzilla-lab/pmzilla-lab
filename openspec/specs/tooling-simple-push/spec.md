# tooling-simple-push Specification

## Purpose

Define what the run before a push (`tests/run_all.sh --avant-poussee`) plays and records for the exact tree of a branch, so that a push to `main` is refused when a required test is red or was not played.

## Requirements

### Requirement: The pre-push run plays the touched database tests on the throwaway database
The system SHALL, in the pre-push run, play on the throwaway database every touched database test, whether or not the range selection chose its suite, never cut at the time cap, and SHALL leave the untouched ones to the night. When the selection is doubtful, every suite of the default list of the throwaway-database script SHALL be played whole. A failure in this phase SHALL make the record red and SHALL NOT be inherited from `main`.

#### Scenario: Touched test file
- **WHEN** the range changes only `tests/db/test_a.py`, and the suite `db` also holds `test_b.py`
- **THEN** the throwaway-database script is called once with `db--test_a`, `test_b` is not played on the database, and the output holds `run_all : tests de base touchés : db--test_a` and `run_all : tests de base non touchés, laissés à la nuit : db`

#### Scenario: Touched test red on the database
- **WHEN** `tests/db/test_a.py` is touched, is skipped without a database and fails with one
- **THEN** the record of the tree is `rouge`, its `heritees` is empty and the run exits 1

#### Scenario: No touched database test
- **WHEN** the range changes only `docs/x.md`
- **THEN** the script is not called and the output holds `run_all : tests de base touchés : aucun`

#### Scenario: Doubtful selection
- **WHEN** the selector exits 2
- **THEN** the script is called with every suite of its default list, each whole

#### Scenario: Run launched by a session
- **WHEN** the pre-push run is launched with the session variable set and `tests/db/test_a.py` is touched
- **THEN** the script is called without the session variable and the phase runs as outside a session

#### Scenario: Time added to the run
- **WHEN** `db--test_a` was played on the database
- **THEN** the per-suite durations of the tree hold one entry with the suite `db`, the phase `base` and its seconds, and the format of the record is unchanged

### Requirement: A database test file is touched by a stated criterion
The system SHALL count a database test file as touched when the range adds or changes it, when it names a changed path or imports a changed module directly, or when a helper of its suite changed. A changed path under `db/` that no test file of the suite `db` names SHALL make that whole suite touched.

#### Scenario: Migration named by a test
- **WHEN** the range adds `db/migrations/0099_x.sql` and only `tests/db/test_b.py` names that file
- **THEN** the script is called with `db--test_b`

#### Scenario: Migration named by no test
- **WHEN** the range adds `db/migrations/0099_x.sql` and no test file of `db` names it
- **THEN** the script is called with `db`

#### Scenario: Helper changed
- **WHEN** the range changes `tests/flow_store/aide_base.py`, which is not a test file
- **THEN** the script is called with `flow_store`

#### Scenario: File touched for two reasons
- **WHEN** the range changes `tests/db/test_b.py` and a migration that `test_b.py` names
- **THEN** `db--test_b` is given once

#### Scenario: Touched test file deleted
- **WHEN** the range deletes `tests/db/test_a.py` and touches no other database test
- **THEN** `db--test_a` is not given and the deletion alone causes no `non joué`

### Requirement: A touched database test skipped for want of a database is not played, never green
The system SHALL, in the pre-push run, report as `non joué` every test file to play on the throwaway database that has a test skipped for want of a database or that was not launched, and SHALL then write a red record and exit 1. A skip with any other reason SHALL keep its present effect.

#### Scenario: Skipped although the phase ran
- **WHEN** the script exits 0 and two tests of `db--test_a` were skipped with `base jetable absente (lancer bash tools/dbtest.sh)`
- **THEN** the output holds `run_all : non joué : db--test_a : 2 test(s) sauté(s) faute de base`, the record is `rouge` and the run exits 1

#### Scenario: Skip reason of the npm suite
- **WHEN** one test of `mothra--roles` was skipped with `DBTEST_PORT absent : pas de base jetable`
- **THEN** the output holds `run_all : non joué : mothra--roles : 1 test(s) sauté(s) faute de base` and the record is `rouge`

#### Scenario: Throwaway database not started
- **WHEN** `db--test_a` is to play and the script exits 2 because Docker does not answer
- **THEN** the output holds `run_all : non joué : db--test_a : base jetable non démarrée (code 2)`, the record is `rouge` and the run exits 1

#### Scenario: Container already present
- **WHEN** `db--test_a` is to play and the script exits 2 because its container already exists
- **THEN** the existing container is not touched, the same `non joué` line is printed and the record is `rouge`

#### Scenario: Intended skip
- **WHEN** `db--test_a` passes on the database with one test skipped with `uv absent`
- **THEN** no `non joué` line is printed and the record is `vert`

#### Scenario: Replay of the wip-age run
- **WHEN** the pre-push run is replayed on the range `f03197de9..8f4f76b07` with the launcher of this change and the old `tests/db/test_flow_wip_age.py`
- **THEN** `db--test_flow_wip_age` is played on the throwaway database and fails with `'pmzilla_flow_views' not found in []`, the record is `rouge` and the run exits 1
