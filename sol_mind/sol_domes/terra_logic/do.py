# dome:meta
# owner: noument
# domain: mind.domes
# requires: dome>=2.0
# shareable: true
# skill:
#   description: The solar-wide register of domes. Each dome has one absolute DOM id and a record with its state, held at its home ment. Create, read, update and delete those records, resolve a DOM id to its address, list a dome's verbs, compose or call a phrase, and check the register against the matrix and the disk. Use when naming a dome stably, asking which domes exist and in what state, or registering a dome a ment has created.
# dome:endmeta
"""sol_domes/do.py -- the dome register (J272, DEC579, DEC580).

dom is the code of dome, as n is of note. A DOM record is one dome's registration: an absolute id, its home, its address
and its state. The record never holds what the world can answer: class comes from the matrix, logic from the disk, verbs
from the dome.

Words (ONT149). A verb is a registered name; scenario is its synonym. A phrase is a verb with its complements bound; scene
is its old synonym, and sentence its synonym since 2026-11-08 (the operator: "sentences are dom verbs with complements";
T10880). `--scenario` and `--scene` already select the verb being run (the framework's -x), so the synonyms here are
verb names (dom.scenarios, dom.scene, dom.sentence), not flags.

Who does what (DEC585). common/canon keeps the model and the matrix: canon.dome.scaffold compiles the plan and canon.dome.build
executes and judges it. dom.create carries the phrase, asks canon by scenario, and mints the record only after a judged build.
dom.register writes the record of a dome already there and builds nothing. A ment creates a domain dome freely (H417 and D110 exempt domain), and registers it here, in her own data, with no call into
another tree. Her logic is this file through a symlink; her records are hers (canon.dome.records.route).

The counter is absolute, as notes' is (POL028 Q2, T7588). One flock on this dome's one meta.json, a floor over every ment's
records, and the counter in git-ignored _state, so a sister's registration never dirties the owner's tree.

dom.delete never erases. An id is retired, never recycled (POL028), so deletion is the state `removed`.
"""
from __future__ import annotations

import importlib.util
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

import yaml

from dome import Dome

PREFIX = "DOM"
DEFAULT_PURPOSE = "to_be_defined"
DIM_DIR = "sol_mind"
DOME_DIR = "sol_domes"
RECORDS_REL = f"{DIM_DIR}/{DOME_DIR}/terra_data/records"
LOGIC_REL = f"{DIM_DIR}/{DOME_DIR}/terra_logic"
RECORD_SCHEMA = "mind.domes.dom.record.v1"
RECORD_RE = re.compile(rf"^{PREFIX}(\d{{3,6}})[-_.]")
CRITERIA = ("schema", "sequence", "noument", "sisters", "retired", "lifecycle", "solar")
LIFECYCLE_ACTS = ("adopt", "retire", "retract", "remove", "relocate")
TRANSITIONS = {"live": {"inert", "retired", "removed"}, "inert": {"live", "retired", "removed"},
               "retired": {"live", "removed"}, "removed": set()}


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def schema_path(root: Path) -> Path:
    return root / LOGIC_REL / "schemas" / "dom.schema.yaml"


def load_schema(root: Path) -> Dict[str, Any]:
    return yaml.safe_load(schema_path(root).read_text(encoding="utf-8")) or {}


def validate_record(rec: Any, schema: Dict[str, Any]) -> List[str]:
    """Every way this record fails the schema, plus the two rules a field-by-field read cannot state."""
    if not isinstance(rec, dict):
        return ["record is not a mapping"]
    props = schema.get("properties") or {}
    errors = [f"missing {k}" for k in schema.get("required") or [] if k not in rec]
    if schema.get("additionalProperties") is False:
        errors += [f"unknown field {k}" for k in rec if k not in props]
    for key, spec in props.items():
        if key not in rec:
            continue
        value = rec[key]
        want = spec.get("type")
        if want == "string" and not isinstance(value, str):
            errors.append(f"{key} is not a string")
            continue
        if want == "array" and not isinstance(value, list):
            errors.append(f"{key} is not a list")
            continue
        if "enum" in spec and value not in spec["enum"]:
            errors.append(f"{key}={value!r} is not one of {spec['enum']}")
        if "pattern" in spec and not re.match(spec["pattern"], str(value)):
            errors.append(f"{key}={value!r} does not match {spec['pattern']}")
    want_address = "/".join(p for p in (str(rec.get("dimension") or ""), str(rec.get("concept") or "")) if p)
    if "address" in rec and rec.get("address") != want_address:
        errors.append(f"address={rec.get('address')!r} disagrees with dimension and concept ({want_address!r})")
    if rec.get("state") == "retired" and not rec.get("kind"):
        errors.append("a retired record needs its kind")
    return errors


# ---- canon, asked from source: the matrix is canon's, so nothing about it is restated here ------------------------------

CANON_RESOLVER_REL = "sol_common/sol_canon/terra_logic/lib/matrix/resolve.py"


def _load_canon(root: Path, rel: str, name: str):
    path = root / "sol_common/sol_canon/terra_logic/lib" / rel
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules.setdefault(name, module)
    spec.loader.exec_module(module)
    return module


def _belt_rules():
    """canon's lib/solar/belt.py from THIS code's own mentspace (every ment's sol_common is canon): the name grammar is
    asked there and never restated here (ONT301, L170; T14154)."""
    return _load_canon(Path(__file__).resolve().parents[3], "solar/belt.py", "_dom_belt_rules")


def matrix_view(root: Path) -> Dict[str, Any]:
    """Each dimension's computed class, the canon source and the retired rows, from canon's own accessor."""
    resolver = _load_canon(root, "matrix/resolve.py", "_dom_matrix_resolve")
    dims = list(resolver.matrix_dimensions())
    source = str((getattr(resolver, "M", {}).get("gate") or {}).get("source_ment") or "noument")
    retired = []
    for name, row in (resolver.retired_domes() or {}).items():
        row = row if isinstance(row, dict) else {}
        address = str(row.get("retired_address") or "")
        if address:
            retired.append({"name": name, "address": address, "state": row.get("state") or "retired",
                            "kind": row.get("kind") or "", "successor": row.get("address_successor") or row.get("successor") or ""})
    classes = sorted(((getattr(resolver, "M", {}).get("dimension_classes") or {}).get("classes") or {}))
    return {"dimensions": dims, "classes": {d: resolver.dimension_class(d) for d in dims},
            "class_names": classes, "canon_source": source, "retired": retired}


def retirement_row(view: Dict[str, Any], dimension: str, concept: str) -> Optional[Dict[str, Any]]:
    """The matrix's retired_domes row for <dimension>/<concept>, or None. The register says `retired` only where the
    matrix already does: canon.matrix.dome.retire writes this row first and then notifies the register (dom_register.py),
    so a retirement written to the register alone would make register and matrix disagree (dom.check). N9373, W1801."""
    address = f"{dimension}/{concept}"
    return next((r for r in (view.get("retired") or []) if r.get("address") == address), None)


# ---- the world: what the disk holds, by identity and never by path -------------------------------------------------------

def ment_dirs(solar: Path) -> List[Path]:
    out = []
    for p in sorted(solar.iterdir()):
        if p.is_dir() and not p.is_symlink() and not p.name.startswith((".", "_")) and (p / "sol_work").is_dir():
            out.append(p)
    return out


def census(solar: Path, dims: Iterable[str]) -> Dict[str, Dict[str, Any]]:
    """One row per distinct logic file, keyed '<home>:<address>', with every path that resolves to it."""
    solar_real = solar.resolve()
    rows: Dict[str, Dict[str, Any]] = {}
    for ment in ment_dirs(solar):
        for dim in dims:
            dim_dir = ment / f"sol_{dim}"
            if not dim_dir.is_dir():
                continue
            candidates = [("", dim_dir / "terra_logic" / "do.py")]
            candidates += [(d.name[4:], d / "terra_logic" / "do.py") for d in sorted(dim_dir.glob("sol_*")) if d.is_dir()]
            for concept, do in candidates:
                if not do.is_file():
                    continue
                parts = do.resolve().relative_to(solar_real).parts if do.resolve().is_relative_to(solar_real) else ()
                want = ("terra_logic", "do.py")
                if concept:
                    home_ok = len(parts) == 5 and parts[1:] == (f"sol_{dim}", f"sol_{concept}", *want)
                else:
                    home_ok = len(parts) == 4 and parts[1:] == (f"sol_{dim}", *want)
                if not home_ok:
                    continue                    # an alias of another dome (ONT250: one dome, one address)
                address = f"{dim}/{concept}" if concept else dim
                key = f"{parts[0]}:{address}"
                row = rows.setdefault(key, {"home": parts[0], "dimension": dim, "concept": concept, "address": address,
                                            "holders": [], "logic": str(do.resolve())})
                row["holders"].append(ment.name)
    return rows


def records_dir(root: Path) -> Path:
    return root / RECORDS_REL


def read_records(root: Path) -> List[Dict[str, Any]]:
    """One ment's records, with a broken file kept in the answer rather than dropped."""
    out = []
    folder = records_dir(root)
    if not folder.is_dir():
        return out
    for path in sorted(folder.iterdir()):
        m = RECORD_RE.match(path.name)
        if not m or int(m.group(1)) == 0 or path.suffix != ".yaml":
            continue
        try:
            rec = yaml.safe_load(path.read_text(encoding="utf-8"))
        except (OSError, yaml.YAMLError) as exc:
            rec = {"_unreadable": str(exc)}
        out.append({"path": str(path), "ment": root.name, "file_id": f"{PREFIX}{m.group(1)}", "record": rec})
    return out


def read_solar_records(solar: Path) -> List[Dict[str, Any]]:
    """Every ment's records. Reads only, as canon's idalloc.fleet_max does; writes stay each ment's own."""
    out = []
    for ment in ment_dirs(solar):
        out.extend(read_records(ment))
    return out


# ---- the verdict: each finding is a way the register and the world disagree ---------------------------------------------

def findings_for(world: Dict[str, Dict[str, Any]], records: List[Dict[str, Any]], view: Dict[str, Any],
                 schema: Dict[str, Any], solar: Optional[Path] = None) -> List[Dict[str, str]]:
    found: List[Dict[str, str]] = []

    def add(kind: str, dome: str, home: str, detail: str) -> None:
        found.append({"kind": kind, "dome": dome, "home": home, "detail": detail})

    conditions = schema.get("x-conditions") or {}
    source = view["canon_source"]
    by_key: Dict[str, Dict[str, Any]] = {}
    by_id: Dict[str, List[Dict[str, Any]]] = {}
    for entry in records:
        rec = entry["record"] if isinstance(entry["record"], dict) else {}
        errors = validate_record(entry["record"], schema)
        if errors:
            add("bad_record", entry["file_id"], entry["ment"], "; ".join(errors))
        by_id.setdefault(str(rec.get("id") or entry["file_id"]), []).append(entry)
        if rec.get("id") and rec.get("id") != entry["file_id"]:
            add("id_disagrees_with_file", entry["file_id"], entry["ment"], f"the record says {rec.get('id')}")
        if rec.get("home") and rec.get("home") != entry["ment"]:
            add("home_mismatch", str(rec.get("id")), entry["ment"], f"the record says home {rec.get('home')}, and it lives at {entry['ment']}")
        if rec.get("state") != "removed":
            by_key[f"{rec.get('home')}:{rec.get('address')}"] = entry
    for dom_id, entries in by_id.items():
        if len(entries) > 1:
            add("duplicate_id", dom_id, entries[0]["ment"], "held by " + ", ".join(e["ment"] for e in entries))
    for key, row in world.items():
        entry = by_key.get(key)
        rec = entry["record"] if entry and isinstance(entry["record"], dict) else None
        if rec is None:
            add("no_record", row["address"], row["home"], "a dome on the disk with no record")
        elif rec.get("state") == "retired":
            add("retired_with_logic", row["address"], row["home"], f"{rec.get('id')} reads retired and its do.py is present")
    for key, entry in by_key.items():
        rec = entry["record"]
        if isinstance(rec, dict) and rec.get("state") in ("live", "inert") and key not in world:
            add("live_no_logic", str(rec.get("address")), str(rec.get("home")), f"{rec.get('id')} reads {rec.get('state')} and no do.py is there")
    for row in view.get("retired") or []:
        key = f"{source}:{row['address']}"
        rec = by_key.get(key, {}).get("record") if key in by_key else None
        if isinstance(rec, dict) and rec.get("state") == "retired":
            continue
        # J288 (DEC648): a RENAME's old address is recorded by its successor's record (past_addresses), the record the
        # canon relocation moved; only a true retirement needs a retired record of its own.
        succ = by_key.get(f"{source}:{row.get('successor')}", {}).get("record") if row.get("kind") == "rename" else None
        if isinstance(succ, dict) and row["address"] in (succ.get("past_addresses") or []):
            continue
        add("retired_unrecorded", row["address"], source, "the matrix retires it and no record says so")
    groups: Dict[str, List[Dict[str, Any]]] = {}
    for row in world.values():
        groups.setdefault(row["address"], []).append(row)
    for address, rows in groups.items():
        dim = rows[0]["dimension"]
        cls = view["classes"].get(dim) or ""
        rule = ((conditions.get("controller") or {}).get("all") if not rows[0]["concept"]
                else (conditions.get("dome") or {}).get(cls)) or {}
        if not rule:
            add("class_unknown", address, rows[0]["home"], f"no condition for class {cls!r}")
            continue
        if rule.get("home") == "canon_source":
            for row in rows:
                if row["home"] != source:
                    add("class_violation", address, row["home"], f"class {cls}: real logic here, and the condition is that it lives at {source}")
        if rule.get("other_logic") == "same_file" and len(rows) > 1:
            add("class_violation", address, rows[0]["home"], f"class {cls}: {len(rows)} distinct logic files, and the condition is one")
        if rule.get("data") == "local" and solar is not None and rows[0]["concept"]:
            for row in rows:
                for holder in row["holders"]:
                    data = solar / holder / f"sol_{dim}" / f"sol_{rows[0]['concept']}" / "terra_data"
                    if data.is_symlink():
                        add("class_violation", address, holder, f"class {cls}: her data is a symlink, and the condition is that it is her own")
    return found


