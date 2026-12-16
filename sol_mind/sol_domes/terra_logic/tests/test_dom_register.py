"""mind/domes (J272, DEC580): the register, against a planted solar.

The check of a register is only worth having if it can fail, so each way the register and the world can disagree is planted
here and must read red (L173, POL028 clause 8). A sister's registration is exercised through a real symlink to the owner's
logic, because that is the case that once dirtied the owner's tree (T7588).
"""
from __future__ import annotations

import importlib.util
import json
import shutil
import sys
from pathlib import Path

import pytest
import yaml

HERE = Path(__file__).resolve().parents[1]
MENT = next(p for p in HERE.parents if (p / "sol_common").is_dir() and (p / "sol_mind").is_dir() and (p / "sol_work").is_dir())
sys.path.insert(0, str(MENT / "sol_atmos/sol_dome/terra_logic/pkg"))
spec = importlib.util.spec_from_file_location("dom_under_test", HERE / "do.py")
dom = importlib.util.module_from_spec(spec)
sys.modules["dom_under_test"] = dom
spec.loader.exec_module(dom)

SCHEMA = yaml.safe_load((HERE / "schemas" / "dom.schema.yaml").read_text())
IDALLOC = MENT / "sol_common/sol_canon/terra_logic/lib/idalloc.py"
VIEW = {"dimensions": ["common", "mind", "work", "domain"],
        "classes": {"common": "sharie", "mind": "genie", "work": "genie", "domain": "indie"},
        "class_names": ["genie", "indie", "sharie"], "canon_source": "owner", "retired": []}


def touch(path: Path, text: str = "# do\n") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path


@pytest.fixture
def solar(tmp_path) -> Path:
    """owner holds the logic of genie and sharie domes; sister and third link to it, and hold their own domain domes."""
    root = tmp_path / "solar"
    own = root / "owner"
    touch(own / "sol_common/sol_canon/terra_logic/do.py")
    (own / "sol_common/sol_canon/terra_logic/lib").mkdir(parents=True)
    shutil.copy(IDALLOC, own / "sol_common/sol_canon/terra_logic/lib/idalloc.py")
    touch(own / "sol_work/terra_logic/do.py")
    touch(own / "sol_work/sol_notes/terra_logic/do.py")
    (own / "sol_work/sol_notes/terra_data/records").mkdir(parents=True)
    touch(own / "sol_mind/sol_domes/terra_logic/do.py")
    touch(own / "sol_mind/sol_domes/terra_logic/meta.json", "{}\n")
    touch(own / "sol_mind/sol_domes/terra_logic/schemas/dom.schema.yaml", yaml.safe_dump(SCHEMA))
    (own / "sol_mind/sol_domes/terra_data/records").mkdir(parents=True)
    touch(own / "sol_domain/sol_shared_name/terra_logic/do.py", "# owner's\n")
    for name in ("sister", "third"):
        m = root / name
        (m / "sol_common").parent.mkdir(parents=True, exist_ok=True)
        (m / "sol_common").symlink_to("../owner/sol_common")
        (m / "sol_work/sol_notes/terra_data/records").mkdir(parents=True)
        (m / "sol_work/sol_notes/terra_logic").symlink_to("../../../owner/sol_work/sol_notes/terra_logic")
        (m / "sol_work/terra_logic").symlink_to("../../owner/sol_work/terra_logic")
        (m / "sol_mind/sol_domes/terra_data/records").mkdir(parents=True)
        (m / "sol_mind/sol_domes/terra_logic").symlink_to("../../../owner/sol_mind/sol_domes/terra_logic")
    touch(root / "sister/sol_domain/sol_shared_name/terra_logic/do.py", "# sister's, and different\n")
    touch(root / "sister/sol_domain/sol_hers/terra_logic/do.py")
    return root


def world(solar: Path):
    return dom.census(solar, VIEW["dimensions"])


def rec(home="owner", dimension="work", concept="notes", state="live", dom_id="DOM001", **extra):
    address = f"{dimension}/{concept}" if concept else dimension
    return {"schema": dom.RECORD_SCHEMA, "id": dom_id, "home": home, "dimension": dimension, "concept": concept,
            "address": address, "state": state, "registered_at": "t", "registered_by": "t", "history": [], **extra}


def entry(record, ment=None):
    r = record if isinstance(record, dict) else {}
    return {"path": "p", "ment": ment or r.get("home", "owner"), "file_id": r.get("id", "DOM999"), "record": record}


def all_entries(solar: Path):
    ids = iter(range(1, 999))
    return [entry(rec(home=r["home"], dimension=r["dimension"], concept=r["concept"], dom_id=f"DOM{next(ids):03d}"))
            for r in world(solar).values()]


def kinds(found):
    return {f["kind"] for f in found}


