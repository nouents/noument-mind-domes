"""T14154 (animent msg-20261202-161550-animent-9b0a; ONT364): the dome-name rule is belt.py's, asked at every site.

canon's lib/solar/belt.py holds CONFORMING_SLUG = ^[a-z0-9]+$ (the operator's ruling of 2026-11-25: letters and digits).
Five sites restated a LETTER-FIRST rule beside it, so a conforming digit-first name -- animent/domain/3dm -- was refused
by dom.register ("each part is a lowercase name") and by the matrix declaration, while the router, the review and the
readiness reading accepted it. Each site now reads belt.DOME_NAME_PARSE: what a dome folder name may be when it is
PARSED, which is every conforming name plus the `_` the legacy domes still carry.

RED FIRST: on HEAD belt.py has no DOME_NAME_PARSE and every site refuses 3dm.
"""
from __future__ import annotations

import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

HERE = Path(__file__).resolve().parents[1]
MENT = next(p for p in HERE.parents if (p / "sol_common").is_dir() and (p / "sol_mind").is_dir())
CANON = MENT / "sol_common" / "sol_canon" / "terra_logic" / "lib"
sys.path.insert(0, str(MENT / "sol_atmos/sol_dome/terra_logic/pkg"))


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


dom = _load("dom_t14154_under_test", HERE / "do.py")
belt = _load("belt_t14154_under_test", CANON / "solar" / "belt.py")
readiness = _load("readiness_t14154_under_test", CANON / "domes" / "readiness.py")
SCHEMA = yaml.safe_load((HERE / "schemas" / "dom.schema.yaml").read_text())
CONFORMING = ["3dm", "3d", "a1", "example", "x86"]        # each matches belt.CONFORMING_SLUG
LEGACY = ["codex_app", "pw_cli"]                           # live domes that still parse (belt.py: a lint, not a parse rule)
NEVER = ["_x", "Abc", "a.b", "a-b", ""]


@pytest.fixture
def root(tmp_path):
    ment = tmp_path / "solar" / "animent"
    ment.mkdir(parents=True)
    (ment / "sol_common").symlink_to(MENT / "sol_common")
    return ment


def test_t14154_the_parse_rule_admits_every_conforming_name_and_the_legacy_underscore():
    rule = re.compile(belt.DOME_NAME_PARSE)
    assert all(belt.CONFORMING_SLUG.match(n) and rule.fullmatch(n) for n in CONFORMING)
    assert all(rule.fullmatch(n) for n in LEGACY)
    assert not any(rule.fullmatch(n) for n in NEVER)


@pytest.mark.parametrize("name", CONFORMING + LEGACY)
def test_t14154_parse_fullpath_reads_the_name_as_a_belt_and_as_a_path(name, root):
    want = ("animent", f"domain/{name}", f"animent/sol_domain/sol_{name}")
    for form in (f"animent/domain/{name}", f"domain/{name}", f"animent/sol_domain/sol_{name}"):
        p = dom.parse_fullpath(form, root)
        assert (p["ment"], p["address"], p["fullpath"]) == want, form


def test_t14154_parse_fullpath_still_refuses_what_is_not_a_name(root):
    for bad in ("animent/domain/Abc", "animent/domain/_x", "animent/do main/x"):
        with pytest.raises(ValueError):
            dom.parse_fullpath(bad, root)


class Canon:
    def __init__(self):
        self.argv = None

    def __call__(self, argv, **kw):
        self.argv = argv
        return subprocess.CompletedProcess(argv, 0, stdout=json.dumps(
            {"success": True, "message": "built", "data": {"verdict": "conformant"}}), stderr="")


@pytest.mark.parametrize("name", CONFORMING)
def test_t14154_build_trial_asks_canon_for_a_digit_first_name(name, tmp_path):
    canon = Canon()
    out = dom.build_trial(tmp_path / "sister", f"domain/{name}", "A trial", SCHEMA, "sister/mind/domes", "",
                          runner=canon, stamp="S")
    assert "is not <dim>/<concept>" not in out["message"], out["message"]
    assert canon.argv is not None and f"--concept={name}" in canon.argv


def test_t14154_build_trial_keeps_the_dimension_letter_first_and_refuses_a_non_name(tmp_path):
    for bad in ("3d/example", "domain/Abc", "domain/a.b", "domain"):
        canon = Canon()
        out = dom.build_trial(tmp_path / "sister", bad, "A trial", SCHEMA, "sister/mind/domes", "", runner=canon, stamp="S")
        assert out["success"] is False and canon.argv is None, bad


@pytest.mark.parametrize("name", CONFORMING + LEGACY)
def test_t14154_readiness_reads_the_address_and_the_folder_path(name):
    m = readiness.ADDRESS_RE.match(f"animent/domain/{name}")
    assert m and m.group("concept") == name
    assert readiness.ADDRESS_RE.match(f"sol animent/domain/{name}/do.help").group("concept") == name
    s = readiness.SOLPATH_RE.search(f"/x/animent/sol_domain/sol_{name}/terra_logic/do.py")
    assert s and s.group("concept") == name


def test_t14154_the_matrix_schema_binding_key_is_the_same_rule():
    schema = json.loads((CANON / "matrix" / "canon_matrix.schema.json").read_text(encoding="utf-8"))
    patterns = []

    def walk(node):
        if isinstance(node, dict):
            if "bindings" in node and isinstance(node["bindings"], dict) and "propertyNames" in node["bindings"]:
                patterns.append(node["bindings"]["propertyNames"]["pattern"])
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)
    walk(schema)
    assert patterns, "the schema holds no bindings key pattern: this test reads nothing"
    for pat in patterns:
        assert pat == f"^[a-z][a-z0-9_]*/sol_{belt.DOME_NAME_PARSE}$", pat
        assert all(re.match(pat, f"domain/sol_{n}") for n in CONFORMING + LEGACY)
        assert not re.match(pat, "3d/sol_example")


def test_t14154_no_site_restates_a_letter_first_dome_name():
    src = (HERE / "do.py").read_text(encoding="utf-8")
    assert 're.fullmatch(r"[a-z][a-z0-9_.-]*", p)' not in src and 're.fullmatch(r"[a-z][a-z0-9_]*", p)' not in src
    rd = (CANON / "domes" / "readiness.py").read_text(encoding="utf-8")
    assert "(?P<concept>[a-z][a-z0-9_]*)" not in rd