# T12533 (doment N10164 F05): a mutating canon verb that is exempt from telling the register, with its reason. Empty
# until a verb is judged to change no dome's state; an entry without a reason is not an exemption.
LIFECYCLE_EXEMPT: Dict[str, str] = {
    # each read in its handler on 2026-11-23 (T12533 s004)
    "canon.matrix.dome.data.dissolve": "archives a dome's data-facet files per holder before a removal (apply_dissolution); "
                                       "the dome's address, state and home are unchanged, and the removal tells the register",
    "canon.matrix.dome.consumer.repath": "rewrites callers' files to a declared replacement address (apply_consumer_repath); "
                                         "no dome's address, state or home changes",
    "canon.matrix.dome.alias.retire": "unlinks a rename's old path alias (apply_alias_retire); the dome's record moved to its "
                                      "new address at the rename, whose relocate act told the register",
    "canon.matrix.dome.restore": "returns a dome's data facet per holder from its archive commit, only terra_data checked "
                                 "out and only an empty data facet cleared (T12533, planted test); the dome's logic, "
                                 "address, state and home are unchanged",
    "mentspace.fix": "removes only residue in member trees -- an untracked empty folder, or a retired dome's untracked folder "
                     "that is empty or holds only canon's placeholder .gitkeep -- and writes canon's keeps and links; read "
                     "2026-11-23 on a live member tree's retired mind/autoeval folder whose record (DOM037) already moved to "
                     "mind/selfimprove: no dome's address, state or home changes",
    "mentspace.retire": "removes or moves the files canon ruled retired (retired-artifacts.register, DEC622) in member trees "
                        "and commits them there; it uses dom_retire only for its sign, commit and send helpers, and no "
                        "dome's address, state or home changes",
    # read 2026-11-24 in handle_canon_supervise and lib/domes/supervise.py (s051's 13e4018f1), T12533
    "canon.supervise": "writes member trees only through mentspace.fix by scenario (exempt above), plus the "
                       "placement-exceptions register (rows closed when their paths read clean), dcomm.send to owners, "
                       "its own receipt and t.update; dom.show is called only to read, and a plan that removes a dome's "
                       "folder is refused unless dom.show reads no live or inert record there -- no dome's address, state "
                       "or home changes",
}


def _mutating_canon_verbs(do_text: str) -> Dict[str, bool]:
    """T12533 (N10164 F05): {verb: reaches the register notify} for every handler of canon's whose first act is the
    custody check (2da7ee962 marks each mutating dome verb so). A notify reached through the handler's own helpers or
    another handler counts. Raises SyntaxError on a source that does not parse."""
    import ast
    tree = ast.parse(do_text)
    funcs: Dict[str, Any] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef):
            for f in node.body:
                if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    funcs.setdefault(f.name, f)

    def self_calls(fn) -> set:
        return {n.func.attr for n in ast.walk(fn) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                and isinstance(n.func.value, ast.Name) and n.func.value.id == "self"}

    memo: Dict[str, bool] = {}

    def reaches(name: str, stack: tuple = ()) -> bool:
        if name in memo:
            return memo[name]
        if name not in funcs or name in stack:
            return False
        calls = self_calls(funcs[name])
        hit = "_dom_notify" in calls or any(reaches(c, stack + (name,)) for c in calls if c != "_dom_notify")
        memo[name] = hit
        return hit

    verbs: Dict[str, bool] = {}
    for name, fn in funcs.items():
        for n in ast.walk(fn):
            if (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "_custody_refusal"
                    and n.args and isinstance(n.args[0], ast.Constant) and isinstance(n.args[0].value, str)):
                verbs[n.args[0].value] = reaches(name)
                break
    return verbs


def lifecycle_verdict(root: Path) -> Dict[str, Any]:
    """Does every act of canon's that changes a dome tell this register? Read from canon's source, red until it does.

    T12533 (doment N10164 F05): it used to read green when five `self._dom_notify("<act>"` literals appeared -- which
    proved five call sites existed and could not see a mutating verb without one (L173). It now judges the population:
    each handler carrying canon's custody check is a mutating dome verb, and each reaches the notify or is exempt with
    its reason. A source with no such handler is blind, never green."""
    canon = root / "sol_common/sol_canon/terra_logic"
    try:
        do, lib = (canon / "do.py").read_text(encoding="utf-8", errors="ignore"), (canon / "lib/domes/dom_register.py").read_text(encoding="utf-8")
    except OSError as exc:
        return {"verdict": "not_built", "reading": f"unreadable: {exc}"}
    missing_lib = [v for v in ("dom.create", "dom.update", "dom.delete") if v not in lib]
    try:
        verbs = _mutating_canon_verbs(do)
    except SyntaxError as exc:
        return {"verdict": "not_built", "reading": f"canon's source does not parse ({exc}): the acts cannot be read"}
    if not verbs:
        return {"verdict": "not_built",
                "reading": "blind: no handler of canon's carries the custody check, so no mutating dome verb is seen"}
    exempt = {v: r for v, r in LIFECYCLE_EXEMPT.items() if v in verbs and str(r or "").strip()}
    stale = sorted(v for v in LIFECYCLE_EXEMPT if v not in verbs)   # an exemption for a verb that is gone exempts nothing
    silent = sorted(v for v, hit in verbs.items() if not hit and v not in exempt)
    told = sum(1 for hit in verbs.values() if hit)
    reading = f"{len(verbs)} mutating canon verb(s): {told} tell the register"
    if exempt:
        reading += f", {len(exempt)} exempt ({', '.join(sorted(exempt))})"
    if silent:
        reading += f"; silent: {silent}"
    if stale:
        reading += f"; stale exemption(s), naming no mutating canon verb: {stale}"
    if missing_lib:
        reading += f"; the register lib lacks {missing_lib}"
    return {"verdict": "green" if not silent and not missing_lib and not stale else "not_built", "reading": reading,
            "silent": silent, "exempt": exempt, "stale_exemptions": stale}


def sequence_verdict(root: Path, records: List[Dict[str, Any]], schema: Dict[str, Any]) -> Dict[str, Any]:
    register = root / "sol_common/sol_canon/terra_data/records/fleet-id-sequences.register.yaml"
    try:
        rows = yaml.safe_load(register.read_text(encoding="utf-8")) or []
    except (OSError, yaml.YAMLError) as exc:
        return {"verdict": "red", "reading": f"register unreadable: {exc}"}
    rows = rows.get("sequences", rows) if isinstance(rows, dict) else rows
    row = next((r for r in rows if isinstance(r, dict) and r.get("prefix") == PREFIX and r.get("dome") == DOME_DIR), None)
    if not row or not row.get("cutover"):
        return {"verdict": "red", "reading": f"{PREFIX} has no row with a cutover in {register.name}"}
    numbers = [int(e["file_id"][len(PREFIX):]) for e in records]
    stored = _stored_counter(root)
    if numbers and stored < max(numbers):
        return {"verdict": "red", "reading": f"the counter reads {stored} below the highest record {max(numbers)}"}
    return {"verdict": "green", "reading": f"row present, cutover {row['cutover']}, counter {stored}, {len(numbers)} records"}


def schema_verdict(view: Dict[str, Any], schema: Dict[str, Any], records: List[Dict[str, Any]]) -> Dict[str, Any]:
    declared = sorted(((schema.get("x-conditions") or {}).get("dome") or {}))
    if declared != sorted(view.get("class_names") or []):
        return {"verdict": "red", "reading": f"the schema's classes {declared} are not the matrix's {view.get('class_names')}"}
    planted = {"schema": RECORD_SCHEMA, "id": "DOM1", "home": "x", "dimension": "work", "concept": "y", "address": "work/z",
               "state": "gone", "registered_at": "t", "registered_by": "t", "history": []}
    if len(validate_record(planted, schema)) < 3:
        return {"verdict": "red", "reading": "the schema did not refuse a record planted to fail it"}
    bad = [e["file_id"] for e in records if validate_record(e["record"], schema)]
    if bad:
        return {"verdict": "red", "reading": f"{len(bad)} record(s) fail: {bad[:5]}"}
    return {"verdict": "green", "reading": f"classes match the matrix, a planted bad record was refused, {len(records)} record(s) pass"}


def check_report(root: Path, view: Dict[str, Any], schema: Dict[str, Any]) -> Dict[str, Any]:
    solar = root.parent
    world = census(solar, view["dimensions"])
    records = read_solar_records(solar)
    found = findings_for(world, records, view, schema, solar=solar)
    source = view["canon_source"]
    registered = [f for f in found if f["kind"] in ("no_record", "live_no_logic", "retired_with_logic", "home_mismatch",
                                                    "class_violation", "class_unknown")]

    def verdict(rows: List[Dict[str, str]], label: str) -> Dict[str, Any]:
        return {"verdict": "green" if not rows else "red",
                "reading": f"{label}: {len(rows)} finding(s)", "findings": len(rows)}

    criteria = {
        "schema": schema_verdict(view, schema, records),
        "sequence": sequence_verdict(root, records, schema),
        "noument": verdict([f for f in registered if f["home"] == source], f"domes at {source}"),
        "sisters": verdict([f for f in registered if f["home"] != source], "domes at her sisters"),
        "retired": verdict([f for f in found if f["kind"] in ("retired_unrecorded", "retired_with_logic")], "retired rows"),
        "lifecycle": lifecycle_verdict(root),
    }
    criteria["solar"] = {"verdict": "green" if not found and all(c["verdict"] == "green" for c in criteria.values()) else "red",
                         "reading": f"{len(found)} finding(s) across solar", "findings": len(found)}
    return {"schema": "mind.domes.check.v1", "criteria": criteria, "findings": found, "domes_on_disk": len(world),
            "records": len(records), "ment": root.name,
            "own_findings": [f for f in found if f["home"] == root.name],
            "kinds": {k: sum(1 for f in found if f["kind"] == k) for k in sorted({f["kind"] for f in found})}}


# ---- minting: one lock, one floor, and the counter outside git -----------------------------------------------------------

def _real_mentspace(root: Path) -> Path:
    """The tree that really holds this dome's logic: noument's, from any ment, through the symlink."""
    return (root / LOGIC_REL / "meta.json").resolve().parents[3]


def _counter_path(root: Path) -> Path:
    return _real_mentspace(root) / "_state" / "allocators" / "domes.json"


def _stored_counter(root: Path) -> int:
    try:
        return int(json.loads(_counter_path(root).read_text(encoding="utf-8")).get("last_allocated_number") or 0)
    except (OSError, ValueError, TypeError, AttributeError):
        return 0


def _file_name(dom_id: str, rec: Dict[str, Any]) -> str:
    slug = "-".join(p for p in (rec["dimension"], rec["concept"]) if p).replace("_", "-")
    return f"{dom_id}-{slug}.yaml"


