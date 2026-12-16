"""T12913 / ONT405: the switchover as seven dom sentences beside the dome cruds.

The register carries each sentence and never moves a service: the acting ones preview, and with --yapply they refuse
naming the owner route that is not built. Every check reads true only from a measurement that could have read false
(L173); a blind instrument reads unread, never silent and never proven.
"""
from __future__ import annotations

import asyncio
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parents[1]
REPO = next(p for p in HERE.parents if (p / "sol_atmos/sol_dome/terra_logic/pkg").is_dir())
sys.path[:0] = [str(REPO / "sol_atmos/sol_dome/terra_logic/pkg"), str(REPO)]
VERBS = ("plan", "stop", "state", "start", "prove", "rollback", "retire")


def _mod():
    spec = importlib.util.spec_from_file_location("domes_t12913", str(HERE / "do.py"))
    m = importlib.util.module_from_spec(spec)
    sys.modules["domes_t12913"] = m
    spec.loader.exec_module(m)
    return m


M = _mod()


def _handlers():
    first = next(p for p in sorted((REPO / "sol_mind/sol_domes/terra_data/records").glob("DOM*.yaml")))
    dom = first.name.split("-")[0].split("_")[0].split(".")[0]
    return M.SolDomesHandlers(SimpleNamespace(mentspace_root=str(REPO))), dom


def _run(h, step, **cfg):
    return asyncio.run(getattr(h, f"sw_{step}")(SimpleNamespace(config=SimpleNamespace(**cfg))))


def _with(pairs, fn):
    saved = {k: getattr(M, k) for k, _ in pairs}
    try:
        for k, v in pairs:
            setattr(M, k, v)
        return fn()
    finally:
        for k, v in saved.items():
            setattr(M, k, v)


def _checks(r):
    return {c["check"]: c["ok"] for c in r["data"]["checks"]}


def _tree(h, dom):
    rec = M.find_record(REPO, dom)["record"]
    return (REPO.parent / rec["home"] / f"sol_{rec['dimension']}" / f"sol_{rec['concept']}").resolve()


# ---- registration ------------------------------------------------------------------------------------------------
def test_the_seven_sentences_are_registered_beside_the_cruds():
    text = (HERE / "do.py").read_text(encoding="utf-8")
    for v in VERBS:
        assert re.search(rf'add_scenario\(\s*"dom\.switchover\.{v}"', text), v
    assert M.SWITCHOVER_ORDER == VERBS
    for v in ("stop", "state", "start", "rollback", "retire"):
        assert re.search(rf'"dom\.switchover\.{v}",[^\n]*mutating=True, preview=True', text), f"{v} previews by default"
    assert re.search(r'"dom\.switchover\.(plan|prove)",[^\n]*read_only=True', text)


def test_each_rule_names_the_props_it_needs():
    assert {"port", "from_unit"} <= set(M.SWITCHOVER_NEEDS["start"])                                  # D4, rule 1
    assert {"from_unit", "port"} <= set(M.SWITCHOVER_NEEDS["state"])              # D6, rule 4
    assert "to_unit" in M.SWITCHOVER_NEEDS["prove"] and "to_unit" in M.SWITCHOVER_NEEDS["rollback"]   # D1, minor


def test_a_sentence_missing_its_props_is_refused_by_name():
    h, dom = _handlers()
    r = _run(h, "stop", dom=dom)
    assert not r["success"] and "--from_unit" in r["message"] and "--watch" in r["message"]
    assert "--to_unit" in _run(h, "prove", dom=dom)["message"]


def test_yapply_refuses_where_the_owner_route_is_not_built_and_changes_nothing():
    h, dom = _handlers()
    unit = next((p.stem for p in (Path.home() / "Library" / "LaunchAgents").glob("*.plist")), None)
    if unit is None:
        return
    preview = _run(h, "rollback", dom=dom, from_unit=unit, to_unit=unit, yapply=False)
    acted = _run(h, "rollback", dom=dom, from_unit=unit, to_unit=unit, yapply=True)
    assert preview["success"] and "PREVIEW" in preview["message"]
    assert not acted["success"] and "not built" in acted["message"] and acted["data"]["applied"] is False


