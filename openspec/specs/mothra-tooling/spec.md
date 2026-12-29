# mothra-tooling Specification

## Purpose
Frame the sessions that work on Mothra, the lab's web application: short session instructions in Mothra's folder that point to the recorded decisions, kept out of the public edition and of the posture evaluation set.

## Requirements

### Requirement: Mothra's folder carries short session instructions that point to the decisions
The system SHALL hold a short English `mothra/CLAUDE.md`, written by the author, with the content of design D6 of mothra-session-guards (references, stack, `node -e` rule, invariants 1 to 14 one line each), checked by a static suite with the phrases of design D7. It SHALL NOT copy a version number or the ADR's text, nor name a person, team, project or domain; the session SHALL NOT write it. Untested until implemented (suite `mothra_consignes`).

#### Scenario: Missing reference
- **WHEN** the file does not name `docs/pmzilla/mothra-tranches.md`
- **THEN** the suite fails with `renvoi absent des consignes de Mothra : docs/pmzilla/mothra-tranches.md`

#### Scenario: Stack not named
- **WHEN** the file does not name `Fastify`
- **THEN** the suite fails with `pile absente des consignes de Mothra : Fastify`

#### Scenario: Missing invariant line
- **WHEN** the file holds no line `9.` naming `ADR 0002`
- **THEN** the suite fails with `invariant absent des consignes de Mothra : 9`

#### Scenario: Copied version
- **WHEN** the file holds a dotted version number of three numeric segments
- **THEN** the suite fails with `version recopiée dans les consignes de Mothra : <texte> (la lire dans mothra/.node-version)`

#### Scenario: Too long
- **WHEN** the file holds more than 80 lines
- **THEN** the suite fails with `consignes de Mothra trop longues : <n> lignes (au plus 80)`

#### Scenario: Missing file
- **WHEN** the file does not exist
- **THEN** the suite fails with `consignes de Mothra absentes : mothra/CLAUDE.md`

### Requirement: Mothra's session instructions stay out of the public edition and of the evaluation set
The system SHALL exclude `mothra/CLAUDE.md` from the public edition by a specific manifest rule placed before any folder rule for `mothra/`, and the static suite SHALL fail with `consignes de Mothra évaluées par le jeu d'essai : <entrée> (décision Q11 à revoir)` when an entry of the posture evaluation list matches it. It SHALL NOT add the file to the evaluation list. Untested until implemented (suites `build_edition`, `mothra_consignes`).

#### Scenario: Edition build
- **WHEN** the edition is built with the file tracked
- **THEN** the file is excluded by its specific rule and the build does not stop with code 6

#### Scenario: Evaluation list entry
- **WHEN** a fake evaluation list holds an entry that matches `mothra/CLAUDE.md`
- **THEN** the suite fails and names the entry

#### Scenario: Root entry only
- **WHEN** the real evaluation list holds only the root `CLAUDE.md` entry
- **THEN** the suite passes and a change of `mothra/CLAUDE.md` triggers no posture evaluation check

### Requirement: A PreToolUse hook refuses the npm, npx and node commands that a session never runs
The system SHALL ship `tools/npm_guard.py`, a PreToolUse hook on Bash that resolves each command as npm does (aliases, unique abbreviations, camelCase of npm 11) and refuses with exit code 2 any npm command outside the list a session runs, npx, node in evaluation or reading its program from standard input, and the other package managers. The only exception SHALL be the `npm ci` of the scenario "Admitted npm ci". It SHALL NOT run, write or print the command.

#### Scenario: Admitted npm ci
- **WHEN** the command is `npm ci` in the forms and under the conditions of requirement "The hook admits npm ci only in a worktree's mothra folder under the author's conditions" (design D2 to D6 of npm-ci-session)
- **THEN** the hook admits it as that requirement states, and it is the only exception to the refusal

#### Scenario: Alias and abbreviation
- **WHEN** the command is `npm isntall x`, `npm upd` or `npm cleanInstall`
- **THEN** the hook exits 2 and its message names the resolved command and the word as written

#### Scenario: Permitted command
- **WHEN** the command is `npm test`, `npm run build`, `npm audit` or `node server.js`
- **THEN** the hook exits 0 with no output

#### Scenario: npm ci outside the exception
- **WHEN** the command is `npm ci --offline`, `npm install` or `npm update`
- **THEN** the hook exits 2, whatever folder it runs from

Suite `npm_guard`.

