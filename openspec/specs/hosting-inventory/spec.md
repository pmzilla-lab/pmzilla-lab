# hosting-inventory Specification

## Purpose

A closed, checkable inventory of the lab's dependencies on the Mac, tracked as one document: every dependency proved by file and line and classed by destination (server, Mac, no object), with its data class, its secret regime and its blocking prerequisite, so that the hosting steps can be chosen and ordered without finding a dependency on the way and without any real data leaving the Mac.

## Requirements

### Requirement: The inventory is one tracked document with fixed columns

The system SHALL keep the inventory of the lab's dependencies on the Mac in one document tracked by Git, at the place of design D1, with one row per dependency and the nine columns of design D2, in that order: identifier, component, mechanism, proof, destination, data class, portability path, blocking prerequisite, backlog entry.

#### Scenario: Every column filled

- **WHEN** a reviewer reads any row of the inventory
- **THEN** each of the nine columns of design D2 holds a non-empty value

#### Scenario: Unique identifiers

- **WHEN** the reviewer lists the identifiers of all rows
- **THEN** no identifier appears twice

### Requirement: Every dependency is proved by file and line, with no unknown

The system SHALL cite, in the proof column of each row, every occurrence of the dependency as `path:line`, the path relative to the root of the repository; each cited path SHALL exist at the commit of the inventory and each cited line SHALL contain the mechanism named by the row. No cell SHALL hold the label `inconnue`.

#### Scenario: Proof that resolves

- **WHEN** the reviewer opens each `path:line` of a row at the commit of the inventory
- **THEN** the file exists, the line exists and it contains the mechanism named in the row

#### Scenario: No unknown

- **WHEN** the document is searched, case-insensitively, for the label `inconnue`
- **THEN** the search returns zero match

### Requirement: Search patterns are recorded and every occurrence is classified

The system SHALL record, in the inventory, each search pattern of design D3 with the scope it was run on and its count of occurrences at the commit of the inventory, and SHALL classify every occurrence either as cited by a row or as a false positive listed with its reason.

#### Scenario: Count reconciled

- **WHEN** the reviewer adds, for one pattern, the occurrences cited by rows and the false positives listed for it
- **THEN** the sum equals the count recorded for that pattern

#### Scenario: Count replayed

- **WHEN** the reviewer runs a recorded pattern again on the recorded scope at the commit of the inventory
- **THEN** the count obtained equals the count recorded

### Requirement: The whole lab is inventoried and each row is classed by destination

The system SHALL cover the four areas of design D4 (Mothra components, database, workstation dependencies, data flows), each in its own section, and SHALL give each row exactly one destination among `serveur`, `reste sur le Mac` and `sans objet`.

#### Scenario: Four areas present

- **WHEN** the reviewer reads the headings of the inventory
- **THEN** one section exists for each of the four areas of design D4, and each holds at least one row

#### Scenario: Local route between Mothra and the postures

- **WHEN** the reviewer reads the row of the local MCP route between Mothra and the postures
- **THEN** its destination is `reste sur le Mac`

### Requirement: No real data crosses the boundary of the Mac

The system SHALL give each row one data class among `réelle`, `synthétique` and `aucune`; a row of class `réelle` SHALL have the destination `reste sur le Mac` and the portability path `aucune`. The data-flow area SHALL hold one row per flow of design D4, each stating its origin, its destination and whether it crosses the boundary of the Mac (`oui` or `non`); no flow of class `réelle` SHALL state `oui`.

#### Scenario: Team-names extract

- **WHEN** the reviewer reads the row of the neighbouring team-names extract read by Mothra
- **THEN** its data class is `réelle`, its destination `reste sur le Mac` and its portability path `aucune`

#### Scenario: Backups and off-site copy

- **WHEN** the reviewer reads the rows of the backups, the off-site copy and the restore test of the database
- **THEN** each has the data class `réelle`, the destination `reste sur le Mac` and the portability path `aucune`

#### Scenario: Real flow never crosses

- **WHEN** the reviewer filters the data-flow rows on the class `réelle`
- **THEN** every one of them states `non` for the crossing of the boundary

### Requirement: The database is read as text only

The system SHALL draw the database rows from files of the repository only (migrations, compose file, scripts). A fact that the text cannot establish SHALL carry the marker `à confirmer à l'exécution` in its blocking-prerequisite column; such a row is not an unknown. No row SHALL cite a value read in the real database, its rehearsal copy, a backup or a running container.

#### Scenario: Fact only known at run time

