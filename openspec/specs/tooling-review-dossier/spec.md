# tooling-review-dossier Specification

## Purpose

A read-only tool that builds, inside the drafts folder, one review dossier for a branch, an index or a rebased tip (the diff, its context and an index file describing the dossier), with fixed exit codes and key phrases, so that a reviewer reads the change without touching Git and without any identity or Jira data.

## Requirements

### Requirement: One review dossier for a branch, an index or a rebased tip
The system SHALL provide `tools/dossier_revue.py`, which writes one review dossier for a branch at its tip, the index of a worktree, or a rebased tip against its former tip (design D1), each hash resolved once at the start. The system SHALL NOT accept a foreign worktree, a key or change name outside the patterns of D1, a tip already in `main`, or an empty index. Untested until implemented.

#### Scenario: Branch at its tip
- **WHEN** the session runs the tool with `branche`, a valid key and a branch that has commits of its own
- **THEN** a dossier named `dossier-` followed by the 12 first hexadecimal characters of the tip is written under the key folder of the drafts folder, and the tool exits 0

#### Scenario: Index of a worktree
- **WHEN** the session runs the tool with `index` and a worktree of the repository whose index holds a staged change
- **THEN** the dossier is named `dossier-index-` followed by the 12 first hexadecimal characters of the fingerprint of the staged change, and it holds the diff from the base and the staged diff alone

#### Scenario: Key with a parent segment
- **WHEN** the key is `..` or holds a `/`
- **THEN** the tool exits 2 with the invalid-key phrase of design D8 and writes nothing

#### Scenario: Tip already in main
- **WHEN** the branch tip is an ancestor of `main`
- **THEN** the tool exits 2 with the phrase `aucun commit propre : le sommet est déjà dans main` and writes nothing

#### Scenario: Branch that moves during the run
- **WHEN** a commit is added to the branch while the tool reads it
- **THEN** every file of the dossier comes from the tip resolved at the start

### Requirement: Content of the dossier
The system SHALL write the files of design D4: diff, history, files, base, files `main` changed since the base, their intersection, the diff of `main` on it, the change files as on `main` (proposal, design, tasks, each delta spec), the staged diff, the range-diff; an empty list is `(aucun)`. The system SHALL NOT read the working tree under review, the index of the `index` object excepted; its only working-tree read is its own file, for `outil_modifie` (D5). Untested until implemented.

#### Scenario: File changed on both sides
- **WHEN** the branch and `main` both changed a file since the base
- **THEN** the path is listed in the intersection, and the extract of `main` holds the change of `main` on that path and on no path outside the intersection

#### Scenario: Change derived from the branch name
- **WHEN** no change is named and the branch is `feat/<change>-t2` while `main` holds the proposal of that change
- **THEN** the dossier holds the proposal, design, tasks and delta specs of that change as on `main`, and the index file names the change

#### Scenario: Change file absent from main
- **WHEN** the named change has no design on `main`
- **THEN** no design file is written and the index file says `absent de main` for it

#### Scenario: Rebased tip
- **WHEN** the tool runs with `rebase` and the former tip of a branch rebased on `main`
- **THEN** the dossier holds the range-diff from the former base to the former tip against the base to the new tip

### Requirement: The index file describes the whole dossier
The system SHALL write `index.md` in format 1 of design D5: its fixed first line, then the key, the branch, the worktree folder name, the tip, the base, `main`, the Paris date of the run, the commit of the tool's code root and whether the tool file was modified there, the change, the counts, and one row per other file with its line count and SHA-256 fingerprint. The system SHALL NOT write an absolute path in the index file. Untested until implemented.

#### Scenario: Index of a branch dossier
- **WHEN** a dossier of a branch is written
- **THEN** its index file starts with `dossier de revue : format=1 ; objet=branche ; sommet=` and the full hash of the tip, and its file table gives for each other file the line count and fingerprint of its written content

#### Scenario: Worktree folder only
- **WHEN** the branch is checked out in a worktree
- **THEN** the field `arbre` holds the folder name of that worktree, never its absolute path

#### Scenario: Tool modified
- **WHEN** the tool file differs from `HEAD` of its code root
- **THEN** the index file says `outil_modifie : oui`, and `outil_modifie : non` on a clean copy

### Requirement: Git is only read
The system SHALL run every Git call through one helper that accepts only the closed list of subcommands and the exact forms of design D2, with optional locks disabled, and SHALL NOT write a reference, an object, the index or a configuration of any repository, nor fetch, nor write a file through a Git option. A subcommand, a form or an option refused by D2 SHALL be refused before any process starts. Under `python3 -I` the tool SHALL write no `__pycache__`. Untested until implemented.

#### Scenario: Repository unchanged
- **WHEN** the tool runs on a throwaway repository for each of the three objects
- **THEN** the references, the names and count of the objects, the bytes and modification time of the index and the configuration are identical before and after the run

#### Scenario: Subcommand outside the list
- **WHEN** the helper is asked for a subcommand outside the closed list
- **THEN** it raises before starting any process

#### Scenario: Writing option
- **WHEN** the helper is asked for `diff --output=<fichier>`, `diff --no-index` or `symbolic-ref HEAD <ref>`
- **THEN** it raises before starting any process and no file or reference is written

