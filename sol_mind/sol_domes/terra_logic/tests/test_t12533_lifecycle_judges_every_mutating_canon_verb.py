"""T12533 (doment N10164 F05): dom.check's lifecycle criterion judges every mutating canon verb, not five literals.

lifecycle_verdict read green when five `self._dom_notify("<act>"` strings appeared in canon's source: it proved that
five call sites existed, and could not see a mutating verb without one -- a check whose subject is its own declaration
agrees with itself (L173). Measured 2026-11-23 by an AST reach over canon's handlers: of the 17 verbs that carry the
custody check (2da7ee962), 6 reach _dom_notify and 11 do not (item.add/remove/rename/move, dome.restore,
dome.data.dissolve, dome.alias.retire, dome.consumer.repath, dome.build, dom.retire, mentspace.retire).

The rule: every handler whose first act is canon's custody check is a mutating dome verb; each reaches the register
notify (directly or through the handler's own helpers), or is declared exempt with its reason. A source in which the
instrument finds no such handler is blind, never green.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
MENT = next(p for p in HERE.parents if (p / "sol_common").is_dir() and (p / "sol_mind").is_dir() and (p / "sol_work").is_dir())
sys.path.insert(0, str(MENT / "sol_atmos/sol_dome/terra_logic/pkg"))
spec = importlib.util.spec_from_file_location("dom_t12533", HERE / "do.py")
dom = importlib.util.module_from_spec(spec)
sys.modules["dom_t12533"] = dom
spec.loader.exec_module(dom)


def _write(root: Path, do_text: str) -> None:
    for rel, text in (("sol_common/sol_canon/terra_logic/do.py", do_text),
                      ("sol_common/sol_canon/terra_logic/lib/domes/dom_register.py", "dom.create dom.update dom.delete")):
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)


def _src(*handlers: str, extra: str = "") -> str:
    return ("class CanonHandlers:\n    def _custody_refusal(self, verb, app):\n        return None\n"
            "    def _dom_notify(self, act, **kw):\n        return {}\n" + "".join(handlers) + extra)


def _h(name: str, verb: str, body: str) -> str:
    return (f"    async def {name}(self, app):\n        _custody = self._custody_refusal({verb!r}, app)\n"
            f"        if _custody is not None:\n            return _custody\n        {body}\n")


def test_t12533_a_silent_mutating_verb_reads_not_built_and_is_named(tmp_path):
    _write(tmp_path, _src(_h("handle_a", "canon.matrix.dome.add", 'self._dom_notify("adopt")'),
                          _h("handle_b", "canon.matrix.dome.data.dissolve", "return {}")))
    v = dom.lifecycle_verdict(tmp_path)
    assert v["verdict"] == "not_built"
    assert "canon.matrix.dome.data.dissolve" in v["reading"] and "canon.matrix.dome.add" not in v["reading"]


def test_t12533_a_notify_reached_through_another_handler_counts(tmp_path, monkeypatch):
    monkeypatch.setattr(dom, "LIFECYCLE_EXEMPT", {})   # the fixture's canon has none of the live exempt verbs
    _write(tmp_path, _src(_h("handle_a", "canon.matrix.dome.retire", 'self._dom_notify("retire")'),
                          _h("handle_b", "dom.retire", "return await self.handle_a(app)")))
    assert dom.lifecycle_verdict(tmp_path)["verdict"] == "green"


def test_t12533_a_source_with_no_mutating_verb_is_blind_not_green(tmp_path):
    # every one of the five old literals is present, in handlers that carry no custody check: the old instrument read
    # this green; the population it can see is empty, so the verdict is blind
    _write(tmp_path, _src(extra="".join(f"    async def handle_{a}(self, app):\n        self._dom_notify({a!r})\n"
                                        for a in ("adopt", "retire", "retract", "remove", "relocate"))))
    v = dom.lifecycle_verdict(tmp_path)
    assert v["verdict"] == "not_built" and "blind" in v["reading"]


def test_t12533_an_exempt_verb_needs_its_reason_and_is_named(monkeypatch, tmp_path):
    _write(tmp_path, _src(_h("handle_a", "canon.matrix.dome.consumer.repath", "return {}")))
    monkeypatch.setattr(dom, "LIFECYCLE_EXEMPT", {"canon.matrix.dome.consumer.repath": "repaths callers' code; the dome's state is unchanged"})
    v = dom.lifecycle_verdict(tmp_path)
    assert v["verdict"] == "green" and "exempt" in v["reading"]


def test_t12533_an_exemption_naming_no_mutating_verb_is_stale_and_reads_red(monkeypatch, tmp_path):
    _write(tmp_path, _src(_h("handle_a", "canon.matrix.dome.add", 'self._dom_notify("adopt")')))
    monkeypatch.setattr(dom, "LIFECYCLE_EXEMPT", {"canon.matrix.dome.gone": "a verb that no longer exists"})
    v = dom.lifecycle_verdict(tmp_path)
    assert v["verdict"] == "not_built" and "canon.matrix.dome.gone" in v["reading"] and "stale" in v["reading"]


def test_t12533_the_live_exemptions_each_name_a_live_mutating_verb_with_a_reason():
    """Read from canon's live source: every declared exemption names a verb that carries the custody check, and says why
    the dome's address, state and home are unchanged by it (2026-11-23: four, each read in its handler)."""
    canon_do = (MENT / "sol_common/sol_canon/terra_logic/do.py").read_text(encoding="utf-8")
    live = dom._mutating_canon_verbs(canon_do)
    assert dom.LIFECYCLE_EXEMPT, "no exemption declared"
    for verb, reason in dom.LIFECYCLE_EXEMPT.items():
        assert verb in live, f"{verb} is exempt but is not a mutating canon verb"
        assert len(str(reason).strip()) >= 40, f"{verb}'s exemption gives no reason"
