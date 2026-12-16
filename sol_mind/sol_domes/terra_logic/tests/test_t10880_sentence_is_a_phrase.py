"""T10880 (the operator, 2026-11-08): "i propose supporting dom phrases and sentences as synonyms / we can say that
sentences are dom verbs with complements". A sentence is a phrase (ONT149's bound rung, ONT368's written form):
dom.sentence is a verb alias of dom.phrase, as dom.scene is, and the ontology admits the word.
"""
from __future__ import annotations

import re
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
MENT = next(p for p in HERE.parents if (p / "sol_common").is_dir() and (p / "sol_mind").is_dir() and (p / "sol_work").is_dir())
ONT = MENT / "sol_common" / "sol_ontology" / "terra_data" / "records"


def test_dom_sentence_is_an_alias_of_dom_phrase():
    text = (HERE / "do.py").read_text(encoding="utf-8")
    assert re.search(r'add_scenario_alias\(\s*"dom\.sentence",\s*"dom\.phrase"', text)
    assert re.search(r'add_scenario_alias\(\s*"dom\.scene",\s*"dom\.phrase"', text)   # the older synonym stays


def test_the_ontology_admits_sentence_for_the_bound_rung():
    ont149 = (ONT / "ONT149-scenario.md").read_text(encoding="utf-8")
    head = ont149.split("\n---", 1)[0]
    assert re.search(r"^- sentence$", head, re.M), "ONT149 aliases carry sentence"
    assert "sentence" in ont149.split("| bound |", 1)[1].split("\n", 1)[0]
    ont368 = (ONT / "ONT368-phrase-notation.md").read_text(encoding="utf-8")
    assert "**sentence**" in ont368 and "sentence" in ont368.split("\n---", 1)[0]
