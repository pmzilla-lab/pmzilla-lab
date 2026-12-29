# PMZilla Lab

PMZilla Lab helps an Agile Lead in daily work. It has two faces that answer each other:

- **The postures**, a coaching assistant that frames, diagnoses and challenges, grounded in a personal library of books and articles.
- **The application**, which turns the Agile Leads' convictions about the flow into hypotheses tested on Jira data, and into sheets that management can read.

The postures give the reasoning; the application gives the evidence.

## The postures

Every answer comes from one identified posture, announced at the top, with its own references and refusals. A posture searches the library before it frames, cites its sources, and asks for context rather than give a generic answer.

| Posture | Works on | Definition |
|---|---|---|
| Discovery | problem, hypotheses, user need, experiments | [discovery](docs/pmzilla/postures/discovery.md) |
| Delivery | flow, predictability, quality, rituals | [delivery](docs/pmzilla/postures/delivery.md) |
| Scaling | multi-team coordination, team topologies, platforms, OKRs | [scaling](docs/pmzilla/postures/scaling.md) |
| Facilitation | workshops, retrospectives, questioning, coaching stance | [facilitation](docs/pmzilla/postures/facilitation.md) |
| Critic | contests every deliverable of the four others, never alone | [Critic](openspec/specs/posture-critic/spec.md) |

- [Commands that put a posture to work](openspec/specs/posture-commands/spec.md): monthly flow follow-up, dependency map reading, one diagnosis rewritten for several audiences.
- [Works cited outside the library](openspec/specs/posture-outside-library/spec.md)

## The application

The application states a chain of working hypotheses about the flow, measures each one on the teams' Jira data, and publishes the result.

- Home: the chain of hypotheses, each link coloured by the teams' latest verdicts.
- Working hypotheses and verdicts: pre-registered, with their refutation criterion.
- Argument sheets: a management face and a method face, reviewed by another Agile Lead, then published.
- Dashboards for workshops: one per hypothesis, with "make it a sheet".
- Analysis window: the last three closed quarters.
- Big room preparation: products, value streams, release, capacity and load per team.
- Demo on a synthetic dataset, with no real data: `bash tools/dbtest.sh --demo` in a Terminal, after the [steps to run the demo](docs/pmzilla/installation.md#1410-run-the-demo).

## Flow and story quality

Reports that the Delivery and Scaling postures read, and that feed the application.

- Flow: [flow report](openspec/specs/jira-flow-reports/spec.md) (throughput, lead time, WIP, age, forecasts), [monthly follow-up in one command](openspec/specs/jira-flow-monthly-run/spec.md), [epic flow](openspec/specs/jira-flow-epic-flow/spec.md), [epic statuses](openspec/specs/jira-flow-epic-statuses/spec.md), [weekly quality photo per version](openspec/specs/jira-flow-version-photo/spec.md), [dependency map](openspec/specs/jira-flow-dependencies/spec.md), [sample behind a figure](openspec/specs/jira-flow-segment-sample/spec.md), [glossary](openspec/specs/jira-flow-glossary/spec.md).
- Jira data: [export](openspec/specs/jira-flow-export/spec.md), [status history](openspec/specs/jira-flow-history/spec.md), [import](openspec/specs/jira-flow-import/spec.md), [labels and fix versions](openspec/specs/jira-flow-labels/spec.md), [delivery fields](openspec/specs/jira-flow-delivery-fields/spec.md), [organisation referential](openspec/specs/jira-flow-organisation/spec.md).
- Story quality: [grid](openspec/specs/story-quality-grid/spec.md), [audit of a pasted story](openspec/specs/story-quality-manual/spec.md), [collection](openspec/specs/story-quality-collect/spec.md), [analysis](openspec/specs/story-quality-analysis/spec.md), [report per team](openspec/specs/story-quality-report/spec.md).

## Library and watch

- Library: [search by meaning and keywords](openspec/specs/library-search-hybrid-ranking/spec.md), [tools the postures query](openspec/specs/library-search-mcp-server/spec.md), [usage of the books by the postures](openspec/specs/library-book-usage/spec.md).
- Watch: [daily collection of followed sources](openspec/specs/watch-collection/spec.md), [pre-sorting and reading list](openspec/specs/watch-triage/spec.md), [daily run](openspec/specs/watch-pipeline/spec.md), [morning summary](openspec/specs/watch-morning-summary/spec.md).

## Memory of the work

- [Experiments and cases](openspec/specs/cases-lifecycle/spec.md), and [search of past cases](openspec/specs/cases-search/spec.md).
- [Coaching journal](openspec/specs/coaching-journal/spec.md): what was tried and observed after each session.
- [Organisation context](openspec/specs/organisation-context/spec.md): short dated notes that frame an answer.

The files listed in [licenses/oarcrew/FILES.md](licenses/oarcrew/FILES.md) are copies from Oarcrew, under the Apache License 2.0 ([licence](licenses/oarcrew/LICENSE), [notice](licenses/oarcrew/NOTICE)). The rest of the product is all rights reserved.

© 2026 edonis. All rights reserved. You may read this code; any other use requires written permission. Third-party components keep their own licenses.
