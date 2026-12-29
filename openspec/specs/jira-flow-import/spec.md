# jira-flow-import Specification

## Purpose

Describes the tool that reads API-export CSV files and imports them incrementally into the `flow` schema of the local database (tickets, teams, links, status transitions). The import never prints a ticket key, a team name or a field value. Sources are the tests in `tests/flow_import/` (database tests use a disposable database and are skipped without it).

## Requirements

### Requirement: Incremental ticket upsert
The system SHALL insert the tickets whose latest snapshot has no live row, update a ticket only when a field of its latest snapshot differs from its live row, and leave unchanged tickets alone.

Source: tests/flow_import/test_derivation.py (Derivation); tests/flow_import/test_derivation_base.py (test_un_passage_est_applique_puis_un_second_import_ne_trouve_rien, test_un_champ_modifie_dans_le_dernier_passage_est_mis_a_jour)

#### Scenario: Updated instant alone differs
- **WHEN** the latest snapshot of a ticket differs from its live row only by the updated instant
- **THEN** the difference counts and the ticket is updated

#### Scenario: Reimport
- **WHEN** the import runs twice with no export run in between
- **THEN** the second run changes nothing and prints "raw layer: no new run to apply"

#### Scenario: Older export
- **WHEN** the last export run met a ticket whose updated instant is older than that of its latest snapshot
- **THEN** the export recorded no new snapshot for it (jira-flow-raw-layer), and the import keeps the live row unchanged

#### Scenario: Two files
- **WHEN** two export runs were recorded since the last import, and the second changed the status of a stored ticket
- **THEN** that ticket is updated to its latest snapshot, counted once as updated, and every other ticket counts as unchanged

### Requirement: Tickets absent from the latest export run kept
The system SHALL keep the tickets without a snapshot in the latest export run, and mark them out of the export only under the requirement "Out-of-export mark".

Source: tests/flow_import/test_derivation.py (Derivation)

#### Scenario: Ticket without snapshot in the latest run
- **WHEN** a stored ticket has no snapshot in the latest export run and the import runs without `--mark-absent`
- **THEN** the ticket is kept and carries no out-of-export mark

### Requirement: Import console reports counts only
The system SHALL report on the console counts only: read, inserted, updated, unchanged, teams created, links added, links removed, and the out-of-export line of design D19.

Source: tests/flow_import/test_derivation_base.py (test_equipes_et_liens_comptes)

#### Scenario: Count lines
- **WHEN** an import applies a new export run
- **THEN** the console prints the read, inserted, updated, unchanged, teams created, links added, links removed and out-of-export counts, and nothing else about the tickets

### Requirement: Teams per ticket
The system SHALL create teams on the fly, attribute each ticket to the first team (or none when empty), and store all distinct teams with their positions, writing only the difference when a ticket's teams change and keeping what is unchanged.

Source: tests/flow_import/test_import.py (test_multi_equipes_sans_equipe)

#### Scenario: Team change
- **WHEN** one ticket's teams change from two to one
- **THEN** only that ticket's team rows change and the others are kept

### Requirement: Links without duplicates
The system SHALL add only new links and remove links that disappeared from the latest snapshot, never duplicate a link on a second import, and keep the existing links of a ticket when its latest snapshot does not track links.

Source: tests/flow_import/test_reconstruction.py (test_liens_compares_seulement_quand_ils_sont_suivis, test_liens_non_suivis_gardent_les_derniers_liens); tests/flow_import/test_derivation_base.py (test_equipes_et_liens_comptes)

#### Scenario: Link vanished
- **WHEN** a link has disappeared and another appeared
- **THEN** one is removed and one is added in the counts

### Requirement: Single transaction and failure behavior
The system SHALL perform the import in one transaction that is rolled back on any error, reduce a database error to the name of its type, never print keys or team names in errors, and, when the database is unreachable, print the database connection error with exit code 1.

Source: tests/flow_import/test_import.py (Refus, test_erreur_en_cours_d_import_annule_tout)

#### Scenario: Mid-import failure
- **WHEN** an unexpected error happens after tickets were written
- **THEN** exit code 1, the error type name is printed, no key or team name appears, and no ticket or team remains

### Requirement: Dry run and output hygiene
The system SHALL, with `--dry-run`, compute the same counts in the database and roll back, writing nothing.

Source: tests/flow_import/test_derivation.py (test_essai_a_blanc_annule_et_ne_dit_pas_rien_quand_il_y_a_une_difference); tests/flow_import/test_derivation_base.py (test_essai_a_blanc_n_ecrit_rien)

