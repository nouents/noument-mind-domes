"""J288 (DEC648): dom.check read mind/mindset as 'retired_unrecorded' after its canon rename, although DOM046 moved to
mind/settings with mind/mindset in past_addresses. A RENAME's old address is recorded by the successor's record; a
true retirement still needs its own retired record. Both directions pinned (L166)."""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

DO = Path(__file__).resolve().parents[1] / "do.py"
ROOT = Path(__file__).resolve().parents[4]
for p in (ROOT / "sol_atmos" / "sol_dome" / "terra_logic" / "pkg", ROOT):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))
_spec = importlib.util.spec_from_file_location("domes_do_j288", DO)
m = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(m)


def _view(kind):
    return {"canon_source": "noument", "retired": [{"name": "sol_old", "address": "mind/old", "state": "retired",
                                                     "kind": kind, "successor": "mind/new"}]}


def _rec(**kw):
    return {"ment": "noument", "file_id": "DOM1", "path": "x", "record": {"id": "DOM1", "home": "noument", "address": "mind/new", "state": "live", **kw}}


def _kinds(found):
    return {f["kind"] for f in found}


def test_a_rename_is_recorded_by_its_successors_past_address():
    found = m.findings_for({}, [_rec(past_addresses=["mind/old"])], _view("rename"), {})
    assert "retired_unrecorded" not in _kinds(found)


def test_a_rename_without_the_past_address_is_still_unrecorded():
    found = m.findings_for({}, [_rec()], _view("rename"), {})
    assert "retired_unrecorded" in _kinds(found)


def test_a_retirement_still_needs_its_own_retired_record():
    found = m.findings_for({}, [_rec(past_addresses=["mind/old"])], _view("retire"), {})
    assert "retired_unrecorded" in _kinds(found)
