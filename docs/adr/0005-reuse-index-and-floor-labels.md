# 5. The hub publishes the reuse index and the floor label list under `/reuse/`

Date: 2026-12-11

## Status

Proposed 2026-12-11. Implements KTD3 and KTD4 of the ontology discovery and Reuse Report
plan, tracked in
[ontology-tooling#18](https://github.com/Integral-Productivity/ontology-tooling/issues/18).
Builds on ADR-0002 and ADR-0004 (`listed` is the single release signal).

Provenance: [ontology-tooling#18](https://github.com/Integral-Productivity/ontology-tooling/issues/18)

## Context

Before an ontology mints a new term, a Reuse Report records what was searched
and whether an existing term can be reused or extended. The search engine and
its commands ship in `ontology-tooling` 0.4.0 (`discover`, `floor-labels`,
`reuse-index-entry`). Three readers need the results in one public place:

- the deep search (`ontology-tooling discover`), whose `ontology-hub` source
  reads past results so a term searched once is found again, including a
  "none found" result;
- the run-time lookup server (`lookup_term`, a later pull request in a new
  repository), which answers an agent without running a search;
- people reviewing a new ontology.

Reuse Reports live in each ontology's repository. Some of those repositories
are private, so a hub build cannot read them. The index therefore has to be a
file committed in the hub.

Searching the 12 floor vocabularies live on every lookup would be slow and
would make the deep search and the lookup disagree when a vocabulary changes.
A saved label list that both read gives the same answer from both.

## Decision

1. **`/reuse/` is a hub-owned path.** The hub serves it from its own GitHub
   Pages site, like `/` and `/404`. It is not an ontology prefix, so it is not
   added to `registry.json` and the router does not change. A test fails if
   `/reuse/` is ever registered or reserved as a prefix.

2. **`reuse/index.json` is the per-term index.** One entry per searched term:
   normalized label, label, outcome (`reuse`, `extend` or `none_found`),
   matched IRI and kind, report URL, search date, hub prefix. Entries are
   written only by `ontology-tooling reuse-index-entry` and committed in the
   same hub change that registers or updates the prefix. `reuse/index.schema.json`
   is the contract; the lookup server reads the same file.

3. **The index is public like the registry, so it holds no withheld terms.**
   An entry for a prefix with `listed: false`, or an entry itself marked
   `listed: false`, fails `tests/test_reuse_files.py`. The same test fails
   when a prefix is set back to `listed: false` while it still has entries,
   so those entries must be removed in the same change
   ([ontology-tooling#22](https://github.com/Integral-Productivity/ontology-tooling/issues/22)).
   Until a private ontology goes public, `lookup_term` answers "not covered"
   for its terms; this is accepted.

4. **Standalone reports live in `reuse/reports/`.** A report that belongs to
   no ontology (for example a search done before a repository exists) is
   committed here, and its entries have no prefix. Such an entry must link to
   a report file that exists in `reuse/reports/`.

5. **`reuse/floor-labels.json` is the saved label list.** It holds the
   classes, properties and SKOS concepts of the 12 floor vocabularies and of
   every listed hub ontology whose Turtle file is public, with each source's
   URL and fetch date. `floor-labels.yml` rebuilds it every Monday. It opens a
   pull request only when terms or sources changed (dates alone do not
   count). When a source cannot be read, the run fails, the committed list is
   kept, and an issue names the source.

6. **The site publishes both files as committed.** `build_site.py` copies
   `reuse/*.json` into the site, and `pages.yml` redeploys on a change under
   `reuse/`, so a merge that changes only reuse files is served.

## Consequences

- The deep search and the lookup server read the same two files over HTTPS
  at `https://ontology.integralproductivity.com/reuse/`.
- Registering a new public ontology changes what the floor list should hold;
  the next weekly rebuild picks it up.
- The rebuild pull request is opened with the workflow token, which does not
  start other workflows. The workflow dispatches `validate` on the branch so
  the required check runs.
- The floor list is about 1.3 MB. That is fine for a server-side fetch; it is
  not meant for browsers.
- The first list was built with a corrected GeoSPARQL URL, because the URL
  shipped in `ontology-tooling` 0.4.0 returns 404. The weekly rebuild will
  fail and open an issue until `ontology-tooling` ships the corrected URL and
  `floor-labels.yml` pins that version.

## Revisit triggers

- The index or the floor list grows past what one HTTPS fetch per lookup
  serves well (for example above 10 MB): split or move it to the lookup
  server's database.
- A private ontology needs run-time lookup before it goes public: the index
  would need an access-controlled copy, which this decision rules out.
- The hub domain moves (hub issue #22): the published URLs change.

## Alternatives rejected

- **Add `/reuse/` to `registry.json` or `reserved`.** The registry maps
  ontology prefixes to repositories, and any registry change redeploys the
  Worker. A hub-owned data path needs neither.
- **Build the index from each ontology's reports at hub build time.** A hub
  build cannot read private repositories.
- **Search the floor vocabularies live.** Slower, and the deep search and the
  lookup could disagree.