#### Scenario: No bytecode
- **WHEN** the tool runs under `python3 -I` from a copy of the tools folder
- **THEN** `lab_paths` is imported and no `__pycache__` folder is created

### Requirement: The dossier stays inside the drafts folder
The system SHALL write the dossier only under the drafts folder of the lab folder (`tools/lab_paths.py`), through a temporary folder renamed whole, modes 0700 and 0600 (design D7). It SHALL refuse with exit 3, writing nothing, a missing drafts folder, a link below it, a resolved path outside it, and an existing dossier unless `--remplacer` is given and the folder is recognised. It SHALL NOT create the drafts folder, write elsewhere, or leave a partial dossier. Untested until implemented.

#### Scenario: Key folder that is a link
- **WHEN** the key folder is a symbolic link to a folder outside the drafts folder
- **THEN** the tool exits 3 with `destination refusée : lien symbolique` and nothing is written on either side

#### Scenario: Failure during the build
- **WHEN** a Git read fails after some files of the dossier are built
- **THEN** no temporary folder and no dossier remain, and the tool exits 4 naming the step

#### Scenario: Dossier already present
- **WHEN** a dossier of the same name exists and `--remplacer` is not given
- **THEN** the tool exits 3 with the already-present phrase and the existing dossier is untouched

#### Scenario: Unrecognised folder
- **WHEN** a folder of the same name exists without the index file's first line and `--remplacer` is given
- **THEN** the tool exits 3 with `dossier existant non reconnu` and removes nothing

### Requirement: No identity and no Jira data added
The system SHALL read only the given repository and the lab paths module, write in the history only hashes, merge marks, subjects and bodies, and replace by `[auteur retiré]`, counted, every author or committer identity in the history or the range-diff (design D6). It SHALL NOT read a database, Jira or a closed path, alter copied content other than by that replacement in the history and range-diff, or print content or an identity. Untested until implemented.

#### Scenario: Sentinel author
- **WHEN** the commits read were made with a sentinel author name and e-mail address
- **THEN** neither appears in any file of the dossier, the range-diff included, nor on the standard or error output, and the index file counts the replacements

#### Scenario: Repository content copied unaltered
- **WHEN** the branch adds a line to a tracked file
- **THEN** the diff of the dossier holds that line exactly as Git gives it

### Requirement: Exit codes and key phrases
The system SHALL exit 0 when the dossier is written, 2 on a usage error, 3 when the destination is refused or cannot be written, 4 when a Git read fails or an unexpected error occurs, and 78 when the lab paths cannot be resolved, with the key phrases of design D8 in French by default and in English with `--language en`. It SHALL NOT print a stack trace, a Git error text or a path other than the dossier's path relative to the drafts folder. Untested until implemented.

#### Scenario: Success line
- **WHEN** a dossier is written
- **THEN** the standard output starts with `dossier de revue écrit : ` followed by the key, the dossier name and the counts, then a line `sommet : ` with the full hash

#### Scenario: Unexpected error
- **WHEN** an unexpected exception occurs
- **THEN** the tool exits 4 and prints `erreur inattendue : ` followed by the exception type only

#### Scenario: Lab paths unresolved
- **WHEN** the lab folder cannot be resolved
- **THEN** the tool exits 78 with the phrase of `tooling-lab-paths` and writes nothing

#### Scenario: English
- **WHEN** the drafts folder is missing and `--language en` is given
- **THEN** the tool exits 3 with `drafts folder not found`

### Requirement: Logic in service functions, JSON record
The system SHALL build the dossier in `construire_dossier`, which only reads Git, and write it in `ecrire_dossier`, which returns the record of design D10; the text output and the `--json` output SHALL only format that record. The system SHALL NOT keep a rule of content, naming or counting in the formatting code alone. Untested until implemented.

#### Scenario: Same record in both outputs
- **WHEN** the same object is written twice into two lab folders, once with `--json`
- **THEN** the JSON record and the text output give the same dossier name, tip, base and counts, and the same exit code

#### Scenario: Build without writing
- **WHEN** `construire_dossier` is called on a throwaway repository
- **THEN** it returns the files and fields of the dossier and nothing is written on disk

### Requirement: The tool imports under Python 3.9
The system SHALL keep `tools/dossier_revue.py` importable by Python 3.9: `from __future__ import annotations` as its first import and no 3.10 form evaluated at run time. It SHALL NOT let an annotation crash its import instead of its own exit codes. Untested until implemented.

#### Scenario: 3.9 grammar
- **WHEN** the source is parsed with the Python 3.9 grammar
- **THEN** it parses without error and its first import is `from __future__ import annotations`

### Requirement: The procedure's command forms pass the guards
The system SHALL let the command forms of design D9 (`python3 -I` on the workspace copy of the tool, with each of the three objects) pass the session guard, the npm guard and the pipe guard without a refusal or a flag. The system SHALL NOT, for that, relax any existing refusal of a guard nor change an existing assertion of their tests. Untested until implemented.

#### Scenario: Branch form as a hook
- **WHEN** the session guard is launched as a hook on `python3 -I <workspace>/tools/dossier_revue.py branche <clé> <branche>`
- **THEN** it lets the command through and writes nothing on its error output
