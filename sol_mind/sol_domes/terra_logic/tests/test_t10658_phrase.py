"""T10658 (the operator, 2026-11-04): dom.phrase reads and writes the phrase of ONT368 --

    <ment>/<dim>/(<dome>)/<verb> --<prop>=<val> --<flag>

"/" separates the address only; props are separated by spaces, as on the command line. The operator first had the
props as "/" segments (DEC601, 2026-11-03), then, 2026-11-04: "lets maintain the space between props, and not support
the /". His sample is the fixture. Each green has its red beside it.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
MENT = next(p for p in HERE.parents if (p / "sol_common").is_dir() and (p / "sol_mind").is_dir() and (p / "sol_work").is_dir())
sys.path.insert(0, str(MENT / "sol_atmos/sol_dome/terra_logic/pkg"))
spec = importlib.util.spec_from_file_location("dom_t10658_phrase_under_test", HERE / "do.py")
dom = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dom)

SAMPLE = "noument/common/ccred/vault.list --holder=noument --apply --format=json"


def test_t10658_the_operators_sample_parses():
    p = dom.parse_phrase(SAMPLE)
    assert p["errors"] == []
    assert (p["ment"], p["dimension"], p["dome"], p["verb"]) == ("noument", "common", "ccred", "vault.list")
    assert p["call"] == "noument/common/ccred/vault.list"
    assert p["props"] == [("holder", "noument"), ("apply", True), ("format", "json")]


def test_t10658_round_trips_and_translates_exactly():
    p = dom.parse_phrase(SAMPLE)
    t = dom.phrase_translations(p["call"], p["props"])
    assert t["phrase"] == SAMPLE
    assert t["command"] == "sol " + SAMPLE
    assert t["mcp"] == {"address": "noument/common/ccred/vault.list",
                        "args": {"holder": "noument", "apply": True, "format": "json"}}


def test_t10658_a_call_without_props_is_its_call():
    p = dom.parse_phrase("noument/work/tasks/t.get")
    assert p["errors"] == [] and p["props"] == [] and p["verb"] == "t.get"


def test_t10658_values_quote_by_the_shells_rules_and_may_hold_slashes():
    p = dom.parse_phrase("noument/work/tasks/t.add --paths_file=_tmp/t/x.txt --title='a b'")
    assert p["errors"] == []
    assert p["props"] == [("paths_file", "_tmp/t/x.txt"), ("title", "a b")]
    t = dom.phrase_translations(p["call"], p["props"])
    assert dom.parse_phrase(t["phrase"])["props"] == p["props"]


def test_t10658_a_repeated_prop_keeps_its_order():
    p = dom.parse_phrase("noument/work/notes/n.create --related=T1 --related=ONT2")
    assert p["props"] == [("related", "T1"), ("related", "ONT2")]
    assert dom.phrase_translations(p["call"], p["props"])["mcp"]["args"] == {"related": ["T1", "ONT2"]}


def test_t10658_the_solarspace_may_lead():
    p = dom.parse_phrase("solar/" + SAMPLE, solarspace="solar")
    assert p["errors"] == [] and p["ment"] == "noument"


@pytest.mark.parametrize("bad, why", [
    ("noument/common/ccred/vault.list/--holder=noument/--format=json", "never by /"),   # the operator, 2026-11-04
    ("noument/common/cc.red/vault.list", "never holds a dot"),                         # DEC601 rule 1
    ("noument/common/ccred/vaultlist", "always holds a dot"),                           # DEC601 rule 2
    ("noument/common/ccred/vault.list holder=noument", "starts with --"),              # DEC601 rule 3
    ("noument/common/ccred/vault.list/holder=noument", "starts with --"),
    ("noument/kitchen/ccred/vault.list", "dimension"),
    ("sol noument/common/ccred/vault.list --holder=noument", "drop it"),
    ("noument/common/ccred/vault.list --title='open", "quoting"),
])
def test_t10658_refuses_by_its_rule(bad, why):
    errors = dom.parse_phrase(bad)["errors"]
    assert errors and any(why in e for e in errors), errors


def test_t10658_complements_compose_into_the_phrase():
    r = {"home": "sister", "address": "domain/hers"}
    assert dom.compose_phrase(r, "h.list", "--limit=3") == "sister/domain/hers/h.list --limit=3"
    assert dom.compose_command(r, "h.list", "--limit=3") == "sol sister/domain/hers/h.list --limit=3"
    with pytest.raises(ValueError):
        dom.compose_phrase(r, "h.list", "limit=3")
