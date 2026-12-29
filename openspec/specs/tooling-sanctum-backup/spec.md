# tooling-sanctum-backup Specification

## Purpose
The posture sanctums are not tracked by Git. A local backup script copies the whole sanctum folder into a dated folder of the lab's backups folder, never overwrites a backup, and rotates the plain dated backups while keeping a protected backup and the labelled ones. The off-site copy of these backups belongs to tooling-offsite-backup.

## Requirements

### Requirement: A dated copy of the whole sanctum
The system SHALL copy the sanctum folder into a backup folder named after the day, check that the copy holds as many files as the sanctum, and print the backup's path with its file count. It SHALL print only paths and file counts, never the content or the name of a sanctum file.

#### Scenario: Copy
- **WHEN** the backup runs on a sanctum of three files
- **THEN** the dated backup holds the three files with their content, and the output names it with `(3 fichiers)`

#### Scenario: Content never shown
- **WHEN** the sanctum files hold a sentinel text
- **THEN** the output holds no sentinel

### Requirement: A backup is never overwritten
The system SHALL, when the backup folder of that day, or of that day and label, already exists, say `La sauvegarde du jour existe déjà`, copy and delete nothing, and exit with code 0.

#### Scenario: Second backup the same day
- **WHEN** the backup runs twice the same day after the sanctum changed
- **THEN** the second run exits 0 with `La sauvegarde du jour existe déjà` and the first copy keeps its content

#### Scenario: Labelled backup already present
- **WHEN** a backup labelled `lot6` of 2026-03-10 exists and the same date and label are asked again
- **THEN** the script exits 0 with `La sauvegarde du jour existe déjà` and the existing copy keeps its content

### Requirement: The rotation keeps the newest plain backups and a protected one
The system SHALL keep a configurable number of the newest plain dated backups, by default as many as the database backup, and delete the older ones, printing `Supprimée :` with the path and file count of each. It SHALL NOT delete the protected backup, a labelled backup, or any other folder of the backups folder, nor count a labelled backup in the retention. An invalid retention SHALL be refused with exit code 2, creating and deleting nothing.

#### Scenario: Retention exceeded
- **WHEN** one more plain backup than the retention is made
- **THEN** the oldest one is deleted and named once in the output

#### Scenario: Same default as the database
- **WHEN** no retention is configured for either backup
- **THEN** the sanctum script and the database script use the same number

#### Scenario: Protected backup
- **WHEN** the protected backup is the oldest and the retention is exceeded
- **THEN** it is kept in addition to the newest backups

#### Scenario: Labelled and foreign folders
- **WHEN** the backups folder holds a labelled backup and a folder that is not a backup
- **THEN** neither is deleted, and the labelled one does not reduce the number of plain backups kept

#### Scenario: Invalid retention
- **WHEN** the retention is `0`, `-1` or `abc` and two plain backups exist
- **THEN** the script exits 2, creates no backup and both backups remain

### Requirement: A second backup of the day carries a label
The system SHALL accept a date followed by a label of lowercase letters and digits to make another backup the same day, and SHALL refuse with exit code 2 an invalid date or label, creating nothing.

#### Scenario: Labelled backup
- **WHEN** a plain backup of the day exists and a labelled backup of the same day is asked
- **THEN** both folders exist after the run

#### Scenario: Invalid label
- **WHEN** the label is empty, holds a space or a path step
- **THEN** the script exits 2 and creates nothing

Source: tests/sauvegarde_sanctum/test_sauvegarde_sanctum.py (test_deuxieme_sauvegarde_du_meme_jour_avec_une_etiquette, test_etiquette_invalide, test_date_invalide)

### Requirement: A missing or empty sanctum stops the backup
The system SHALL exit with code 2 and `Sanctum introuvable ou vide` when the sanctum folder is absent or holds no file, and SHALL create no backup. A copy that fails SHALL exit with code 2 without rotating.

#### Scenario: Sanctum absent
- **WHEN** the sanctum folder does not exist
- **THEN** the script exits 2 and the backups folder stays empty

#### Scenario: Sanctum empty
- **WHEN** the sanctum folder exists and holds no file
- **THEN** the script exits 2 with `Sanctum introuvable ou vide` and the backups folder stays empty

#### Scenario: Copy refused
- **WHEN** the copy command fails
- **THEN** the script exits 2 with `Copie échouée`, no dated folder of the day exists, no backup is deleted, and the output names no sanctum file

### Requirement: An unfinished copy never passes for a backup
The system SHALL write a copy under a temporary name that no reader of backups recognises, check its file count, and only then give it its dated name. A failed or incomplete copy SHALL leave no folder under the dated name, delete no backup, and not prevent the next attempt. A temporary folder left by an interrupted run SHALL be removed by the next backup that makes a copy.

#### Scenario: Incomplete copy
- **WHEN** the sanctum holds 3 files, the copy of 2026-03-10 receives only 2, and 2026-03-09 is already saved
- **THEN** the script exits 2 with `Copie incomplète : 2 fichiers sur 3`, no `bmad-memory-2026-03-10` nor temporary folder exists, and the backup of 2026-03-09 is intact

#### Scenario: Next attempt
- **WHEN** the backup runs again on 2026-03-10 after that failure, with a working copy
- **THEN** it exits 0 and `bmad-memory-2026-03-10` holds the 3 files

#### Scenario: Interrupted run
- **WHEN** the backups folder holds a temporary folder left by a process that no longer runs, and the backup of 2026-03-10 runs
- **THEN** the temporary folder is gone and `bmad-memory-2026-03-10` holds the 3 files

### Requirement: The sanctum is found from any code folder
The system SHALL, with no explicit source, copy the sanctum of the content folder given by the shared lab paths, whatever the code folder it is launched from, into the lab's backups folder. When the content folder cannot be found, it SHALL exit with the code of the shared lab paths and create nothing.

#### Scenario: Launched from the run tree
- **WHEN** the script is launched from a worktree that has no sanctum, while the main repository holds a fictitious sanctum of 3 files
- **THEN** it exits 0 and the dated backup holds the 3 files of the main repository

#### Scenario: Content folder not found
- **WHEN** the configured content folder does not exist
- **THEN** the script exits 78 and no backup is created
