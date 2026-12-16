"""ONT360 (operator 2026-10-31): --dome takes both conventions, the path and the belt (ONT301), and they name one dome.

A path is the dome's real folder, from the solarspace or from the mentspace. The grammar is canon's lib/solar/belt.py and is not
restated here (L170), which is why the planted mentspace links the real sol_common. The sol_ prefix tells a path from a belt, and
a path under _tmp is a trial and never a dome. A name that may be another solarspace is refused by name: nothing federates yet, and
a guess would register a dome that is not here.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

import asyncio
import pytest

HERE = Path(__file__).resolve().parents[1]
MENT = next(p for p in HERE.parents if (p / "sol_common").is_dir() and (p / "sol_mind").is_dir())
sys.path.insert(0, str(MENT / "sol_atmos/sol_dome/terra_logic/pkg"))
spec = importlib.util.spec_from_file_location("dom_fullpath_under_test", HERE / "do.py")
dom = importlib.util.module_from_spec(spec)
sys.modules["dom_fullpath_under_test"] = dom
spec.loader.exec_module(dom)


@pytest.fixture
def root(tmp_path):
    ment = tmp_path / "solar" / "noument"
    ment.mkdir(parents=True)
    (ment / "sol_common").symlink_to(MENT / "sol_common")
    return ment


@pytest.mark.parametrize("form", [
    "sol_domain/sol_example",
    "sol_domain/sol_example/",
    "noument/sol_domain/sol_example",
    "solar/noument/sol_domain/sol_example",
    "domain/example",
    "noument/domain/example",
    "noument/domain/example/do.help",
    "solar/noument/domain/example",
    "solar/noument/domain/example/do.help",
])
def test_every_form_names_one_dome(form, root):
    p = dom.parse_fullpath(form, root)
    assert (p["ment"], p["address"], p["fullpath"]) == ("noument", "domain/example", "noument/sol_domain/sol_example")
    assert p["belt"] == "noument/domain/example"


@pytest.mark.parametrize("form", ["solar/domain/example", "solar/sol_domain/sol_example"])
def test_naming_the_solarspace_needs_the_ment_too(form, root):
    with pytest.raises(ValueError, match="names the solarspace"):
        dom.parse_fullpath(form, root)


def test_a_ment_named_as_the_solarspace_is_still_a_ment(root):
    (root.parent / "solar").mkdir()
    assert dom.parse_fullpath("solar/domain/example", root)["ment"] == "solar"


def test_the_absolute_form_is_read_from_the_solarspace(root):
    p = dom.parse_fullpath(str(root / "sol_domain/sol_example"), root)
    assert p["address"] == "domain/example" and p["ment"] == "noument"


def test_another_ments_dome_keeps_its_ment(root):
    p = dom.parse_fullpath("sysent/sol_domain/sol_icomm", root)
    assert p["ment"] == "sysent" and p["fullpath"] == "sysent/sol_domain/sol_icomm"


def test_a_dimensions_own_dome_has_no_concept(root):
    p = dom.parse_fullpath("noument/sol_atmos", root)
    assert p["address"] == "atmos" and p["fullpath"] == "noument/sol_atmos" and p["belt"] == "noument/atmos"


def test_domes_nest_to_any_depth(root):
    """The operator's ruling of 2026-09-14, in the belt's grammar: a subdome is a dome."""
    p = dom.parse_fullpath("noument/sol_domain/sol_a/sol_b", root)
    assert p["address"] == "domain/a/b" and p["belt"] == "noument/domain/a/b"


@pytest.mark.parametrize("form, why", [
    ("", "needs"),
    ("noument/_tmp/dom.create/x/sol_domain/sol_example", "trial"),
    ("sol_domain/sol_example/terra_logic", "past the dome"),
    ("sol_domain/sol_example/terra_data/records/x", "past the dome"),
    ("other/noument/sol_domain/sol_example", "solarspace"),
    ("sol_domain/../sol_work/sol_x", "not a dome"),
    ("sol_Domain/sol_x", "not a dome"),
    ("/elsewhere/noument/sol_domain/sol_x", "outside"),
])
def test_what_is_not_a_dome_path_is_refused_by_name(form, why, root):
    with pytest.raises(ValueError, match=why):
        dom.parse_fullpath(form, root)


def _register(root, **cfg):
    base = dict(dome="", all=False, retired=False, reason="", yapply=False, run_mode="", purpose="")
    h = dom.SolDomesHandlers(SimpleNamespace(mentspace_root=root))
    calls = []
    async def fake_create(app):
        calls.append((app.config.dome, app.config.run_mode))
        return {"success": True}
    h.create = fake_create
    return asyncio.run(h.register(SimpleNamespace(config=SimpleNamespace(**{**base, **cfg})))), calls


def test_register_reads_the_path_and_hands_its_address_on(root):
    (root / "sol_domain/sol_example/terra_logic").mkdir(parents=True)
    (root / "sol_domain/sol_example/terra_logic/do.py").write_text("#")
    out, calls = _register(root, dome="noument/sol_domain/sol_example", yapply=True)
    assert out["success"] and calls == [("domain/example", "oprun")]
    assert _register(root, dome="sol_domain/sol_example")[1] == [("domain/example", "dryrun")]


def test_register_refuses_a_dome_with_no_logic_and_names_the_builder(root):
    out, calls = _register(root, dome="sol_domain/sol_absent", yapply=True)
    assert out["success"] is False and "dom.create" in out["message"] and calls == []


def test_register_refuses_another_ments_dome_and_names_her_route(root):
    out, calls = _register(root, dome="sysent/sol_domain/sol_icomm", yapply=True)
    assert out["success"] is False and "sol sysent/mind/domes/dom.register" in out["message"] and calls == []


def test_register_takes_the_belt_too(root):
    (root / "sol_domain/sol_example/terra_logic").mkdir(parents=True)
    (root / "sol_domain/sol_example/terra_logic/do.py").write_text("#")
    assert _register(root, dome="noument/domain/example")[1] == [("domain/example", "dryrun")]


def test_register_with_no_consent_passes_the_preview_mode_on(root):
    (root / "sol_domain/sol_example/terra_logic").mkdir(parents=True)
    (root / "sol_domain/sol_example/terra_logic/do.py").write_text("#")
    assert _register(root, dome="sol_domain/sol_example", run_mode="dryrun")[1] == [("domain/example", "dryrun")]
    assert _register(root, dome="sol_domain/sol_example", run_mode="oprun")[1] == [("domain/example", "oprun")]


def test_register_is_not_a_trial(root):
    (root / "sol_domain/sol_example/terra_logic").mkdir(parents=True)
    out, calls = _register(root, dome="sol_domain/sol_example", run_mode="tmprun")
    assert out["success"] is False and "dom.create" in out["message"] and calls == []


def test_register_is_its_own_verb_and_create_takes_the_path_too():
    src = (HERE / "do.py").read_text()
    assert 'add_scenario("dom.register", h.register,' in src and 'add_scenario_alias("dom.register"' not in src
    i = src.index("async def create(self, app)")
    assert "parse_fullpath(" in src[i:src.index("async def update", i)]


@pytest.mark.parametrize("form", ["solar/noument/domain/example", "solar/noument/sol_domain/sol_example", "noument/sol_domain/sol_example",
                                  "noument/domain/example", "domain/example", "sol_domain/sol_example"])
def test_a_record_is_found_by_every_form(form, root):
    """dom.show, dom.update and dom.delete all look a record up here, so every form the verbs take must reach it (L170)."""
    (root / "sol_work").mkdir()                       # what makes a folder a ment, for ment_dirs
    (root / "sol_domain").mkdir()                     # what lets <dim>/<concept> read as a dimension and not as <ment>/<dim>
    folder = root / "sol_mind/sol_domes/terra_data/records"
    folder.mkdir(parents=True)
    (folder / "DOM500-domain-example.yaml").write_text(
        "id: DOM500\nhome: noument\ndimension: domain\nconcept: example\naddress: domain/example\nstate: live\n")
    entry = dom.find_record(root, form)
    assert entry and entry["record"]["id"] == "DOM500"