# ---- the port (defect 1 of the first battery) -------------------------------------------------------------------------
NETSTAT = """Active Internet connections (including servers)
Proto Recv-Q Send-Q  Local Address          Foreign Address        (state)          rxbytes      txbytes  rhiwat  shiwat          process:pid    state  options           gencnt    flags   flags1 usecnt rtncnt fltrs
tcp4       0      0  127.0.0.1.8093         *.*                    LISTEN                 0            0  131072  131072           python3.12:5000  00100 00000006 00000000057f2665 00000000 00000800      1      0 000000
tcp4       0      0  *.9000                 *.*                    LISTEN                 0            0  131072  131072           Cursor Helper (P:93196  00100 00000006 00000000057f2665 00000000 00000800      1      0 000000
tcp4       0      0  127.0.0.1.80930        *.*                    LISTEN                 0            0  131072  131072           x:1  00100 00000006 00000000057f2665 00000000 00000800      1      0 000000
"""


def test_netstat_names_another_accounts_listener_by_pid():
    assert M.netstat_listeners(8093, NETSTAT) == [5000]
    assert M.netstat_listeners(9000, NETSTAT) == [93196]
    assert M.netstat_listeners(8094, NETSTAT) == []


def test_a_listener_of_another_account_never_reads_silent():
    assert M.port_state(8093, netstat=[5000], connect=False)["state"] == "unread"
    assert M.port_state(8093, netstat=[5000], connect=True)["state"] == "listening"
    assert M.port_state(8093, netstat=None, connect=False)["state"] == "unread"
    assert M.port_state(8093, netstat=[], connect=False)["state"] == "silent"


def test_start_and_state_need_the_port_silent():                                 # D4 rule 1, D6 rule 4
    h, dom = _handlers()
    quiet = lambda port, **kw: {"state": "silent", "connect": False, "pids": [], "netstat": []}   # noqa: E731
    busy = lambda port, **kw: {"state": "listening", "connect": True, "pids": [], "netstat": None}   # noqa: E731
    blind = lambda port, **kw: {"state": "unread", "connect": False, "pids": [], "netstat": None}   # noqa: E731
    stopped = lambda label, roots=(): {"found": True, "unreadable": [], "frames": [{"frame": "launchctl system", "path": "", "pid": None}]}   # noqa: E731
    for fake, expect, ok in ((quiet, True, True), (busy, False, False), (blind, None, False)):
        r = _with([("port_state", fake), ("unit_frames", stopped), ("process_table", lambda: {})],
                  lambda: _run(h, "start", dom=dom, to_unit="u", from_unit="v", port="8093"))
        assert _checks(r)["port_state"] is expect, fake
        assert r["success"] is ok, (fake, r["message"])                           # a blind port is not a preview that holds


# ---- the unit (defect 3) --------------------------------------------------------------------------------------------
def test_a_domain_launchctl_cannot_read_is_unread_not_absent():                  # D3
    denied = subprocess.CompletedProcess([], 113, "", "Operation not permitted while printing gui/<uid-a>")
    absent = subprocess.CompletedProcess([], 113, "", "Could not find service \"x\" in domain for user gui: <uid-a>")
    real = subprocess.run

    def fake(denied_for):
        return lambda argv, **kw: (denied_for if argv[:2] == ["launchctl", "print"] else real(argv, **kw))

    u = _with([], lambda: (setattr(M.subprocess, "run", fake(denied)), M.unit_frames("no.such.unit.t12913"))[1])
    M.subprocess.run = real
    assert u["found"] is None and any(x.startswith("launchctl") for x in u["unreadable"])
    M.subprocess.run = fake(absent)
    try:
        u2 = M.unit_frames("no.such.unit.t12913")
    finally:
        M.subprocess.run = real
    assert not any(x.startswith("launchctl") for x in u2["unreadable"])           # "could not find service" is absence


