---
name: rapport-du-matin
description: Single source of the measures and of the format of the morning report: one row per measure (Id, measure, source, threshold, action if out of threshold, status computed / read by hand / not measured), the order of the four sections and the five steps of Iris. Used by Iris to write the morning report.
---

# Morning report

Single source of the measures of the morning report and of its format. The sheet of Iris points here and holds no list of measures. `tools/morning_summary.py` computes the parts marked `computed` and carries no list of its own; it is not changed by this skill. A decision that creates a measure adds its row here in the same change (line of the sheet of Themis).

Hypothesis: this skill is written in English; the report is written in French, with the fixed labels below.

## Roles

| Who | Does |
|---|---|
| The skill | says what and how: the steps of Iris, the format, the measures table |
| `tools/morning_summary.py` | computes the parts marked `computed`; carries no list of measures |
| Iris | calls the skill, runs the script, completes by hand the `read by hand` rows, compares each measure to its threshold, writes the report |
| Themis | adds to the skill, in the same change as the decision, every measure born of a decision |
| Sofia | gives the size of the reserve (QUEUE-6) and queues the slowest step first (RUN-1, RUN-10) |

## Steps of Iris

1. Call this skill.
2. Run `tools/morning_summary.py`: it gives the measures marked `computed`.
3. Complete by hand the measures marked `read by hand` (outputs, git log of `main`, git worktree list, traces of the morning sessions, register).
4. Compare each measure to its threshold.
5. Write the report, in French, in the order of `## Format`.

## Format

Order of the four sections (title in the skill, then title in the report):

1. What waits for the author (report: "Ce qui attend l'auteur").
2. Failures (report: "Échecs").
3. Measures out of threshold (report: "Mesures hors seuil").
4. The rest (report: "Le reste").

Rules:

- The report fits in 60 lines. Head of the report, in this order: the first line (verdict of the night, then number of actions for the author); directly under it, the backup failure of NIGHT-9 if there is one (section 2 points to its Id); then the sections.
- One fact is written once, in the first section that applies; other sections point to its Id.
- Section 1 holds only what the author must do or decide today, one line each: action, reason, command or file. A point already decided, or due later, is left out.
- One line per measure: figure, sample and exclusions, source, threshold, status; the two grouped lines at the end of section 4 are the exception.
- A section with nothing to report holds the single line `Rien à signaler.` When every measure is within its threshold and nothing waits nor failed, the report is the first line, then that single line, then section 4.
- Measures not measured, and measures within their threshold, are grouped in two lines at the end of section 4 (Ids only). A figure searched and not found is printed `introuvable` with the file that was searched.
- Before writing "introuvable" or "cause non cherchée", read the source named in the row and grep the register for the exceptions of the day.
- A sensitive run over 30 min without a written cause is printed `cause non cherchée` and counts as out of threshold.
- An action that goes to the author goes to section 1: a proposal of removal of GUARD-2, a disk to extend of NIGHT-3, a gesture left of AUTH-2, a frozen copy of SCR-8, a cadence reminder of SCR-7, the questioning of the push mode of RUN-8.
- A blocking failure goes to section 2: NIGHT-1 red, NIGHT-6 after 3 nights, NIGHT-9, GUARD-4, a failed watch of SCR-1.
- Hours are read with `date`, durations are quoted at their measure, never estimated (C18). Roles, never names.

## Measures in force

Status: `computed` (by `tools/morning_summary.py`, with the JSON key), `read by hand`, `not measured` (each has its backlog entry naming the source to create). A cell with no value holds `none`. An Id is stable: a measure removed leaves its Id unused.