#### Scenario: Dry run counts
- **WHEN** an import runs with `--dry-run` and then for real
- **THEN** the counts lines are identical and the derived tables are unchanged after the first

### Requirement: Import output names no ticket, team or value
The system SHALL never print a ticket key, team name or field value in any mode or language. English output SHALL be available with `--language en`.

Source: tests/flow_import/test_derivation.py (test_les_sorties_ne_portent_ni_cle_ni_equipe_ni_valeur)

#### Scenario: English
- **WHEN** `--language en` is given
- **THEN** the output includes the "Tickets read" and "Teams created" lines and no transitions line

### Requirement: Out-of-export mark
The system SHALL, with the `--mark-absent` option, set the out-of-export instant (the import instant) on every stored ticket absent from the sightings of the last export run that does not already carry it, and SHALL clear the instant of every ticket sighted in that run, with or without the option.

Source: tests/flow_import/test_derivation.py (Derivation); tests/flow_import/test_derivation_base.py (DerivationEnBase)

#### Scenario: Ticket leaves the export
- **WHEN** a stored ticket is absent from the sightings of the last export run, a complete set, and the option is given
- **THEN** it carries the import instant as out-of-export instant, and the console prints "Tickets out of the export: 1 marked, 0 back"

#### Scenario: Ticket comes back
- **WHEN** a marked ticket is sighted in a later run, even without the option
- **THEN** its mark is cleared and counted as back

#### Scenario: Without the option
- **WHEN** an import runs without the option and a stored ticket is not sighted
- **THEN** no mark is set

### Requirement: Out-of-export mark reported without deletion
The system SHALL report the marked and returned counts with the key phrase of design D19 of the GDPR alignment. It SHALL NOT delete a marked ticket, SHALL NOT move the instant of a ticket already marked, and SHALL NOT print a key.

Source: tests/flow_import/test_derivation.py (Derivation); tests/flow_import/test_derivation_base.py (DerivationEnBase)

#### Scenario: Ticket already marked
- **WHEN** a ticket already marked out of the export is still not sighted and the import runs with `--mark-absent`
- **THEN** the ticket is still stored, its out-of-export instant is unchanged, and the console prints the marked and back counts without any key

### Requirement: Mark only with a complete export set
The system SHALL accept `--mark-absent` only when the last export run searched every named export query of the settings in one run (design D4, confirmed by the author on 2026-10-18; an export with `--query` records a run that is not a complete set). It SHALL NOT combine several `--query` runs into a complete set or look back to an earlier complete run.

Source: tests/flow_import/test_derivation_base.py (test_jeu_incomplet_refuse_sans_rien_ecrire)

#### Scenario: Partial run after a complete one
- **WHEN** a complete export run is followed by a `--query` run, and the option is given
- **THEN** the import is refused with the same two lines as for a partial export run: the earlier complete run is not used

#### Scenario: Files of two days
- **WHEN** each query was searched by a separate `--query` run, on two different days, and the option is given
- **THEN** the import is refused with the same two lines as for a partial export run

### Requirement: Mark refused after a partial export run
When the last export run is a `--query` run, the system SHALL refuse `--mark-absent`: stop with exit code 1, writing nothing, and print the incomplete-set key phrase of design D19 of the GDPR alignment followed by the partial-run phrase of design D4, which tells to run a complete export first. It SHALL NOT name a query in the refusal.

Source: tests/flow_import/test_derivation.py (test_jeu_incomplet_refuse_avant_toute_ecriture; the partial-run phrase by amendment task 14.3)

#### Scenario: One file missing
- **WHEN** two named queries are configured, the last export run searched only one (`--query`), and the option is given
- **THEN** the output holds "incomplete export set: --mark-absent refused" then "last export run limited to one query (--query): run a complete export first, without --query", nothing is written, and the exit code is 1

#### Scenario: French refusal
- **WHEN** the last export run is a `--query` run and the import runs in French with the option
- **THEN** the output holds "dernier passage d'export limité à une requête (--query) : lancez d'abord un passage complet de l'export, sans --query"

### Requirement: Mark refused without any export run
When the raw layer holds no export run, the system SHALL refuse `--mark-absent` the same way as after a partial export run, with the incomplete-set phrase alone.

Source: tests/flow_import/test_derivation.py (test_aucun_passage_avec_l_option_refuse_comme_un_jeu_incomplet)