def mint_and_write(root: Path, rec: Dict[str, Any], schema: Dict[str, Any]) -> Tuple[str, Path]:
    """Reserve the next id and create the record under one flock, so no reader sees an id without its record."""
    import fcntl
    idalloc = _load_canon(root, "idalloc.py", "_dom_idalloc")
    folder = records_dir(root)
    folder.mkdir(parents=True, exist_ok=True)
    meta_real = (root / LOGIC_REL / "meta.json").resolve()
    fd = os.open(str(meta_real), os.O_RDONLY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        meta = json.loads(meta_real.read_text(encoding="utf-8") or "{}")
        local = [int(m.group(1)) for p in folder.iterdir() if (m := RECORD_RE.match(p.name))]
        number = idalloc.floored_next(_stored_counter(root), max(local or [0]), DIM_DIR, DOME_DIR, PREFIX,
                                      collective=True, start=root, meta=meta)
        dom_id = f"{PREFIX}{number:03d}"
        counter = _counter_path(root)                         # advance before the write: a crash burns an id (POL028 c4)
        counter.parent.mkdir(parents=True, exist_ok=True)
        tmp = counter.with_suffix(f".{os.getpid()}.tmp")
        tmp.write_text(json.dumps({"last_allocated_number": number, "last_allocated_id": dom_id, "updated_at": _now(),
                                   "lock": f"flock on {meta_real}", "minted_for": root.name}, indent=1) + "\n", encoding="utf-8")
        os.replace(tmp, counter)
        full = dict(rec, id=dom_id)
        errors = validate_record(full, schema)
        if errors:
            raise ValueError("; ".join(errors))
        path = folder / _file_name(dom_id, full)
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
        out = os.open(str(path), flags, 0o644)
        try:
            os.write(out, yaml.safe_dump(full, sort_keys=False, allow_unicode=True, width=120).encode("utf-8"))
            os.fsync(out)
        finally:
            os.close(out)
        return dom_id, path
    finally:
        try:
            fcntl.flock(fd, fcntl.LOCK_UN)
        finally:
            os.close(fd)


def parse_fullpath(raw: str, root: Path) -> Dict[str, str]:
    """ONT360: --dome as a full path or a belt, to the dome's ment, address, full path and belt. Both grammars are canon's
    lib/solar/belt.py, which is asked and not restated (ONT301, L170). Raises ValueError naming what the text is instead."""
    text = str(raw or "").strip().rstrip("/")
    if not text:
        raise ValueError("--dome needs a dome's full path, such as noument/sol_domain/sol_example, or its belt")
    solar = Path(root).parent
    parts = [p for p in text.split("/") if p]
    if "_tmp" in parts:
        raise ValueError(f"{text} is a trial under _tmp, and a trial is not a dome: dom.create's oprun builds the real one")
    # T14154: a part is a ment, a space, a dimension, a dome or a verb; a dome may begin with a digit (ONT364), so the
    # first character follows belt's dome-name rule and the rest keeps the `.` and `-` a verb or a ment may carry.
    first = _belt_rules().DOME_NAME_PARSE.split("]", 1)[0] + "]"
    if not text.startswith("/") and not all(re.fullmatch(first + r"[a-z0-9_.-]*", p) for p in parts):
        raise ValueError(f"{text} is not a dome: each part is a lowercase name")
    belts = _load_canon(root, "solar/belt.py", "_dom_belt")
    path = text
    if not text.startswith("/"):
        if parts[0] == solar.name and not (solar / solar.name).exists():     # the solarspace, named: a path or a belt
            parts = parts[1:]
            is_belt = not any(p.startswith("sol_") for p in parts)
            if not parts or parts[0].startswith("sol_") or (is_belt and len(parts) < 3):
                raise ValueError(f"{text} names the solarspace and no ment: <space>/<ment>/... says whose dome it is")
            text = "/".join(parts)
        if not any(p.startswith("sol_") for p in parts):
            if len(parts) > 3:
                coords = belts.parse_belt(text)
                ment, tail = coords["ment"], [coords["dimension"], *([] if coords["shape"] == "umbrella" else coords["dome_chain"])]
            else:
                ment, tail = (parts[0], parts[1:]) if len(parts) == 3 else (root.name, parts)
            return _dome_names(ment, tail)
        if parts[0].startswith("sol_"):
            parts = [root.name, *parts]
        elif len(parts) < 2 or not parts[1].startswith("sol_"):
            raise ValueError(f"{text} names a root this solarspace does not know. If it is another solarspace, nothing "
                             f"federates yet: this one is {solar.name}")
        path = "/".join(parts)
    try:
        coords = belts.belt_of_path(path, solar)
    except belts.BeltError as exc:
        raise ValueError(f"{text} is outside this solarspace or not a dome: {exc}") from None
    if coords.get("kind") == "mentspace" or coords.get("facet"):
        raise ValueError(f"{text} is not a dome's folder: a full path ends at the dome, and {coords.get('facet') or 'a mentspace'} "
                         "is past the dome or above it")
    chain = [] if coords["kind"] == "umbrella" else list(coords["dome_chain"])
    return _dome_names(coords["ment"], [coords["dimension"], *chain])


def _dome_names(ment: str, tail: List[str]) -> Dict[str, str]:
    address = "/".join(tail)
    return {"ment": ment, "address": address, "belt": f"{ment}/{address}",
            "fullpath": "/".join([ment, *[f"sol_{p}" for p in tail]])}


def _ask_canon_to_build(root: Path, dim: str, concept: str, purpose: str, mode: str, *extra: str, runner: Any = subprocess.run) -> Dict[str, Any]:
    """The build is canon's, reached by scenario and never by import (D008). DEC585."""
    sol = shutil.which("sol") or str(Path.home() / ".local" / "bin" / "sol")
    argv = [sol, f"{root.name}/common/canon/canon.dome.build", f"--dim={dim}", f"--concept={concept}", f"--purpose={purpose}",
            *extra, f"--run_mode={mode}", "--format=json"]
    proc = runner(argv, capture_output=True, text=True, timeout=300)
    found = re.search(r'\{\s*"success"', proc.stdout or "")
    try:
        answer = json.JSONDecoder().raw_decode(proc.stdout[found.start():])[0] if found else {}
    except ValueError:
        answer = {}
    return {"success": bool(answer.get("success")), "canon": answer.get("data") or {},
            "message": str(answer.get("message") or (proc.stderr or "")[-300:] or "canon gave no answer")}


def build_live(root: Path, address: str, purpose: str, schema: Dict[str, Any], by: str, reason: str, *,
               runner: Any = subprocess.run) -> Dict[str, Any]:
    """DEC585's order: canon builds and judges, and only then is an id minted, so a refused build spends nothing (POL028 Q2)."""
    dim, _, concept = address.partition("/")
    answer = _ask_canon_to_build(root, dim, concept, purpose, "oprun", runner=runner)
    out = {**answer, "id": None, "record": None, "fullpath": _dome_names(root.name, address.split("/"))["fullpath"]}
    if not out["success"]:
        return out
    rec = new_record(root.name, {"dimension": dim, "concept": concept, "address": address}, by, reason or purpose)
    try:
        out["id"], path = mint_and_write(root, rec, schema)
    except (OSError, ValueError) as exc:
        return {**out, "success": False, "message": f"{out['fullpath']} is built and has no record, because the mint failed: {exc}. "
                                                    f"dom.check reads it red; dom.register --dome={out['fullpath']} --yapply registers it"}
    return {**out, "record": str(path)}


def phrase_purpose(given: Any) -> str:
    """The phrase may leave the purpose out (the operator, 2026-10-31), and the dome then says so in its own words until its owner defines it."""
    return str(given or "").strip() or DEFAULT_PURPOSE


def trial_dome(text: str, root: Path) -> Any:
    """The dome a dom.review path names under this ment's _tmp, or None when the path names no trial, or '' when it does and no dome is there. Only the review reads a trial:
    parse_fullpath still refuses one, so no verb that writes can take it for a dome. The operator, 2026-11-02: the location is the first objection, and it does not stop the review."""
    raw = str(text or "").strip().rstrip("/")
    if "_tmp" not in Path(raw).parts:
        return None
    tmp = (Path(root) / "_tmp").resolve()
    for candidate in ([Path(raw)] if Path(raw).is_absolute() else [Path(root) / raw, Path(root).parent / raw]):
        real = candidate.resolve()
        if not real.is_dir() or tmp not in real.parents:
            continue
        found = [real] if (real / "terra_logic" / "do.py").is_file() else sorted(p for p in real.glob("sol_*/sol_*") if (p / "terra_logic" / "do.py").is_file())
        if len(found) == 1:
            return found[0]
    return ""


def build_trial(root: Path, address: str, purpose: str, schema: Dict[str, Any], by: str, reason: str, *,
                runner: Any = subprocess.run, stamp: str = "") -> Dict[str, Any]:
    """DEC585 amendment 1: ask canon to build the phrase's dome under _tmp, and write its record there as DOM000. No id is spent
    and no live target is touched (POL041 Q9). A refused build leaves no record."""
    parts = address.split("/")
    # T14154: the concept is a dome name and follows belt's parse rule; the dimension stays letter-first.
    if len(parts) != 2 or not re.fullmatch(_belt_rules().DIMENSION_NAME_PARSE, parts[0]) \
            or not re.fullmatch(_belt_rules().DOME_NAME_PARSE, parts[1]):
        return {"success": False, "message": f"--dome={address} is not <dim>/<concept>", "record": None, "trial": None}
    dim, concept = parts
    when = stamp or datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    trial = root / "_tmp" / "dom.create" / f"{when}-{dim}-{concept}"
    answer = _ask_canon_to_build(root, dim, concept, purpose, "tmprun", f"--target_root={trial}", runner=runner)
    out = {**answer, "record": None, "trial": str(trial)}
    if not out["success"]:
        return out
    rec = dict(new_record(root.name, {"dimension": dim, "concept": concept, "address": address}, by, reason or "trial"),
               id=f"{PREFIX}000")
    errors = validate_record(rec, schema)
    if errors:
        return {**out, "success": False, "message": f"the trial record fails its schema: {'; '.join(errors)}"}
    path = trial / RECORDS_REL / _file_name(rec["id"], rec)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(rec, sort_keys=False, allow_unicode=True, width=120), encoding="utf-8")
    return {**out, "record": str(path)}


def new_record(home: str, row: Dict[str, Any], by: str, reason: str, *, state: str = "live", kind: str = "",
               successor: str = "") -> Dict[str, Any]:
    at = _now()
    rec = {"schema": RECORD_SCHEMA, "home": home, "dimension": row["dimension"], "concept": row["concept"],
           "address": row["address"], "state": state}
    if kind:
        rec["kind"] = kind
    if successor:
        rec["successor"] = successor
    rec.update({"registered_at": at, "registered_by": by,
                "history": [{"at": at, "by": by, "state": state, "reason": reason or "registered"}]})
    return rec


def retired_row(row: Dict[str, Any]) -> Dict[str, Any]:
    dim, _, concept = row["address"].partition("/")
    return {"dimension": dim, "concept": concept, "address": row["address"]}


def find_record(root: Path, wanted: str, *, solar: bool = True) -> Optional[Dict[str, Any]]:
    """A record by DOM id, by full path (ONT360), or by belt: <dim>/<concept> at this ment, or <ment>/<dim>/<concept> anywhere."""
    entries = read_solar_records(root.parent) if solar else read_records(root)
    published = solar and not (root / "sol_work").is_dir()
    if published:       # T1003795: a published copy is no mentspace (no sol_work), so the census of them passes it by
        entries = read_records(root) + entries
    wanted = wanted.strip()
    if "sol_" in wanted or wanted.startswith("/") or wanted.split("/")[0] == root.parent.name:
        try:
            parsed = parse_fullpath(wanted, root)
        except ValueError:
            return None
        wanted = f"{parsed['ment']}/{parsed['address']}"
    ment = root.name
    parts = wanted.split("/")
    if re.match(rf"^{PREFIX}\d+$", wanted):
        n = int(wanted[len(PREFIX):])
        for e in entries:
            if int(e["file_id"][len(PREFIX):]) == n:
                return e
        return None
    if len(parts) == 3 or (len(parts) == 2 and not published and not (root / f"sol_{parts[0]}").is_dir()):
        ment, address = parts[0], "/".join(parts[1:])
    else:
        address = wanted
    hits = [e for e in entries if isinstance(e["record"], dict) and e["record"].get("address") == address]
    for e in hits:
        if e["record"].get("home") == ment:
            return e
    return hits[0] if len(hits) == 1 else None


# ONT368 (the operator, 2026-11-04, reversing DEC601's prop segments): a phrase is the call written in the belt
# convention, then its props separated by SPACES, as on the command line --
#     <ment>/<dim>/(<dome>)/<verb> --<prop>=<val> --<flag>
# A dome-space segment never holds a dot, a verb always does, and every prop starts with "--" (DEC601 rules 1-3 stand).
# A prop is never a "/" segment: "/" separates the address only. Values are quoted by the shell's rules (shlex). The
# command line is "sol " + the phrase; MCP is the call and the props as args. T10658: dom.phrase reads and writes it.
PHRASE_DIMS = ("atmos", "bodig", "common", "domain", "mind", "work")


def phrase_argv(props: Iterable[Tuple[str, Any]]) -> List[str]:
    """The props as command-line arguments: a flag is --k, a pair --k=v. Pure."""
    return [f"--{k}" if v is True else f"--{k}={v}" for k, v in props]


def render_phrase(call: str, props: Iterable[Tuple[str, Any]]) -> str:
    """The phrase of a call and its props: the call, then each prop after a space, shell-quoted (ONT368). Pure."""
    argv = phrase_argv(props)
    return call + (f" {shlex.join(argv)}" if argv else "")


def phrase_translations(call: str, props: List[Tuple[str, Any]]) -> Dict[str, Any]:
    """ONT368's translations, exact in both directions: the phrase, the command line and MCP args. A repeated prop keeps
    its order and becomes a list in MCP. Pure."""
    args: Dict[str, Any] = {}
    for k, v in props:
        if k in args:
            args[k] = (args[k] if isinstance(args[k], list) else [args[k]]) + [v]
        else:
            args[k] = v
    phrase = render_phrase(call, props)
    return {"phrase": phrase, "command": f"sol {phrase}", "mcp": {"address": call, "args": args}}


def parse_phrase(phrase: str, solarspace: str = "") -> Dict[str, Any]:
    """Read a phrase by ONT368's rules (T10658): the call, then space-separated props. Every refusal names its rule;
    nothing is guessed. Pure."""
    out: Dict[str, Any] = {"phrase": phrase, "call": "", "ment": "", "dimension": "", "dome": "", "verb": "",
                           "props": [], "errors": []}
    errs: List[str] = out["errors"]
    try:
        tokens = shlex.split(str(phrase or ""))
    except ValueError as exc:
        errs.append(f"the phrase does not split by the shell's quoting rules: {exc}")
        return out
    if not tokens:
        errs.append("an empty phrase")
        return out
    if tokens[0] == "sol":
        errs.append("a phrase is the call and its props; the command line adds 'sol' (ONT368): drop it")
        return out
    call, rest = tokens[0], tokens[1:]
    if "/--" in call:
        errs.append("props are separated by spaces, never by / (the operator, 2026-11-04): write <verb> --<prop>=<val>")
        return out
    segs = call.split("/")
    if solarspace and len(segs) > 3 and segs[0] == solarspace:
        segs = segs[1:]
    if len(segs) > 4 and "." in segs[3]:
        errs.extend(f"a prop starts with -- and follows a space (DEC601 rule 3; ONT368): {x!r}" for x in segs[4:])
        return out
    if len(segs) == 4:
        ment, dim, dome, verb = segs
    elif len(segs) == 3:
        (ment, dim, verb), dome = segs, ""
    else:
        errs.append(f"a call is <ment>/<dim>/(<dome>)/<verb>; {call!r} has {len(segs)} segment(s)")
        return out
    for name in (ment, dim, dome):
        if name and "." in name:
            errs.append(f"a dome-space segment never holds a dot (DEC601 rule 1): {name!r}")
    if dim not in PHRASE_DIMS:
        errs.append(f"{dim!r} is not a dimension ({', '.join(PHRASE_DIMS)})")
    if _belt_rules().RECORD_ID.match(verb):
        # ONT369, the grammar's record_id: a last segment that starts with a capital and holds no dot names a RECORD
        # through its dome. It is read as such and is not a call, so the phrase is still refused -- by its real name.
        out["record"] = verb
        errs.append(f"{verb!r} is a record id (ONT369): this is a record reference, not a call with a verb")
    elif "." not in verb:
        errs.append(f"a verb always holds a dot (DEC601 rule 2): {verb!r}")
    out.update(ment=ment, dimension=dim, dome=dome, verb=verb, call="/".join(x for x in (ment, dim, dome, verb) if x))
    for tok in rest:
        if not tok.startswith(_belt_rules().PROP_PREFIX) or len(tok) <= len(_belt_rules().PROP_PREFIX):
            errs.append(f"a prop starts with -- (DEC601 rule 3): {tok!r}")
            continue
        k, eq, v = tok[len(_belt_rules().PROP_PREFIX):].partition("=")
        out["props"].append((k, v if eq else True))
    return out


def props_from_complements(complements: str) -> List[Tuple[str, Any]]:
    """--complements as given on the command line, read into props; each must start with -- (DEC601 rule 3)."""
    props: List[Tuple[str, Any]] = []
    for tok in shlex.split(str(complements or "")):
        if not tok.startswith(_belt_rules().PROP_PREFIX) or len(tok) <= len(_belt_rules().PROP_PREFIX):
            raise ValueError(f"a prop starts with -- (DEC601 rule 3): {tok!r}")
        k, eq, v = tok[len(_belt_rules().PROP_PREFIX):].partition("=")
        props.append((k, v if eq else True))
    return props


def compose_phrase(rec: Dict[str, Any], verb: str, complements: str = "") -> str:
    """A phrase is a verb with its complements bound, written at its address (ONT149, ONT368): the call, then the props."""
    return render_phrase(f"{rec['home']}/{rec['address']}/{verb}", props_from_complements(complements))


def compose_command(rec: Dict[str, Any], verb: str, complements: str = "") -> str:
    """The phrase's command-line translation (ONT368): 'sol ' and the phrase."""
    return phrase_translations(f"{rec['home']}/{rec['address']}/{verb}", props_from_complements(complements))["command"]


def _sol_json(argv: List[str], timeout: int = 90) -> Tuple[int, Dict[str, Any], str]:
    sol = shutil.which("sol") or str(Path.home() / ".local" / "bin" / "sol")
    proc = subprocess.run([sol, *argv, "--format=json"], capture_output=True, text=True, timeout=timeout)
    text = proc.stdout
    i = text.find("{")
    try:
        return proc.returncode, json.loads(text[i:]) if i >= 0 else {}, proc.stderr[-400:]
    except ValueError:
        return proc.returncode, {}, (proc.stderr or text)[-400:]


def dome_verbs(rec: Dict[str, Any]) -> Tuple[List[Dict[str, Any]], str]:
    code, data, err = _sol_json([f"{rec['home']}/{rec['address']}/do.scenarios"])
    rows = (data.get("data") or {}).get("scenarios") if isinstance(data.get("data"), dict) else None
    if not isinstance(rows, list):
        return [], err or data.get("message") or f"do.scenarios exited {code}"
    return [{"verb": r.get("name"), "read_only": bool(r.get("read_only")), "help": r.get("help"),
             "consent": (r.get("execution_contract") or {}).get("consent")} for r in rows], ""