### Requirement: The hook follows paths, launchers and compound commands
The system SHALL apply the same refusal behind absolute paths (Homebrew, the version manager's default and per-shell paths, any case), launchers (`env`, `command`, `time`, `sudo`, `timeout`, `xargs`, `find -exec`, `sh -c`, `eval`, `fnm exec`, `uv run`), `;`, `&&`, `||`, `|`, sub-shells, substitutions and variables. A command name it cannot resolve SHALL be refused. Suite `npm_guard`.

#### Scenario: Launcher and list
- **WHEN** the command is `cd mothra && bash -c 'fnm exec npm i'`
- **THEN** the hook exits 2

#### Scenario: Unresolved name
- **WHEN** the command is `$(which npm) install`
- **THEN** the hook exits 2 and names an unresolved command

### Requirement: A shell file argument is accepted only in a strict form
The system SHALL refuse a shell file argument with a bare expansion (benign variables included), a wildcard, a `..` after expansion, a path to `/dev` or `/proc`, or a last component that may be `stdin`, a number or `-`; an unknown long option or an option holding an expansion; fish, csh and tcsh. It SHALL read options in order and treat word splitting as unknown once `IFS` is named. Suite `npm_guard`.

#### Scenario: Quoted expansion and bare expansion
- **WHEN** the command is `bash "$D/x.sh"` or `bash $1-x.sh`
- **THEN** the hook exits 0 for the first and 2 for the second

### Requirement: The shell analysis is a net, not a replacement for the deny rules
The system SHALL treat the hook as complementing the `settings.json` deny rules, never replacing them, because no shell analyser is complete (`eval`, aliases, functions, encodings). The single exception SHALL be the two forms of `npm ci` admitted by design D2 of npm-ci-session, whose deny rules the author removed: for them the hook is the only barrier and the source. Removing any other deny rule SHALL remain an explicit decision of the author, rule by rule.

#### Scenario: Deny rules kept
- **WHEN** the hook passes a command that a deny rule refuses
- **THEN** the deny rule still blocks it

#### Scenario: Gap between the guard and the deny block
- **WHEN** an `npm ci` command of the deny test's matrix is denied by the declared block but passed by the hook
- **THEN** the suite fails and names the command

Decision R-20261031-53 of the author removed the deny rules of the two admitted `npm ci` forms. Suite `npm_guard`.

### Requirement: The hook refuses in case of doubt
The system SHALL exit 0 with no output only for an input that is not the hook JSON, for a tool other than Bash, for an empty command, for a permitted command, and for `npm ci` admitted with every condition holding. It SHALL exit 2 for a command it cannot read (unclosed quote or parenthesis, nesting beyond its bound), for an unknown or ambiguous npm subcommand, for any exception of its analysis, and for any exception or timeout of the `npm ci` check. Suite `npm_guard`.

#### Scenario: Unclosed quote
- **WHEN** the command is `echo 'abc`
- **THEN** the hook exits 2 and says the command is unreadable

#### Scenario: Deep nesting
- **WHEN** a line `n''pm install` is followed by 1000 nested `$(`
- **THEN** the hook exits 2 without a traceback

#### Scenario: Check that fails
- **WHEN** the `npm ci` check raises an exception or exceeds its time bound
- **THEN** the hook exits 2 with the phrase `vérification impossible` and no traceback

### Requirement: The hook does not replace the registration by the author
The system SHALL NOT edit `.claude/settings.json`: the author registers the hook (`hooks.PreToolUse`, matcher `Bash`, `onFailure` block, timeout 10) in a step file; the 273 deny rules stay, the hook is one more net. `docs/pmzilla/installation.md` gives the entry. Untested until registered.

#### Scenario: Before registration
- **WHEN** the hook is not in `.claude/settings.json`
- **THEN** the suites stay green and the ban holds in words and by the deny rules

### Requirement: The hook admits npm ci only in a worktree's mothra folder under the author's conditions
The system SHALL admit, with exit 0 and no output, `npm ci` run from the `mothra` folder of a linked worktree under the lab's worktrees folder, or `cd <folder> && npm ci` with `<folder>` one literal word resolving to it, when the conditions of R-20261030-11 (a) hold (next requirement). It SHALL NOT admit an option, an alias, a launcher, anything before or after, an expanded folder, the workspace or the run tree. Untested until implemented (suite `npm_guard`).

#### Scenario: Admitted in a clean worktree
- **WHEN** a throwaway repository has a linked worktree under a test worktrees folder, its package files identical to `origin/main`, a clean tree and no finish lock, and the command is `npm ci` from its `mothra` folder or `cd <its mothra folder> && npm ci`
- **THEN** the hook exits 0 with no output

#### Scenario: Form other than npm ci
- **WHEN** the same worktree receives `npm ci --offline`, `npm clean-install`, `npm --prefix mothra ci`, `env npm ci`, `cd x; npm ci`, `npm ci && npm test` or `cd "$D" && npm ci`
- **THEN** the hook exits 2 with the phrase `forme non admise (aucune option, aucun alias, rien avant ni après)`

#### Scenario: Workspace
- **WHEN** the command is `npm ci` from the `mothra` folder of the main worktree, or of a linked worktree outside the worktrees folder
- **THEN** the hook exits 2 with the phrase `pas dans le dossier mothra d'un worktree (espace de travail, dossier d'exécution ou autre dossier)`

#### Scenario: cd with .. refused
- **WHEN** the command is `cd ../<worktree>/mothra && npm ci`, `cd ./mothra && npm ci` or `cd -P mothra && npm ci`, or a relative `cd` while `CDPATH` is set in the hook's environment, even if the folder resolves to a clean worktree's `mothra` folder
- **THEN** the hook exits 2 with the phrase `forme non admise (aucune option, aucun alias, rien avant ni après)`

#### Scenario: Repository outside the lab refused
- **WHEN** the command is `npm ci` from the `mothra` folder of a linked worktree of a repository whose common Git folder is not under the lab's content root taken from the guard's code root, even when that repository has a worktrees folder beside it laid out like the lab's
- **THEN** the hook exits 2 with the `pas dans le dossier mothra d'un worktree` phrase

### Requirement: The npm ci conditions are those of R-20261030-11 (a)
The system SHALL refuse `npm ci` unless every `package.json`, `package-lock.json` and `.npmrc` under `mothra/`, outside `node_modules`, is identical on disk and in `origin/main` (a `.npmrc` absent from `origin/main` counting as a difference), the worktree has no uncommitted modification, and no finish lock exists in the common Git folder. It SHALL NOT fetch `origin/main` and SHALL NOT add any other condition. Untested until implemented (suite `npm_guard`).

#### Scenario: Finish in progress
- **WHEN** the finish lock folder exists in the common Git folder, live or stale
- **THEN** the hook exits 2 with the phrase `fin en cours (verrou de fin présent)`

#### Scenario: Modified lock
- **WHEN** a `package-lock.json` under `mothra/` differs from `origin/main`, committed on the branch
- **THEN** the hook exits 2 with the phrase `package-lock.json différent de origin/main : <chemin>`

#### Scenario: Script added in a package.json
- **WHEN** a `package.json` under `mothra/` gains a script, committed on the branch
- **THEN** the hook exits 2 with the phrase `package.json différent de origin/main : <chemin>`

#### Scenario: .npmrc added
- **WHEN** a `.npmrc` exists under `mothra/`, outside `node_modules`, and is absent from `origin/main`, untracked or ignored
- **THEN** the hook exits 2 with the phrase `.npmrc absent de origin/main ou différent : <chemin>`

#### Scenario: Package file name in capitals
- **WHEN** a `Package.json` or a `.NPMRC` under `mothra/`, outside `node_modules`, differs from `origin/main` or is absent from it
- **THEN** the names are matched after NFC normalisation and casefolding, and the hook exits 2 with the `package.json` or `.npmrc` phrase naming that path

#### Scenario: Uncommitted modification
- **WHEN** any file of the worktree is modified or untracked, ignored files excepted
- **THEN** the hook exits 2 with the phrase `modification non commitée dans le worktree`

#### Scenario: origin/main missing
- **WHEN** the repository has no `origin/main`
- **THEN** the hook exits 2 with the phrase `état Git illisible ou origin/main introuvable`

### Requirement: The npm ci refusal line is fixed and decided before formatting
The system SHALL print, for a refused `npm ci`, the single line of design D7 of npm-ci-session: prefix `garde npm : npm ci refusé : `, the failed conditions' phrases joined by `; ` in D7's order, then the closing sentence of D7. A function SHALL return the failed conditions as a list; the message SHALL only print them. It SHALL NOT print the command, the worktree's absolute path or a file's content. Untested until implemented (suite `npm_guard`).

#### Scenario: Two failed conditions
- **WHEN** a worktree has an uncommitted change to a `package-lock.json` under `mothra/`
- **THEN** the line holds `modification non commitée dans le worktree` then `package-lock.json différent de origin/main : <chemin>`, in this order, and the path is relative to the worktree's top level

#### Scenario: Form refused first
- **WHEN** the command is `npm ci --offline` in a worktree that also has an uncommitted change
- **THEN** the line holds only the `forme non admise` phrase

### Requirement: The npm ci check only reads Git and the worktree
The system SHALL check the conditions in `tools/npm_ci_conditions.py`, standard library only, through Git reads with fixed arguments (design D6) and a walk of `mothra/` that skips `node_modules`, imported by the guard only for a command reduced to `npm ci`. It SHALL NOT fetch, pull, write a file, run npm or node, open a network connection, or read outside the worktree and its common Git folder. Untested until implemented (suite `npm_guard`).

#### Scenario: Source read by the suite
- **WHEN** the suite reads the module's source
- **THEN** it finds no network import, no file opened for writing, no Git subcommand other than the reads of design D6, and no call that runs npm or node

### Requirement: The npm ci exception states what it replaces and when it falls
The system SHALL write, in the module's docstring, the guard's comment and the guide, that the exception replaces the two deny rules of design D8 of npm-ci-session and the author's `npm ci` gestures on new worktrees, and falls with the change that gives a worktree its `node_modules` without a session `npm ci` (design D11). It SHALL NOT be widened to another npm form without a decision of the author. Untested until implemented (review of task 4.1).

#### Scenario: Removal written
- **WHEN** the review reads the module, the guard and the guide
- **THEN** each states what the exception replaces and its removal condition

### Requirement: The test runner knows an npm suite kind
The system SHALL run the npm suites of a declared list (folder, name) in the existing relay (process group, time limit, closed input, own temporary folder, database variables removed unless `DBTEST_PORT`), from dependencies already installed from the lock, without network. The suite line SHALL give `N réussis, M échec(s)` and one `saut :` line per skipped test, and the durations file SHALL record the type `npm`.

#### Scenario: Green npm suite
- **WHEN** the npm suite passes with one skipped test
- **THEN** the suite line gives its counts, one `saut :` line follows, and the durations file holds a line of type `npm`

Source: untested until implemented (tests/run_all, tasks 3.1 and 3.2)

### Requirement: Skipped npm tests are counted apart
The system SHALL give the npm suite line the skipped count in the shell form of skips-visible (design D9), and SHALL add the part `suites npm <c>` to the runner's skipped line only when at least one npm suite ran. It SHALL NOT change the skipped line of a run without an npm suite, nor count npm skips in the shell part.

#### Scenario: Skipped npm tests counted apart
- **WHEN** an npm suite passes with two skipped tests
- **THEN** its line holds `OK (sautés=2)` and the runner prints `Tests sautés : <n> (suites Python <a>, branches shell <b>, suites npm 2)`

#### Scenario: No npm suite run
- **WHEN** a run holds no npm suite
- **THEN** the runner's skipped line is `Tests sautés : <n> (suites Python <a>, branches shell <b>)`, as today

Source: untested until implemented (tests/run_all, tasks 3.1 and 3.2)

### Requirement: The runner never installs npm packages
The system SHALL report a declared npm suite whose folder is missing as a failure with `suite npm absente : <nom>`, and missing dependencies or dependencies that differ from the lock as a failure with `dépendances npm absentes ou différentes du verrou : <nom> (lancer npm ci dans mothra/)`. It SHALL NOT install, update or download a package.

#### Scenario: Suite folder missing
- **WHEN** the declared npm suite's folder does not exist
- **THEN** the suite is reported failed with `suite npm absente` and the exit code is 1

#### Scenario: Dependencies differ from the lock
- **WHEN** the installed dependencies do not match the lock
- **THEN** the suite fails with `dépendances npm absentes ou différentes du verrou`, and no install is attempted

Source: untested until implemented (tests/run_all, tasks 3.1 and 3.2)

### Requirement: A Node other than the pinned one is a named failure
The system SHALL set in the workspace `engines` equal to the version file of mothra-node-lts (design D11) and `engine-strict`, and the test runner SHALL fail the npm suite, before running it, with `Node de Mothra différent de la version fixée` when the Node found differs. It SHALL NOT write the version anywhere but the version file, nor run the npm suite on another Node.

#### Scenario: Other Node
- **WHEN** the Node on the path differs from the version file
- **THEN** the npm suite fails with `Node de Mothra différent de la version fixée` and is not run

Source: untested until implemented (tests/run_all, tasks 2.2 and 3.1; the version file comes from mothra-node-lts)

### Requirement: Mothra's npm packages are inventoried
The system SHALL make the components suite fail, reading the npm lock, when a direct dependency of a Mothra package is not pinned exactly, when such a dependency has no inventory entry, or when `engines` differs from the version file. The inventory entry of Mothra's Node is specified in `tooling-components` by mothra-node-lts. It SHALL NOT accept a range for a direct dependency.

#### Scenario: Engines disagree
- **WHEN** `engines` and the version file give different versions
- **THEN** the components suite fails

#### Scenario: Range in a package
- **WHEN** a direct dependency of a Mothra package is declared with a range
- **THEN** the components suite fails and names the package

Source: untested until implemented (tests/composants, task 2.4)

### Requirement: The npm lock holds only public, freely licensed packages
The system SHALL check in the npm suite, from the npm lock alone, that every package is resolved from the public npm registry, has an integrity hash and a licence of the accepted list (design D16), and fail naming the package with the phrases of design D16. It SHALL NOT accept a paid, commercial, `UNLICENSED` or unknown licence, and SHALL NOT run `npm audit` or reach the network (the author runs `npm audit`).

Source: untested until implemented (npm suite `mothra`, task 2.6)

#### Scenario: Paid licence
- **WHEN** a transitive package of the lock declares a commercial licence
- **THEN** the npm suite fails with `licence refusée :` naming the package and its licence

#### Scenario: Private registry
- **WHEN** a package of the lock is resolved from an address other than the public npm registry
- **THEN** the npm suite fails with `registre non public :` naming the package

#### Scenario: Missing licence
- **WHEN** a package of the lock declares no licence
- **THEN** the npm suite fails with `licence absente :` naming the package, and no network call is made

#### Scenario: Dependencies of the static-file plugin checked
- **WHEN** a fake lock holds `@fastify/static` (design D7) and a package it brings in that declares a refused licence
- **THEN** the npm suite fails with `licence refusée :` naming that package and its licence

### Requirement: A licence outside the general list needs a named exception, and only installed platforms are licence-checked
The system SHALL accept a licence outside the general list only through a named exception of design D16 (one package, one licence, a reason), and SHALL skip only the licence check, only for the optional entries of a platform that is not installed, counting them. It SHALL NOT extend an exception to another package or licence, nor skip the registry, link or integrity checks.

Source: untested until implemented (npm suite `mothra`, task 2.6 as amended on 2026-10-27, branch of group 7)

#### Scenario: Named exception accepted
- **WHEN** a package of a fake lock declares a licence outside the general list and the accepted list holds an exception naming exactly that package, that licence and a reason
- **THEN** the package passes the licence check and the general list is unchanged

#### Scenario: Same licence, other package refused
- **WHEN** a fictitious package of a fake lock declares the licence of an existing exception but is not named by any exception
- **THEN** the npm suite fails with `licence refusée :` naming that package and its licence

#### Scenario: Exception without a reason refused
- **WHEN** an exception names a package and its licence but its reason is absent or empty
- **THEN** the npm suite fails with `exception sans raison :` followed by that package's name, the exception grants nothing, and the package also fails with `licence refusée :` naming it and its licence

#### Scenario: Orphan exception reported
- **WHEN** an exception names a package that is not in the lock
- **THEN** the npm suite fails with `exception sans paquet dans le verrou :` followed by that package's name

#### Scenario: Optional entry of another platform skipped and counted
- **WHEN** an optional entry of a fake lock is marked for an operating system or a processor of no installed platform, or for a libc absent from the installed platform of the same operating system and processor, and declares a refused licence
- **THEN** its licence is not checked, the information message `entrées optionnelles d'autres plateformes ignorées : <n> (<plateformes>)` gives the number of skipped entries and their platforms without any licence, package or path and does not fail the suite, and the entry still fails with `registre non public :` when it is resolved outside the public registry, and still fails when it has no integrity hash

#### Scenario: Mandatory entry of another platform checked
- **WHEN** a mandatory entry of a fake lock is marked for a platform that is not installed and declares a refused licence
- **THEN** the npm suite fails with `licence refusée :` naming the package and its licence

#### Scenario: Optional entry without platform marks checked
- **WHEN** an optional entry declares neither an operating system nor a processor and declares a refused licence
- **THEN** the npm suite fails with `licence refusée :` naming the package and its licence

### Requirement: The suite selection maps Mothra and contract paths to their suites
The system SHALL select the npm suite for a staged Mothra path, also the components suite for the npm lock and the Node version file, the npm suite and the views reader suite for the views contract, the parity cases and the generated schemas (slice 0), and the flow reports suite and the npm suite for the glossary export (later slice) (design D10). It SHALL NOT fall back to the complete run for a mapped TypeScript path.

#### Scenario: TypeScript file staged
- **WHEN** only a TypeScript file of the server package is staged
- **THEN** the selection is the npm suite alone

#### Scenario: Parity cases staged
- **WHEN** the parity cases file is staged
- **THEN** the selection holds the npm suite and the reader of aggregated views suite

#### Scenario: Glossary export staged
- **WHEN** only the glossary export of the contract folder is staged
- **THEN** the selection holds the flow reports suite and the npm suite

Source: untested until implemented (tests/select_suites, tasks 3.3, 3.4)

### Requirement: The server's database code is in the finishing script's database list
The system SHALL include the server's database access code and its database tests in the finishing script's database list, SHALL make the static database-coverage test recognise TypeScript test files that use the throwaway-database guard, and SHALL add the npm suite to the throwaway-database script's default list. It SHALL NOT exempt Mothra's database code from refusal 14.

#### Scenario: TypeScript database test outside the list
- **WHEN** a TypeScript test file uses the throwaway-database guard and is not covered by the database list
- **THEN** the static test fails and names the file

#### Scenario: Server database code changed
- **WHEN** a branch changes the server's database access code without a green throwaway-database record
- **THEN** the finish exits 14

Source: untested until implemented (tests/db, tests/db_scripts, task 3.5)

### Requirement: Mothra and the contract folder are classified for the public edition
The system SHALL classify every tracked file of the Mothra folder and of the contract folder in the edition manifest, and the publication check SHALL walk them. The bundle and the installed dependencies SHALL NOT be tracked.

#### Scenario: Unclassified Mothra file
- **WHEN** a new tracked file under the Mothra folder has no manifest rule
- **THEN** the edition build exits 6 and names the path

Source: untested until implemented (tests/build_edition, task 2.5)

### Requirement: The end-to-end pass runs on the throwaway database only
The system SHALL provide the separate end-to-end pass of design D12 (Playwright for Node), outside the complete runner, that refuses without `DBTEST_PORT` with exit 2 and `run_e2e : base jetable absente (lancer bash tools/dbtest.sh --e2e)`, exits 1 when red and 0 when green, and opens the page at the Mothra server's address (design D7). It SHALL NOT connect to the real database, download a browser, or target the Vite development server.

#### Scenario: Without throwaway database
- **WHEN** the pass is launched without `DBTEST_PORT`
- **THEN** it exits 2 with `run_e2e : base jetable absente` and starts no browser

#### Scenario: Skeleton path
- **WHEN** the pass runs in slice 0 on the synthetic dataset loaded in the throwaway database
- **THEN** the skeleton page shows the status by team table with at least one cell rendered with the masked label of the catalogue, and the pass exits 0

#### Scenario: Page served by the Mothra server
- **WHEN** the end-to-end mode of the throwaway script runs the pass
- **THEN** the pass loads the page (the built bundle) and its data (the API) from the one address of the Mothra server on 127.0.0.1, and no Vite development server is started

Source: untested until implemented (tests/db_scripts, tests/e2e, tasks 8.2 and 8.3)

### Requirement: The end-to-end mode of the throwaway script records a proof per tree
The system SHALL give the throwaway-database script an end-to-end mode that prepares its container, migrations, synthetic dataset, bundle built from the tree and Mothra server (design D12) and runs the pass; after a green run on a clean, unchanged tree, it SHALL append the tree of `HEAD` to the end-to-end record of the common Git folder, owner-only, with `Empreinte e2e enregistrée`. Otherwise it SHALL write nothing and give the existing reasons. The record SHALL hold no path, date or password.

#### Scenario: Green pass on a clean tree
- **WHEN** the end-to-end mode passes on a clean checkout
- **THEN** the end-to-end record holds the tree of `HEAD` and the output holds `Empreinte e2e enregistrée`

#### Scenario: Dirty tree
- **WHEN** the checkout holds an untracked non-ignored file
- **THEN** no line is added and the reason `arbre non propre` is printed

#### Scenario: Finish freeze
- **WHEN** the end-to-end mode starts while another finish holds the lock and the caller's lock token does not match
- **THEN** it exits 3 as the default mode does, starts no container and writes no record

#### Scenario: Bundle built before the pass
- **WHEN** the end-to-end mode runs with a fake build command and a fake pass
- **THEN** the build command runs in the tree before the server starts and before the pass

#### Scenario: Failed build
- **WHEN** the fake build command of the bundle exits non-zero
- **THEN** the mode prints `construction du bundle en échec (code <n>)` with the build command's code, exits 4 (design D12), starts neither the server nor the pass and writes no record

#### Scenario: Code 4 documented
- **WHEN** the help of the throwaway-database script is printed
- **THEN** its exit codes list code 4 for a failed bundle build of the end-to-end mode

Source: untested (tests/db_scripts, task 8.3)

### Requirement: The interface paths are a declared, checked list
The system SHALL declare the interface paths of design D12 in one list of the finishing script, and a static test SHALL fail, naming the entry, when a listed path matches nothing, and naming the folder, when a Mothra front, contract or route folder is outside the list.

#### Scenario: Route folder outside the list
- **WHEN** the server's route folder is not covered by the interface list
- **THEN** the static test fails and names the folder

Source: untested until implemented (tests/finish_branch, task 8.1)

### Requirement: The synthetic flow dataset exists before the first screen
The system SHALL provide, before any Mothra screen exists, a deterministic synthetic dataset for the flow schema (#240) with the generic designations, invented keys, relative dates and witness values of design D13. In slice 0 it SHALL populate the view served by the skeleton; from slice 1, the aggregated views per team and quarter, over the three closed quarters of the window (capability mothra-quarter-window), with witness teams and small samples. It SHALL NOT be derived from real data.

#### Scenario: Skeleton view populated
- **WHEN** the slice 0 dataset is loaded in the throwaway database and the status by team view is read under the view-limited role
- **THEN** the view returns rows and at least one of its cells is NULL (masked by the database)

#### Scenario: Views populated
- **WHEN** the slice 1 dataset is loaded in the throwaway database and the aggregated views per team and quarter are read under the view-limited role
- **THEN** each view returns rows and at least one cell of each view is NULL (masked by the database)

#### Scenario: Deterministic
- **WHEN** the dataset is loaded twice on the same day
- **THEN** the views return the same rows

Source: untested until implemented (tests/mothra_donnees, tasks 5.2 and 14.1)

### Requirement: The synthetic dataset loads only into the throwaway database
The system SHALL make the dataset loader refuse without `DBTEST_PORT`, exit 2 with `jeu synthétique : base jetable absente`, and write under the import role of the throwaway database only. The loader SHALL NOT read a file of the flow content folder or connect to the real database.

#### Scenario: Without throwaway database
- **WHEN** the loader is run without `DBTEST_PORT`
- **THEN** it exits 2 with `jeu synthétique : base jetable absente` and opens no connection

Source: untested until implemented (tests/mothra_donnees, task 5.1)

### Requirement: The session rule forbids a Node one-liner that opens the database
The system SHALL state in the session instructions, beside the rule on Python one-liners, that the session never writes a `node -e` command or a Node script that opens the database (design D14). The user adds this rule; the change SHALL NOT edit the session instructions itself.

#### Scenario: Instructions read
- **WHEN** the paragraph on Jira in the database of the session instructions is read
- **THEN** it names `node -e` and Node scripts that open the database as forbidden

Source: untested until implemented (user edit, task 9.1)

### Requirement: The first administrator is bootstrapped by a tool the author launches
The system SHALL provide `tools/mothra_accounts.py bootstrap-admin <identifier>`, writing in one transaction, under the storage role, the user, its `admin` role and the roles given by `--role`, with the exit codes and phrases of design L9. It SHALL NOT replace an administrator, accept an identifier the single source of names judges a name, echo the identifier, nor connect in a session without the throwaway database.

Source: untested until implemented (suite `mothra_accounts`, task 10.1)

#### Scenario: Bootstrap on the throwaway database
- **WHEN** the tool is run with `admin-a` and `--role author` on a throwaway database without administrator
- **THEN** it exits 0 with `mothra_accounts : administrateur amorcé`, and `admin-a` holds `admin` and `author`

#### Scenario: Second administrator
- **WHEN** the tool is run again with another identifier
- **THEN** it exits 3 with `mothra_accounts : un administrateur existe déjà` and nothing changes

#### Scenario: Identifier judged a name
- **WHEN** the identifier holds, as a whole word, a name of the fake sensitive-names list
- **THEN** it exits 2 with `mothra_accounts : identifiant refusé`, without the identifier, and connects to nothing

#### Scenario: Identifier holding a name of the extract
- **WHEN** the identifier holds, as a whole word, a distinctive name of the fake extract that neighbours the fake list
- **THEN** it exits 2 with `mothra_accounts : identifiant refusé` and connects to nothing, the names having been read by `load_judged_names` only

#### Scenario: Same verdicts as the account routes
- **WHEN** the tool's identifier judge is run on every case of `mothra/contract/test-data/cas-identifiants.json`, on the fictitious folder with an extract and on the one without
- **THEN** each verdict equals the expected verdict of the case for that folder (`verdict`, `verdict_without_extract`), the one the account routes and the written-text check are held to (design L14)

#### Scenario: Session without throwaway database
- **WHEN** the tool runs with the Claude Code session variable set and no `DBTEST_PORT`
- **THEN** it exits 4 with `mothra_accounts : session sans base jetable` before any connection

### Requirement: The bootstrap tool refuses the management role in Hydra
The system SHALL refuse, in `tools/mothra_accounts.py bootstrap-admin`, `--role management` before any connection, exit 5 with the phrase of design L9, and SHALL accept `--role agile_lead`, `author`, `reviewer` and `admin` (design L13; R-20261115-78, K1). It SHALL NOT create an account holding `management`, write anything on that refusal, echo the identifier, nor refuse a permitted role.

Source: untested until implemented (suite `mothra_accounts`, task 10.2)

#### Scenario: Management role refused
- **WHEN** the tool is run with `admin-a` and `--role management` on a throwaway database without administrator
- **THEN** it exits 5 with `mothra_accounts : Le rôle Direction ne peut pas encore être attribué : il arrivera avec les écrans de direction.`, without the identifier, before any connection, and no user is written

#### Scenario: Management role refused in English
- **WHEN** the tool is run with `--language en`, `admin-a` and `--role management`
- **THEN** it exits 5 with `mothra_accounts: The Management role cannot be granted yet: it will come with the management screens.`, naming no release, and no user is written

#### Scenario: Permitted roles accepted
- **WHEN** the tool is run with `admin-a`, `--role agile_lead`, `--role author` and `--role reviewer` on a throwaway database without administrator
- **THEN** it exits 0 and `admin-a` holds `admin`, `agile_lead`, `author` and `reviewer`

#### Scenario: Admin role given explicitly
- **WHEN** the tool is run with `admin-a` and `--role admin` on a throwaway database without administrator
- **THEN** it exits 0 and `admin-a` holds `admin` once

### Requirement: The judged names are served to the server by the single source
The system SHALL provide `tools/judged_names_feed.py <list path>`, printing one per line the names of `load_judged_names` for that list, with the codes of design L14 (S1; R-20261115-89 (1)). It SHALL NOT read names but through `tools/sensitive_names.py`, write a file, print a name when an extract is empty or unreadable, nor read a real list in a session.

Source: untested until implemented (tasks 10.4 and 16.1)

#### Scenario: Names of the list and of the extract
- **WHEN** the producer is run on a fictitious list of `mothra/server/test/listes/` whose folder holds an extract and a generic list
- **THEN** it exits 0 and prints the names of the list and the distinctive names of the extract, without the generic names

#### Scenario: Real list in a session
- **WHEN** the producer runs with the Claude Code session variable set on a path outside `mothra/server/test/listes/`
- **THEN** it exits 4 with `noms jugés : liste réelle refusée en session` on its standard error, reads nothing and prints nothing on its standard output

#### Scenario: List missing
- **WHEN** the producer is run on a list path that names no file
- **THEN** it exits 3 with `noms jugés : liste indisponible`, without the path

#### Scenario: Extract absent
- **WHEN** the producer is run on the fictitious list of `mothra/server/test/listes/identifiants-sans-extrait/`, whose folder holds no `equipes-lisibles.yaml`
- **THEN** it exits 0 and prints the names of the list alone, as `load_judged_names` gives them

#### Scenario: Extract present but empty
- **WHEN** the producer is run on a fictitious list whose neighbouring extract is an empty file, or holds only names of the neighbouring generic list
- **THEN** it exits 5 with `noms jugés : extrait indisponible` on its standard error, without path or name, and prints nothing on its standard output

#### Scenario: Extract present but unreadable
- **WHEN** the producer is run on a fictitious list whose neighbouring extract is not UTF-8, or cannot be read for lack of rights
- **THEN** it exits 5 with `noms jugés : extrait indisponible` on its standard error, without path or name, and prints nothing on its standard output

#### Scenario: Run as the server runs it
- **WHEN** the producer is run, as the server runs it through `MOTHRA_PYTHON` (design L14, R-20261116-01), by the interpreter of the suite (3.10 or more) with `-I -X utf8` and an empty environment, while a `PYTHONPATH` naming a folder that holds a fake `sensitive_names.py` is set in the calling process
- **THEN** its output equals `load_judged_names` of the list and holds no name printed by the fake module

#### Scenario: Shared text cases through the single source
- **WHEN** the producer is run on the list of `mothra/server/test/listes/cas-texte/`, whose names are those of `cas-texte.json`, and every text of the cases is judged with `line_matches` and `patterns` over its output
- **THEN** its output equals `load_judged_names` of that list and each verdict equals the field `matches` of the case

### Requirement: The bootstrap tool bootstraps the administrator only
The system SHALL offer, in `tools/mothra_accounts.py`, the single sub-command `bootstrap-admin`; the Agile Lead accounts SHALL be created by the administrator through the accounts screen (design L9, L13; R-20261115-78, K4). It SHALL NOT offer a sub-command that creates, changes or deletes another account.

Source: untested until implemented (suite `mothra_accounts`, task 10.1)

#### Scenario: Unknown sub-command
- **WHEN** the tool is run with a sub-command other than `bootstrap-admin`
- **THEN** it exits 2 with its usage and connects to nothing

### Requirement: The bootstrap tool follows the language mechanism of the lab's tools
The system SHALL print the phrases of `tools/mothra_accounts.py` from a catalogue read through `tools/messages.py`, with the option `--language fr|en`, French by default, the texts being those of design "Codes and messages" (design L9; R-20261115-78, K3). It SHALL NOT change an exit code or what is written with the language, print a phrase outside the catalogue, nor keep a key in one language only.

Source: untested until implemented (suite `mothra_accounts`, task 10.3)

#### Scenario: English phrase
- **WHEN** the tool is run with `--language en` and a second administrator on a throwaway database that already has one
- **THEN** it exits 3 with `mothra_accounts: an administrator already exists` and nothing changes

#### Scenario: Catalogues consistent
- **WHEN** `check_catalogs` is run on the tool's catalogue
- **THEN** it returns no gap