#### Scenario: No export run
- **WHEN** the raw layer holds no export run and the option is given
- **THEN** the output holds "incomplete export set: --mark-absent refused" without the partial-run line, nothing is written, and the exit code is 1

### Requirement: Tickets past retention not imported
The system SHALL skip the snapshots of tickets resolved longer ago than the retention period, count them with the key phrase of design D19, and SHALL NOT insert or update them.

Source: tests/flow_import/test_derivation.py (test_ticket_resolu_au_dela_de_la_conservation_ignore_et_compte); tests/flow_import/test_derivation_base.py (test_ticket_resolu_au_dela_de_la_conservation_ignore_et_compte)

#### Scenario: Old row
- **WHEN** the latest snapshot of a ticket is resolved before the retention period
- **THEN** the ticket is not inserted or updated by the import and the console prints "tickets past retention, skipped: 1"

### Requirement: Mark refused on an empty export or too many absent tickets
The system SHALL refuse `--mark-absent` with exit code 1, writing nothing, when the last export run holds no sighting or when the tickets to mark exceed the share of stored tickets set by `--max-absent-percent` (which has a default); it SHALL NOT mark part of them.

Source: tests/flow_import/test_derivation.py (test_export_vide_refuse, test_trop_d_absents_refuse_sans_rien_marquer); tests/flow_import/test_derivation_base.py

#### Scenario: Empty export
- **WHEN** the last export run is a complete set with no sighting and the option is given
- **THEN** the output holds "empty export: --mark-absent refused", nothing is written, and the exit code is 1

#### Scenario: Too many absent
- **WHEN** two of four stored tickets are not sighted and the threshold given with the option is below that share
- **THEN** the output says too many tickets are absent, no ticket is marked, and the exit code is 1

### Requirement: Invalid absent percentage refused
The system SHALL refuse an invalid percentage given with `--max-absent-percent` with exit code 2 before any connection.

Source: tests/flow_import/test_derivation.py (test_pourcentage_invalide_refuse_avant_toute_connexion)

#### Scenario: Invalid percentage
- **WHEN** `--max-absent-percent` is given an invalid value
- **THEN** the exit code is 2 and no connection is opened

### Requirement: Import derives from the raw layer without files
The system SHALL, under the import role, in one transaction and with no "applied" state (design D4), bring tickets, their teams and links to each ticket's latest snapshot, and replay the out-of-export marks from the last export run. When nothing changes it SHALL print the no-new-run phrase of design D6 (exit 0). It SHALL refuse an export file and `--history` before any connection (exit 2, phrases of design D6), and SHALL NOT write transitions, history flags or periods.

#### Scenario: One new run
- **WHEN** the export recorded one run and the import runs
- **THEN** the derived tables reflect that run's snapshots, and a second import prints "raw layer: no new run to apply" with exit code 0

#### Scenario: Transitions untouched
- **WHEN** the import runs on a database holding transitions, history flags and periods
- **THEN** none of them is changed

#### Scenario: Export file given
- **WHEN** the import is given an export file
- **THEN** the output holds "export files are no longer read: the import derives from the raw layer", the exit code is 2, and no connection is opened

#### Scenario: History option
- **WHEN** the import is given `--history`
- **THEN** the output holds "--history is retired: the history collection writes the transitions" and the exit code is 2

### Requirement: Gone mark cleared when the export sights the ticket again
The system SHALL, in the import transaction, with or without `--mark-absent`, reset to 0 the not-found counter and clear the gone instant of every ticket marked gone that the last export run sights, and print at every run the count with the key phrase of design D15, the dry run writing nothing. It SHALL NOT change the counter of a ticket not marked gone, delete a ticket, change its transitions or periods, or print a key. Untested until implemented.

#### Scenario: Gone ticket sighted
- **WHEN** a ticket marked gone with a counter of 3 is sighted in the last export run, and the import runs without `--mark-absent`
- **THEN** its counter is 0, it has no gone instant, its transitions are unchanged, and the output holds "tickets marked gone, sighted again by the export: 1"

#### Scenario: Ticket not gone
- **WHEN** a ticket with a counter of 2 and no gone instant is sighted in the last export run
- **THEN** its counter stays 2

#### Scenario: Gone ticket not sighted
- **WHEN** a ticket marked gone is absent from the last export run
- **THEN** its counter and gone instant are unchanged

#### Scenario: Dry run
- **WHEN** the import runs with `--dry-run` and a sighted ticket is marked gone
- **THEN** the output holds the same count line and the ticket keeps its mark

