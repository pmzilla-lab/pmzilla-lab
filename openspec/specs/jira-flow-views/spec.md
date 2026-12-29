# jira-flow-views Specification

## Purpose

Describes the aggregated-views reader, the only route the assistant has to Jira data in the database: it shows a closed list of aggregated views (flow views by team, team-name views, story quality views, the fix version share view) with small count cells masked. Sources are `tests/flow_views/test_flow_views.py` and `tests/flow_views/test_langue.py`.

## Requirements

### Requirement: Closed list of views
The system SHALL offer `list` (the available views with their description, the current masking threshold and the masking marker) and `show <view>`. The title of `list` giving the configured threshold and the masking marker is untested (suite tests/flow_views).

Source: tests/flow_views/test_flow_views.py (test_liste_des_vues, VuesDeQualite, VuesDesNomsDEquipe)

#### Scenario: Listing
- **WHEN** `list` is run, in French or in English
- **THEN** every known view appears, the three quality views and the two team-name views included with a description in that language, and the exit code is 0

### Requirement: Known views
The system SHALL accept only the known views: the four flow views, the two team-name views, the fix version share view, the version quality photo view, the fix version lag view, the delivery fields coverage view and the three story quality views, and the Mothra views of the scenarios "Mothra views" and "Mothra views of slice 2".

#### Scenario: Mothra views
- **WHEN** the known views are listed from Mothra slice 1
- **THEN** they also hold the six aggregated views (five per team and quarter, and the unplanned share view per quarter for the product, mothra-slices design D33) and, under the exception F12 (mothra-slices design D35), the view of created and done items per team and closed quarter for the product scope

#### Scenario: Mothra views of slice 2
- **WHEN** the known views are listed after the migration of slice 2
- **THEN** they also hold the backlog size and age view and the per-team unplanned share view, and a table name is still refused before any connection

#### Scenario: Views of the migrations
- **WHEN** the known views are compared with the migrations
- **THEN** the four flow views are those of the flow migration, the two team-name views those of migration `0014`, the share view that of migration `0018`, the photo and lag views those of the photo views migration, the coverage view that of the delivery fields view migration, the three quality views those of the quality migration, from slice 1 the six aggregated views those of the slice 1 migration and, from slice 2, the two views of the slice 2 migration

Source: tests/flow_views (test_flow_views.py, test_part_fix_version.py); photo, lag and coverage views untested until implemented; six views untested (slice 1); views of the exception F12 untested; views of slice 2: tests/flow_views/test_vues_tranche2.py, tests/flow_views/test_contrat_vues.py

### Requirement: Unknown view refused
Any other name (a table name of either schema, a schema-qualified name, a name in another case, injection text or empty) SHALL be refused before any database connection, with exit code 1 and an "unknown view" message, and the reader SHALL raise an error for it.

Source: tests/flow_views/test_flow_views.py (test_vue_inconnue_refusee_avant_toute_connexion, VuesDeQualite)

#### Scenario: Unknown view
- **WHEN** `show issues` or `show teams` is run
- **THEN** exit code 1, "unknown view" on stderr, and no connection is opened

#### Scenario: Quality table name refused
- **WHEN** `show contents`, `show quality.quality_by_team` or a quality view name in upper case is run
- **THEN** exit code 1, "unknown view" on stderr, and no connection is opened

### Requirement: Listing language and structured cells
The listing SHALL describe the quality views, the team-name views and the aggregated views in the message language. Count columns SHALL be returned by a service function as structured cells, a masked cell carrying its reason and threshold (scenarios below), and `show` SHALL only format them.

Source: tests/flow_views/test_flow_views.py (VuesDeQualite, VuesDesNomsDEquipe); tests/flow_views/test_langue.py (test_liste_des_vues_dans_chaque_langue); cell of design D3 untested

#### Scenario: Structured masked cell
- **WHEN** a count of 3 is read from a team-name view with the threshold at 5
- **THEN** the service function returns the cell with no value, the reason "under_threshold" and the threshold 5, and `show` prints it as "masqué" ("masked" in English) while the Jira team identifier of the same row is printed as stored

#### Scenario: Cell of design D3
- **WHEN** the reader reads the contract (later slice) and a count of 3 is read with the threshold at 5
- **THEN** the service function returns the cell of mothra-slices design D3, `{ "state": "masked", "threshold": 5 }`, with no value property: from then on every masked cell is that cell and never carries a value, and `show` prints it as before

#### Scenario: Identifier and team type never masked
- **WHEN** a row of a view holds a masked count
- **THEN** the Jira team identifier and the team type of that row are never masked

### Requirement: Dedicated view role
The system SHALL connect only under a views role whose rights are limited to views: the flow views role for the flow, team-name and aggregated per team and quarter views, in the flow schema, and the quality views role for the quality views, in the quality schema.

