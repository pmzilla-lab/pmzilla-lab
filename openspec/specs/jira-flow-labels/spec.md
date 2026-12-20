# jira-flow-labels Specification

## Purpose
Describes the declared Jira labels and fix versions: how they are declared in the flow settings, kept by the export, the history collection and the import (never the undeclared ones), counted without being printed, and used by the cycles report for up-merge and Epic Review figures. Sources are the export, history, import, settings and cycles tests cited per requirement.

## Requirements

### Requirement: Declared labels in the flow settings
The system SHALL read the declared labels from the `declared_labels` block of the flow settings, organised by role (`up_merge`, `epic_review`, `pilot_domain`, `ready`, `confirmation`), each role giving a prefix and its declared labels, every declared label starting with its role's prefix. It SHALL NOT accept a role `cycle` (R-20261205-06).

Source: tests/flux_config/test_nouveaux_blocs.py (TestEtiquettesDeclarees). New roles untested until implemented.

#### Scenario: Labels by role
- **WHEN** the block declares an Epic Review role with its prefix and two labels starting with that prefix
- **THEN** the two labels are read as declared labels of the Epic Review role

### Requirement: No declared-labels block, no label
Without the `declared_labels` block, the system SHALL read and store no label.

Source: tests/export_jira_api/test_referentiel_et_etiquettes.py (test_sans_bloc_aucune_colonne_d_etiquette_meme_si_le_ticket_en_porte)

#### Scenario: No block
- **WHEN** the settings have no declared-labels block
- **THEN** the export requests no label and writes no declared-label column

### Requirement: Number of labels per declared role
The up-merge role SHALL declare exactly the legal and the hotfix label; the `pilot_domain` role SHALL declare exactly one label; the `ready` role SHALL declare at most one label, an empty or absent value being read as not configured without message.

Source: tests/flux_config/test_nouveaux_blocs.py (TestEtiquettesDeclarees). New roles untested until implemented.

#### Scenario: Ready label not chosen yet
- **WHEN** the `ready` role holds an empty value
- **THEN** the block is read without message and the Ready label is not configured

### Requirement: Malformed declared-labels block stops the reading tool
The system SHALL read the declared-labels block with the strict loader; an unknown role, the former role `cycle` included, a label outside its prefix or a label declared twice SHALL stop the reading tool with exit code 1, naming the key path and line, never a value.

Source: tests/flux_config/test_nouveaux_blocs.py (TestEtiquettesDeclarees)

#### Scenario: Label outside its prefix
- **WHEN** an Epic Review label does not start with the Epic Review prefix
- **THEN** the tool stops with exit code 1, names the key path and line, and does not echo the label

### Requirement: Declared-label rule broken stops the reading tool
An up-merge role without both labels, a `pilot_domain` role without exactly one label, a `ready` role with more than one label, a confirmation label without its meaning, or a `cycle_keys` key in any role SHALL stop the reading tool with exit code 1, naming the key path and line, never a value.

Source: tests/flux_config/test_nouveaux_blocs.py (TestEtiquettesDeclarees). New roles untested until implemented.

#### Scenario: Two domain labels
- **WHEN** the `pilot_domain` role declares two labels
- **THEN** the tool stops with exit code 1, names the key path and line, and echoes neither label

#### Scenario: Unknown cycle key
- **WHEN** a role of the block holds a `cycle_keys` key naming a cycle key
- **THEN** the tool stops with exit code 1, names the key path and line, and echoes neither the label nor the key

### Requirement: Only declared labels are stored
The system SHALL keep, from the labels of a ticket read through the API, only the declared ones: the history collection SHALL keep only the add and remove events and the current values of declared labels, and SHALL store only periods of declared labels.

Source: tests/history_jira/test_collecte_etendue.py; tests/history_jira/test_magasin_base.py (skipped without the disposable database)

#### Scenario: Cache events
- **WHEN** the changelog adds an undeclared label and removes a declared one
- **THEN** the stored periods reflect only the removal of the declared label, with its instant

### Requirement: Export requests no labels field
The export SHALL NOT request the labels field (design D5 of the database-only change).

