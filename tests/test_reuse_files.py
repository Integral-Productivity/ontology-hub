"""Tests for the hub-owned reuse files under reuse/ (ADR-0005).

reuse/index.json is the per-term index of Reuse Reports; reuse/floor-labels.json
is the saved label list of the floor vocabularies and the public hub ontologies.
Both are public, so neither may hold a term of a ``listed: false`` prefix.

    python -m pytest -q tests/test_reuse_files.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import jsonschema
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import build_site  # noqa: E402

REUSE = ROOT / "reuse"
#: Standalone Reuse Reports are committed here and linked by this URL.
REPORTS_URL = "https://github.com/Integral-Productivity/ontology-hub/blob/main/reuse/reports/"


def load(name: str):
    return json.loads((REUSE / name).read_text("utf-8"))


def registry() -> dict:
    return json.loads((ROOT / "registry.json").read_text("utf-8"))


def unlisted(reg: dict) -> set[str]:
    return {p for p, cfg in reg["prefixes"].items() if cfg.get("listed") is False}


def index_problems(index: dict, reg: dict, reports_dir: Path = REUSE / "reports") -> list[str]:
    """Why the index may not be published as it is; empty when it may."""
    problems = []
    hidden = unlisted(reg)
    for n, e in enumerate(index.get("entries", [])):
        where = f"entry {n} ({e.get('label')!r})"
        prefix = e.get("prefix")
        if prefix is None:
            report = e.get("report", "")
            if not report.startswith(REPORTS_URL):
                problems.append(f"{where}: no prefix, so its report must be under {REPORTS_URL}")
            elif not (reports_dir / report[len(REPORTS_URL):]).is_file():
                problems.append(f"{where}: report {report} is not committed in reuse/reports/")
        elif prefix not in reg["prefixes"]:
            problems.append(f"{where}: prefix {prefix} is not in registry.json")
        elif prefix in hidden:
            problems.append(f"{where}: prefix {prefix} is listed: false; its entries are withheld until public")
        if e.get("listed") is False:
            problems.append(f"{where}: an entry marked listed: false may not be published")
    return problems


def floor_problems(floor: dict, reg: dict) -> list[str]:
    """Hub terms in the floor list must come from a registered, listed prefix."""
    hidden = unlisted(reg)
    return [f"{t['iri']}: from {t['vocabulary']}, which is not a listed hub prefix"
            for t in floor.get("terms", [])
            if t.get("hub") and (t.get("vocabulary") in hidden or t.get("vocabulary") not in reg["prefixes"])]


REG = {"prefixes": {"/a/": {"repo": "a"}, "/b/": {"repo": "b", "listed": False}}}


def entry(**kw) -> dict:
    base = {"normalized_label": "role", "label": "Role", "outcome": "reuse",
            "matched_iri": "http://www.w3.org/ns/org#Role", "kind": "owl:Class",
            "report": "https://github.com/Integral-Productivity/a/blob/main/docs/reuse/r.reuse.yaml",
            "searched_at": "2026-12-10", "prefix": "/a/", "listed": True}
    return {**base, **kw}


# --- the rules, on made-up data -------------------------------------------------

def test_entry_for_a_listed_registered_prefix_passes():
    assert index_problems({"entries": [entry()]}, REG) == []


def test_entry_whose_prefix_is_not_in_the_registry_fails():
    assert "not in registry.json" in index_problems({"entries": [entry(prefix="/zzz/")]}, REG)[0]


def test_entry_for_an_unlisted_prefix_fails():
    # Also the check behind ontology-tooling#22: a prefix flipped back to listed: false
    # fails here until its entries are removed.
    assert "listed: false" in index_problems({"entries": [entry(prefix="/b/")]}, REG)[0]


def test_entry_marked_unlisted_fails():
    assert index_problems({"entries": [entry(listed=False)]}, REG)


def test_standalone_entry_needs_a_committed_hub_report(tmp_path):
    (tmp_path / "panarchy.reuse.yaml").write_text("topic: x\n")
    ok = entry(prefix=None, report=REPORTS_URL + "panarchy.reuse.yaml")
    assert index_problems({"entries": [ok]}, REG, tmp_path) == []
    missing = entry(prefix=None, report=REPORTS_URL + "nope.reuse.yaml")
    assert "not committed" in index_problems({"entries": [missing]}, REG, tmp_path)[0]
    elsewhere = entry(prefix=None)
    assert "must be under" in index_problems({"entries": [elsewhere]}, REG, tmp_path)[0]


def test_floor_term_from_an_unlisted_prefix_fails():
    term = {"iri": "https://x/b#T", "vocabulary": "/b/", "hub": True}
    assert floor_problems({"terms": [term]}, REG)
    assert floor_problems({"terms": [{**term, "vocabulary": "/a/"}]}, REG) == []
    assert floor_problems({"terms": [{**term, "vocabulary": "schema", "hub": False}]}, REG) == []


def test_schema_rejects_a_reuse_entry_without_an_iri():
    schema = load("index.schema.json")
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate({"entries": [entry(matched_iri=None)]}, schema)
    jsonschema.validate({"entries": [entry(outcome="none_found", matched_iri=None, kind=None)]}, schema)


# --- the committed files --------------------------------------------------------

def test_index_matches_its_schema():
    jsonschema.validate(load("index.json"), load("index.schema.json"))


def test_index_entries_are_publishable():
    assert index_problems(load("index.json"), registry()) == []


def test_floor_labels_hold_no_withheld_terms():
    floor = load("floor-labels.json")
    assert {"generated_at", "sources", "terms"} <= floor.keys()
    assert floor_problems(floor, registry()) == []


def test_reuse_path_is_not_a_registry_prefix():
    reg = registry()
    assert "/reuse/" not in reg["prefixes"] and "/reuse/" not in reg.get("reserved", [])


def test_built_site_serves_the_reuse_files(tmp_path):
    build_site.build(tmp_path / "site")
    for name in ("index.json", "floor-labels.json"):
        assert json.loads((tmp_path / "site" / "reuse" / name).read_text("utf-8")) == load(name)