# ---- the schema can refuse ------------------------------------------------------------------------------------------------

def test_a_good_record_passes():
    assert dom.validate_record(rec(), SCHEMA) == []


@pytest.mark.parametrize("bad, why", [
    ({"id": "DOM1"}, "does not match"),
    ({"state": "gone"}, "is not one of"),
    ({"address": "work/other"}, "disagrees with"),
    ({"unknown": 1}, "unknown field"),
    ({"state": "retired"}, "needs its kind"),
    ({"kind": "other", "state": "retired"}, "is not one of"),
    ({"past_addresses": "x"}, "is not a list"),
])
def test_the_schema_refuses(bad, why):
    assert any(why in e for e in dom.validate_record({**rec(), **bad}, SCHEMA)), bad


def test_a_missing_field_is_refused():
    r = rec()
    del r["home"]
    assert "missing home" in dom.validate_record(r, SCHEMA)


def test_the_schemas_classes_equal_the_matrixs():
    """Against the real matrix: a new class, or a renamed one, turns this red."""
    matrix = yaml.safe_load((MENT / "sol_common/sol_canon/terra_logic/lib/matrix/canon_matrix.yaml").read_text())
    assert sorted(SCHEMA["x-conditions"]["dome"]) == sorted(matrix["dimension_classes"]["classes"])


def test_schema_verdict_goes_red_when_the_classes_differ():
    assert dom.schema_verdict({**VIEW, "class_names": ["genie", "indie", "sharie", "new"]}, SCHEMA, [])["verdict"] == "red"
    assert dom.schema_verdict(VIEW, SCHEMA, [])["verdict"] == "green"


# ---- the census counts domes, not paths -----------------------------------------------------------------------------------

def test_a_symlinked_dome_is_one_dome_at_its_home(solar):
    w = world(solar)
    notes = w["owner:work/notes"]
    assert notes["home"] == "owner"
    assert sorted(notes["holders"]) == ["owner", "sister", "third"]
    assert not [k for k in w if k.startswith(("sister:work", "third:work"))]


def test_same_name_different_code_is_two_domes(solar):
    w = world(solar)
    assert "owner:domain/shared_name" in w and "sister:domain/shared_name" in w


def test_a_dimensions_own_dome_is_counted(solar):
    assert world(solar)["owner:work"]["concept"] == ""


def test_an_alias_of_a_ment_is_not_a_second_ment(solar):
    (solar / "sister-pro").symlink_to("sister")
    mint(solar / "sister")
    assert [m.name for m in dom.ment_dirs(solar)] == ["owner", "sister", "third"]
    assert len(dom.read_solar_records(solar)) == 1
    assert sorted(world(solar)["owner:work/notes"]["holders"]) == ["owner", "sister", "third"]


# ---- each red state reads red ---------------------------------------------------------------------------------------------

def test_a_complete_register_reads_clean(solar):
    assert dom.findings_for(world(solar), all_entries(solar), VIEW, SCHEMA, solar=solar) == []


def test_red_no_record(solar):
    records = [e for e in all_entries(solar) if e["record"]["address"] != "domain/hers"]
    found = dom.findings_for(world(solar), records, VIEW, SCHEMA, solar=solar)
    assert [(f["kind"], f["dome"], f["home"]) for f in found] == [("no_record", "domain/hers", "sister")]


def test_red_live_with_no_logic(solar):
    records = all_entries(solar) + [entry(rec(concept="gone", dom_id="DOM500"))]
    assert "live_no_logic" in kinds(dom.findings_for(world(solar), records, VIEW, SCHEMA, solar=solar))


def test_red_retired_with_logic(solar):
    records = all_entries(solar)
    for e in records:
        if e["record"]["address"] == "work/notes":
            e["record"].update(state="retired", kind="rename")
    assert "retired_with_logic" in kinds(dom.findings_for(world(solar), records, VIEW, SCHEMA, solar=solar))


def test_red_two_records_one_id(solar):
    records = all_entries(solar)
    records[1]["record"]["id"] = records[0]["record"]["id"]
    records[1]["file_id"] = records[0]["file_id"]
    assert "duplicate_id" in kinds(dom.findings_for(world(solar), records, VIEW, SCHEMA, solar=solar))


def test_red_a_record_held_by_the_wrong_ment(solar):
    records = all_entries(solar)
    records[0]["ment"] = "third"
    assert "home_mismatch" in kinds(dom.findings_for(world(solar), records, VIEW, SCHEMA, solar=solar))


def test_red_a_retired_row_with_no_record(solar):
    view = {**VIEW, "retired": [{"name": "sol_old", "address": "common/old", "state": "retired", "kind": "rename", "successor": ""}]}
    assert "retired_unrecorded" in kinds(dom.findings_for(world(solar), all_entries(solar), view, SCHEMA, solar=solar))