def test_a_unit_kept_in_a_ments_state_is_found(tmp_path):                         # D3
    d = tmp_path / "sol" / "_state" / "prod" / "launchd"
    d.mkdir(parents=True)
    (d / "ai.x.unit-1.plist").write_text("<plist/>")
    u = M.unit_frames("ai.x.unit-1", [tmp_path / "sol"])
    assert u["found"] is True and any("_state" in f["frame"] for f in u["frames"])


def test_the_unit_search_reaches_the_system_frame_not_only_the_callers_home():
    daemons = sorted(Path("/Library/LaunchDaemons").glob("*.plist"))
    if not daemons:
        return
    u = M.unit_frames(daemons[0].stem)
    assert u["found"] is True and any(f["frame"] == "/Library/LaunchDaemons" for f in u["frames"])


def test_retire_does_not_refuse_a_delegator_unit_that_is_already_gone():          # minor T7
    h, dom = _handlers()
    gone = lambda label, roots=(): {"found": False, "unreadable": [], "frames": []}   # noqa: E731
    recs = lambda *a, **k: {"found": True, "runs": 1, "not_pass": 0, "all_pass": True, "span_days": 9.0, "window_met": True}   # noqa: E731
    r = _with([("unit_frames", gone), ("receipts_verdict", recs)], lambda: _run(h, "retire", dom=dom, from_unit="u", successor_watch="W1"))
    assert _checks(r)["from_unit_unit"] is True and r["success"]


# ---- the receipts (defect 5, rule 8) ----------------------------------------------------------------------------------
def _receipts(root, watch, n, start="2026-11-20", hours=0.25, result="pass", bad_at=None):
    from datetime import datetime, timedelta, timezone
    d = root / "m" / "sol_work" / "sol_flows" / "terra_data" / "records" / f"{watch}-x" / "runs"
    d.mkdir(parents=True, exist_ok=True)
    t0 = datetime.fromisoformat(start).replace(tzinfo=timezone.utc)
    for i in range(n):
        a = t0 + timedelta(hours=hours * i)
        (d / f"{watch}-{i:04d}.json").write_text(json.dumps({"started_at": a.isoformat(), "ended_at": (a + timedelta(seconds=2)).isoformat(),
                                                             "result": "fail" if i == bad_at else result}))


def test_the_window_needs_every_run_pass_and_the_span_to_cover_it(tmp_path):
    _receipts(tmp_path, "W9", 400, hours=0.25)                                    # ~4.2 days: solarient's W2013 case
    short = M.receipts_verdict(tmp_path, "W9", 7)
    assert short["all_pass"] and not short["window_met"] and 4.0 < short["span_days"] < 4.4
    assert M.receipts_verdict(tmp_path, "W9", 4)["window_met"] is True
    _receipts(tmp_path, "W8", 40, hours=6, bad_at=10)                              # 10 days, one failing run
    assert M.receipts_verdict(tmp_path, "W8", 7)["window_met"] is False
    assert M.receipts_verdict(tmp_path, "W404", 7)["found"] is False


# ---- state (defect 6, rule 4) -----------------------------------------------------------------------------------------
def test_the_manifest_hashes_lists_modes_and_symlinks_and_never_opens_a_credential(tmp_path):
    (tmp_path / "data.db").write_bytes(b"abc")
    (tmp_path / "api.token").write_bytes(b"s3cret")
    (tmp_path / "named.txt").write_bytes(b"x")
    (tmp_path / "sub").mkdir(mode=0o700)
    (tmp_path / "sub").chmod(0o700)
    (tmp_path / "link").symlink_to("data.db")
    m = M.state_manifest(tmp_path, ["named.txt"])
    assert [r["path"] for r in m["files"]] == ["data.db"]
    assert sorted(m["excluded"]) == ["api.token", "named.txt"]
    assert m["files"][0]["sha256"] == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    assert {"path": "sub", "mode": "0o700"} in m["dirs"]
    assert m["symlinks"] == [{"path": "link", "target": "data.db"}]


