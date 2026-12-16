"""DEC717 (T11894, W1946 step 03): common/services is retired, and work/wservs is its successor.

Pinned from the records themselves, the matrix and the DOM register, never from a report of the act:
- the matrix carries the retirement row for common/sol_services: its address, its successor's address, DEC717 as its
  authority and a forwarding close (D146 rule 6 requires one);
- the matrix no longer REQUIRES sol_services in the common dimension;
- the DOM register reads DOM032 retired with successor work/wservs, and DOM488 work/wservs live;
- the successor really serves what the retired address is forwarded to: the services verbs are bound there.

Every name carries `dec717`.
"""
from __future__ import annotations

from pathlib import Path

import yaml

TERRA = Path(__file__).resolve().parents[1]
MENT = next(p for p in TERRA.parents if (p / "sol_common").is_dir() and (p / "sol_mind").is_dir())
MATRIX = MENT / "sol_common" / "sol_canon" / "terra_logic" / "lib" / "matrix" / "canon_matrix.yaml"
RECORDS = MENT / "sol_mind" / "sol_domes" / "terra_data" / "records"


def _matrix() -> dict:
    return yaml.safe_load(MATRIX.read_text(encoding="utf-8"))


def _dom(dom_id: str) -> dict:
    found = sorted(RECORDS.glob(f"{dom_id}-*.yaml"))
    assert len(found) == 1, [p.name for p in found]
    return yaml.safe_load(found[0].read_text(encoding="utf-8"))


def test_dec717_the_matrix_carries_the_retirement_row_with_its_successor_authority_and_close():
    row = (_matrix().get("retired_domes") or {}).get("sol_services")
    assert isinstance(row, dict), "no retired_domes row for sol_services"
    assert row.get("state") == "retired"
    assert row.get("retired_address") == "common/services"
    assert row.get("address_successor") == "work/wservs"
    assert "DEC717" in str(row.get("authority") or "")
    assert str(row.get("window_closes") or "").strip(), "a retirement names when its forwarding closes (D146 rule 6)"


def test_dec717_the_common_dimension_no_longer_requires_sol_services():
    common = ((_matrix().get("canon_control_terms") or {}).get("dimensions") or {}).get("common") or {}
    for key in ("i.v!", "i.v", "s.v"):
        assert "sol_services" not in (common.get(key) or []), key


def test_dec717_the_register_reads_dom032_retired_with_its_successor():
    rec = _dom("DOM032")
    assert rec.get("address") == "common/services"
    assert rec.get("state") in ("retired", "removed"), rec.get("state")
    assert rec.get("successor") == "work/wservs"
    assert any(h.get("state") == "retired" for h in rec.get("history") or []), "the register keeps the retirement in its history"


def test_dec717_the_successor_is_live_and_serves_the_services_verbs():
    rec = _dom("DOM488")
    assert rec.get("address") == "work/wservs" and rec.get("state") == "live"
    do_py = (MENT / "sol_work" / "sol_wservs" / "terra_logic" / "do.py").read_text(encoding="utf-8")
    binding = (MENT / "sol_common" / "sol_ccron" / "terra_logic" / "lib" / "services" / "binding.py").read_text(encoding="utf-8")
    assert "bind_scenarios(self" in do_py
    for verb in ("services.list", "services.show", "services.run", "services.healthcheck", "services.catalog"):
        assert f'"{verb}"' in binding, verb