# T10882: a sentence's props are checked against what its verb accepts. dom.phrase checked the verb only, so
# "conv.subagent.plan --brief_file=..." read green before --brief_file existed (T10881). The accepted flags are read from
# the dome itself -- its --help listing, the same list the runtime refuses unknown flags against (T6192) -- and the verb
# is never run. Blind is never clean: no listing reads `unread`.
_FLAG = re.compile(r"(?<![A-Za-z0-9_-])--([a-z][a-z0-9_]*)")


def accepted_flags(help_text: str) -> List[str]:
    return sorted(set(_FLAG.findall(help_text or "")))


def props_verdict(props: Iterable[Tuple[str, Any]], flags: List[str]) -> Dict[str, Any]:
    import difflib
    names = [str(k) for k, _ in props]
    if not names:
        return {"verdict": "pass", "checked": [], "unknown": [], "nearest": {}}
    if not flags:
        return {"verdict": "unread", "checked": names, "unknown": [], "nearest": {},
                "why": "the verb's flag listing could not be read; an unread listing is not a pass"}
    unknown = [k for k in names if k not in flags]
    return {"verdict": "fail" if unknown else "pass", "checked": names, "unknown": unknown,
            "nearest": {k: difflib.get_close_matches(k, flags, n=3, cutoff=0.6) for k in unknown}}


def _sol_help(call: str, timeout: int = 90) -> Tuple[int, str]:
    """The verb's own flag listing (`sol <call> --help`); argparse prints it and exits, so nothing runs."""
    sol = shutil.which("sol") or str(Path.home() / ".local" / "bin" / "sol")
    try:
        proc = subprocess.run([sol, call, "--help"], capture_output=True, text=True, timeout=timeout)
    except Exception as exc:                                        # noqa: BLE001 -- unread, said by the verdict
        return 1, str(exc)
    return proc.returncode, (proc.stdout or "") + (proc.stderr or "")


def state_from_answer(verbs: List[Dict[str, Any]], err: str) -> Optional[str]:
    """live or inert, from what the dome answered. None when it never answered: no answer is not 'no verbs'."""
    if verbs:
        return "live"
    return None if str(err).startswith("timeout") else "inert"


def ask_state(home: str, row: Dict[str, Any]) -> Optional[str]:
    """The behavioural test, because a static one fails (L167): a real facade shows no add_scenario, a stub imports dome."""
    try:
        verbs, err = dome_verbs({"home": home, "address": row["address"]})
    except subprocess.TimeoutExpired:
        verbs, err = [], "timeout"
    return state_from_answer(verbs, err)


# ONT405 (T12913): the switchover as seven sentences beside the dome cruds. The register CARRIES each sentence (as dom.retire
# carries canon's): it reads the world and previews the act, and it never moves a service itself -- a launchd unit, a
# watch, another ment's _state are the owners' (the write boundary names them). Each acting sentence therefore previews
# its real preconditions without --yapply, and with --yapply it acts only through an owner's route that exists; where
# none does it refuses naming the gap, never reading green (L164, L173).
SWITCHOVER_ORDER = ("plan", "stop", "state", "start", "prove", "rollback", "retire")
SWITCHOVER_NEEDS = {                      # the props each sentence requires (the rest are optional complements)
    "plan": ("dom", "from_unit", "to_unit", "port"),
    "stop": ("dom", "from_unit", "watch"),
    "state": ("dom", "source", "from_unit", "port"),       # rule 4: nothing may write the source -- her unit stopped, the port silent
    "start": ("dom", "to_unit", "port", "from_unit"),      # rule 1: no two units on one port -- the port must read silent
    "prove": ("dom", "to_unit"),                           # rule 5: the successor, named -- health must name HER process in HER tree
    "rollback": ("dom", "from_unit", "to_unit"),
    "retire": ("dom", "from_unit", "successor_watch"),
}
SWITCHOVER_OWNER = {                      # the owner route an acting sentence needs; --yapply refuses until it is built
    "stop": ("the delegator's watch, then her keep-alive unit", "common/collective launchd (a bare bootout) and work/wcron (watch stop)"),
    "state": ("the sha256 copy of her _state into the recipient's", "a copy route into the recipient's tree (a write outside this mentspace)"),
    "start": ("the successor's keep-alive unit, loaded", "common/collective launchd (a bare bootstrap)"),
    "rollback": ("the successor unloaded and the delegator's units reloaded", "common/collective launchd.reload for hers, a bare bootout for his"),
    "retire": ("the delegator's units retired with the successor's as successors", "common/collective launchd.retire, after a green window of wcron receipts"),
}
SWITCHOVER_CREDENTIAL_NAMES = (".env", "credential", "token", "secret", "id_rsa", ".pem", ".key", ".p12")


def _port_number(raw: Any) -> Optional[int]:
    try:
        n = int(str(raw).strip())
    except ValueError:
        return None
    return n if 0 < n < 65536 else None


def tcp_open(port: int, timeout: float = 1.0) -> bool:
    import socket
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=timeout):
            return True
    except OSError:
        return False


def netstat_listeners(port: int, text: Optional[str] = None) -> Optional[List[int]]:
    """The pids LISTENing on the port, from `netstat -anv -p tcp`, whose process column names every account's listener.
    lsof is not used: without root it sees only the caller's own processes, so another account's listener came back
    empty and read 'silent' (solarient's measure, 2026-11-24). None when netstat could not be read. A listener
    whose pid column is unreadable is kept as pid 0, so it still counts as a listener."""
    if text is None:
        try:
            proc = subprocess.run(["netstat", "-anv", "-p", "tcp"], capture_output=True, text=True, timeout=20)
        except Exception:                                            # noqa: BLE001 -- unread, said by the caller
            return None
        if proc.returncode != 0 or "Local Address" not in proc.stdout:
            return None
        text = proc.stdout
    pids: set = set()
    for line in text.splitlines():
        cols = line.split()
        if len(cols) > 5 and cols[0].startswith("tcp") and cols[5] == "LISTEN" and (cols[3].endswith(f".{port}")):
            m = re.search(r":(\d+)\s+[0-9a-f]{5}\s", line)
            pids.add(int(m.group(1)) if m else 0)
    return sorted(pids)


def own_family(table: Dict[int, Dict[str, Any]], me: Optional[int] = None) -> set:
    """The calling process, every ancestor up to pid 1, and every descendant. Every switchover sentence is called with
    --port=N, so its own launcher, shell and dome process carry the port in their argv: counting them made 'silent'
    unreadable (solarient F1, T13 measured pids 37476, 37480, 37542 on a free port)."""
    me = os.getpid() if me is None else me
    fam, cur = {me}, me
    while cur in table and table[cur]["ppid"] not in fam and table[cur]["ppid"] > 1:
        cur = table[cur]["ppid"]
        fam.add(cur)
    for pid in table:
        chain, c = [], pid
        while c in table and c not in chain and len(chain) < 64:
            chain.append(c)
            c = table[c]["ppid"]
        if me in chain:
            fam.add(pid)
    return fam


def port_carriers(port: int, table: Dict[int, Dict[str, Any]], me: Optional[int] = None) -> List[int]:
    """Pids of any account whose argv carries the port (--port=N or --port N), by the process table, EXCEPT this call's own
    family (its ancestors and descendants) and any process whose argv names a dom.switchover phrase (another caller's)."""
    pat = re.compile(rf"--port(?:=|\s+){port}(?!\d)")
    skip = own_family(table, me)
    return sorted(pid for pid, row in table.items()
                  if pid not in skip and pat.search(str(row.get("command") or "")) and "dom.switchover." not in str(row.get("command") or ""))


def port_state(port: int, netstat: Optional[List[int]] = None, connect: Optional[bool] = None,
               table: Optional[Dict[int, Dict[str, Any]]] = None, unit_live: Optional[bool] = None) -> Dict[str, Any]:
    """'listening', 'silent' or 'unread' for a TCP port. One instrument saying listening is listening. Silent needs the
    connect refused AND either (a) netstat read and empty, or (b) netstat NOT readable (a Homebrew-python child prints
    no TCP sockets, measured) and no process of any account carries the port in its argv and the delegator's unit has
    no live process (solarient E4). A disagreement, a blind second instrument or an unknown unit is 'unread', never
    'silent' (L173)."""
    conn = tcp_open(port, 2.0) if connect is None else connect
    ns = netstat_listeners(port) if netstat is None else netstat
    if conn:
        return {"state": "listening", "connect": True, "pids": [p for p in (ns or []) if p], "netstat": ns}
    if ns is None:
        tbl = process_table() if table is None else table
        carriers = port_carriers(port, tbl)
        if carriers:
            return {"state": "unread", "connect": False, "pids": carriers, "netstat": None,
                    "why": "netstat is blind here and a process carries the port in its argv while the connect was refused"}
        if tbl and unit_live is False:
            return {"state": "silent", "connect": False, "pids": [], "netstat": None,
                    "basis": "connect refused, no process of any account carries the port in its argv, the delegator's unit has no live process"}
        return {"state": "unread", "connect": False, "pids": [], "netstat": None,
                "why": "netstat could not be read" + ("" if tbl else " and the process table is empty")
                       + ("" if unit_live is False else "; the delegator's unit is running and may hold the port" if unit_live else "; the delegator's liveness is not known")}
    if ns:
        return {"state": "unread", "connect": False, "pids": [p for p in ns if p], "netstat": ns,
                "why": "the connect was refused but netstat lists a listener: the instruments disagree"}
    return {"state": "silent", "connect": False, "pids": [], "netstat": ns}


def process_table() -> Dict[int, Dict[str, Any]]:
    """{pid: {ppid, user, command}} for every process, by ps, which names every account's (lsof and netstat could not, from
    here). {} when unread."""
    try:
        out = subprocess.run(["ps", "-axo", "pid=,ppid=,user=,command="], capture_output=True, text=True, timeout=20).stdout
    except Exception:                                                # noqa: BLE001
        return {}
    table: Dict[int, Dict[str, Any]] = {}
    for ln in out.splitlines():
        parts = ln.split(None, 3)
        if len(parts) >= 3 and parts[0].isdigit() and parts[1].isdigit():
            table[int(parts[0])] = {"ppid": int(parts[1]), "user": parts[2], "command": parts[3] if len(parts) > 3 else ""}
    return table


def process_chain(pid: int, table: Optional[Dict[int, Dict[str, Any]]] = None, limit: int = 16) -> List[Dict[str, Any]]:
    """The process and its ancestors, nearest first, each with its user and command line."""
    table = process_table() if table is None else table
    chain, cur = [], pid
    while cur and cur in table and len(chain) < limit and cur not in {c["pid"] for c in chain}:
        chain.append({"pid": cur, **table[cur]})
        cur = table[cur]["ppid"]
    return chain


def process_parents() -> Dict[int, int]:
    """{pid: ppid} for every process, by ps (which lists every account's, unlike lsof). {} when unread."""
    try:
        out = subprocess.run(["ps", "-axo", "pid=,ppid="], capture_output=True, text=True, timeout=20).stdout
    except Exception:                                                # noqa: BLE001
        return {}
    return {int(a): int(b) for a, b in (ln.split() for ln in out.splitlines() if len(ln.split()) == 2 and all(x.isdigit() for x in ln.split()))}


def descends_from(pid: int, ancestors: Iterable[int], parents: Optional[Dict[int, int]] = None) -> bool:
    """The pid is one of the ancestors or a descendant of one: a unit's job pid is its launcher, and the service it runs
    is a child (measured on a live service 2026-11-24: unit 595, health names 5000)."""
    parents = process_parents() if parents is None else parents
    wanted, cur, seen = set(ancestors), pid, set()
    while cur and cur not in seen:
        if cur in wanted:
            return True
        seen.add(cur)
        cur = parents.get(cur, 0)
    return False


def unit_frames(label: str, roots: Iterable[Path] = ()) -> Dict[str, Any]:
    """Where a launchd unit is, in every frame it can live in: the system's LaunchDaemons and LaunchAgents, each account's
    LaunchAgents, and what launchctl prints for system/ and gui/<uid>/. found True/False, or None when a directory or
    domain could not be read and the unit was not found elsewhere: not-found is only said by a complete search."""
    frames, unreadable = [], []
    homes = [Path("/Library/LaunchDaemons"), Path("/Library/LaunchAgents")]
    homes += [h / "Library" / "LaunchAgents" for h in sorted(Path("/Users").glob("*")) if h.is_dir() and h.name not in ("Shared", "Guest")]
    for d in homes:
        p = d / f"{label}.plist"
        try:
            if p.is_file():
                frames.append({"frame": str(d), "path": str(p)})
        except PermissionError:
            unreadable.append(str(d))
        except OSError:
            continue
        else:
            if not d.exists():
                continue
            try:
                list(d.iterdir())
            except PermissionError:
                unreadable.append(str(d))
    for root in roots:                       # a plist kept in a ment's own _state (<ment>/_state/<product>/launchd/<label>.plist)
        try:
            for p in sorted(Path(root).glob(f"_state/**/launchd/{label}.plist")):
                frames.append({"frame": f"{root}/_state", "path": str(p)})
        except OSError:
            unreadable.append(f"{root}/_state")
    uids = {0, os.getuid()}
    for h in Path("/Users").glob("*"):
        try:
            uids.add(h.stat().st_uid)
        except OSError:
            pass
    for dom in ["system"] + [f"gui/{u}" for u in sorted(uids) if u]:
        try:
            r = subprocess.run(["launchctl", "print", f"{dom}/{label}"], capture_output=True, text=True, timeout=10)
        except Exception:                                            # noqa: BLE001
            unreadable.append(f"launchctl {dom}")
            continue
        if r.returncode == 0:
            m = re.search(r"^\s*pid = (\d+)\s*$", r.stdout, re.M)
            frames.append({"frame": f"launchctl {dom}", "path": "", "pid": int(m.group(1)) if m else None})
        elif "could not find service" not in (r.stdout + r.stderr).lower():
            # only "Could not find service" says absent; "Operation not permitted" (another account's gui domain) or
            # "Could not print domain" says the domain was not READ -- a non-zero exit is not absence (solarient D3)
            unreadable.append(f"launchctl {dom}")
    found = True if frames else (None if unreadable else False)
    return {"found": found, "frames": frames, "unreadable": unreadable}