Source: tests/flow_views/test_flow_views.py (test_connexion_sous_le_seul_role_des_vues, VuesDeQualite, VuesDesNomsDEquipe, AvecBase); six views untested (slice 1)

#### Scenario: Role per view
- **WHEN** each of the views is read
- **THEN** the flow views, the fix version share view, the team-name views and the aggregated per team and quarter views are read under the flow views role in the flow schema, and the quality views under the quality views role in the quality schema

### Requirement: Unreachable database reported
The system SHALL print the database error with exit code 1 when the database is unreachable.

Source: tests/flow_views/test_flow_views.py (test_connexion_sous_le_seul_role_des_vues); tests/flow_views/test_langue.py (test_erreur_de_base_dans_chaque_langue)

#### Scenario: Unreachable database
- **WHEN** the connection fails
- **THEN** the error message is shown and the exit code is 1

### Requirement: Views roles read no table
Through these roles the system SHALL NOT be able to read the ticket table, nor any table of the `quality` schema. The count columns of the quality views SHALL be masked like the flow counts, and the single-PO flag SHALL never be masked.

Source: tests/flow_views/test_flow_views.py (test_le_chemin_de_lecture_ne_permet_pas_de_lire_une_table, VuesDeQualite, AvecBase.test_le_role_des_vues_de_qualite_lit_les_vues_et_aucune_table)

#### Scenario: Table access
- **WHEN** a direct query of the ticket table is tried under the role
- **THEN** the database refuses for insufficient privilege

#### Scenario: Quality table access
- **WHEN** a direct query of the quality contents or items table, or of the ticket table, is tried under the quality views role
- **THEN** the database refuses for insufficient privilege

#### Scenario: Masked quality counts
- **WHEN** a coverage row holds counts under the threshold and a single-PO flag
- **THEN** the counts are shown as "masqué" ("masked" in English) and the flag is shown as it is

### Requirement: Small-cell masking
The system SHALL write a count cell (tickets, links and the quality counts) smaller than the threshold as "masqué" in French and "masked" in English, show larger values unchanged, never print a ticket key, and print a "no rows" text for an empty view. Only count columns SHALL be masked.

#### Scenario: End to end
- **WHEN** a view has a team with 12 tickets and a team with 2
- **THEN** the first shows 12 and the second "masqué", and no ticket key appears

Source: tests/flow_views/test_flow_views.py (SansBase, SurvivantsDeMutation, AvecBase.test_lecture_et_masquage_de_bout_en_bout); tests/flow_views/test_langue.py (test_seuil_releve_rappele_dans_chaque_langue)

### Requirement: Missing value masked
The system SHALL mask a missing value with the same marker, so a count the view itself masked, including by its complementary masking, is shown like a count under the threshold: a masked cell can hide a count of five or more, and nothing SHALL say which.

#### Scenario: Missing value
- **WHEN** a count column holds no value
- **THEN** the cell is shown as "masqué" ("masked" in English), like a count under the threshold

Source: tests/flow_views/test_flow_views.py (test_masquage_et_rendu; cellule on a null count)

### Requirement: Effective threshold
The effective threshold SHALL never be below five: it is the highest of the floor, the settings value (a lower or unreadable setting falls back to the floor, an unreadable one with a warning on stderr; absent file gives the floor) and the optional `--min-cell` value, and a `--min-cell` below the floor SHALL print a notice that the floor is applied.

#### Scenario: Threshold never lowered
- **WHEN** the setting is 2 or the option is 1
- **THEN** the effective threshold is 5

Source: tests/flow_views/test_flow_views.py (SansBase, SurvivantsDeMutation); tests/flow_views/test_langue.py (test_seuil_releve_sous_le_plancher_dans_chaque_langue)

### Requirement: Settings under the content root
The settings value SHALL be read from `Flux-Lab/flux.yaml` under the content root resolved by the shared path module, never under the code root; when that root cannot be found, the run SHALL stop with the shared message and exit code 78, never falling back to the floor.

#### Scenario: Setting under the content root
- **WHEN** the content root holds `Flux-Lab/flux.yaml` with a threshold of 9 and the code root holds none
- **THEN** the configured threshold is 9

#### Scenario: Content root missing
- **WHEN** the content root points to a missing folder
- **THEN** the run stops with exit code 78 instead of using the floor

Source: tests/flow_views/test_flow_views.py (SansBase, SurvivantsDeMutation)

### Requirement: Raised threshold reminder
When the effective threshold is above five, `show` SHALL recall it once on stderr with the marker; at the floor it SHALL print no reminder.

#### Scenario: Raised threshold
- **WHEN** `--min-cell 20` is given
- **THEN** a cell of 12 tickets displays as "masqué", and stderr recalls once that the threshold is 20 tickets

#### Scenario: Floor without reminder
- **WHEN** `show` runs without the option and with a readable setting, so the threshold is at the floor
- **THEN** nothing is printed on stderr