def test_state_refuses_while_the_delegators_unit_runs_and_builds_no_manifest(tmp_path):   # D6, E2
    h, dom = _handlers()
    src = tmp_path / "state"
    src.mkdir()
    (src / "f.db").write_bytes(b"x")
    running = lambda label, roots=(): {"found": True, "unreadable": [], "frames": [{"frame": "launchctl system", "path": "", "pid": 4242}]}   # noqa: E731
    quiet = lambda port, **kw: {"state": "silent", "connect": False, "pids": [], "netstat": []}   # noqa: E731
    boom = lambda *a, **k: (_ for _ in ()).throw(AssertionError("the manifest was built before the unit and port held"))   # noqa: E731
    solar_src = REPO / "_tmp" / "t12913_state_src"
    solar_src.mkdir(parents=True, exist_ok=True)
    (solar_src / "f.db").write_bytes(b"x")
    try:
        r = _with([("unit_frames", running), ("port_state", quiet), ("process_table", lambda: {}), ("state_manifest", boom)],
                  lambda: _run(h, "state", dom=dom, source=str(solar_src), from_unit="u", port="8093"))
    finally:
        (solar_src / "f.db").unlink(missing_ok=True)
        solar_src.rmdir()
    assert not r["success"] and _checks(r)["delegator_stopped"] is False and _checks(r)["manifest"] is None


def test_an_unreadable_launchctl_never_reads_the_unit_stopped():                  # E1
    blind = lambda label, roots=(): {"found": True, "unreadable": ["launchctl gui/<uid-a>"], "frames": [{"frame": "/s/_state", "path": "/nope/x.plist"}]}   # noqa: E731
    lv = _with([("unit_frames", blind)], lambda: M.unit_liveness("u", [], {1: {"ppid": 0, "user": "r", "command": "launchd"}}))
    assert lv["live"] is None                                                       # plist unread, launchctl blind: unknown


def test_the_units_process_is_found_by_its_plists_program_arguments(tmp_path):    # E3
    import plistlib
    plist = tmp_path / "ai.x.svc.plist"
    plist.write_bytes(plistlib.dumps({"Label": "ai.x.svc", "ProgramArguments": ["/usr/bin/python3", "/t/service.py", "run"]}))
    table = {3645: {"ppid": 1, "user": "acct", "command": "/usr/bin/python3 /t/service.py run"},
             9: {"ppid": 1, "user": "acct", "command": "/usr/bin/python3 /t/other.py run"}}
    assert M.unit_process_pids([str(plist)], table) == ([3645], True)
    assert M.unit_process_pids([str(tmp_path / "missing.plist")], table) == ([], False)     # unread is not "none"
    blind = lambda label, roots=(): {"found": True, "unreadable": ["launchctl gui/<uid-a>"], "frames": [{"frame": "/s/_state", "path": str(plist)}]}   # noqa: E731
    assert _with([("unit_frames", blind)], lambda: M.unit_liveness("u", [], table))["live"] is True
    assert _with([("unit_frames", blind)], lambda: M.unit_liveness("u", [], {9: table[9]}))["live"] is False


def test_silent_from_a_blind_netstat_needs_the_process_table_and_a_stopped_unit():   # E4
    tbl = {1: {"ppid": 0, "user": "r", "command": "launchd"}}
    assert M.port_state(8093, netstat=None, connect=False, table=tbl, unit_live=False)["state"] == "silent"
    assert M.port_state(8093, netstat=None, connect=False, table=tbl, unit_live=None)["state"] == "unread"
    assert M.port_state(8093, netstat=None, connect=False, table=tbl, unit_live=True)["state"] == "unread"
    assert M.port_state(8093, netstat=None, connect=False, table={}, unit_live=False)["state"] == "unread"   # no table: blind
    carried = {4920: {"ppid": 1, "user": "acct", "command": "python app.py --host 127.0.0.1 --port=8093"}}
    s = M.port_state(8093, netstat=None, connect=False, table=carried, unit_live=False)
    assert s["state"] == "unread" and s["pids"] == [4920]                           # a process carries the port
    assert M.port_carriers(8093, {1: {"ppid": 0, "command": "x --port 80930"}}) == []          # 80930 is not 8093
    assert M.port_state(8093, netstat=None, connect=True, table=tbl)["state"] == "listening"