#### Scenario: French
- **WHEN** the import runs in French and one gone ticket is sighted
- **THEN** the output holds "tickets marqués disparus, revus par l'export : 1"

### Requirement: Current versions derived
The system SHALL bring each ticket's live current versions, release date and flag included, to its latest snapshot, in the transaction of the other derived tables; a snapshot without release attributes SHALL give null ones, and one without version tracking SHALL leave the rows unchanged. It SHALL count changes in the field counts, never printing a name, date or flag.

Source: untested until implemented

#### Scenario: Version removed in Jira
- **WHEN** a ticket had two fix versions and its latest snapshot holds one
- **THEN** one row remains for it after the import

#### Scenario: Snapshot without tracking
- **WHEN** the latest snapshot of a ticket has a null versions column
- **THEN** its live rows are not changed and no difference is counted

#### Scenario: Release date set
- **WHEN** the latest snapshot of a ticket gives a release date to a version whose live row has none
- **THEN** the live row carries that date after the import and one difference of the versions field is counted

#### Scenario: Snapshot before release attributes
- **WHEN** the latest snapshot of a ticket holds version names without release attributes
- **THEN** its live rows carry those names with a null date and a null flag

#### Scenario: Output
- **WHEN** the import runs with a distinctive version name and a distinctive release date in a snapshot
- **THEN** neither appears in any output line

### Requirement: The import derives nothing from a forbidden project
The system SHALL, in the derivation and in `--rebuild` with or without `--apply`, ignore every snapshot whose key or project is forbidden (design D1), and SHALL NOT copy into the derived tables a parent, a link source or a link target that is forbidden, from any raw snapshot, written before or after the export lock (design D11), and SHALL print the signal line of design D2 if any is set aside. It SHALL NOT delete or update a row already stored (design D8).

#### Scenario: Forbidden snapshot in the raw layer
- **WHEN** the raw layer holds a SUPX snapshot and a declared snapshot whose parent is SUPX-2, and the import runs then `--rebuild --apply` runs
- **THEN** no SUPX ticket, parent or link is derived, the declared ticket is derived without that parent, and the signal line of design D2 is printed

#### Scenario: Forbidden link ends in a raw snapshot
- **WHEN** the raw layer holds a declared snapshot that links to SUPX-4 and another declared snapshot whose link source is SUPX-5, both written before the lock, and the import runs
- **THEN** no link with a SUPX end is derived, both raw snapshots are unchanged, and the signal line of design D2 is printed

#### Scenario: Existing forbidden row kept
- **WHEN** the derived tables already hold a SUPX row and the import runs
- **THEN** that row is neither deleted nor updated by the import

### Requirement: The import refuses a ban missing from the setting
The system SHALL, in the import, compare the `flow` list of the database with the setting after the connection and before any computation, with `--dry-run`, `--rebuild` and `--seed` too. On a refusal, it SHALL write nothing. An unreadable list of the database SHALL stop it with exit code 1 and the phrase of the export. An accepted import that writes SHALL add to the list the bans of the setting that it lacks, in its own transaction, and SHALL NOT delete any.

#### Scenario: Import refused
- **WHEN** the `flow` list holds `SUPX` and `SUPY`, the setting holds `SUPX`, the raw layer holds a new snapshot of `PRJA-1`, and the import runs
- **THEN** the exit code is 6, the output holds the refusal phrase with 1, 2 and 1, `PRJA-1` is not derived, and the list still holds `SUPX` and `SUPY`

#### Scenario: Dry run and rebuild refused
- **WHEN** the lists are the same and the import runs with `--dry-run`, then `--rebuild`, then `--rebuild --seed --apply`
- **THEN** each run exits with code 6 and the refusal phrase, and writes nothing, seed snapshots included

#### Scenario: Import completes the list
- **WHEN** the `flow` list holds `SUPX`, the setting holds `SUPX` and `SUPY`, and the import runs
- **THEN** the exit code is 0, the list holds `SUPX` and `SUPY`, and no deletion is sent to the database

#### Scenario: Database list unreadable in the import
- **WHEN** reading the `flow` list raises a database error and the import runs in English
- **THEN** the exit code is 1, the output holds "list of project bans unreadable in the database: nothing written" and no detail of the error, and nothing is written

## Open questions

1. The write role used by the import and the rule that only the user runs it are access-control facts documented in code comments; confirm whether to specify them here.
