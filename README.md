# ontology-hub

Domain-level infrastructure for **<https://ontology.integralproductivity.com/>**.
No ontology lives here. Each ontology is its own repository and publishes its
own GitHub Pages project site; this hub decides which path goes to which
repository, and serves the root landing page.

```
registry.json      path prefix → publishing repository (edit this to add an ontology)
worker.js          ontology-router Cloudflare Worker: routing + content negotiation
build.py           inlines registry.json into worker.js → deployable script
build_site.py      renders the landing page (/) from registry.json
smoke.py           live acceptance checks against the domain
reuse/             hub-owned reuse data served at /reuse/ (ADR-0005):
                   index.json (Reuse Report index), floor-labels.json (saved label list),
                   reports/ (standalone Reuse Reports)
tests/             Worker routing tests (node --test) and reuse-file tests (pytest), run on every PR
docs/adr/          decisions; ADR-0001 records the move from metawork-ontology
```

## How a request is served

1. Cloudflare route `ontology.integralproductivity.com/*` runs Worker `ontology-router`.
2. A request under a registered prefix (or for that prefix's `.ttl`) whose
   `Accept` prefers RDF over HTML gets `303 See Other` → the ontology's `.ttl`.
3. Otherwise a registered prefix is fetched from
   `integral-productivity.github.io/<repo><path>` (`mode: project-site`).
4. Every other path (`/`, `/404`) passes through to GitHub Pages for this
   repository, which owns the custom domain.

## Add an ontology

1. In the ontology repo: build its site so files sit under its prefix
   (`site/<name>/…`) and the Turtle file at the root (`site/<name>.ttl`), deploy Pages as a project site,
   no custom domain.
2. Here: add the prefix to `registry.json` (`mode: project-site`,
   `turtle: /<name>.ttl` at the root, `title`, `source`, and `listed: false`
   until the first public release; ADR-0002). Prefixes are permanent once
   published; reserved ones are listed under `reserved`. `listed` is the
   release signal (ADR-0004): removing `listed: false` puts the prefix on the
   landing page and makes `smoke.py` assert its page and Turtle file.
3. Open a PR. `validate` runs the routing tests; on merge, `deploy-router`
   uploads the Worker and runs `smoke.py`, and `pages` rebuilds the landing page.

## Deploy

`main` is protected by the repository ruleset in
[`.github/rulesets/main.json`](.github/rulesets/main.json): changes arrive by
pull request only (squash), the `router-and-site` check from `validate` must
pass, and force-push and deletion are blocked. A push to `main` redeploys the
live Worker, so this is the gate in front of production. The file is the
record; apply edits with
`gh api -X PUT repos/Integral-Productivity/ontology-hub/rulesets/<id> --input .github/rulesets/main.json`.

- `deploy-router.yml` — on change to the Worker or registry. Needs secret
  `CLOUDFLARE_API_TOKEN` in environment `cloudflare`, which only `main` may
  deploy to (Workers Scripts: Edit on account *Integral
  Productivity LLC*; Workers Routes: Edit and Zone: Read on zone
  `integralproductivity.com`).
- `pages.yml` — the landing page. Pages source: GitHub Actions; custom domain
  `ontology.integralproductivity.com`, Enforce HTTPS on.
- `floor-labels.yml` — weekly rebuild of `reuse/floor-labels.json` with
  `ontology-tooling floor-labels`; opens a pull request when terms change and
  an issue when a source cannot be read (ADR-0005).
- `smoke.yml` — daily and on demand; the acceptance checks from
  [metawork-ontology#1](https://github.com/Integral-Productivity/metawork-ontology/issues/1),
  run for every prefix in `registry.json` (ADR-0004). Routing and 303
  negotiation are asserted for every prefix; the page and Turtle file are
  asserted for released prefixes and reported as `PEND` for `listed: false`
  ones. Only `FAIL` fails the run. Planning logic is unit-tested with
  `python -m unittest discover -s tests`.

Manual equivalent: `python build.py > /tmp/ontology-router.js`, then upload as
Workers script `ontology-router` (`PUT /accounts/{account}/workers/scripts/ontology-router`,
multipart, `metadata.body_part = "script"`).

## License

Content CC-BY-SA-4.0; code MIT. See [`LICENSE.md`](LICENSE.md).