Source: tests/flow_views/test_flow_views.py (SansBase, SurvivantsDeMutation); tests/flow_views/test_langue.py (test_seuil_releve_rappele_dans_chaque_langue)

### Requirement: Read only
The system SHALL write nothing and SHALL display tables with aligned columns and a separator line. The rows of the flow and team-name views SHALL be sorted by their values. The rows of the three story quality views SHALL come in the order of team, item kind and criterion code (the product view, which has no team column: item kind and criterion code), never in the order of a count, whatever the counts (design D15 of change story-quality-audit, M3 (a)).

#### Scenario: Rendering
- **WHEN** a table with masked cells is rendered
- **THEN** columns are aligned and masked cells appear as "masqué" ("masked" in English)

#### Scenario: Quality view order
- **WHEN** `show quality_by_team` runs on a fixture whose counts would reverse the order if the rows were sorted by a count
- **THEN** the rows come in the order of team, item kind and criterion code

#### Scenario: Product view order
- **WHEN** `show quality_by_product` runs on the same kind of fixture
- **THEN** the rows come in the order of item kind and criterion code

Source: tools/flow_views.py (rendre, main); tests/flow_views/test_flow_views.py (test_masquage_et_rendu; VuesDeQualite: test_les_lignes_des_vues_de_qualite_sont_dans_l_ordre_equipe_genre_code_jamais_celui_d_un_compte, test_l_ordre_de_la_vue_du_produit_est_genre_puis_code, test_l_ordre_de_la_couverture_est_equipe_puis_genre)

### Requirement: Message language
The system SHALL accept the `--language fr|en` option, print its messages in French by default and in English with `--language en`: the listing header and view descriptions, the unknown-view message (which lists the available views), the database error, the notice that the threshold is raised to the floor, the reminder of a raised threshold, the "no rows" text and the masking marker ("masqué" in French, "masked" in English). An English run SHALL NOT print the French messages.

#### Scenario: English messages
- **WHEN** `list` runs with `--language en`
- **THEN** the descriptions and notices are printed in English, every known view is listed, and the French header does not appear

#### Scenario: Unknown view in English
- **WHEN** `show issues` runs with `--language en`
- **THEN** the exit code is 1, stderr names the unknown view and the available views in English, and no connection is opened

#### Scenario: French by default
- **WHEN** no language is given
- **THEN** the unknown-view message, the database error and the threshold notice are in French

#### Scenario: Marker in each language
- **WHEN** a view with a masked cell is rendered in French and in English
- **THEN** the cell reads "masqué" in French and "masked" in English

Source: tests/flow_views/test_langue.py

### Requirement: Fix version share view
The system SHALL provide the view `v_team_fix_version_share`: per team and calendar quarter of resolution, over the last three closed quarters (the running quarter left out), finished items (type `Epic` and tickets out of the export left out), those with a current fix version, and the share in percent, plus a product line. It SHALL show no version name and no key, and be read under the flow views role only.

Source: tests/db/test_flow_fix_version_share.py

#### Scenario: One team, one quarter
- **WHEN** a team resolved 10 items in a quarter and 8 carry a fix version
- **THEN** the row shows 10, 8 and 80

#### Scenario: Old quarter
- **WHEN** an item was resolved four quarters ago
- **THEN** it is in no row

#### Scenario: Current quarter
- **WHEN** an item was resolved in the current quarter
- **THEN** it is in no row

### Requirement: Fix version share masking
The system SHALL mask, inside the view, a team cell under 5 items, and the count with a version and the share when the count with or without a version is under 5. It SHALL mask the product cells of a quarter when the masked team cells are exactly one, or add up to under 5 items, or under 5 with or without a version.

Source: tests/db/test_flow_fix_version_share.py (test_masquage_sous_cinq, test_masquage_complementaire, test_masquage_de_la_ligne_produit)

#### Scenario: Small team
- **WHEN** a team resolved 3 items in a quarter
- **THEN** its items, with-version count and share are null

#### Scenario: Four without a version
- **WHEN** a team resolved 20 items and 4 have no fix version
- **THEN** its items show 20 and its with-version count and share are null

#### Scenario: Product line recovered by difference
- **WHEN** exactly one team of a quarter is masked
- **THEN** the product cells of that quarter are null

### Requirement: Fix version lower bound
The system SHALL publish in `with_fix_version_min` the items minus 4 for a team and quarter whose items are visible and with fewer than 5 items lacking a version, null otherwise and for the product line. It SHALL give no exact count, alone or by difference with the product line.

Source: tests/db/test_flow_fix_version_share.py (test_borne_basse_publiee_sans_valeur_exacte, test_deux_equipes_a_borne_ne_redonnent_pas_de_valeur_exacte)

#### Scenario: High share
- **WHEN** a team resolved 20 items and 18 carry a fix version
- **THEN** its with-version count and share are null and its lower bound is 16