| Id | Measure | Source | Threshold | Action if out of threshold | Status |
|---|---|---|---|---|---|
| RUN-1 | Runs before a push, non-sensitive category, day before: number of runs, median duration, longest run | Category and branch: fields "categorie" and "branche" of ~/.pmzilla-lab/ci/avant-poussee/*.json; older record without the field: sensitive if "voie_protegee" is among its guards. Never one median for both categories. | median at most 10 min | each run over 10 min listed as a gap; cause sought; Sofia queues the slowest step first | read by hand |
| RUN-2 | Runs before a push, sensitive category (the branch touches a path returned by `tools/voie_protegee.py`), day before: number, median duration, longest run; aim: stable around 20 min, never 40 | Category and branch: fields "categorie" and "branche" of ~/.pmzilla-lab/ci/avant-poussee/*.json; older record without the field: sensitive if "voie_protegee" is among its guards. Never one median for both categories. | median under 20 min, and no sensitive run over 30 min (RUN-3); median of sensitive runs, target under 20 min | each sensitive run over 20 min listed as a gap; cause sought the same day | read by hand |
| RUN-3 | Each sensitive run over 30 min: branch and cause (suites launched, overlap, batch size), or `cause non cherchée` | Cause: register first (exceptions to the threshold), then overlap and the 3 longest suites of the record. | no sensitive run over 30 min | cause sought the same day, correction forward, exception entered in the register by Themis; `cause non cherchée` counts as a gap | read by hand |
| RUN-4 | Suites launched per run before a push: median and range, per category | none | none | none | read by hand |
| RUN-5 | Duration per suite: the 5 longest suites of the day with their duration; gap counted of the run against its declared floor on tooling branches | `~/.pmzilla-lab/ci/avant-poussee-suites/*.json` (duration, phase, code per suite) | none (no threshold decided; the gap to the floor is counted each day) | a suite whose rank is confirmed goes to the head of the architect's change | read by hand |
| RUN-6 | Overlaps: runs before a push that ran at the same time, with their durations | none | none | counted in the cause of RUN-3 | read by hand |
| RUN-7 | Runs before a push at the same time on the Mac: highest number at once in the day | none | one at a time | a second run at once is a deviation, cause sought | read by hand |
| RUN-8 | Push by `pousser_main.sh`: median duration over 7 days of the envelope alone (fast-forward and push), the run before a push excluded (it is RUN-1 and RUN-2) | none | at most 10 min | cause sought and the mode questioned with the author (section 1) | read by hand |
| RUN-9 | Minutes per step of a push (rebase, local run, review of Argus when sensitive, envelope); push outside the sensitive case over 10 min | C6 | push path within 10 min | deviation counted | not measured (morning-report lot not in service; backlog task) |
| RUN-10 | Steps of the whole chain (spec, review, rebase, run, push, night proof): minutes per step | none | none | Sofia queues the slowest step first | read by hand |
| RUN-11 | Pushes refused in code 95 (missing record or missing review) | TD1 | 0 | deviation | read by hand |
| RUN-12 | Pushes with inherited reds (cause `poussee-rouges-herites` of `poussees.tsv`), each with its reds still open | C6 | none | none | not measured (morning-report lot not in service; backlog task) |
| RUN-13 | Runs launched without their prerequisites (node_modules, image, Node, Python) | none | 0 | incident: cause sought | read by hand |
| RUN-14 | Proofs launched without the free native check first (mechanical proof, removal of the old, select_suites, finish_checks) | P9 | 0 | deviation | read by hand |
| RUN-15 | Share of red proofs due to a real defect: number and minutes | P9 | against the base of the previous 7 days | none | read by hand |
| RUN-16 | Heavy proof: duration per step and per suite | none | none | none | read by hand |
| NIGHT-1 | Night proof on `main`: verdict, duration, red suites classed (environment, already known). The verdict is written on the first line, with the phases skipped | TD4; `~/.pmzilla-lab/nuit/mesure.tsv` (new and known reds), then the latest `~/.pmzilla-lab/ci/rapport-<date>-*.txt` and its `-sortie.txt` (red suites, message, phases skipped) | green | a red night goes to the failures, corrected forward the same day | read by hand |
| NIGHT-2 | Pre-flight check of the night (Colima, disk, Node and node_modules, clock, no heavy run): every gap | none | no gap | each gap listed | read by hand |
| NIGHT-3 | Colima disk: free space before and after the night cleanup | none | alert under 20 GiB | command to extend the disk proposed (author's gesture, section 1) | read by hand |
| NIGHT-4 | Escapes: reds seen at night and not at the push, links learned by `select_suites`, residue of the evening review | none | none | learned link committed and listed | read by hand |
| NIGHT-5 | Night review of Argus on a rolling slice of untouched code: progress | none | none | none | read by hand |
| NIGHT-6 | Masking mutation: nights without a score | none | a score each planned night | line from the first night without a score; blocking failure after 3 nights | read by hand |
| NIGHT-7 | Duration per suite and per phase of the night pass | answers of the author (short passes) | none | sizes the entry that splits the night pass | read by hand (same report as NIGHT-1) |
| NIGHT-8 | Demo coverage: every page and every card type reached by the demo walk | none | no gap | a gap is a red night, corrected forward | not measured (coverage test not written; backlog task) |
| NIGHT-9 | Backups (`db_backup.sh`, `offsite_backup.sh`): failure of the night. Off-site copy: age in days of the last successful copy, read in the doctor (`uv run tools/doctor.py`, check `offsite`, with its reason); when the doctor cannot read it (off-site disk unplugged), the report writes « âge inconnu » with the date of the last known copy, with no red alert; disk not plugged = one line in section 1 | none | no failure | blocking failure at the head of the report; an unknown age alone is none | read by hand (doctor) |
| GUARD-1 | Refusals of the day (session guard, auto mode, deny rule, hook, codes 91, 92, 94, 95, 96, 97), one line each with the command and the reason; tasks and subjects set aside | none | 0 stops for a cause outside C1 | a refusal that blocks the queue goes to section 1; over the threshold: correct one line of C1 or the queue, no new rule | read by hand |
| GUARD-2 | Guards and checks added: entry date (`tools/gardes_ajoutees.tsv`), refusals, real errors stopped, days since the last real error | C13 | a real error stopped within 14 days | over 14 days without a real error stopped: proposed for removal at the next workshop slot, in section 1, with no question | read by hand |
| GUARD-3 | Command errors and incidents of the day (incident journal), then the open incidents | none | none | none | read by hand |
| GUARD-4 | Code 94 (push refused after the local advance of `main`) | TD1 | 0 | failure, with its revert command | read by hand |
| AUTH-1 | Gestures of the author the day before: total, by family (`.claude`, real data, other), reminders; a gesture that is only an allow, and a gesture on `mothra/CLAUDE.md`, flagged | Family read from the names of the logs in the steps folder of the workshop (geste-* = .claude, migrations-* = real data); trials launched by the session (essai_geste) counted apart. | other = 0; reminders = 0 | cause sought for each gesture outside the exceptions | computed (total, key `gestures`); family read by hand |
| AUTH-2 | Gestures left to the author, each with its proposed delegation route | none | none | section 1 | read by hand |
| AUTH-3 | Commands launched by the author before 10:00, trials included. Measured on the day before | none | zero point | a rise against the zero point: cause sought | read by hand (traces of the morning sessions, commands of the author before 10:00, trials included, as for PROC-2) |
| AUTH-4 | Branches pushed between 22:00 and 07:00: names and hours | none | zero point | none | read by hand (git log of `main`) |
| AUTH-5 | Questions put to the author, and those outside his domain | W27 | 0 outside his domain | judgement after 7 days | read by hand |
| AUTH-6 | Hypotheses invalidated afterwards, with their spec | none | none | judgement after 7 days | read by hand |
| AUTH-7 | Single-way decisions applied by the orchestrator (delegated), one line each | none | none | none | read by hand |
| AUTH-8 | M2: delay "need ready" to production over 14 days | C6; `tools/mesures_auteur.py` | none | comparison two weeks after the last change of the programme | computed (key `delay`; no data while the recording has no caller) |
| QUEUE-1 | Active subjects of the queue (rule C1; a subject set aside does not count). Open worktrees: branch, last commit, age in days against its lane, state "finished" (on `main` and worktree removed); worktree kept after a push | W11; C1 | limit 5 active subjects (C1) | over the limit: no new subject; older than its lane: proposed for re-slicing | read by hand (queue; git worktree list) |
| QUEUE-2 | Branches ready and waiting for a push | none | at most 5 | no new branch opened | read by hand |
| QUEUE-3 | Branch opened for a single backlog entry; doc push outside the branch of the day | W24 | 0 | deviation | read by hand |
| QUEUE-4 | The day's count: tasks set aside with their cause, minutes of free place with a non-empty queue, what the silence held back. Mandatory every morning | none | free place with a non-empty queue: 30 min at most per night | over the threshold: correct one line of C1 or the queue, no new rule | read by hand |
| QUEUE-5 | Share of product pushed; minutes of empty place and cause; wait before a push per branch | none | none | none | read by hand (wait: not measured) |
| QUEUE-6 | Size of the reserve | none | none | none | read by hand (by Sofia) |
| QUEUE-7 | Review rounds per spec and per review of Argus | T3; TD3 | spec: 1 round (T3); Argus: 2 rounds at most (TD3) | deviation, cause sought | read by hand |
| QUEUE-8 | Reviews of Argus avoided: blocking points lifted before a push (number, gravity) | none | none | none | read by hand |
| QUEUE-9 | Workshop subjects taken before 10:00. Measured on the day before | W32 | at most 2 | deviation | read by hand |
| ERR-1 | Errors seen twice or more since the day before: incident, count, control added or reason | none | none without a control | a control or a test, outside the push path | read by hand (`incidents` in the steps folder of the workshop, refusals of the night, brouillons/nuit/themis-erreurs-repetees-*.md) |
| PROC-1 | Deviations of the orchestrator per day, by type (refused command, badly kept queue, wrongly applied decision) | none | against the reference period | a rise: back to the previous model; a deviation seen twice: mechanical guard or line of the profile | read by hand |
| PROC-2 | Agents out of their role, read from the traces; deviations noted (stash, roles, empty place) | none | none | a deviation seen twice: mechanical guard or tool removed from the sheet | read by hand |
| PROC-3 | Hours and durations: hour read with `date`, duration quoted at its measure | C18 | 0 estimated | deviation | read by hand |
| PROC-4 | Code Mode: tokens per merge, median over 7 sliding days, merges of the day | none | none | none | not measured (no source read; backlog task) |
| PROC-5 | Six measures of the switchover (duration of a passage, defects missed, reverts and red nights, delay spec to flag, features of the week, gestures) | none | as in the change of the test strategy | none | not measured (change not in service; backlog task) |
| PROC-6 | Tokens of the day before, main session and agents apart, by model: tokens without cache read (input, output, cache written), then cache read | decision of the author | none | none; always printed, one line in section 4 | read by hand (output of brouillons/code-mode/jetons-par-jour.py, given to Iris by Ulysses) |
| PER-1 | Insights, monthly: suggestions taken, already covered or set aside | none | none | none | read by hand (on the 1st of the month) |
| PER-2 | Version upgrade: elements removed or renamed (agents, workflows, commands, skills) | R13 | a used element removed blocks the upgrade | replacement decided before the upgrade | read by hand (at each upgrade) |
| PER-3 | Judge in shadow: rate of missed defects | none | threshold of the spec of stage 4 | none | not measured (judge not in service; backlog task) |
| PER-4 | Measure per type of proof (type, gate); count per family before any removal of a product suite | answers of the author (tests by type) | none | no action before the measure | not measured (backlog task) |
| SCR-1 | Watch of the day: run state, articles kept | change of the morning summary | run done | a failed run goes to the failures | computed (key `watch`) |
| SCR-2 | Due reviews of cases and experiments | change of the morning summary | none | none | computed (key `reviews`) |
| SCR-3 | Ready jobs of the queue | change of the morning summary | none | none | computed (key `queue`) |
| SCR-4 | Last check of the doctor: date, problems | change of the morning summary | 0 problem | each problem listed | computed (key `doctor`) |
| SCR-5 | Merges of the night | change of the project | none | none | computed (key `merges`) |
| SCR-6 | Watch sources in error | none | 0 | none | computed (key `source_errors`) |
| SCR-7 | Cadence reminders due (watch digest, flow follow-up, Critic mirror) | none | none due | section 1 | computed (key `reminders`) |
| SCR-8 | Frozen copies late, with the refresh command | none | none | command in section 1 | computed (key `frozen`) |

State of migrations is read from the logs in the steps folder of the workshop, never from memory; a number is named with its file in db/migrations/.
