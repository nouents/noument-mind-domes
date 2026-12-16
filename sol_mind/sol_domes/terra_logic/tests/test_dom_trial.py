"""DEC585 amendment 1 (T10241): dom.create's tmprun builds the real dome under _tmp, spends no id and touches no live target.

canon is a planted runner here, so what is pinned is dom.create's side: what it asks of canon, where the trial record lands, and
that a refused build leaves no record. The real build is pinned in canon's test_t10241_dome_build_follows_the_scaffold.py.
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

HERE = Path(__file__).resolve().parents[1]
MENT = next(p for p in HERE.parents if (p / "sol_common").is_dir() and (p / "sol_mind").is_dir())
sys.path.insert(0, str(MENT / "sol_atmos/sol_dome/terra_logic/pkg"))
spec = importlib.util.spec_from_file_location("dom_trial_under_test", HERE / "do.py")
dom = importlib.util.module_from_spec(spec)
sys.modules["dom_trial_under_test"] = dom
spec.loader.exec_module(dom)
SCHEMA = yaml.safe_load((HERE / "schemas" / "dom.schema.yaml").read_text())


class Canon:
    def __init__(self, ok=True):
        self.ok, self.argv = ok, None

    def __call__(self, argv, **kw):
        self.argv = argv
        return subprocess.CompletedProcess(argv, 0 if self.ok else 1, stdout=json.dumps(
            {"success": self.ok, "message": "built" if self.ok else "refused by canon", "data": {"verdict": "conformant"}}),
            stderr="")


def _trial(root, runner, address="domain/example", purpose="A trial"):
    return dom.build_trial(root, address, purpose, SCHEMA, f"{root.name}/mind/domes", "", runner=runner, stamp="S")


def test_it_asks_canon_for_a_tmprun_under_this_mentspaces_tmp(tmp_path):
    root, canon = tmp_path / "sister", Canon()
    out = _trial(root, canon)
    assert out["success"] is True
    assert canon.argv[1] == "sister/common/canon/canon.dome.build"
    assert {"--dim=domain", "--concept=example", "--purpose=A trial", "--run_mode=tmprun"} <= set(canon.argv)
    assert f"--target_root={root}/_tmp/dom.create/S-domain-example" in canon.argv


def test_the_trial_record_is_valid_spends_no_id_and_sits_inside_the_trial(tmp_path):
    root = tmp_path / "sister"
    out = _trial(root, Canon())
    path = Path(out["record"])
    assert root / "_tmp" in path.parents and path.name == "DOM000-domain-example.yaml"
    rec = yaml.safe_load(path.read_text())
    assert rec["id"] == "DOM000" and rec["home"] == "sister" and dom.validate_record(rec, SCHEMA) == []
    assert not (root / "sol_mind").exists() and not (root / "_state").exists()


def test_a_refused_build_leaves_no_record(tmp_path):
    root = tmp_path / "sister"
    out = _trial(root, Canon(ok=False))
    assert out["success"] is False and "refused by canon" in out["message"] and out["record"] is None
    assert not list(root.rglob("DOM000*"))


def test_canon_that_gives_no_answer_is_a_failure(tmp_path):
    def silent(argv, **kw):
        return subprocess.CompletedProcess(argv, 0, stdout="", stderr="no answer")
    assert _trial(tmp_path / "sister", silent)["success"] is False


@pytest.mark.parametrize("address", ["domain", "domain/a/b", "/x", "domain/Bad", "../x/y"])
def test_an_address_that_is_not_dim_and_concept_runs_nothing(address, tmp_path):
    canon = Canon()
    out = _trial(tmp_path / "sister", canon, address=address)
    assert out["success"] is False and canon.argv is None


def test_the_verb_takes_run_modes_as_its_whole_consent():
    src = (HERE / "do.py").read_text()
    assert 'add_scenario("dom.create", h.create,' in src
    line = next(l for l in src.splitlines() if 'add_scenario("dom.create", h.create,' in l)
    assert "run_mode_consent=True" in line and "mutating=True" not in line


# ---- the operational build (s016): canon builds, and only then is an id minted -------------------------------------------------

class Mint:
    def __init__(self, fail=False):
        self.fail, self.records = fail, []

    def __call__(self, root, rec, schema):
        if self.fail:
            raise ValueError("schema says no")
        self.records.append(rec)
        return "DOM445", root / "DOM445.yaml"


def test_oprun_asks_canon_then_mints_one_record(tmp_path, monkeypatch):
    mint, canon = Mint(), Canon()
    monkeypatch.setattr(dom, "mint_and_write", mint)
    out = dom.build_live(tmp_path / "sister", "domain/fresh", "A real one", SCHEMA, "sister/mind/domes", "", runner=canon)
    assert out["success"] is True and out["id"] == "DOM445" and len(mint.records) == 1
    assert "--run_mode=oprun" in canon.argv and not [a for a in canon.argv if a.startswith("--target_root")]
    assert mint.records[0]["address"] == "domain/fresh" and mint.records[0]["home"] == "sister"


def test_a_refused_build_spends_no_id(tmp_path, monkeypatch):
    mint = Mint()
    monkeypatch.setattr(dom, "mint_and_write", mint)
    out = dom.build_live(tmp_path / "sister", "domain/fresh", "A real one", SCHEMA, "sister/mind/domes", "", runner=Canon(ok=False))
    assert out["success"] is False and mint.records == [] and out["id"] is None


def test_a_failed_mint_says_the_dome_stands_unregistered_and_how_to_register_it(tmp_path, monkeypatch):
    monkeypatch.setattr(dom, "mint_and_write", Mint(fail=True))
    out = dom.build_live(tmp_path / "sister", "domain/fresh", "A real one", SCHEMA, "sister/mind/domes", "", runner=Canon())
    assert out["success"] is False and out["id"] is None
    assert "dom.register" in out["message"] and "sister/sol_domain/sol_fresh" in out["message"]


# ---- the operator 2026-10-31: 'default purpose to to_be_defined so it can be run without explicit' -----------------------------

@pytest.mark.parametrize("given, want", [("", "to_be_defined"), ("   ", "to_be_defined"), (None, "to_be_defined"), ("A real one", "A real one")])
def test_a_phrase_with_no_purpose_reads_to_be_defined(given, want):
    assert dom.phrase_purpose(given) == want


def test_the_default_is_a_purpose_canon_accepts():
    canon = Canon()
    assert dom.phrase_purpose("") and "\n" not in dom.phrase_purpose("")
    src = (HERE / "do.py").read_text()
    assert "needs --purpose" not in src