# ---- prove (defects 1, 2, 7) ------------------------------------------------------------------------------------------
def _proc_table(user, command, pid=5000, unit_pid=595):
    return {unit_pid: {"ppid": 1, "user": "root", "command": "launchd job"}, pid: {"ppid": unit_pid, "user": user, "command": command}}


def _prove(h, dom, *, health_pid=5000, command=None, unit_pid=595, code_current=None, extra=None, **cfg):
    tree = _tree(h, dom)
    command = command if command is not None else f"python {tree}/terra_logic/service.py run"
    health = {"pid": health_pid, **({"code_current": code_current} if code_current is not None else {})}
    fakes = [("tcp_open", lambda port, timeout=1.0: port == 8093),
             ("port_state", lambda port, **kw: {"state": "listening", "connect": True, "pids": [], "netstat": None}),
             ("health_answer", lambda port, path="/health", timeout=3.0: {"reached": True, "status": 200, "json": health}),
             ("unit_frames", lambda label, roots=(): {"found": True, "unreadable": [], "frames": [{"frame": "launchctl system", "path": "", "pid": unit_pid}]}),
             ("process_table", lambda: _proc_table("acct", command, health_pid, unit_pid or 595))] + (extra or [])
    return _with(fakes, lambda: _run(h, "prove", dom=dom, port="8093", to_unit="x.unit", health_path="/api/v1/health", **cfg))


def test_the_genuine_successor_reads_every_measured_check_true():
    h, dom = _handlers()
    r = _prove(h, dom)
    c = _checks(r)
    assert c["health_names_pid"] is True and c["serves_recipient_tree"] is True and c["process_is_the_unit"] is True
    assert r["data"]["verdict"] == "partial"                                      # conform and client are not measured here


def test_a_service_served_from_another_ments_tree_fails_the_proof():             # D1: service served from another ment's tree
    h, dom = _handlers()
    r = _prove(h, dom, command="python /srv/solar/other/sol_domain/sol_example/terra_logic/service.py")
    assert _checks(r)["serves_recipient_tree"] is False and r["data"]["verdict"] == "failed"


def test_a_pid_outside_the_units_process_chain_fails_the_proof():
    h, dom = _handlers()
    table = {7000: {"ppid": 1, "user": "acct", "command": f"python {_tree(h, dom)}/x.py"}, 595: {"ppid": 1, "user": "root", "command": "job"}}
    r = _prove(h, dom, health_pid=7000, extra=[("process_table", lambda: table)])
    assert _checks(r)["process_is_the_unit"] is False and r["data"]["verdict"] == "failed"


def test_code_current_false_fails_and_a_pid_that_does_not_exist_is_unread():
    h, dom = _handlers()
    assert _checks(_prove(h, dom, code_current=False))["code_current"] is False
    r = _prove(h, dom, health_pid=999999, extra=[("process_table", lambda: {595: {"ppid": 1, "user": "root", "command": "job"}})])
    assert _checks(r)["health_names_pid"] is None and r["data"]["verdict"] != "proven"


def test_a_unit_with_no_readable_pid_leaves_the_proof_unread():
    h, dom = _handlers()
    r = _prove(h, dom, unit_pid=None)
    assert _checks(r)["process_is_the_unit"] is None and r["data"]["verdict"] != "proven"


def test_a_canary_that_answers_fails_the_proof():
    import socket
    s = socket.socket(); s.bind(("127.0.0.1", 0)); s.listen(1)
    try:
        h, dom = _handlers()
        r = _run(h, "prove", dom=dom, to_unit="no.such.unit.t12913", canary_port=str(s.getsockname()[1]))
        assert r["data"]["verdict"] == "failed" and _checks(r)["canary_offline"] is False
    finally:
        s.close()