### Requirement: Homogeneity reading
The system SHALL provide `version-share [--floor N]` (default 80), which reads the view and prints one outcome: homogeneous over the three completed quarters, homogeneous since a quarter start, or not homogeneous. The current quarter never counts. A team whose quarters are all masked, or not all present and readable for the first outcome, SHALL be left out as not established.

Source: tests/flow_views/test_part_fix_version.py (Verdict, QuatreTrimestresTermines)

#### Scenario: Since a date
- **WHEN** every team meets the floor from the second quarter on and one team does not before
- **THEN** the outcome is "homogeneous since" the start of that second quarter

#### Scenario: Not homogeneous
- **WHEN** a team's last unmasked quarter is under the floor
- **THEN** the outcome is "not homogeneous"

#### Scenario: Masked quarter
- **WHEN** a team has a masked quarter and meets the floor in the others
- **THEN** it is not established and the other teams decide the outcome

#### Scenario: Three completed quarters
- **WHEN** every team meets the floor in each of the three completed quarters
- **THEN** the outcome names the three completed quarters, never four

### Requirement: Bound and no-team line in the reading
The system SHALL read a published lower bound as above the floor for that quarter when bound over items reaches it, else as not established. It SHALL leave the "(sans équipe)" line out of the outcome and print it on its own line.

Source: tests/flow_views/test_part_fix_version.py (BorneBasse, SansEquipe)

#### Scenario: Bound at the floor
- **WHEN** a team's quarters hold the bound 16 of 20 items and the floor is 80
- **THEN** the team is above the floor for those quarters

#### Scenario: No-team line
- **WHEN** the view holds a "(sans équipe)" line
- **THEN** the outcome ignores it and its own line shows its share, bound or masked

### Requirement: Share columns masked with the counts
The system SHALL mask the items and with-version counts of the share view like the other count columns when the reader threshold is raised, the share of a row whenever its items, with or without counts fall under it, and the product line of a quarter whose masked team cells would be recovered by difference. It SHALL recall a raised threshold on the error output.

Source: tests/flow_views/test_part_fix_version.py (Masquage, test_seuil_releve_rappele_sur_la_sortie_d_erreur)

#### Scenario: Raised threshold
- **WHEN** the threshold is raised to 10 and a row holds 12 items, 9 with a version
- **THEN** the with-version count and the share are shown "masqué"

#### Scenario: Product line at a raised threshold
- **WHEN** the threshold is raised to 10 and one team of a quarter holds 7 items
- **THEN** the product line of that quarter is shown "masqué"

### Requirement: Photo view shows coverage only before N
The system SHALL provide the view `v_version_quality_photo`, which returns, while no N is adopted, one coverage row per photo run and week (source, coverage, week, photo instant) and no team, version, count or share. It SHALL be read under the flow views role only and show no version name or key.

Source: untested until implemented

#### Scenario: Before N
- **WHEN** the store holds a reconstruction of ten weeks and one live photo, and the register of N is empty
- **THEN** the view returns eleven coverage rows, with their source and coverage, and no count column holds a value

### Requirement: No count exposed before N
The system SHALL fail its tests when the photo view returns a count or a share while the register of N is empty, for every count and share column of design D14. It SHALL NOT expose a count by any column, row kind or product line before N.

Source: untested until implemented

#### Scenario: Guard test
- **WHEN** a disposable database holds photos with counts of 5 and more and no adopted N, and the view is read under the flow views role
- **THEN** every count and share column is null on every row, and the test fails if one is not

### Requirement: Photo view shows the retained weeks after N
After an adoption of N, the system SHALL return counts only for the week starting N weeks before the release week of each version with a release date, with N and its adoption date, plus the coverage rows. A version with a null release date SHALL have no retained week and no count.

Source: untested until implemented

#### Scenario: Release dates still null
- **WHEN** N is adopted and every release date of the register is null
- **THEN** the view returns the coverage rows only, and no count

#### Scenario: Retained week
- **WHEN** N is 6 and a version's release week starts on a given Monday
- **THEN** only the photo rows of the week starting six weeks earlier carry counts for that version

### Requirement: Photo view shows a modified N
The system SHALL expose on every row of the photo view `n_modified_after_reading`, true as soon as the register holds more than one adoption, and the previous N with its adoption date, null with a single adoption. It SHALL NOT expose the reason of an adoption.

Source: untested until implemented

#### Scenario: One adoption
- **WHEN** N was adopted once
- **THEN** every row shows `n_modified_after_reading` false and no previous N

#### Scenario: Second adoption
- **WHEN** N was adopted at 6 weeks, then at 8 weeks with a reason
- **THEN** every row, coverage rows included, shows `n_modified_after_reading` true, the previous N 6 and its adoption date, and no reason

### Requirement: Photo view masking on the retained weeks
On the retained weeks, the system SHALL mask a count under 5. In each pair (part, whole) of design D11, it SHALL mask the part when the part or the whole minus the part is under 5. It SHALL mask the product cells of a retained week when its masked team cells, zeros included, are exactly one or add up to under 5.

