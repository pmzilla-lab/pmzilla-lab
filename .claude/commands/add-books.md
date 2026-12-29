---
description: Prepares the configuration of new books (classification, exclusions, catalogue) from file names, and prints the commands for you to run
argument-hint: "<book file names>"
model: sonnet
allowed-tools: Read(tools/mapping_lab.py), Read(tools/book_catalog.yaml), Read(docs/pmzilla/bibliotheque-lacunes.md), Read(docs/pmzilla/installation.md), Edit(tools/mapping_lab.py), Edit(tools/book_catalog.yaml), Edit(docs/pmzilla/bibliotheque-lacunes.md), Grep, Glob
---

Add these books to the library configuration: $ARGUMENTS

Language: this command is written in English, but serve the user in THEIR language (French by default when their request is in French).

You work from the FILE NAMES the user gives. You never open the books.

## Steps

1. **Markdown.** The library indexes Markdown files. The import of PDF and EPUB books is not yet provided in this edition: ask the user for the Markdown file of each book in `Bibliotheque-MD`, and say so when they give a PDF or an EPUB. The classification line (`MAPPING` of `tools/mapping_lab.py`) is that of the Markdown.
2. **Domains.** For each book, PROPOSE its domains among `P` (produit), `D` (flow), `O` (organisation), `F` (facilitation), `T` (tech), with a one-line reason from the title. Wait for the user's validation before writing anything: you never decide the domains alone.
3. **Write, once validated.** The `MAPPING` line (`R + "<Folder>/<Name>.md": "<codes>"`, a book that must not be indexed gets `""` and a comment), the `EXCLUSIONS` line of a duplicate, and the catalogue entry in `tools/book_catalog.yaml` (key = the `.md` file name; `titre`, `auteurs`, `annee` when known). When a value (author, title, year) can only be deduced from the file name, set `a_verifier: true`. Copy no text from a book.
4. **Pending items.** Skip this step when `docs/pmzilla/bibliotheque-lacunes.md` does not exist. Read the section "À traiter au prochain ajout de livres" of `docs/pmzilla/bibliotheque-lacunes.md`. Apply the configuration part of each item (for example an `EXCLUSIONS` line) and give the commands it needs. Remove an item from that section ONLY after the user confirms that those commands ran.
5. **Print the commands, in this order, for the user's Terminal (run none)**, with the file names filled in (section 12 of `docs/pmzilla/installation.md` is the reference):
   1. sort by domain: `uv run tools/sort_by_domain.py Bibliotheque-MD Bibliotheque-Lab`;
   2. indexing, written directly into the database: `uv run ~/PMZilla-Lab/pmzilla_lab_library.py index Bibliotheque-Lab Watch-Lab` (the organisation context notes stay unchanged without the option `--context <context folder>`, which the daily run passes: add it only to refresh the notes too);
   3. BM25 probe: `uv run ~/PMZilla-Lab/pmzilla_lab_library.py probe` (expected: `BM25 index readable`).
   4. Snapshot of the search results, re-recorded at the author's sitting that follows the indexing of the 7:10 daily run, after reading that run's report and a readable probe (item 3): `uv run tools/library_parity.py record --replace`. A gesture of the author, grouped with that sitting, never run by you, never during a database upgrade.
6. **Say** that the daily watch run indexes directly into the database: a change to the book catalogue therefore reaches the database at the next daily run, even if the user does not run step 5.2 now.
7. **Documentation.** If a book fills a topic of the gaps document, say so and update that file. Do not commit.

## Never

- Run the sort (`sort_by_domain.py`) or the indexer (`pmzilla_lab_library.py` `index`, `rename-collection`, `probe`, `status`).
- Read book contents or the content folders (`Bibliotheque-MD`, `Bibliotheque-Lab`, `Bibliotheque-Images`, `Watch-Lab`, `Watch-Excluded`); only the file names given by the user.
- Decide the domains without proposing them to the user.
- Launch anything reserved to the user: the list is `CLAUDE.md`, "Commands the user alone runs", which prevails over this reminder; among them the real Jira tools (`history_jira.py`, `export_jira_api.py`), `flow_import.py`, `flow_compare.py` and the database scripts (`db.py` and the others of that list). Also reserved: any calculation with the database as source (`--source db`), any database client (`psql`, `docker exec`), the owner bypass variable (`PMZILLA_SKIP_GREEN_CHECK`), the posture evaluation set.
- Write a person's, team's or project's name in any file.