def test_prove_runs_only_read_only_calls():                                       # D7
    ok, why = M.readonly_call_verdict("sol noument/mind/domes/dom.list --yapply")
    assert ok is False and "yapply" in why
    rows = {"data": {"scenarios": [{"name": "a.conform", "read_only": False}, {"name": "a.check", "read_only": True}]}}
    fake = lambda argv, timeout=90: (0, rows, "")   # noqa: E731
    assert _with([("_sol_json", fake)], lambda: M.readonly_call_verdict("sol m/d/dome/a.conform"))[0] is False   # declared acting
    assert _with([("_sol_json", fake)], lambda: M.readonly_call_verdict("sol m/d/dome/a.check"))[0] is True
    assert _with([("_sol_json", lambda argv, timeout=90: (1, {}, "x"))], lambda: M.readonly_call_verdict("sol m/d/dome/a.check"))[0] is None   # blind: not run


def test_the_health_path_is_a_prop():
    text = (HERE / "do.py").read_text(encoding="utf-8")
    assert '("health_path"' in text and "health_answer(port, hpath)" in text


def test_a_service_that_is_a_child_of_its_units_pid_is_named_by_it():
    assert M.descends_from(5000, [595], {5000: 700, 700: 595, 595: 1}) is True
    assert M.descends_from(5000, [595], {5000: 700, 700: 1}) is False
    assert M.descends_from(595, [595], {}) is True
    assert M.descends_from(5000, [], {5000: 1}) is False


def test_a_sentences_own_process_family_never_counts_as_a_carrier_of_its_port():   # F1
    import os
    me = os.getpid()
    table = {me: {"ppid": 700, "user": "s", "command": "python do.py dom.switchover.plan --port=8099"},
             700: {"ppid": 600, "user": "s", "command": "sol noument/mind/domes/dom.switchover.plan --port=8099"},
             600: {"ppid": 1, "user": "s", "command": "zsh -c sol noument/mind/domes/dom.switchover.plan --port=8099"},
             701: {"ppid": me, "user": "s", "command": "child --port=8099"},
             555: {"ppid": 1, "user": "acct", "command": "svc run --host 127.0.0.1 --port=8099"},
             556: {"ppid": 1, "user": "s", "command": "sol noument/mind/domes/dom.switchover.stop --port=8099"}}   # another caller's phrase
    assert M.port_carriers(8099, table) == [555]                                    # only the process outside the family
    assert M.port_carriers(8099, {k: v for k, v in table.items() if k != 555}) == []
    s = M.port_state(8099, netstat=None, connect=False, table={k: v for k, v in table.items() if k != 555}, unit_live=False)
    assert s["state"] == "silent"                                                   # a free port reads silent from inside its own call
    assert M.port_state(8099, netstat=None, connect=False, table=table, unit_live=False)["state"] == "unread"   # 555 carries it


def test_plan_and_stop_feed_the_delegators_liveness_into_the_port_check():
    h, dom = _handlers()
    stopped = lambda label, roots=(): {"found": True, "unreadable": [], "frames": [{"frame": "launchctl system", "path": "", "pid": None}]}   # noqa: E731
    seen = {}
    def fake(port, **kw):
        seen.update(kw)
        return {"state": "silent", "connect": False, "pids": [], "netstat": None}
    _with([("unit_frames", stopped), ("port_state", fake), ("process_table", lambda: {})],
          lambda: _run(h, "plan", dom=dom, from_unit="a", to_unit="b", port="8099"))
    assert seen.get("unit_live") is False


def test_the_unread_reason_says_whether_the_delegator_is_running_or_unknown():
    tbl = {1: {"ppid": 0, "user": "r", "command": "launchd"}}
    assert "running" in M.port_state(8099, netstat=None, connect=False, table=tbl, unit_live=True)["why"]
    assert "not known" in M.port_state(8099, netstat=None, connect=False, table=tbl, unit_live=None)["why"]