def unit_process_pids(plists: Iterable[str], table: Dict[int, Dict[str, Any]]) -> Tuple[List[int], bool]:
    """(pids, read): the processes whose argv ENDS WITH the plist's ProgramArguments, any account's, from the process table.
    read is False when no plist could be read -- then an empty list says nothing (solarient E3: 3645 is
    one unit's, 97400 is another unit's)."""
    import plistlib
    pids: set = set()
    read = False
    for path in plists:
        try:
            with open(path, "rb") as fh:
                args = plistlib.load(fh).get("ProgramArguments") or []
        except Exception:                                            # noqa: BLE001 -- unreadable plist: not read
            continue
        if not args:
            continue
        read = True
        tail = " ".join(str(a) for a in args)
        pids.update(pid for pid, row in table.items() if str(row.get("command") or "").endswith(tail))
    return sorted(pids), read


def unit_liveness(label: str, roots: Iterable[Path], table: Dict[int, Dict[str, Any]]) -> Dict[str, Any]:
    """Is the unit running? live True/False/None. True: launchctl names a pid, or a process's argv ends with its
    ProgramArguments. False only when a reader could have said True: launchctl read in a frame and printed no pid, or
    the plist was read and the process table lists none, or the search was complete and the unit is nowhere. Otherwise
    None -- an unreadable launchctl never reads stopped (solarient E1)."""
    u = unit_frames(label, roots)
    lc = [f["pid"] for f in u["frames"] if f.get("pid")]
    plists = [f["path"] for f in u["frames"] if f.get("path")]
    proc, plist_read = unit_process_pids(plists, table)
    pids = sorted(set(lc) | set(proc))
    lc_blind = any(x.startswith("launchctl") for x in u["unreadable"])
    lc_read_noprint = any(f["frame"].startswith("launchctl") and not f.get("pid") for f in u["frames"])
    if pids:
        live: Optional[bool] = True
    elif lc_read_noprint or (plist_read and bool(table)) or (u["found"] is False and not lc_blind):
        live = False
    else:
        live = None
    return {"live": live, "pids": pids, "launchctl_pids": lc, "process_pids": proc, "found": u["found"],
            "unreadable": u["unreadable"], "frames": u["frames"], "plist_read": plist_read}


def health_answer(port: int, path: str = "/health", timeout: float = 3.0) -> Dict[str, Any]:
    import urllib.request
    path = "/" + str(path or "/health").lstrip("/")
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=timeout) as r:
            body, code = r.read(65536).decode("utf-8", "replace"), r.status
    except Exception as exc:                                         # noqa: BLE001
        return {"reached": False, "why": str(exc)[:160]}
    try:
        doc = json.loads(body)
    except ValueError:
        doc = None
    return {"reached": True, "status": code, "json": doc if isinstance(doc, dict) else None, "bytes": len(body)}


def state_manifest(source: Path, exclude: Iterable[str]) -> Dict[str, Any]:
    """sha256 and mode per file under source. A credential file (named in --exclude, or by a credential-looking name) is
    listed as excluded and never opened. Read-only."""
    import hashlib
    skip = {str(x).strip() for x in exclude if str(x).strip()}
    rows, excluded, dirs, links = [], [], [], []
    for p in sorted(source.rglob("*")):
        if p.is_symlink():                   # never followed, never silently dropped: listed
            links.append({"path": str(p.relative_to(source)), "target": os.readlink(p)})
            continue
        if p.is_dir():
            dirs.append({"path": str(p.relative_to(source)), "mode": oct(p.stat().st_mode & 0o7777)})
            continue
        if not p.is_file():
            continue
        rel = str(p.relative_to(source))
        low = p.name.lower()
        if p.name in skip or rel in skip or any(c in low for c in SWITCHOVER_CREDENTIAL_NAMES):
            excluded.append(rel)
            continue
        h = hashlib.sha256()
        with p.open("rb") as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b""):
                h.update(chunk)
        st = p.stat()
        rows.append({"path": rel, "sha256": h.hexdigest(), "mode": oct(st.st_mode & 0o7777), "bytes": st.st_size})
    return {"files": rows, "excluded": excluded, "dirs": dirs, "symlinks": links}


def readonly_call_verdict(call: str) -> Tuple[Optional[bool], str]:
    """A call given to prove must be read-only: no --yapply token, and its verb declared read_only by its own dome
    (do.scenarios). Blind is a refusal: a verb whose declaration could not be read is not run (solarient D7)."""
    argv = shlex.split(call)
    argv = argv[1:] if argv and argv[0] == "sol" else argv
    if not argv or argv[0].startswith("-"):
        return False, "no address in the call"
    if any(t == "--yapply" or t.startswith("--yapply=") for t in argv):
        return False, "the call carries --yapply: prove runs read-only calls only"
    dome, _, verb = argv[0].rpartition("/")
    code, env, err = _sol_json([f"{dome}/do.scenarios"], timeout=120)
    rows = (env.get("data") or {}).get("scenarios") if isinstance(env.get("data"), dict) else None
    if not isinstance(rows, list):
        return None, f"{dome}'s verb declarations could not be read ({err or env.get('message')}): not run"
    row = next((r for r in rows if r.get("name") == verb), None)
    if row is None:
        return False, f"{verb} is not a verb of {dome}"
    if not row.get("read_only"):
        return False, f"{verb} is not declared read_only by {dome}: prove does not run it"
    return True, "declared read_only"


def receipts_verdict(solar: Path, watch: str, window_days: float, now: Optional[datetime] = None) -> Dict[str, Any]:
    """The successor watch's run receipts (<ment>/sol_work/sol_flows/.../<W###>-*/runs/*.json): every run must read pass,
    and the first start to the last end must cover the window (rule 8). Read-only."""
    runs = []
    for d in sorted(Path(solar).glob(f"*/sol_work/sol_flows/terra_data/records/{watch}-*/runs")):
        for f in sorted(d.glob("*.json")):
            try:
                doc = json.loads(f.read_text(encoding="utf-8"))
                runs.append((str(doc.get("started_at") or ""), str(doc.get("ended_at") or ""), str(doc.get("result") or "")))
            except (OSError, ValueError):
                runs.append(("", "", "unreadable"))
    if not runs:
        return {"found": False, "runs": 0, "all_pass": False, "span_days": 0.0, "window_met": False}
    def when(x: str) -> Optional[datetime]:
        try:
            return datetime.fromisoformat(x)
        except ValueError:
            return None
    starts = [t for t in (when(r[0]) for r in runs) if t]
    ends = [t for t in (when(r[1]) for r in runs) if t]
    span = ((max(ends) - min(starts)).total_seconds() / 86400.0) if starts and ends else 0.0
    bad = sum(1 for r in runs if r[2] != "pass")
    return {"found": True, "runs": len(runs), "not_pass": bad, "all_pass": bad == 0, "span_days": round(span, 3),
            "window_met": bad == 0 and span >= float(window_days)}