def test_red_genie_logic_at_a_sister(solar):
    """A genie dome whose logic is real at a sister has forked: its home breaks the condition, and two files exist."""
    link = solar / "sister/sol_work/sol_notes/terra_logic"
    link.unlink()
    touch(link / "do.py", "# a fork\n")
    found = dom.findings_for(world(solar), [], VIEW, SCHEMA, solar=solar)
    details = [f["detail"] for f in found if f["kind"] == "class_violation" and f["dome"] == "work/notes"]
    assert any("lives at owner" in d for d in details) and any("2 distinct logic files" in d for d in details)


def test_red_genie_data_that_is_a_symlink(solar):
    data = solar / "sister/sol_work/sol_notes/terra_data"
    shutil.rmtree(data)
    data.symlink_to("../../../owner/sol_work/sol_notes/terra_data")
    found = dom.findings_for(world(solar), all_entries(solar), VIEW, SCHEMA, solar=solar)
    assert any(f["kind"] == "class_violation" and "her data is a symlink" in f["detail"] for f in found)


def test_indie_domes_may_share_a_name(solar):
    found = dom.findings_for(world(solar), all_entries(solar), VIEW, SCHEMA, solar=solar)
    assert not [f for f in found if f["dome"] == "domain/shared_name"]


def test_retired_unrecorded_is_clean_once_recorded(solar):
    view = {**VIEW, "retired": [{"name": "sol_old", "address": "common/old", "state": "retired", "kind": "rename", "successor": ""}]}
    records = all_entries(solar) + [entry(rec(dimension="common", concept="old", state="retired", kind="rename", dom_id="DOM600"))]
    assert dom.findings_for(world(solar), records, view, SCHEMA, solar=solar) == []


# ---- the counter is absolute, and a sister's registration stays hers ------------------------------------------------------

def mint(root: Path, dimension="domain", concept="hers"):
    row = {"dimension": dimension, "concept": concept, "address": f"{dimension}/{concept}"}
    return dom.mint_and_write(root, dom.new_record(root.name, row, "t", "test"), SCHEMA)


def test_the_counter_is_absolute_across_ments(solar):
    a, _ = mint(solar / "sister")
    b, _ = mint(solar / "third", concept="theirs")
    c, _ = mint(solar / "owner", concept="mine")
    assert [a, b, c] == ["DOM001", "DOM002", "DOM003"]


def test_the_floor_sees_a_record_the_counter_never_saw(solar):
    touch(solar / "third/sol_mind/sol_domes/terra_data/records/DOM040-work-x.yaml", "id: DOM040\n")
    assert mint(solar / "sister")[0] == "DOM041"


def test_an_id_is_never_recycled_when_its_file_goes(solar):
    first, path = mint(solar / "sister")
    path.unlink()
    assert mint(solar / "sister")[0] != first


def test_a_sisters_record_lands_in_her_tree_and_leaves_the_owners_tracked_files_alone(solar):
    meta = solar / "owner/sol_mind/sol_domes/terra_logic/meta.json"
    before = meta.read_bytes()
    _, path = mint(solar / "sister")
    assert path.parent == solar / "sister/sol_mind/sol_domes/terra_data/records"
    assert meta.read_bytes() == before
    assert not list((solar / "owner/sol_mind/sol_domes/terra_data/records").iterdir())
    state = json.loads((solar / "owner/_state/allocators/domes.json").read_text())
    assert state["last_allocated_id"] == "DOM001" and state["minted_for"] == "sister"


def test_a_bad_record_is_refused_and_writes_nothing(solar):
    bad = dom.new_record("sister", {"dimension": "domain", "concept": "x", "address": "domain/x"}, "t", "t", state="gone")
    with pytest.raises(ValueError):
        dom.mint_and_write(solar / "sister", bad, SCHEMA)
    assert not list((solar / "sister/sol_mind/sol_domes/terra_data/records").iterdir())


def test_the_template_and_other_files_are_not_records(solar):
    folder = solar / "sister/sol_mind/sol_domes/terra_data/records"
    touch(folder / "DOM000-template.yaml", "id: DOM000\n")
    touch(folder / "README.md", "x\n")
    assert dom.read_records(solar / "sister") == []


# ---- a do.py that answers no verbs is registered as what it is ------------------------------------------------------------

def test_inert_is_a_state_the_schema_admits():
    assert dom.validate_record(rec(dimension="domain", concept="stub", state="inert"), SCHEMA) == []


@pytest.mark.parametrize("verbs, err, state", [
    ([{"verb": "x.list"}], "", "live"),
    ([], "answered no catalog (rc 0)", "inert"),
    ([], "", "inert"),
])
def test_the_state_is_what_the_dome_answers(verbs, err, state):
    assert dom.state_from_answer(verbs, err) == state


