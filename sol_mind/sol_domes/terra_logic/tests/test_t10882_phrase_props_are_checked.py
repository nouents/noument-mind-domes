"""T10882: a sentence's props are checked against what its verb accepts.

MEASURED 2026-11-08 (T10881): dom.phrase checked a phrase's VERB against the dome's registered verbs, but not its
props: "noument/work/wconv/conv.subagent.plan --brief_file=..." read green before --brief_file existed, and the same
sentence would have been refused at run time (T6192: unknown_flag). dom.phrase.check reads the flags the dome accepts
from the dome itself -- its --help listing, the same list T6192 refuses against -- without running the verb; and
dom.phrase reports the same verdict. Blind is never clean: an unreadable listing reads `unread`, never `pass`.
"""
from __future__ import annotations

import asyncio
import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parents[1]
REPO = next(p for p in HERE.parents if (p / "sol_atmos/sol_dome/terra_logic/pkg").is_dir())
sys.path[:0] = [str(REPO / "sol_atmos/sol_dome/terra_logic/pkg"), str(REPO)]


def _mod():
    spec = importlib.util.spec_from_file_location("domes_t10882", str(HERE / "do.py"))
    m = importlib.util.module_from_spec(spec)
    sys.modules["domes_t10882"] = m
    spec.loader.exec_module(m)
    return m


M = _mod()
HELP = """usage: do.py [-h] [-x SCENE_OR_STAGE] [--debug] [--format {json,text}] [--yapply]
             [--agent AGENT] [--brief_file BRIEF_FILE] [--reply_schema REPLY_SCHEMA]
options:
  --complements COMPLEMENTS, --props COMPLEMENTS
                        a help text that mentions --not_a_flag only inside prose-like-this
"""


def test_the_accepted_flags_are_read_from_the_help_listing():
    flags = M.accepted_flags(HELP)
    assert {"debug", "format", "yapply", "agent", "brief_file", "reply_schema", "complements", "props"} <= set(flags)
    assert "x" not in flags and "h" not in flags


def test_a_prop_the_verb_accepts_passes_and_one_it_does_not_fails_with_the_nearest():
    flags = M.accepted_flags(HELP)
    ok = M.props_verdict([("agent", "sekker"), ("brief_file", "B01/prompt.txt"), ("yapply", True)], flags)
    assert ok["verdict"] == "pass" and ok["unknown"] == []
    bad = M.props_verdict([("agent", "sekker"), ("brieffile", "x")], flags)
    assert bad["verdict"] == "fail" and bad["unknown"] == ["brieffile"] and "brief_file" in bad["nearest"]["brieffile"]


def test_an_unreadable_listing_is_unread_never_pass():
    assert M.props_verdict([("agent", "x")], [])["verdict"] == "unread"
    assert M.props_verdict([], [])["verdict"] == "pass", "a phrase with no props has nothing to check"


def _handlers(monkeypatch, props, help_text, code=0):
    h = M.SolDomesHandlers.__new__(M.SolDomesHandlers)
    bound = {"entry": {"record": {"home": "noument", "address": "work/wconv", "id": "DOM0001"}},
             "row": {"verb": "conv.subagent.plan", "read_only": True, "consent": None, "help": "h"},
             "phrase": "noument/work/wconv/conv.subagent.plan", "command": "sol noument/work/wconv/conv.subagent.plan",
             "mcp": {}, "props": props, "argv": []}
    monkeypatch.setattr(h, "_bound", lambda app: (bound, None), raising=False)
    asked = []
    monkeypatch.setattr(M, "_sol_help", lambda call: asked.append(call) or (code, help_text))
    return h, asked


def test_phrase_check_reads_the_verbs_own_listing_and_refuses_an_unknown_prop(monkeypatch):
    h, asked = _handlers(monkeypatch, [("brief_file", "x"), ("nonesuch", "1")], HELP)
    out = asyncio.run(h.phrase_check(SimpleNamespace(config=SimpleNamespace())))
    assert not out["success"] and out["data"]["props_check"]["unknown"] == ["nonesuch"], out
    assert asked == ["noument/work/wconv/conv.subagent.plan"], "the listing is the verb's own, read without running it"


def test_phrase_check_passes_a_sentence_whose_props_exist(monkeypatch):
    h, _ = _handlers(monkeypatch, [("brief_file", "x"), ("reply_schema", "y")], HELP)
    out = asyncio.run(h.phrase_check(SimpleNamespace(config=SimpleNamespace())))
    assert out["success"] and out["data"]["props_check"]["verdict"] == "pass", out


def test_phrase_check_fails_blind(monkeypatch):
    h, _ = _handlers(monkeypatch, [("brief_file", "x")], "", code=2)
    out = asyncio.run(h.phrase_check(SimpleNamespace(config=SimpleNamespace())))
    assert not out["success"] and out["data"]["props_check"]["verdict"] == "unread"


def test_dom_phrase_reports_the_same_verdict(monkeypatch):
    h, _ = _handlers(monkeypatch, [("nonesuch", "1")], HELP)
    out = asyncio.run(h.phrase(SimpleNamespace(config=SimpleNamespace())))
    assert not out["success"] and out["data"]["props_check"]["verdict"] == "fail", out
    h2, _ = _handlers(monkeypatch, [("brief_file", "x")], HELP)
    ok = asyncio.run(h2.phrase(SimpleNamespace(config=SimpleNamespace())))
    assert ok["success"] and ok["data"]["props_check"]["verdict"] == "pass"


def test_dom_phrase_check_is_registered_read_only():
    text = (HERE / "do.py").read_text(encoding="utf-8")
    assert 'self.add_scenario("dom.phrase.check", h.phrase_check,' in text
    line = next(l for l in text.splitlines() if 'add_scenario("dom.phrase.check"' in l)
    assert "read_only=True" in line