Source: tests/export_jira_api/test_export_jira_api.py (NouveauxComportements.test_champs_demandes_sans_etiquette_ni_version)

#### Scenario: Requested fields
- **WHEN** the export queries the Jira API
- **THEN** the requested fields hold no labels field

### Requirement: Undeclared labels discarded, never written or printed
Undeclared labels SHALL be discarded in memory after counting. The system SHALL NOT write all the labels of a ticket to a file or the database, and SHALL NOT print a label.

Source: tests/export_jira_api/test_export_jira_api.py (NouveauxComportements.test_champs_demandes_sans_etiquette_ni_version); tests/history_jira/test_collecte_etendue.py; tests/history_jira/test_magasin_base.py

#### Scenario: Mixed labels
- **WHEN** a ticket carries one declared Epic Review label and two undeclared labels
- **THEN** the export requests no label, the history collection stores a period for the declared label alone, and neither the database nor the console holds the two others

### Requirement: Look-alike labels counted, never listed
The system SHALL count, at export, the distinct undeclared labels that start with a declared prefix and the tickets carrying them, and print the look-alike key phrase of design D19 with the count. It SHALL NOT print, write or store those labels.

Source: tests/export_jira_api/test_referentiel_et_etiquettes.py (EtiquettesProches)

#### Scenario: Renamed label in the application
- **WHEN** a ticket carries a label that starts with the Epic Review prefix but is not declared
- **THEN** the console prints "undeclared labels with a declared prefix: 1" and no label text

### Requirement: Jira labels only
The system SHALL read labels only from Jira issues through the Jira API and SHALL NOT call a Confluence API or read a Confluence page. Every report section built on labels SHALL name them "Jira labels" in English and "étiquettes Jira" in French. The system SHALL stay read-only towards Jira: it SHALL NOT add, remove or rename a label or a fix version.

Source: tests/export_jira_api/test_referentiel_et_etiquettes.py (JiraSeulement); wording untested

#### Scenario: Calls recorded
- **WHEN** an export and a history collection run against the fake server
- **THEN** every recorded call is a read of the Jira API, none targets a Confluence path, and none is a write method

#### Scenario: Report wording
- **WHEN** a report section built on labels is written in English
- **THEN** it is titled with "Jira labels"

### Requirement: Fix versions stored with their periods
The system SHALL read, in the history collection, the add and remove events and the current fix versions of each ticket it queries, and store in the database the version periods of each ticket; the export SHALL NOT request the fix versions (design D5 of the database-only change).

Source: tests/history_jira/test_collecte_etendue.py; tests/history_jira/test_magasin_base.py (skipped without the disposable database)

#### Scenario: Version moved
- **WHEN** a ticket's fix version is changed from one version to another
- **THEN** the database holds a closed period for the first and an open period for the second, and the console shows counts only

### Requirement: Version names never printed nor reported
The system SHALL NOT print a version name and SHALL NOT write a version name in a report.

Source: tests/history_jira/test_collecte_etendue.py; tests/history_jira/test_magasin_base.py (skipped without the disposable database)

#### Scenario: Report on a versioned ticket
- **WHEN** a report covers a ticket that has a fix version
- **THEN** the report holds no version name, and the console prints no version name

### Requirement: Exactly one up-merge label
The system SHALL count, at export, the tickets that currently carry both declared up-merge labels, and print the two-labels key phrase of design D19 with the count. It SHALL NOT list the tickets, nor pick one of the two labels for them.

Source: tests/export_jira_api/test_referentiel_et_etiquettes.py

#### Scenario: Two labels
- **WHEN** one ticket carries the legal and the hotfix up-merge labels
- **THEN** the console prints "up-merge items with two labels: 1" and no key

### Requirement: Confirmation meanings of labels
Each confirmation label SHALL declare its meaning, taken in or not taken in. The system SHALL NOT deduce a meaning from the text of a label.

Source: tests/flux_config/test_nouveaux_blocs.py (TestEtiquettesDeclarees)

#### Scenario: Confirmation without a meaning
- **WHEN** a confirmation label declares no meaning
- **THEN** the reading tool stops with exit code 1, names the key path and line, and does not echo the label
