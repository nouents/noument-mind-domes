"""T12052 s05: dom.retire declares the consent its body already holds.

dom.retire passes --yapply to common/canon only when it was given one, and otherwise answers "PREVIEW ... -- add
--yapply" (read 2026-11-19). Its registration declared nothing, so the catalog read consent "undeclared". A gated
verb with a preview declares mutating=True, preview=True (T9595, T9744), as dom.delete declares mutating=True.
"""
from __future__ import annotations

from pathlib import Path

DO = Path(__file__).resolve().parents[1] / "do.py"


def test_dom_retire_declares_gated_consent_with_a_preview():
    src = DO.read_text(encoding="utf-8")
    start = src.index('self.add_scenario("dom.retire"')
    line = src[start:src.index("\n", start)]
    assert "mutating=True" in line and "preview=True" in line, line