Source: untested until implemented

#### Scenario: Recovered by difference
- **WHEN** a team's retained row holds 20 defects found and 17 still open
- **THEN** the open count is null and the found count shows 20

#### Scenario: Product line recovered by difference
- **WHEN** exactly one team cell of a retained week and version is masked
- **THEN** the product cells of that week and version are null

#### Scenario: Zero recovered by difference
- **WHEN** a team's retained row holds 0 reopened defects and the other team cells of that week and version are visible
- **THEN** the team's reopened cell is null and the product's reopened cell is null, since a masked zero counts as a masked cell

### Requirement: Defects without affects version masked as a row to complete
The system SHALL treat "defects created = without affects + defects found by version" as a row to complete: when the masked cells (without affects, hidden version terms) are exactly one or add up to under 5, it SHALL mask the smallest visible cell of the row too, with the shares, on team and product lines alike (design D18-D).

Source: untested until implemented

#### Scenario: One hidden version
- **WHEN** a team holds in a retained week 40 defects created, 15 without affects version and two versions with 20 and 3 defects found
- **THEN** the hidden term (3) makes the masked cells exactly one: the team's defects without affects version and its share are null, and the defects created show

#### Scenario: Defect with two affects versions
- **WHEN** a defect carries two affects versions
- **THEN** it counts once in each version found, and the masking rule above still applies

#### Scenario: Raised threshold, terms masked by the view
- **WHEN** the view shows 40 defects created, 12 without affects version, a version with 20 found, and masks two versions of 4 found each, and the reader raises the threshold to 10
- **THEN** the hidden sum is 40 - 12 - 20 = 8, under 10, with two hidden terms: the defects without affects version are masked, and so is their share

#### Scenario: Known limit, defects with several affects versions
- **WHEN** a whole row is published (created, without affects version, found by version)
- **THEN** the number of defects with several affects versions is readable by difference (sum of the found minus created plus without affects); it is not a cell and may be under 5, an accepted limit (design, Risks)

### Requirement: Raised threshold on the product line
When the reader raises the threshold, the system SHALL count, for a product cell, every team cell not visible at that threshold, those masked by the view included, and use the product minus the visible team cells as their sum.

Source: untested until implemented

#### Scenario: Two cells masked by the view
- **WHEN** two team cells masked by the view add up to 7 and the threshold is raised to 10
- **THEN** the product cell is masked

### Requirement: Shares of the photo view
On the retained weeks, the system SHALL compute in the view the share of throughput in correction and the share of defects without affects version, in percent, masked with their part or whole. It SHALL NOT add defects found and defects corrected.

Source: untested until implemented

#### Scenario: Share in correction
- **WHEN** a team's retained version-free row holds 20 resolved items, 6 of them defects
- **THEN** the view shows a share in correction of 30

### Requirement: Fix version lag view
The system SHALL provide the view `v_team_fix_version_lag`: per team and quarter of resolution, over the last three closed quarters, resolved items with a current fix version (type `Epic` and tickets out of the export left out), by delay from resolution to the first fix version addition in four buckets, and those without history. It SHALL be readable whether N is adopted or not.

Source: untested until implemented

#### Scenario: Fix version set at release preparation
- **WHEN** a team resolved 10 items in a quarter, each getting its first fix version 40 days after resolution
- **THEN** its row shows 10 items and 10 in the bucket "later"

#### Scenario: Older quarter
- **WHEN** an item with a fix version was resolved four quarters ago
- **THEN** it is in no row of the lag view

### Requirement: Fix version lag masking
The system SHALL mask in the lag view a cell under 5, and the smallest visible bucket of a row when its masked buckets, zeros included, are exactly one or add up to under 5. It SHALL show a team-quarter row only when the detail of the share view is visible for the same team and quarter, and a product bucket only when every team cell of its column is visible (design D18). It SHALL show no version name or key.

Source: untested until implemented

#### Scenario: One small bucket
- **WHEN** a team's row holds 12 items, 3 of them before resolution and 9 later
- **THEN** both bucket cells are null and the item count shows 12

#### Scenario: Zero buckets
- **WHEN** a team's row holds 10 items, all of them later
- **THEN** the item count shows 10 and every bucket cell is null, since the four zero buckets are masked and the visible one would give them back by difference

#### Scenario: Product bucket masked by a team cell
- **WHEN** a team's row holds 13 items, 2 before resolution and 11 within 7 days, and the other teams' cells are visible
- **THEN** no product bucket cell is visible and the product line never has exactly one masked bucket while its items are visible

#### Scenario: Row hidden by the share
- **WHEN** a team resolved 20 items in a quarter, 18 with a fix version, so that the share view masks the count 18 (2 without fix version, under 5)
- **THEN** the lag view shows no cell of that team-quarter row (items included) and none of the product row of the quarter

