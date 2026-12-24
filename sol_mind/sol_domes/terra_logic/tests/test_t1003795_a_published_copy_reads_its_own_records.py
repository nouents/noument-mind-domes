"""T1003795: the published register can be read by somebody who has nothing but the publication.

A visitor of nouents/noument-mind-domes could list the register and not open one entry: the lookup asks the mentspaces of
a solarspace, a published copy is none, and dom.show needed canon's resolver, which is not published.
"""
from __future__ import annotations

import asyncio
import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

HERE = Path(__file__).resolve().parents[1]
MENT = next(p for p in HERE.parents if (p / "sol_common").is_dir() and (p / "sol_mind").is_dir())
sys.path.insert(0, str(MENT / "sol_atmos/sol_dome/terra_logic/pkg"))
spec = importlib.util.spec_from_file_location("dom_published_under_test", HERE / "do.py")
dom = importlib.util.module_from_spec(spec)
sys.modules["dom_published_under_test"] = dom
spec.loader.exec_module(dom)

RECORDS = "sol_mind/sol_domes/terra_data/records"


def _record(root: Path, n: int, address: str, state: str = "live") -> None:
    folder = root / RECORDS
    folder.mkdir(parents=True, exist_ok=True)
    dim, _, concept = address.partition("/")
    (folder / f"DOM{n:03d}-{address.replace('/', '-')}.yaml").write_text(
        f"id: DOM{n:03d}\nhome: noument\ndimension: {dim}\nconcept: '{concept}'\naddress: {address}\nstate: {state}\n")


@pytest.fixture
def copy(tmp_path):
    root = tmp_path / "downloads" / "noument-mind-domes"
    _record(root, 2, "atmos/dome")
    _record(root, 41, "mind/domes")
    return root


@pytest.mark.parametrize("wanted", ["DOM002", "atmos/dome", "noument/atmos/dome"])
def test_a_published_copy_finds_its_own_record(copy, wanted):
    assert dom.find_record(copy, wanted)["record"]["id"] == "DOM002"


def test_an_unknown_id_is_still_nothing(copy):
    assert dom.find_record(copy, "DOM999") is None


def test_a_mentspace_is_read_once_and_a_bare_pair_still_names_a_ment(copy):
    ment = copy.parent / "noument"
    (ment / "sol_work").mkdir(parents=True)
    _record(ment, 2, "atmos/dome")
    assert dom.find_record(ment, "DOM002")["ment"] == "noument"
    assert dom.find_record(ment, "atmos/dome") is None      # no sol_atmos here: the pair reads <ment>/<dimension>


def _show(root: Path, wanted: str):
    klass = next(c for c in vars(dom).values() if isinstance(c, type) and "show" in vars(c) and "resolve" in vars(c))
    me = SimpleNamespace(root=root, _cfg=lambda app, k: wanted if k == "dom" else "")
    return asyncio.run(vars(klass)["show"](me, SimpleNamespace()))


def test_show_without_canon_gives_the_record_and_says_what_it_did_not_read(copy):
    out = _show(copy, "DOM041")
    assert out["success"], out["message"]
    assert out["data"]["record"]["address"] == "mind/domes"
    assert out["data"]["derived"] is None and "resolve.py" in out["data"]["derived_unread"]