- **WHEN** a database fact of design D4 (for example the shared memory actually available to the server) cannot be read in a file of the repository
- **THEN** its row carries the marker `à confirmer à l'exécution` in the blocking-prerequisite column

#### Scenario: Only repository files as proof

- **WHEN** the reviewer reads the proof column of the database rows
- **THEN** every proof is a `path:line` of a file of the repository, and none is a command output, a container or a database

### Requirement: Secrets are classed under the Mac regime and the hosting regime

The system SHALL give each row whose mechanism is a secret two values of design D8: the regime on the Mac today, as the code reads it, with its proof; and the regime at hosting, `gestionnaire de secrets` for the destination `serveur` and `sans objet` for the destination `reste sur le Mac`. A row SHALL NOT give a plain file as the regime at hosting. No row SHALL hold a secret value or any part of one.

#### Scenario: Mothra secret going to the server

- **WHEN** the reviewer reads the row of a secret of Mothra whose destination is `serveur`
- **THEN** its regime on the Mac names the mechanism its proof shows at the commit of the inventory and cites R-20261129-58, and its regime at hosting is `gestionnaire de secrets` and cites R-20261207-127 (3)

#### Scenario: Lab secret staying on the Mac

- **WHEN** the reviewer reads the row of the Jira token used by the lab's tools
- **THEN** its regime on the Mac is the Keychain, with its proof, and its regime at hosting is `sans objet`

#### Scenario: No secret value

- **WHEN** the document is checked for secret values
- **THEN** it holds service names, variable names and paths only, never a value

### Requirement: Constraints on real data are prerequisites, never reopened

The system SHALL fill the blocking-prerequisite column with the register lines of design D5 that apply to the row, or `aucun`. A row whose portability would require changing the masking, the read-only access to Jira, the forbidden project, the real database, `.claude/` or `CLAUDE.md` SHALL have the portability path `aucune`, the mention `renvoyé à l'auteur` and no backlog entry.

#### Scenario: Listening address of Mothra's server

- **WHEN** the reviewer reads the row of the listening address of Mothra's server
- **THEN** its blocking prerequisite cites R-20261029-19 (single sign-on) and R-20261114-103 (review of the masking criterion)

#### Scenario: Settings of the development sessions

- **WHEN** the reviewer reads the rows of `.claude/`
- **THEN** each cites tracked paths only, has the destination `reste sur le Mac`, the portability path `aucune` and no backlog entry

### Requirement: Backlog entries per mechanism and component, for the server only

The system SHALL create one BMAD reserve entry for each pair of mechanism and component whose rows have the destination `serveur` and a portability path other than `aucune`; the entry SHALL list the identifiers of its rows and their blocking prerequisites, and each of these rows SHALL carry the reference of the entry. Every other row SHALL carry `aucune` followed by its reason. No GitHub issue is created.

#### Scenario: Several occurrences of one pair

- **WHEN** two rows share the same mechanism and the same component, both with the destination `serveur`
- **THEN** exactly one entry exists for that pair and both rows carry its reference

#### Scenario: Row staying on the Mac

- **WHEN** a row has the destination `reste sur le Mac`
- **THEN** its backlog column holds `aucune` followed by a reason, and no entry names its identifier

### Requirement: The inventory follows the writing rules of tracked files

The system SHALL write the home folder as `<home>` in every path, SHALL name no person, team, Jira project or domain, SHALL copy no content of the closed paths of `CLAUDE.md`, SHALL describe configuration files (such as `flux.yaml`, `tri.yaml`, `sources.yaml`) by their structure only, never by their values, and SHALL hold no ticket key.

#### Scenario: Home folder

- **WHEN** the document is searched for `/Users/`
- **THEN** the search returns zero match, and paths under the home folder start with `<home>`

#### Scenario: Configuration by structure

- **WHEN** the reviewer reads a row about a configuration file of the lab
- **THEN** it names keys or sections of the file, never a value it holds

#### Scenario: Sensitive names refused

- **WHEN** the inventory is committed while it holds a name of the sensitive-names list
- **THEN** the pre-commit hook refuses the commit

### Requirement: Step 1 changes nothing but the document and the backlog

The system SHALL limit the diff of step 1 to the inventory document, the BMAD reserve entries of design D6 and this change; no code, test, setting, hook, deny rule or database SHALL be modified.

#### Scenario: Diff of the branch

- **WHEN** the reviewer lists the files changed by the branch of step 1 against `main`
- **THEN** every path is the inventory document, a file of the BMAD backlog or a file of this change