def test_a_call_that_never_came_back_is_not_inert():
    """A slow host must not stamp a real dome inert: no answer is not the answer 'no verbs'."""
    assert dom.state_from_answer([], "timeout: no answer") is None


def test_a_dome_that_cannot_be_asked_is_left_unregistered(monkeypatch):
    def slow(rec):
        raise dom.subprocess.TimeoutExpired("sol", 90)
    monkeypatch.setattr(dom, "dome_verbs", slow)
    assert dom.ask_state("sister", {"address": "domain/hers"}) is None


def test_an_inert_dome_can_become_live_and_a_removed_one_cannot():
    assert "live" in dom.TRANSITIONS["inert"] and "inert" in dom.TRANSITIONS["live"]
    assert not dom.TRANSITIONS["removed"]


def test_an_inert_record_with_logic_is_not_a_finding(solar):
    records = all_entries(solar)
    for e in records:
        if e["record"]["address"] == "domain/hers":
            e["record"]["state"] = "inert"
    assert dom.findings_for(world(solar), records, VIEW, SCHEMA, solar=solar) == []


def test_an_inert_record_with_no_logic_reads_red(solar):
    records = all_entries(solar) + [entry(rec(dimension="domain", concept="gone", state="inert", dom_id="DOM700"))]
    assert "live_no_logic" in kinds(dom.findings_for(world(solar), records, VIEW, SCHEMA, solar=solar))


# ---- canon's lifecycle ----------------------------------------------------------------------------------------------------

def _canon(root, do_text, lib_text="dom.create dom.update dom.delete"):
    touch(root / "sol_common/sol_canon/terra_logic/do.py", do_text)
    touch(root / "sol_common/sol_canon/terra_logic/lib/domes/dom_register.py", lib_text)


# T12533 (doment N10164 F05): the fixtures are canon HANDLERS, not five literals. The literal search proved that five
# call sites existed and could not see a mutating verb without one; the verdict now judges every verb that carries
# canon's custody check (the population), each by whether it reaches the register notify.
def _handler(name, verb, body):
    return (f"    async def {name}(self, app):\n"
            f"        _custody = self._custody_refusal({verb!r}, app)\n"
            f"        if _custody is not None:\n"
            f"            return _custody\n"
            f"        {body}\n")


def _canon_class(*handlers):
    return ("class CanonHandlers:\n    def _custody_refusal(self, verb, app):\n        return None\n"
            "    def _dom_notify(self, act, **kw):\n        return {}\n" + "".join(handlers))


def test_lifecycle_is_not_built_until_canon_calls_at_every_act(tmp_path):
    _canon(tmp_path, _canon_class(_handler("handle_a", "canon.matrix.dome.add", 'self._dom_notify("adopt")'),
                                  _handler("handle_b", "canon.matrix.item.rename", "return None")))
    v = dom.lifecycle_verdict(tmp_path)
    assert v["verdict"] == "not_built" and "canon.matrix.item.rename" in v["reading"]


def test_lifecycle_is_green_when_canon_calls_at_every_act(tmp_path, monkeypatch):
    monkeypatch.setattr(dom, "LIFECYCLE_EXEMPT", {})   # the fixture's canon has none of the live exempt verbs
    _canon(tmp_path, _canon_class(_handler("handle_a", "canon.matrix.dome.add", 'self._dom_notify("adopt")'),
                                  _handler("handle_b", "canon.matrix.item.rename", "return self._helper()"))
           + '    def _helper(self):\n        return self._dom_notify("relocate")\n')
    assert dom.lifecycle_verdict(tmp_path)["verdict"] == "green"


# ---- the words ------------------------------------------------------------------------------------------------------------

def test_a_phrase_is_a_verb_with_its_complements_at_its_address():
    r = rec(home="sister", dimension="domain", concept="hers")
    # ONT368 (T10658; the operator 2026-11-04): the phrase is the call and its space-separated props; the command line
    # adds "sol"
    assert dom.compose_phrase(r, "h.list", "--limit=3") == "sister/domain/hers/h.list --limit=3"
    assert dom.compose_phrase(r, "h.list") == "sister/domain/hers/h.list"
    assert dom.compose_command(r, "h.list", "--limit=3") == "sol sister/domain/hers/h.list --limit=3"


def test_find_record_by_id_and_by_address(solar):
    mint(solar / "sister")
    root = solar / "sister"
    assert dom.find_record(root, "DOM001")["ment"] == "sister"
    assert dom.find_record(root, "domain/hers")["ment"] == "sister"
    assert dom.find_record(solar / "third", "sister/domain/hers")["ment"] == "sister"
    assert dom.find_record(root, "DOM999") is None