#### Scenario: Four teams, columns b1 to b5
- **WHEN** four teams hold A = [10, 2, 20, 20, 20], B = [10, 1, 20, 20, 20], C = [20, 20, 2, 10, 20] and D = [20, 20, 1, 10, 20] in the five buckets, every share detail being visible
- **THEN** each team masks its small number and its smallest visible bucket, the product buckets of columns 1 to 4 are masked, and column 5 (visible in every team) stays: A2 + B2 is never recoverable

### Requirement: Delivery fields coverage view
The system SHALL provide the view `v_team_delivery_fields_coverage` (design D9 of change jira-delivery-fields): per team, quarter of resolution over the last three closed quarters and item kind, epics on their own rows, the finished items and the items with each delivery field filled. It SHALL show no version, sprint, option value or key, and SHALL be read under the flow views role only.

#### Scenario: One team, one quarter
- **WHEN** a team resolved 12 stories in a quarter, 7 of them with a sprint
- **THEN** its story row shows 12 items and 7 with a sprint

#### Scenario: Epics apart
- **WHEN** a team resolved 6 stories and 8 epics in a quarter
- **THEN** the stories and the epics are counted on two rows of their item kind

#### Scenario: Running quarter
- **WHEN** a team resolved stories in the running quarter only
- **THEN** the coverage view has no row for that team

### Requirement: Coverage view masking
The system SHALL mask inside the coverage view an item count under 5, and a filled count when the filled or the unfilled count is under 5. The reader SHALL return these cells as structured masked cells with the reason `under_threshold` and the threshold.

#### Scenario: Few items with a sprint
- **WHEN** a team resolved 12 items in a quarter, 3 of them with a sprint
- **THEN** its items show 12, and the reader returns the sprint cell masked with the reason `under_threshold`

#### Scenario: Few items without a field
- **WHEN** a team resolved 20 items in a quarter, 18 of them with a target version
- **THEN** the target version cell is masked, since the unfilled count is under 5

### Requirement: Quarter views read the last three closed quarters
Every quarter view SHALL cover the last three closed quarters before the UTC quarter of the reading instant, read from `flow.closed_quarter_starts`. It SHALL NOT show the running quarter, a fourth quarter or an inline window. The oldest start SHALL never be older than the reading instant minus the maximum retention period plus one day.

Source: untested until implemented (tasks 2.1, 2.2)

#### Scenario: Running quarter left out
- **WHEN** an item was resolved in the running quarter
- **THEN** it is in no row of any quarter view

#### Scenario: Fourth closed quarter left out
- **WHEN** an item was resolved four quarters before the running quarter
- **THEN** it is in no row of any quarter view

#### Scenario: Window bound on every day
- **WHEN** the window function is evaluated for every UTC day from 2027 to 2030, a leap year included
- **THEN** it gives three quarter starts, none of them the running quarter, and the oldest is never older than that day minus the maximum retention period plus one day

#### Scenario: No inline four-quarter window
- **WHEN** the latest definition of each quarter view is read without a database
- **THEN** none holds a four-quarter series, and each reads its quarters from the window function