class SolDomesHandlers:
    def __init__(self, dome: "SolDomes"):
        self.dome = dome

    @property
    def root(self) -> Path:
        return Path(self.dome.mentspace_root).resolve()     # archer-pro is archer: one tree, one home (T10241)

    @staticmethod
    def _cfg(app, name: str, default: Any = "") -> Any:
        return getattr(getattr(app, "config", None), name, default)

    def _by(self) -> str:
        return f"{self.root.name}/mind/domes"

    async def schema(self, app) -> Dict[str, Any]:
        view = matrix_view(self.root)
        doc = load_schema(self.root)
        return Dome.ok(f"dom.schema: {len(doc.get('required') or [])} required fields, classes {view['class_names']}",
                          {"schema": doc, "class_by_dimension": view["classes"], "canon_source": view["canon_source"],
                           "states": TRANSITIONS and sorted(TRANSITIONS)})

    async def list(self, app) -> Dict[str, Any]:
        scope = str(self._cfg(app, "scope") or "ment")
        if scope not in ("ment", "solar"):
            return Dome.fail(f"dom.list: --scope is ment or solar, not {scope!r}")
        entries = read_solar_records(self.root.parent) if scope == "solar" else read_records(self.root)
        state, dim = str(self._cfg(app, "state") or ""), str(self._cfg(app, "dimension") or "")
        rows = []
        for e in entries:
            r = e["record"] if isinstance(e["record"], dict) else {}
            if (state and r.get("state") != state) or (dim and r.get("dimension") != dim):
                continue
            rows.append({"id": r.get("id", e["file_id"]), "home": r.get("home", e["ment"]), "address": r.get("address"), "state": r.get("state")})
        return Dome.ok(f"dom.list: {len(rows)} dome(s), scope {scope}", {"scope": scope, "count": len(rows), "domes": rows})

    async def show(self, app) -> Dict[str, Any]:
        wanted = str(self._cfg(app, "dom") or self._cfg(app, "dome") or "")
        if not wanted:
            return Dome.fail("dom.show needs --dom=DOM### or --dome=[<ment>/]<dim>/<concept>")
        entry = find_record(self.root, wanted)
        if entry is None:
            return Dome.fail(f"dom.show: no record for {wanted!r}")
        rec = entry["record"]
        if not (self.root / CANON_RESOLVER_REL).is_file():
            # T1003795: a published copy ships the records, not canon. The record is shown; what is derived from canon
            # and from the disk of the workspace is said to be unread, never guessed.
            return Dome.ok(f"dom.show {rec.get('id')}: {rec.get('home')}/{rec.get('address')}, {rec.get('state')}",
                           {"record": rec, "path": entry["path"], "derived": None,
                            "derived_unread": f"{CANON_RESOLVER_REL} is not here: this copy holds the records alone"})
        view = matrix_view(self.root)
        row = census(self.root.parent, view["dimensions"]).get(f"{rec.get('home')}:{rec.get('address')}") or {}
        return Dome.ok(f"dom.show {rec.get('id')}: {rec.get('home')}/{rec.get('address')}, {rec.get('state')}",
                          {"record": rec, "path": entry["path"],
                           "names": _dome_names(str(rec.get("home")), str(rec.get("address")).split("/")),
                           "derived": {"class": view["classes"].get(rec.get("dimension")), "logic_present": bool(row),
                                       "logic": row.get("logic"), "holders": len(row.get("holders") or [])}})

    async def resolve(self, app) -> Dict[str, Any]:
        wanted = str(self._cfg(app, "dom") or "")
        entry = find_record(self.root, wanted) if wanted else None
        if entry is None:
            return Dome.fail(f"dom.resolve: no record for {wanted!r}; give --dom=DOM###")
        rec = entry["record"]
        return Dome.ok(f"{rec['id']} -> {rec['home']}/{rec['address']}",
                          {"id": rec["id"], "address": f"{rec['home']}/{rec['address']}", "state": rec.get("state")})

    def _entry_for_call(self, app, wanted: str = "") -> Tuple[Optional[Dict[str, Any]], Optional[Dict[str, Any]]]:
        wanted = wanted or str(self._cfg(app, "dom") or self._cfg(app, "dome") or "")
        entry = find_record(self.root, wanted) if wanted else None
        if entry is None:
            return None, Dome.fail(f"no record for {wanted!r}; give --dom=DOM### or --dome=[<ment>/]<dim>/<concept>")
        if entry["record"].get("state") != "live":
            return None, Dome.fail(f"{entry['record'].get('id')} reads {entry['record'].get('state')}: it takes no phrase"
                                      + (f"; its successor is {entry['record'].get('successor')}" if entry["record"].get("successor") else ""))
        return entry, None

    async def verbs(self, app) -> Dict[str, Any]:
        entry, refused = self._entry_for_call(app)
        if refused:
            return refused
        rows, err = dome_verbs(entry["record"])
        if err:
            return Dome.fail(f"dom.verbs: {err}")
        return Dome.ok(f"dom.verbs {entry['record']['id']}: {len(rows)} verb(s)", {"id": entry["record"]["id"], "verbs": rows})

    def _bound(self, app) -> Tuple[Optional[Dict[str, Any]], Optional[Dict[str, Any]]]:
        """The phrase bound to its dome's registered verb: from --phrase (ONT368, T10658), or from
        --dom/--dome, --verb and --complements. Either way it is answered in slash form with its translations."""
        text = str(self._cfg(app, "phrase") or "").strip()
        if text:
            parsed = parse_phrase(text, self.root.parent.name)
            if parsed["errors"]:
                return None, Dome.fail(f"phrase refused: {parsed['errors'][0]}", {"phrase": text, "errors": parsed["errors"]})
            if not parsed["dome"]:
                return None, Dome.fail(f"{parsed['call']}: an umbrella call is read, but dom.phrase binds a dome's verb; "
                                       "name the dome (<ment>/<dim>/<dome>/<verb>)", {"phrase": text})
            entry, refused = self._entry_for_call(app, f"{parsed['ment']}/{parsed['dimension']}/{parsed['dome']}")
            verb, props = parsed["verb"], parsed["props"]
        else:
            entry, refused = self._entry_for_call(app)
            verb = str(self._cfg(app, "verb") or "")
            try:
                props = props_from_complements(str(self._cfg(app, "complements") or ""))
            except ValueError as exc:
                return None, Dome.fail(f"phrase refused: {exc}")
        if refused:
            return None, refused
        if not verb:
            return None, Dome.fail("a phrase needs its verb: --phrase=\"<ment>/<dim>/<dome>/<verb> --<prop>=<val>\", or --verb")
        rows, err = dome_verbs(entry["record"])
        if err:
            return None, Dome.fail(f"cannot read the dome's verbs: {err}")
        row = next((r for r in rows if r["verb"] == verb), None)
        if row is None:
            return None, Dome.fail(f"{entry['record']['id']} has no verb {verb!r}", {"verbs": [r["verb"] for r in rows]})
        call = f"{entry['record']['home']}/{entry['record']['address']}/{verb}"
        tr = phrase_translations(call, props)
        return {"entry": entry, "row": row, "phrase": tr["phrase"], "command": tr["command"], "mcp": tr["mcp"],
                "props": props, "argv": phrase_argv(props)}, None

    def _props_check(self, bound: Dict[str, Any]) -> Dict[str, Any]:
        rec = bound["entry"]["record"]
        call = f"{rec['home']}/{rec['address']}/{bound['row']['verb']}"
        if not bound["props"]:
            out = props_verdict([], [])
        else:
            code, text = _sol_help(call)
            flags = accepted_flags(text) if code == 0 else []
            out = props_verdict(bound["props"], flags)
            out["flags_read"] = len(flags)
        out["source"] = f"sol {call} --help"
        return out

    async def phrase(self, app) -> Dict[str, Any]:
        bound, refused = self._bound(app)
        if refused:
            return refused
        pc = self._props_check(bound)
        data = {"phrase": bound["phrase"], "command": bound["command"], "mcp": bound["mcp"],
                "props": [[k, v] for k, v in bound["props"]], "read_only": bound["row"]["read_only"],
                "consent": bound["row"]["consent"], "help": bound["row"]["help"], "props_check": pc}
        if pc["verdict"] == "fail":
            return Dome.fail(f"{bound['phrase']}: the verb takes no " + ", ".join(f"--{k}" for k in pc["unknown"])
                             + " (dom.phrase.check)", data)
        return Dome.ok(bound["phrase"], data)

    async def phrase_check(self, app) -> Dict[str, Any]:
        """dom.phrase.check (T10882): the verb is the dome's, and every prop is a flag the verb accepts, read from the
        verb's own --help listing without running it. Fails on an unknown prop, and on an unread listing."""
        bound, refused = self._bound(app)
        if refused:
            return refused
        pc = self._props_check(bound)
        data = {"phrase": bound["phrase"], "verb": bound["row"]["verb"], "props_check": pc}
        if pc["verdict"] == "pass":
            return Dome.ok(f"dom.phrase.check PASS: {bound['phrase']} -- its verb is registered and each of its "
                           f"{len(pc['checked'])} prop(s) is accepted", data)
        if pc["verdict"] == "unread":
            return Dome.fail(f"dom.phrase.check UNREAD: {bound['phrase']} -- {pc['why']}", data)
        near = "; ".join(f"--{k} (nearest: {', '.join('--' + n for n in v) or 'none'})" for k, v in pc["nearest"].items())
        return Dome.fail(f"dom.phrase.check FAIL: {bound['phrase']} -- the verb takes no {near}", data)

    async def call(self, app) -> Dict[str, Any]:
        bound, refused = self._bound(app)
        if refused:
            return refused
        if not bound["row"]["read_only"]:
            return Dome.fail(f"dom.call runs read-only verbs only; {bound['row']['verb']} is not one. Run the phrase itself, "
                                "under its own consent", {"phrase": bound["phrase"], "consent": bound["row"]["consent"]})
        rec = bound["entry"]["record"]
        code, data, err = _sol_json([f"{rec['home']}/{rec['address']}/{bound['row']['verb']}", *bound["argv"]])
        result = {"phrase": bound["phrase"], "exit_code": code, "result": data, "stderr_tail": err}
        return (Dome.ok if code == 0 else Dome.fail)(f"dom.call {bound['phrase']}: exit {code}", result)

    async def register(self, app) -> Dict[str, Any]:
        """The instrument for a dome that already exists: it writes the record and builds nothing (ONT360). dom.create is the
        verb that builds. A preview without --yapply."""
        root = self.root
        cfg = getattr(app, "config", None)
        if str(self._cfg(app, "run_mode") or "") in ("tmprun", "tmpmode"):
            return Dome.fail("dom.register has no trial, because it builds nothing: dom.create --run_mode=tmprun tries a build")
        setattr(cfg, "run_mode", str(self._cfg(app, "run_mode") or ("oprun" if self._cfg(app, "yapply", False) else "dryrun")))
        if self._cfg(app, "all", False) or self._cfg(app, "retired", False):
            return await self.create(app)
        try:
            parsed = parse_fullpath(str(self._cfg(app, "dome") or ""), root)
        except ValueError as exc:
            return Dome.fail(f"dom.register refused: {exc}")
        if parsed["ment"] != root.name:
            return Dome.fail(f"{parsed['fullpath']} is {parsed['ment']}'s, not {root.name}'s. A ment moves her own arm "
                                f"(POL030): sol {parsed['ment']}/mind/domes/dom.register --dome={parsed['fullpath']} --yapply")
        tail = parsed["fullpath"].split("/")[1:]
        if not (root.joinpath(*tail) / "terra_logic" / "do.py").exists():
            return Dome.fail(f"no do.py at {parsed['fullpath']}, so there is no dome to register. dom.create builds one: "
                                f"sol {root.name}/mind/domes/dom.create --dome={parsed['fullpath']} --purpose=<one line> --run_mode=tmprun")
        setattr(cfg, "dome", parsed["address"])
        return await self.create(app)

    async def create(self, app) -> Dict[str, Any]:
        """Carries the phrase (DEC585): canon builds and judges a new dome, and only then is its id minted. A dome already there is registered and nothing is built."""
        root = self.root
        mode = str(self._cfg(app, "run_mode") or "dryrun")
        apply = mode == "oprun" or bool(self._cfg(app, "yapply", False))
        if mode == "tmprun" and (self._cfg(app, "retired", False) or self._cfg(app, "all", False)):
            return Dome.fail("dom.create --run_mode=tmprun builds one dome: name it with --dome=<dim>/<concept>")
        view = matrix_view(root)
        schema = load_schema(root)
        world = census(root.parent, view["dimensions"])
        existing = {f"{(e['record'] or {}).get('home')}:{(e['record'] or {}).get('address')}"
                    for e in read_solar_records(root.parent) if isinstance(e["record"], dict)}
        reason = str(self._cfg(app, "reason") or "")
        plan: List[Tuple[Dict[str, Any], Dict[str, Any]]] = []
        unasked: List[str] = []
        if self._cfg(app, "retired", False):
            if root.name != view["canon_source"]:
                return Dome.fail(f"dom.create --retired is the canon source's: {view['canon_source']}. The matrix's retired rows have no other home")
            for row in view["retired"]:
                if f"{root.name}:{row['address']}" not in existing:
                    base = retired_row(row)
                    plan.append((base, new_record(root.name, base, self._by(), reason or "backfill from the matrix's retired_domes",
                                                  state="retired", kind=row["kind"], successor=str(row["successor"]))))
        elif self._cfg(app, "all", False):
            for key, row in sorted(world.items(), key=lambda kv: (view["dimensions"].index(kv[1]["dimension"]), kv[1]["concept"])):
                if row["home"] == root.name and key not in existing:
                    state = ask_state(root.name, row)
                    if state is None:
                        unasked.append(row["address"])
                        continue
                    plan.append((row, new_record(root.name, row, self._by(), reason or "backfill", state=state)))
        else:
            if not str(self._cfg(app, "dome") or "").strip():
                return Dome.fail("dom.create needs --dome=<full path or belt>, --all, or --retired")
            try:
                parsed = parse_fullpath(str(self._cfg(app, "dome")), root)
            except ValueError as exc:
                return Dome.fail(f"dom.create refused: {exc}")
            address = parsed["address"]
            if parsed["ment"] != root.name:
                return Dome.fail(f"{parsed['fullpath']} is {parsed['ment']}'s, not {root.name}'s. A ment moves her own arm "
                                    f"(POL030): sol {parsed['ment']}/mind/domes/dom.create --dome={parsed['fullpath']}")
            key = f"{root.name}:{address}"
            row = world.get(key)
            if row is None:
                homes = sorted(r["home"] for r in world.values() if r["address"] == address)
                if homes:
                    return Dome.fail(f"{address} has its home at {', '.join(homes)}, not at {root.name}. A ment moves her own arm "
                                        f"(POL030): sol {homes[0]}/mind/domes/dom.create --dome={address} --yapply")
                if mode == "tmprun":
                    trial = build_trial(root, address, phrase_purpose(self._cfg(app, "purpose")), schema, self._by(), reason)
                    verdict = (trial.get("canon") or {}).get("verdict", "refused")
                    data = {**trial, "run_mode": mode, "applied": False, "verdict": verdict}
                    if not trial["success"]:
                        return Dome.fail(f"dom.create TRIAL: {trial['message']}", data)
                    dim, concept = (address.split("/") + [""])[:2]
                    review = f"sol {root.name}/mind/domes/dom.review --dome={trial['trial']}/sol_{dim}/sol_{concept}"
                    data["review_with"] = review
                    return Dome.ok(f"dom.create TRIAL: {address} built at {trial['trial']}, {verdict}; no id spent. Add its verbs, then review it: {review}", data)
                purpose = phrase_purpose(self._cfg(app, "purpose"))
                if mode == "oprun":
                    built = build_live(root, address, purpose, schema, self._by(), reason)
                    data = {**built, "run_mode": mode, "applied": bool(built["id"])}
                    if not built["success"]:
                        return Dome.fail(f"dom.create: {built['message']}", data)
                    return Dome.ok(f"dom.create: built {built['fullpath']} and registered it as {built['id']}; "
                                      "commit it through git.commit.own", data)
                answer = _ask_canon_to_build(root, *(address.split("/") + [""])[:2], purpose, "dryrun")
                data = {**answer, "run_mode": mode, "applied": False}
                if not answer["success"]:
                    return Dome.fail(f"dom.create PREVIEW: {answer['message']}", data)
                return Dome.ok(f"dom.create PREVIEW: {answer['message']}; --run_mode=tmprun builds a trial, --yapply builds it", data)
            if mode == "tmprun":
                return Dome.fail(f"{address} already exists at {root.name}, so a trial builds nothing; dom.create registers it")
            if key in existing:
                return Dome.fail(f"{address} is already registered at {root.name}")
            state = ask_state(root.name, row)
            if state is None:
                return Dome.fail(f"{address} gave no answer when asked for its verbs, so its state is unknown; nothing written")
            plan.append((row, new_record(root.name, row, self._by(), reason or "registered", state=state)))
        if not plan:
            return Dome.ok("dom.create: nothing to register", {"created": [], "applied": apply, "unasked": unasked})
        for _, rec in plan:
            errors = validate_record(dict(rec, id=f"{PREFIX}000"), schema)
            if errors:
                return Dome.fail(f"dom.create refused {rec['address']}: {'; '.join(errors)}", {"errors": errors})
        if not apply:
            return Dome.ok(f"dom.create PREVIEW: would register {len(plan)} dome(s) -- add --yapply",
                              {"applied": False, "would_register": [r["address"] for _, r in plan], "unasked": unasked,
                               "inert": [r["address"] for _, r in plan if r["state"] == "inert"]})
        created = []
        for _, rec in plan:
            dom_id, path = mint_and_write(root, rec, schema)
            created.append({"id": dom_id, "address": rec["address"], "state": rec["state"], "path": str(path)})
        first, last = created[0]["id"], created[-1]["id"]
        tail = f"; {len(unasked)} gave no answer and are left for a later run" if unasked else ""
        return Dome.ok(f"dom.create: registered {len(created)} dome(s), {first}..{last}{tail}",
                          {"applied": True, "created": created, "unasked": unasked})

    def _own_entry(self, app, verb: str) -> Tuple[Optional[Dict[str, Any]], Optional[Dict[str, Any]]]:
        wanted = str(self._cfg(app, "dom") or "")
        if not wanted:
            return None, Dome.fail(f"{verb} needs --dom=DOM###")
        entry = find_record(self.root, wanted, solar=False)
        if entry is None:
            elsewhere = find_record(self.root, wanted)
            if elsewhere is not None:
                return None, Dome.fail(f"{wanted} lives at {elsewhere['ment']}. A ment moves her own arm (POL030): "
                                          f"sol {elsewhere['ment']}/mind/domes/{verb}")
            return None, Dome.fail(f"{verb}: no record {wanted!r}")
        return entry, None

    def _write_back(self, entry: Dict[str, Any], rec: Dict[str, Any]) -> Optional[str]:
        errors = validate_record(rec, load_schema(self.root))
        if errors:
            return "; ".join(errors)
        path = Path(entry["path"])
        tmp = path.with_suffix(f".{os.getpid()}.tmp")
        tmp.write_text(yaml.safe_dump(rec, sort_keys=False, allow_unicode=True, width=120), encoding="utf-8")
        os.replace(tmp, path)
        return None

    async def update(self, app) -> Dict[str, Any]:
        entry, refused = self._own_entry(app, "dom.update")
        if refused:
            return refused
        reason = str(self._cfg(app, "reason") or "")
        if not reason:
            return Dome.fail("dom.update needs --reason")
        rec = json.loads(json.dumps(entry["record"]))
        changed = {}
        state = str(self._cfg(app, "state") or "")
        if state and state != rec.get("state"):
            if state not in TRANSITIONS.get(rec.get("state"), set()):
                return Dome.fail(f"{rec['id']}: {rec.get('state')} cannot become {state}")
            if state == "removed":
                return Dome.fail("use dom.delete for removed: it checks the dome is gone")
            if state == "retired" and retirement_row(matrix_view(self.root), str(rec.get("dimension") or ""), str(rec.get("concept") or "")) is None:
                return Dome.fail(f"{rec['id']}: the matrix holds no retirement row for {rec.get('dimension')}/{rec.get('concept')}. "
                                 f"Use dom.retire --dom={rec['id']} --successor=<dim>/<concept> --reason=<authority>: canon writes the "
                                 "row and then records it here, so the register never says retired alone")
            rec["state"], changed["state"] = state, state
        for field in ("kind", "successor"):
            value = str(self._cfg(app, field) or "")
            if value:
                rec[field], changed[field] = value, value
        address = str(self._cfg(app, "address") or "").strip().strip("/")
        if address and address != rec.get("address"):
            dim, _, concept = address.partition("/")
            if not (self.root / f"sol_{dim}" / (f"sol_{concept}" if concept else "") / "terra_logic" / "do.py").is_file():
                return Dome.fail(f"no do.py at {address} in {self.root.name}: move the dome first (canon.matrix.dome.move or .rename)")
            rec["past_addresses"] = [*rec.get("past_addresses", []), rec["address"]]
            rec.update(address=address, dimension=dim, concept=concept)
            changed["address"] = address
        if not changed:
            return Dome.fail("dom.update: nothing to change; give --state, --kind, --successor or --address")
        rec["history"] = [*rec.get("history", []), {"at": _now(), "by": self._by(), "reason": reason, **changed}]
        err = self._write_back(entry, rec)
        if err:
            return Dome.fail(f"dom.update refused: {err}", {"errors": err})
        return Dome.ok(f"dom.update {rec['id']}: {changed}", {"id": rec["id"], "changed": changed, "record": rec})

    async def delete(self, app) -> Dict[str, Any]:
        entry, refused = self._own_entry(app, "dom.delete")
        if refused:
            return refused
        reason = str(self._cfg(app, "reason") or "")
        if not reason:
            return Dome.fail("dom.delete needs --reason")
        rec = json.loads(json.dumps(entry["record"]))
        if rec.get("state") == "removed":
            return Dome.fail(f"{rec['id']} already reads removed")
        dim, concept = rec.get("dimension"), rec.get("concept")
        do = self.root / f"sol_{dim}" / (f"sol_{concept}" if concept else "") / "terra_logic" / "do.py"
        if do.is_file():
            return Dome.fail(f"{rec['id']}: {do} is still there. Remove the dome first (canon.matrix.dome.remove), then record it")
        rec["state"] = "removed"
        rec["history"] = [*rec.get("history", []), {"at": _now(), "by": self._by(), "state": "removed", "reason": reason}]
        err = self._write_back(entry, rec)
        if err:
            return Dome.fail(f"dom.delete refused: {err}")
        return Dome.ok(f"dom.delete {rec['id']}: reads removed. The record stays and its id stays spent (POL028)", {"record": rec})

    async def retire(self, app) -> Dict[str, Any]:
        """The lifecycle's middle verb, beside dom.create and dom.delete (N9373, W1801). It carries the phrase and asks
        canon by scenario, as dom.create does (DEC585): canon.matrix.dome.retire writes the retired_domes row, drops the
        dome from the matrix lists and notifies this register, so dom.retire holds no retirement logic of its own.
        Without --yapply it shows canon's dry run, its live consumers, its data holders and its window."""
        entry, refused = self._own_entry(app, "dom.retire")
        if refused:
            return refused
        reason, successor = str(self._cfg(app, "reason") or ""), str(self._cfg(app, "successor") or "")
        if not reason or not successor:
            return Dome.fail("dom.retire needs --successor=<dimension>/<concept> and --reason=<the authority that retires it>")
        rec = entry["record"]
        if "retired" not in TRANSITIONS.get(rec.get("state"), set()):
            return Dome.fail(f"{rec['id']}: {rec.get('state')} cannot become retired")
        apply = bool(self._cfg(app, "yapply", False))
        # The whole act is canon's (POL062 R10, DEC619): common/canon/dom.retire writes the retirement row if the matrix
        # has none, then dissolves the dome in every member's tree and commits there. This verb carries the phrase.
        session = str(self._cfg(app, "session") or os.environ.get("CLAUDE_SESSION_ID") or "")
        argv = [f"{self.root.name}/common/canon/dom.retire", f"--dome={rec.get('dimension')}/{rec.get('concept')}",
                f"--successor={successor}", f"--authority={reason}"] + ([f"--session={session}"] if session else []) \
            + (["--yapply"] if apply else [])
        code, env, err = _sol_json(argv, timeout=300)
        cdata = env.get("data") or {}
        data = {"id": rec["id"], "canon_call": argv, "canon": env, "wrote": bool(cdata.get("wrote") or cdata.get("retired_row")),
                "postcondition": cdata.get("postcondition"), "register": cdata.get("dom_register")}
        # A status field is not a verdict (L169): canon reports success false when its postcondition diverges, which
        # it does for every retirement inside its window (the retired dome is still in the tree, `in_tree_retired`).
        # What decides is whether canon wrote the row: wrote -> retired, with the divergence reported; not wrote -> refused.
        if not cdata.get("wrote") and (code != 0 or not env.get("success")):
            return Dome.fail(f"dom.retire {rec['id']}: canon refused -- {env.get('message') or err}", data)
        if apply:
            return Dome.ok(f"dom.retire {rec['id']}: retired -- {env.get('message')}", data)
        return Dome.ok(f"dom.retire {rec['id']} PREVIEW: {env.get('message')} -- add --yapply", data)

    # ---- ONT405: the switchover sentences (T12913) ------------------------------------------------------------------
    def _unit_roots(self, rec: Dict[str, Any]) -> List[Path]:
        solar = self.root.parent
        return [self.root] + ([solar / str(rec["home"])] if rec.get("home") and rec.get("home") != self.root.name else [])

    def _sw_phrase(self, step: str, props: List[Tuple[str, Any]]) -> str:
        return render_phrase(f"{self.root.name}/mind/domes/dom.switchover.{step}", [(k, v) for k, v in props if v not in ("", None)])

    async def _switchover(self, app, step: str) -> Dict[str, Any]:
        verb = f"dom.switchover.{step}"
        get = lambda n: str(self._cfg(app, n) or "").strip()                       # noqa: E731
        missing = [n for n in SWITCHOVER_NEEDS[step] if not get(n)]
        if missing:
            return Dome.fail(f"{verb} needs " + " ".join(f"--{n}" for n in missing), {"missing": missing})
        entry = find_record(self.root, get("dom"))
        if entry is None:
            return Dome.fail(f"{verb}: no DOM record {get('dom')!r} in the solar register")
        rec = entry["record"]
        apply = bool(self._cfg(app, "yapply", False))
        checks: List[Dict[str, Any]] = []

        def check(name: str, ok: Optional[bool], detail: str) -> None:           # ok None = not measured here
            checks.append({"check": name, "ok": ok, "detail": detail})

        if rec.get("state") not in ("live", "inert"):
            check("dom_state", False, f"{rec.get('id')} reads {rec.get('state')}: a {rec.get('state')} dome has no service to move")
        else:
            check("dom_state", True, f"{rec.get('id')} {rec.get('home')}/{rec.get('address')} reads {rec.get('state')}")
        for prop in ("from_unit", "to_unit"):
            if get(prop) and step in ("plan", "stop", "start", "rollback", "retire"):
                if prop == "to_unit" and step not in ("plan", "start", "rollback"):
                    continue
                if prop == "from_unit" and step in ("start", "state"):
                    continue
                u = unit_frames(get(prop), self._unit_roots(rec))
                where = "; ".join(f["path"] or f["frame"] for f in u["frames"])
                gone_ok = step == "retire" and prop == "from_unit" and u["found"] is False   # already retired: nothing to refuse
                check(f"{prop}_unit", True if gone_ok else u["found"],
                      f"{get(prop)}: not found -- already gone, which is where retire ends" if gone_ok else
                      f"{get(prop)}: found in {where}" if u["found"] else
                      f"{get(prop)}: not found in any frame searched" if u["found"] is False else
                      f"{get(prop)}: not found, and {len(u['unreadable'])} frame(s) could not be read ({', '.join(u['unreadable'][:4])}): unread, not absent")
        table = process_table() if step in ("plan", "stop", "start", "state", "prove") else {}
        from_live: Optional[bool] = None
        if step in ("plan", "stop", "start", "state") and get("from_unit"):
            lv = unit_liveness(get("from_unit"), self._unit_roots(rec), table)
            from_live = lv["live"]
        if step in ("start", "state") and get("from_unit"):
            check("delegator_stopped", None if lv["live"] is None else (not lv["live"]),
                  f"unit {get('from_unit')} is running as pid {lv['pids']}: stop it first (rules 1 and 4)" if lv["live"] else
                  f"unit {get('from_unit')} shows no live process" if lv["live"] is False else
                  f"unit {get('from_unit')}: liveness unread (launchctl unreadable: {lv['unreadable'][:2]}; plist read: {lv['plist_read']})")
        port = _port_number(get("port")) if get("port") else None
        port_info: Optional[Dict[str, Any]] = None
        if get("port") and port is None:
            check("port", False, f"--port={get('port')!r} is not a TCP port")
        if port is not None and step in ("plan", "stop", "prove", "start", "state"):
            ps = port_state(port, table=table or None, unit_live=from_live)
            port_info = {"port": port, **ps}
            # start (rule 1) and state (rule 4) need the port SILENT; the others only report it
            need_silent = step in ("start", "state")
            check("port_state", (None if ps["state"] == "unread" else ps["state"] == "silent") if need_silent
                  else (None if ps["state"] == "unread" else True),
                  f"port {port}: {ps['state']}" + (f", pid {','.join(map(str, ps['pids']))}" if ps["pids"] else "")
                  + (f" ({ps['why']})" if ps.get("why") else ""))
        data: Dict[str, Any] = {"id": rec.get("id"), "step": step, "checks": checks, "applied": False, "port": port_info}

        if step == "plan":
            props = {"dom": get("dom"), "from_unit": get("from_unit"), "to_unit": get("to_unit"), "port": get("port"),
                     "watch": "<W###>", "source": "<her _state/<product>>", "exclude": "<credential file names>",
                     "canary_port": 9, "successor_watch": "<W###>", "window_days": 7}
            data["steps"] = [{"step": s, "phrase": self._sw_phrase(s, [(k, props[k]) for k in SWITCHOVER_NEEDS[s] if k in props]),
                              "acts_through": SWITCHOVER_OWNER.get(s, ("read-only", ""))[1] or "this dome (read-only)"}
                             for s in SWITCHOVER_ORDER]
            bad = [c for c in checks if c["ok"] is False]
            return (Dome.fail if bad else Dome.ok)(f"{verb} {rec.get('id')}: {len(data['steps'])} step(s), "
                                                    f"{len(bad)} precondition(s) unmet", data)

        if step == "prove":
            canary = _port_number(get("canary_port") or "9")
            if canary is None:
                return Dome.fail(f"{verb}: --canary_port={get('canary_port')!r} is not a TCP port")
            canary_up = tcp_open(canary)
            check("canary_offline", not canary_up, f"port {canary} {'ANSWERS: a canary on a dead port must read offline' if canary_up else 'reads offline'}")
            tree = (self.root.parent / str(rec.get("home")) / f"sol_{rec.get('dimension')}" / f"sol_{rec.get('concept')}").resolve()
            if port is None:
                check("health_names_pid", None, "give --port to measure the successor's health")
            else:
                hpath = get("health_path") or "/health"
                h = health_answer(port, hpath)
                check("health_reached", bool(h.get("reached")), f"GET {hpath} on {port}: {h.get('status', h.get('why'))}")
                doc = h.get("json") or {}
                pid = doc.get("pid") if h.get("reached") else None
                lv = unit_liveness(get("to_unit"), self._unit_roots(rec), table)
                unit = {"unreadable": lv["unreadable"]}
                unit_pids = lv["pids"]
                listeners = list(port_state(port, table=table or None)["pids"])
                chain = process_chain(int(pid), table) if str(pid or "").isdigit() else []
                chain_pids = [c["pid"] for c in chain]
                if not str(pid or "").isdigit():
                    check("health_names_pid", None if h.get("reached") else False, f"health names no pid ({'reached' if h.get('reached') else 'unreached'})")
                elif not chain:
                    check("health_names_pid", None, f"pid {pid} is not in the process table (unread)")
                else:
                    check("health_names_pid", True, f"health names pid {pid}, user {chain[0]['user']}")
                    # the successor, not the delegator or another dome: her command line names the recipient's tree
                    in_tree = any(str(tree) + "/" in c["command"] for c in chain)
                    other = [c["command"][:120] for c in chain if "/sol_" in c["command"] and str(tree) + "/" not in c["command"]][:1]
                    check("serves_recipient_tree", in_tree if (in_tree or chain) else None,
                          f"the process tree of pid {pid} " + (f"runs from {tree}" if in_tree else f"does not run from {tree}" + (f" (it runs: {other[0]})" if other else "")))
                    if unit_pids:
                        check("process_is_the_unit", any(x in chain_pids for x in unit_pids),
                              f"unit {get('to_unit')} pid {unit_pids}; the health pid's chain is {chain_pids[:6]}")
                    else:
                        check("process_is_the_unit", None, f"unit {get('to_unit')}: no pid readable (launchctl" + (f" unreadable: {unit['unreadable'][:2]}" if unit["unreadable"] else " lists none") + ")")
                    if "code_current" in doc:
                        check("code_current", doc.get("code_current") is True, f"health reports code_current={doc.get('code_current')!r}")
                    if listeners and not any(x in chain_pids for x in listeners):
                        check("pid_is_the_listener", False, f"the listener {listeners} is not in the health pid's chain {chain_pids[:6]}")
            for prop, name in (("conform_call", "conform_green"), ("client_call", "real_client")):
                call = get(prop)
                if not call:
                    check(name, None, f"not measured here: give --{prop}=<a read-only sol call whose success proves it>")
                    continue
                ro, why = readonly_call_verdict(call)
                if ro is not True:
                    check(name, ro, f"{call}: not run -- {why}")
                    continue
                argv = shlex.split(call)
                argv = argv[1:] if argv and argv[0] == "sol" else argv
                code, env, err = _sol_json(argv, timeout=300)
                check(name, bool(env.get("success")) and code == 0, f"{call}: {env.get('message') or err}")
            bad = [c for c in checks if c["ok"] is False]
            unread = [c for c in checks if c["ok"] is None]
            data["verdict"] = "failed" if bad else ("partial" if unread else "proven")
            # Blind is never clean (L173): a check not measured keeps the verdict short of proven.
            ok = data["verdict"] == "proven"
            return (Dome.ok if ok else Dome.fail)(f"{verb} {rec.get('id')}: {data['verdict']} -- {len(bad)} failed, {len(unread)} not measured", data)

        if step == "state":
            src = Path(get("source")).expanduser()
            src = (src if src.is_absolute() else self.root / src).resolve()
            solar = self.root.parent.resolve()
            held = {c["check"]: c["ok"] for c in checks}
            if held.get("delegator_stopped") is not True or held.get("port_state") is not True:
                check("manifest", None, "not built: the delegator's unit must read stopped and the port silent first (rule 4); building it would hash a source that may still be written")
            elif solar not in src.parents:
                check("source_inside_solar", False, f"{src} is outside {solar}")
            elif not src.is_dir():
                check("source_dir", False, f"{src} is not a directory")
            else:
                man = state_manifest(src, re.split(r"[,\n]", get("exclude")))
                data["manifest"] = {"source": str(src), "files": len(man["files"]), "excluded": man["excluded"], "rows": man["files"][:200],
                                    "dirs": man["dirs"], "symlinks": man["symlinks"]}
                check("manifest", True, f"{len(man['files'])} file(s) hashed (sha256, mode kept), {len(man['dirs'])} directorie(s) with their modes, "
                                        f"{len(man['symlinks'])} symlink(s) listed not followed, {len(man['excluded'])} credential file(s) excluded unopened")

        if step == "retire":
            w = receipts_verdict(self.root.parent, get("successor_watch"), float(get("window_days") or 7))
            data["receipts"] = w
            check("successor_watch_receipts", w["window_met"] if w["found"] else False,
                  f"{get('successor_watch')}: no run receipts found" if not w["found"] else
                  f"{get('successor_watch')}: {w['runs']} run(s), {w['not_pass']} not pass, spanning {w['span_days']} day(s) of the {get('window_days') or 7}-day window")

        # a required instrument that read nothing is not a pass: unread blocks the preview as a failure does (L173)
        bad = [c for c in checks if c["ok"] is False or (c["ok"] is None and c["check"] in ("delegator_stopped", "port_state", "manifest"))]
        what, route = SWITCHOVER_OWNER[step]
        data["owner_route"] = {"act": what, "needs": route}
        if bad:
            return Dome.fail(f"{verb} {rec.get('id')}: {len(bad)} precondition(s) unmet -- " + "; ".join(c["detail"] for c in bad), data)
        if apply:
            return Dome.fail(f"{verb} {rec.get('id')} refused: {what} is the owner's act, and its route is not built ({route}); "
                             "this dome never moves a service itself. Nothing was changed", data)
        return Dome.ok(f"{verb} {rec.get('id')} PREVIEW: preconditions hold for {what} -- acting needs {route}", data)

    async def sw_plan(self, app) -> Dict[str, Any]: return await self._switchover(app, "plan")
    async def sw_stop(self, app) -> Dict[str, Any]: return await self._switchover(app, "stop")
    async def sw_state(self, app) -> Dict[str, Any]: return await self._switchover(app, "state")
    async def sw_start(self, app) -> Dict[str, Any]: return await self._switchover(app, "start")
    async def sw_prove(self, app) -> Dict[str, Any]: return await self._switchover(app, "prove")
    async def sw_rollback(self, app) -> Dict[str, Any]: return await self._switchover(app, "rollback")
    async def sw_retire(self, app) -> Dict[str, Any]: return await self._switchover(app, "retire")

    async def review(self, app) -> Dict[str, Any]:
        """J273 R14, F3: verify a dome, a new one or any other. The rules are canon's table, the same canon.dome.build judges from, so this verb holds none of its own (DEC585).
        It adds what only this register can say: the dome's DOM record."""
        wanted = str(self._cfg(app, "dome") or "")
        trial = trial_dome(wanted, self.root)
        if trial == "":
            return Dome.fail(f"dom.review: {wanted} is under _tmp, and this ment's _tmp holds no one dome there")
        if trial:
            ment, address = self.root.name, f"{trial.parent.name.removeprefix('sol_')}/{trial.name.removeprefix('sol_')}"
            target = [f"--trial={trial}", "--registered=trial"]
        else:
            try:
                parsed = parse_fullpath(wanted, self.root)
            except ValueError as exc:
                return Dome.fail(f"dom.review: {exc}")
            ment, address = parsed["ment"], parsed["address"]
            entry = find_record(self.root, f"{ment}/{address}")
            state = str(entry["record"].get("state") or "") if entry else "unregistered"
            target = [f"--dome={ment}/{address}", f"--registered={state}"]
        sol = shutil.which("sol") or str(Path.home() / ".local" / "bin" / "sol")
        done = subprocess.run([sol, f"{self.root.name}/common/canon/canon.dome.review", *target, "--format=json"],
                              capture_output=True, text=True, timeout=900)
        found = re.search(r'\{\s*"success"', done.stdout or "")
        try:
            answer = json.JSONDecoder().raw_decode(done.stdout[found.start():])[0] if found else {}
        except ValueError:
            answer = {}
        if not answer:
            return Dome.fail(f"dom.review {ment}/{address}: canon gave no answer", {"verdict": "unread", "stderr": (done.stderr or "")[-300:]})
        return answer

    async def check(self, app) -> Dict[str, Any]:
        report = check_report(self.root, matrix_view(self.root), load_schema(self.root))
        criterion = str(self._cfg(app, "criterion") or "")
        scope = str(self._cfg(app, "scope") or "ment")
        if criterion:
            if criterion not in CRITERIA:
                return Dome.fail(f"dom.check: --criterion is one of {CRITERIA}, not {criterion!r}")
            c = report["criteria"][criterion]
            ok, msg = c["verdict"] == "green", f"dom.check {criterion}: {c['verdict']} -- {c['reading']}"
        elif scope == "solar":
            c = report["criteria"]["solar"]
            ok, msg = c["verdict"] == "green", f"dom.check solar: {c['verdict']} -- {c['reading']}; {report['kinds']}"
        elif scope == "ment":
            own = report["own_findings"]
            ok, msg = not own, f"dom.check {self.root.name}: {len(own)} finding(s) of hers"
        else:
            return Dome.fail(f"dom.check: --scope is ment or solar, not {scope!r}")
        if not report["domes_on_disk"]:
            return Dome.fail("dom.check is blind: it found no dome on the disk, which cannot be true", report)
        return (Dome.ok if ok else Dome.fail)(msg, report)

    async def records_conform(self, app) -> Dict[str, Any]:
        schema = load_schema(self.root)
        rows = read_records(self.root)
        bad = {e["file_id"]: validate_record(e["record"], schema) for e in rows if validate_record(e["record"], schema)}
        msg = f"records.conform: {len(rows)} record(s), {len(bad)} failing"
        return (Dome.ok if not bad else Dome.fail)(msg, {"count": len(rows), "failing": bad})


