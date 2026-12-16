"""dom.retire (N9373, W1801): the lifecycle's middle verb, and the register never says `retired` alone.

canon.matrix.dome.retire writes the retired_domes row and then notifies the register through dom.update --state=retired
(common/canon lib/domes/dom_register.py). dom.update used to accept that state from anyone, so a retirement written to the
register alone made register and matrix disagree. The register now takes `retired` only where the matrix holds the row,
and dom.retire carries the phrase to canon's act.

The dome is loaded from THIS file's tree, so a staged copy tests itself (T10158).
"""
from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
MENT = next(p for p in HERE.parents if (p / "sol_common").is_dir() and (p / "sol_mind").is_dir() and (p / "sol_work").is_dir())
sys.path.insert(0, str(MENT / "sol_atmos/sol_dome/terra_logic/pkg"))
spec = importlib.util.spec_from_file_location("dom_retire_under_test", HERE / "do.py")
dom = importlib.util.module_from_spec(spec)
sys.modules["dom_retire_under_test"] = dom
spec.loader.exec_module(dom)

VIEW = {"retired": [{"name": "sol_rhythms", "address": "common/rhythms", "state": "retired", "kind": "dissolution",
                     "successor": "common/ccron"}]}


def test_the_row_is_found_by_its_address():
    assert dom.retirement_row(VIEW, "common", "rhythms")["successor"] == "common/ccron"


def test_no_row_means_the_register_may_not_say_retired():
    assert dom.retirement_row(VIEW, "mind", "profile") is None
    assert dom.retirement_row({"retired": []}, "common", "rhythms") is None


def test_dom_retire_is_registered_and_previews_through_canon():
    env = dict(os.environ)
    env["PYTHONPATH"] = str(MENT / "sol_atmos/sol_dome/terra_logic/pkg") + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    env.setdefault("DOME_MENTSPACE_ROOT", str(MENT))
    r = subprocess.run([sys.executable, str(HERE / "do.py"), "-x", "dom.retire", "--dom=DOM046", "--successor=mind/awakening",  # a live dome, previewed only (DOM047 is retired, W1801)
                        
                        "--reason=test preview only", "--format=json"], capture_output=True, text=True, timeout=300, env=env, cwd=str(MENT))
    out = r.stdout
    i = 0 if out.startswith("{") else out.find("\n{") + 1
    assert "{" in out, f"no envelope: {out[-300:]} {r.stderr[-300:]}"
    d, _ = json.JSONDecoder().raw_decode(out[i:])
    data = d.get("data") or {}
    assert "PREVIEW" in d.get("message", ""), d.get("message")
    assert data.get("canon_call", [""])[0].endswith("/common/canon/dom.retire")  # the whole act is canon's (POL062 R10)
    assert "--yapply" not in data.get("canon_call", [])