### Requirement: Declared limit of the oldest quarter
The system SHALL state in the help of each quarter view (the view's comment, its description in `list` and the help text) that the oldest of the three quarters may lose at most one day and a few hours on the last days of a quarter (about 1 %). It SHALL NOT mask or withhold that quarter for this reason.

Source: untested until implemented (tasks 2.1, 2.2)

#### Scenario: Help in French
- **WHEN** `list` runs in French
- **THEN** the description of each quarter view holds « le plus ancien des trois trimestres peut perdre au plus un jour et quelques heures les derniers jours d'un trimestre (environ 1 %) »

#### Scenario: Last day of a quarter
- **WHEN** the views are read on the last UTC day of a quarter
- **THEN** the oldest quarter is shown with its rows, unmasked by this rule

### Requirement: Grouped row of the last three quarters
The system SHALL give, in the lead time, cycle time and throughput view, one grouped row per team: its counts are the sums of the three quarterly counts shown, its statistics are computed over the items of those quarters. Each count of the grouped row SHALL be masked as soon as one quarterly cell of its series is masked (scenario "Masked series"). Its other masking rules SHALL be unchanged, the series having three terms.

#### Scenario: Nothing published or pooled outside the rule
- **WHEN** a grouped count is computed
- **THEN** no grouped count whose series has a masked quarter is published, whatever the sum of the masked quarters, and no quarter that the view does not show is pooled

#### Scenario: Masked series
- **WHEN** one quarterly cell of the series of a grouped count is masked
- **THEN** that count (throughput, items_lt, items_ct, items without commitment or items_old) is masked, in the view read directly as in the reader (design D1); a readable quarterly zero of items without commitment (throughput and items_ct visible) does not count as a masked cell of its series

#### Scenario: Sum of the three quarters
- **WHEN** a team's three quarterly throughput cells are 10, 12 and 9, all visible, on the synthetic dataset
- **THEN** the grouped row shows a throughput of 31

#### Scenario: A masked quarter
- **WHEN** one of a team's three quarterly throughput cells is masked
- **THEN** the throughput of its grouped row is masked

#### Scenario: Two masked quarters that would pin each cell
- **WHEN** a team's quarterly throughputs are 4, 4 and 10 on a disposable database, and the view is read directly
- **THEN** the throughput of the grouped row is NULL, never 18

#### Scenario: Three masked quarters
- **WHEN** a team's quarterly throughputs are 4, 4 and 4 on a disposable database, and the view is read directly
- **THEN** the throughput of the grouped row is NULL, never 12

#### Scenario: Two masked quarters adding up to five or more
- **WHEN** a team's quarterly throughputs are 6, 3 and 3 on a disposable database, and the view is read directly
- **THEN** the throughput of the grouped row is NULL

#### Scenario: Lead time masked by the pair rule
- **WHEN** a team's quarterly throughputs are 10, 10 and 20, all visible, and its quarterly items_lt are 9, 9 and 10, on a disposable database
- **THEN** the grouped row shows a throughput of 40 and its items_lt is NULL, never 28

#### Scenario: Counts that appear when items_lt is masked
- **WHEN** a team's quarterly throughputs are 10, 10 and 20, its items_lt 9, 9 and 10, and its items_ct 5, 5 and 15, on a disposable database
- **THEN** the grouped row's items_lt is NULL, and its items_ct 25, items without commitment 15 and items_old 0 are shown, each the sum of published quarterly cells

#### Scenario: Parity with the reader
- **WHEN** the view and the reader's masking of the year are computed on the same grid of teams, with a quarter where items without commitment is 0 (the year at 5 or more) and a case where items_ct is 0
- **THEN** each count of each grouped row is visible in the view exactly when the reader shows it, except a grouped items without commitment of 0, which the view shows and the reader masks

Source: tests/db/test_flow_slice1_views.py; untested until implemented for two or more masked quarters (change masking-year-from-quarters-sql, tasks 2.1 to 2.3 and the switched expectation of task 3.2)

### Requirement: The reader takes its views from the contract folder without relaxing anything
The system SHALL read its closed list of views, their schema and role kind and their count columns from the views contract (mothra-slices design D2), SHALL keep its floor of five in its code, and SHALL compute the threshold as the highest of the floor, the contract threshold, the setting and the option. It SHALL NOT fall back to a built-in list, lower the threshold, mask a non-count column or accept a view absent from the contract.

#### Scenario: Existing behaviour kept
- **WHEN** the existing suite of the reader runs with the tracked contract
- **THEN** every existing test passes without change, except the structured-cell test, rewritten to the cell of mothra-slices design D3

#### Scenario: Parity cases
- **WHEN** the Python suite plays the parity cases of the contract folder
- **THEN** every cell, view and threshold case gives the expected result

Source: untested until implemented (later slice)

### Requirement: The reader refuses a bad contract with exit code 3
The system SHALL refuse, before any connection, with exit code 3 and the catalogue phrase `contrat des vues absent`, `contrat des vues invalide` or `seuil du contrat sous le plancher` (English with `--language en`: `views contract missing`, `views contract invalid`, `contract threshold below the floor`), naming no path. It SHALL NOT change the meaning of exit codes 0 and 1.

#### Scenario: Invalid contract in English
- **WHEN** `list` runs with `--language en` and the contract is not valid JSON
- **THEN** the exit code is 3, stderr holds `views contract invalid`, and no connection is opened

Source: untested until implemented (later slice)

### Requirement: Aggregated views per team and quarter feed Mothra's verdicts
The system SHALL offer, under the flow views role, aggregated views with item counts: per team and quarter, lead time, cycle time and throughput (the team's stories and tasks), ready queue, blocked share; per quarter for the product, unplanned share and share of done tasks without a team. It SHALL NOT expose a key, a title, a person or a ticket row, attach an item to a team by link, parent or epic, nor rank teams.

Source: untested until implemented (tests/db, tests/flow_views, tasks 15.1, 15.2)

#### Scenario: Listed and served
- **WHEN** `list` is run after the migration of the slice 1 views
- **THEN** the aggregated views of slice 1 appear, and a table name is still refused before any connection

#### Scenario: No per-ticket row
- **WHEN** the columns of an aggregated view of slice 1 are read
- **THEN** they hold a team or the product, a quarter, statistics and item counts, never a key, a title or a person

#### Scenario: Unplanned share for the product only
- **WHEN** the unplanned share view is read while defects carry no team
- **THEN** it has no team column and gives, per quarter, the product's unplanned share and share of done tasks without a team

#### Scenario: Throughput without deduced attachment
- **WHEN** a done task carries no team but is linked to a story of a team or sits under its epic
- **THEN** it counts in no team's throughput and in the product share of done tasks without a team

### Requirement: Statistics of the aggregated views are masked under the floor
The system SHALL mask, in the aggregated views per team and quarter, every count and every statistic (median, P85, share) computed on fewer items than the threshold, never below five, as NULL in the view and a structured masked cell in the reader. It SHALL NOT expose, estimate or recompute a masked statistic, nor say which masking hid it.

Source: untested until implemented (tests/db, tests/flow_views, task 15.1)

#### Scenario: Small quarter
- **WHEN** a team's quarter holds 3 done items
- **THEN** its item count and its median cycle time are masked

### Requirement: Created and done items per team and closed quarter for the product scope
The system SHALL offer, under the flow views role, stories and defects created and done per team and product row, for each of the last three closed quarters, for the product scope (mothra-slices design D35), masked by the rules of masking-sums. It SHALL NOT expose a running or older quarter, a week grain, a key, a title or a person, nor attach a defect to a team by link, parent or epic.

Source: untested until implemented (tests/db, tests/flow_views, exception F12, task 36.1)

#### Scenario: Product row with a masked team cell
- **WHEN** one team cell of a quarter's column is masked
- **THEN** the product row of that column is masked too

#### Scenario: Defects without a team
- **WHEN** defects carry no team
- **THEN** they are counted under the row without a team and in the product row, never in a team's row

#### Scenario: Running quarter
- **WHEN** the view is read during a quarter
- **THEN** that quarter has no row

### Requirement: Backlog size and age per team at the end of each closed quarter
The system SHALL offer, under the flow views role, per team and end of each of the last three closed quarters, the count, mean and median age and share over a year old of the items open and not yet committed at that date, open portfolio items on a separate row, every count and statistic on fewer items than the threshold masked. It SHALL NOT expose a key, a title, a person or a running quarter, nor attach an item to a team by link, parent or epic.

#### Scenario: Item committed during the quarter
- **WHEN** an item created before a quarter passes the commitment point before the end of that quarter
- **THEN** it counts in the backlog row of the earlier quarter ends where it was still open and uncommitted, and not in the row of that quarter's end

#### Scenario: Portfolio item on its own row
- **WHEN** a team holds 7 open portfolio items and 30 open uncommitted stories at a quarter end
- **THEN** the backlog row counts 30, the portfolio row counts 7

#### Scenario: Item open over a year
- **WHEN** a backlog item was created 400 days before the quarter end and is still open and uncommitted at that date
- **THEN** it counts in the backlog count and in the count over a year old of that row

#### Scenario: Small backlog masked
- **WHEN** a team holds 4 open uncommitted items at a quarter end
- **THEN** the count, the mean, the median and the share over a year old of that row are masked

### Requirement: Unplanned share per team through the defects' team field, with its coverage
The system SHALL offer, under the flow views role, per team and closed quarter of the last three, the done items and the unplanned ones among them (defects, support and emergencies), a defect counting for a team only through the defects' team field, and per closed quarter for the product the share of done defects that carry a team in that field (the coverage), all masked under the threshold. It SHALL NOT attach a defect to a team by link, parent or epic, nor expose a key, a title or a person.

#### Scenario: Defect carrying a team
- **WHEN** a done defect carries team A in the defects' team field
- **THEN** it counts in team A's unplanned items of its quarter

#### Scenario: Defect without a team
- **WHEN** a done defect carries no team in that field but is linked to a story of team A
- **THEN** it counts in no team's row and lowers the product coverage of its quarter

#### Scenario: Coverage of the field
- **WHEN** 60 of the 80 done defects of a quarter carry a team in that field
- **THEN** the product row of that quarter shows a coverage of 75 %

### Requirement: The views of slice 2 mask a share as soon as one of its two parts is under the threshold
The system SHALL mask, zero included: in the backlog view, the count and share over a year old when that count or the rest of the row is under the threshold; in the unplanned share view, the unplanned count and share when the unplanned or the planned part is under it, and the coverage when the done defects with or without a team are under it. It SHALL NOT show a zero, a full share or a figure that gives a masked part by subtraction.

#### Scenario: Rest of the backlog under the threshold
- **WHEN** 27 of a team's 30 open uncommitted items are over a year old at a quarter end
- **THEN** the count and the share over a year old of that row are masked

#### Scenario: No item over a year
- **WHEN** none of a team's 30 open uncommitted items is over a year old at a quarter end
- **THEN** the count and the share over a year old of that row are masked, never shown as zero

#### Scenario: Every done item unplanned
- **WHEN** the 60 done items of a team in a quarter are all unplanned
- **THEN** the unplanned count and share of that row are masked

#### Scenario: Every done defect carrying a team
- **WHEN** the 80 done defects of a quarter all carry a team in that field
- **THEN** the coverage of that quarter is masked, never shown as 100 %