class SolDomes(Dome):
    """The dome register: one absolute DOM id per dome, and a state-bearing record at its home (J272, DEC580)."""

    dome_owner = "noument"
    DOMAIN = "mind.domes"
    SHAREABLE = True
    DOME_NAMESPACES = ("dom", "records")
    DOME_LINE = "The solar-wide dome register: one absolute DOM id per dome, with a record and a state at its home ment."
    DOME_OWNS = ["sol_mind/sol_domes/terra_data/records/"]
    DOME_USE_WHEN = [
        "naming a dome stably, across a rename or a move",
        "asking which domes exist in solar and in what state",
        "registering a dome this ment has created",
        "finding a dome's verbs, or composing and calling a phrase from a DOM id",
    ]
    DOME_FIRST_COMMANDS = [
        "sol noument/mind/domes/dom.list --scope=solar",
        "sol noument/mind/domes/dom.show --dome=work/notes",
        "sol noument/mind/domes/dom.check --scope=solar",
        "sol noument/mind/domes/dom.register --dome=noument/sol_domain/sol_<concept>",
    ]
    DOME_TRY_COMMANDS = ["sol noument/mind/domes/dom.schema"]
    DOME_DO_NOT = [
        "do not expect dom.create's oprun to build a dome with shared logic yet: it builds a domain dome today, and --run_mode=tmprun tries any (T10241 s016)",
        "do not register another ment's dome from your tree: it is hers to call in her own (POL030)",
        "do not hand-pick a DOM id or reuse one: dom.delete marks a record removed and the id stays spent (POL028)",
        "do not store in a record what the matrix or the disk can answer",
    ]

    def __init__(self, *a, **kw):
        super().__init__("domes", *a, **kw)
        self.handlers = SolDomesHandlers(self)

    def substrate_path(self) -> Path:
        return Path(os.path.abspath(__file__)).parents[1] / "terra_data" / "records"

    def register_scenarios(self, argx=None):
        super().register_scenarios(argx)
        h = self.handlers
        for name, params in (
            ("dom", {"help": "the DOM id, e.g. DOM042"}),
            ("dome", {"help": "dom.create: <dim>/<concept>; dom.show: [<ment>/]<dim>/<concept>"}),
            ("verb", {"help": "dom.phrase / dom.call: the registered verb (scenario) to bind. Not --scenario: the framework's -x owns it"}),
            ("complements", {"aliases": ["--props", "--objects"], "help": "dom.phrase / dom.call: the verb's complements, as one quoted string"}),
            ("phrase", {"help": "dom.phrase / dom.call: the whole phrase (ONT368): \"<ment>/<dim>/<dome>/<verb> --<prop>=<val> --<flag>\", quoted as one argument"}),
            ("scope", {"help": "dom.list / dom.check: ment (default) or solar"}),
            ("criterion", {"help": f"dom.check: one of {CRITERIA}"}),
            ("state", {"help": "dom.update: live, inert or retired; dom.list: filter"}),
            ("dimension", {"help": "dom.list: filter by dimension"}),
            ("kind", {"help": "dom.update: dissolution or rename, for a retired dome"}),
            ("successor", {"help": "dom.update: where a retired dome went"}),
            ("session", {"help": "dom.retire: the SE session the canonical act is attributed to; given, never inferred"}),
            ("address", {"help": "dom.update: the new <dim>/<concept> after canon moved or renamed the dome; the old one is kept in past_addresses"}),
            ("reason", {"help": "dom.update / dom.delete (required): why; dom.create: optional"}),
            ("purpose", {"help": "dom.create: one line saying what a new dome is for; the phrase's complement for a trial"}),
            ("from_unit", {"help": "dom.switchover.*: the delegator's launchd unit label"}),
            ("to_unit", {"help": "dom.switchover.plan / .start: the successor's launchd unit label; .prove: optional, its own pid (launchctl) is compared with the health's"}),
            ("port", {"help": "dom.switchover.plan / .prove: the service's TCP port"}),
            ("watch", {"help": "dom.switchover.stop: the delegator's watch (W###), stopped before her keep-alive"}),
            ("source", {"help": "dom.switchover.state: the delegator's _state/<product> directory, inside solar"}),
            ("exclude", {"help": "dom.switchover.state: credential file names, comma-separated; never opened"}),
            ("canary_port", {"help": "dom.switchover.prove: a dead port that must read offline (default 9)"}),
            ("successor_watch", {"help": "dom.switchover.retire: the successor's watch (W###) whose green receipts open the window"}),
            ("window_days", {"help": "dom.switchover.retire: the green window in days (default 7)"}),
            ("health_path", {"help": "dom.switchover.prove: the health path on --port (default /health; e.g. /api/v1/health)"}),
            ("conform_call", {"help": "dom.switchover.prove: a read-only sol call whose success proves conform is green"}),
            ("client_call", {"help": "dom.switchover.prove: a read-only sol call whose success proves a real client works"}),
        ):
            self.add_arg(name, {"type": "string", "default": "", "aliases": params.get("aliases", [f"--{name}"]) if "aliases" not in params else [f"--{name}", *params["aliases"]], "help": params["help"]})
        self.add_arg("all", {"type": "bool", "default": False, "help": "dom.create: register every dome whose home is this ment and has no record"})
        self.add_arg("retired", {"type": "bool", "default": False, "help": "dom.create: register the matrix's retired_domes, at the canon source only"})

        self.add_scenario("dom.schema", h.schema, "The DOM record's schema, its conditions per entanglement class, and each dimension's computed class", read_only=True)
        self.add_scenario("dom.list", h.list, "List DOM records (--scope=ment|solar [--state] [--dimension])", read_only=True)
        self.add_scenario("dom.show", h.show, "One DOM record with what the matrix and the disk derive (--dom=DOM### or --dome=[<ment>/]<dim>/<concept>)", read_only=True)
        self.add_scenario("dom.resolve", h.resolve, "A DOM id to its address (--dom=DOM###)", read_only=True)
        self.add_scenario("dom.verbs", h.verbs, "A dome's verbs (scenarios), asked of the dome itself (--dom or --dome)", read_only=True)
        self.add_scenario("dom.phrase", h.phrase, "Read or compose a phrase (ONT368): --phrase=\"<ment>/<dim>/<dome>/<verb> --<prop>=<val> --<flag>\", or --dom --verb [--complements]; checked against the dome's registered verbs and its props against the verb's flags (T10882); answers the phrase, its command line and its MCP args; runs nothing", read_only=True)
        self.add_scenario("dom.phrase.check", h.phrase_check, "T10882: check a phrase whole -- its verb is the dome's and each prop is a flag the verb accepts, read from the verb's own --help listing without running it (--phrase or --dom --verb [--complements]); fails on an unknown prop or an unread listing", read_only=True)
        self.add_scenario("dom.call", h.call, "Perform a phrase through the sol router, for a read-only verb only; any other verb is refused with its phrase (--dom --verb [--complements])", read_only=True)
        self.add_scenario("dom.register", h.register, "Register a dome that already exists: mint its absolute id and write its record, building nothing (--dome=<full path or belt, ONT360> | --all | --retired); previews without --yapply", run_mode_consent=True)
        self.add_scenario("dom.create", h.create, "Create a dome and register it (--dome=<full path or belt, ONT360> [--purpose=<one line>, default to_be_defined]): no mode previews the plan; --run_mode=tmprun builds it under _tmp and judges it, spending no id; --yapply builds it in place, judges it, and only then mints its id (DEC585). A domain dome is built whole; a shared-logic dome is built into the skeleton canon.matrix.dome.add declared and linked, so that act comes first (T10241 s016). A dome already there is registered, as dom.register does", run_mode_consent=True)
        self.add_scenario("dom.update", h.update, "Change a record of this ment: state, kind, successor or address (--dom --reason ...) --yapply", mutating=True)
        self.add_scenario("dom.retire", h.retire, "Retire a dome: canon writes its retirement row and the register follows, one act (--dom=DOM### --successor=<dim>/<concept> --reason=<authority>); a preview without --yapply", mutating=True, preview=True)
        # ONT405: the switchover, as sentences beside the cruds. Each acting one previews by default (T12913).
        self.add_scenario("dom.switchover.plan", h.sw_plan, "ONT405: the switchover's ordered steps as phrases, and the preconditions measured now (--dom --from_unit --to_unit --port); read-only", read_only=True)
        self.add_scenario("dom.switchover.stop", h.sw_stop, "ONT405: stop the delegator's watch, then her keep-alive, and measure the port silent (--dom --from_unit --watch [--port]); previews without --yapply", mutating=True, preview=True)
        self.add_scenario("dom.switchover.state", h.sw_state, "ONT405: copy her state while nothing writes it, sha256 per file, credential files excluded unopened, modes kept (--dom --source [--exclude]); previews the manifest without --yapply", mutating=True, preview=True)
        self.add_scenario("dom.switchover.start", h.sw_start, "ONT405: load the successor's unit; its health must name its own pid and code (--dom --to_unit); previews without --yapply", mutating=True, preview=True)
        self.add_scenario("dom.switchover.prove", h.sw_prove, "ONT405: measure the successor -- health names its pid, a canary on a dead port reads offline, conform is green, a real client works (--dom [--port --canary_port --conform_call --client_call]); proven only when every check was measured and passed; read-only", read_only=True)
        self.add_scenario("dom.switchover.rollback", h.sw_rollback, "ONT405: unload the successor and reload the delegator's units (--dom --from_unit); previews without --yapply", mutating=True, preview=True)
        self.add_scenario("dom.switchover.retire", h.sw_retire, "ONT405: the delegator retires her units with the successor's as successors, after a green window of watch receipts (--dom --from_unit --successor_watch [--window_days=7]); previews without --yapply", mutating=True, preview=True)
        self.add_scenario("dom.delete", h.delete, "Mark a record removed, once the dome is gone. The record stays and the id stays spent (--dom --reason) --yapply", mutating=True)
        self.add_scenario("dom.review", h.review, "Verify one dome, new or old, by canon's rule table, the same dom.create is built by (--dome=<full path or belt, ONT360>): data.verdict and each rule with its authority and why", read_only=True)
        self.add_scenario("dom.check", h.check, "Register, matrix and disk against each other; reads red on each disagreement (--scope=ment|solar [--criterion])", read_only=True)
        self.add_scenario("records.conform", h.records_conform, "Audit this ment's DOM records against the schema", read_only=True)

        self.add_scenario_alias("dom.read", "dom.show", "Synonym of dom.show")
        self.add_scenario_alias("dom.scenarios", "dom.verbs", "Synonym of dom.verbs: a scenario is a verb (ONT149)")
        self.add_scenario_alias("dom.scene", "dom.phrase", "Synonym of dom.phrase: a scene is a phrase (ONT149)")
        self.add_scenario_alias("dom.sentence", "dom.phrase", "Synonym of dom.phrase: a sentence is a phrase, a dom verb with its complements (the operator, 2026-11-08; ONT149, ONT368)")


if __name__ == "__main__":
    Dome.main()
