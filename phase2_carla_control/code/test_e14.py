"""Offline tests (no CARLA) for E14: runner v11 policies and patch properties, calibration gate, Webster plan, statistics, and a full fake-run of the pipeline (calibration -> freeze -> main -> lock diagnosis -> report)."""
import importlib.util, json, os, random, shutil, sys, tempfile, types
from dataclasses import dataclass
from types import SimpleNamespace as NS
from unittest import mock
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
sys.modules.setdefault("carla", mock.MagicMock())
for m in ("carla_adapter", "junction_controller", "perception_noise"):
    try: __import__(m)
    except Exception: sys.modules[m] = mock.MagicMock()
try:
    import junction_model
except Exception:
    jm = types.ModuleType("junction_model"); jm.EMERGENCY_CLASSES = ("ambulance",)
    @dataclass
    class Decision:
        t: float; phase: int; yellow: bool; mode: str; reason: str; a: dict; b: tuple; c: tuple
    jm.Decision = Decision; sys.modules["junction_model"] = jm
def load(name, path=None):
    spec = importlib.util.spec_from_file_location(name, path or os.path.join(HERE, name + ".py")); m = importlib.util.module_from_spec(spec); sys.modules[name] = m; spec.loader.exec_module(m); return m
V11 = load("carla_runner_v11"); V10 = load("carla_runner_v10"); P = load("pipeline_e14")
PH = {0: ("A0", "A2"), 1: ("A1", "A3")}; PO = {a: p for p, apps in PH.items() for a in apps}
class Ap:
    def __init__(self, q, w=0.0): self.queue, self.wait_s = q, w
def obs(t, w=None):
    w = w or {}; return NS(t=t, approaches={a: Ap(0, w.get(a, 0.0)) for a in ("A0", "A1", "A2", "A3")}, emergencies=[])
def run(p, arrs, waits=None):
    out = []
    for i, arr in enumerate(arrs):
        p.arr = arr; d = p.step(obs(float(i), (waits or {}).get(i)), 1.0); out.append((d.phase, bool(d.yellow)))
    return out
def first_switch(seq):
    for i, (ph, y) in enumerate(seq):
        if y: return i
    return None
KW = dict(min_green=6.684, max_green=72.28, emergency=False)

def t_patch_properties():
    s11 = open(os.path.join(HERE, "carla_runner_v11.py"), encoding="utf-8").read(); s10 = open(os.path.join(HERE, "carla_runner_v10.py"), encoding="utf-8").read()
    import difflib
    rem = [l for l in difflib.unified_diff(s10.splitlines(), s11.splitlines(), lineterm="", n=0) if l.startswith("-") and not l.startswith("---")]
    assert not rem
    for k in ("--drain", "--straight-only", "n_ctl += int(args.drain / ctl_dt)", "next_spawn = 1e18", "ActuatedSB", "ActuatedVAG", "WebsterFixed", "arr_rate_main_per_min", "jam_snapshot[\"boxveh\"]"):
        assert k in s11, k
    assert V11.make_policy.__code__.co_names  # imports fine
    for n in ("mp_arr", "va", "mpc"): assert n in s11
def t_factory_classes():
    spec = {"phases": {"0": ["A0", "A2"], "1": ["A1", "A3"]}}
    os.environ["E14_CFG"] = json.dumps(dict(KW, gap=3.0, zone=9.0)); assert type(V11.make_policy("act_sb", spec, None)).__name__ == "ActuatedSB"
    os.environ["E14_CFG"] = json.dumps(dict(KW, passage=3.0, det_range=50.0, dz_protect=True, opp_eta=10.0, wait_guard=40.0)); assert type(V11.make_policy("va_g", spec, None)).__name__ == "ActuatedVAG"
    os.environ["E14_CFG"] = json.dumps(dict(g0=20.0, g1=15.0)); assert type(V11.make_policy("webster", spec, None)).__name__ == "WebsterFixed"
    os.environ["E13_CFG"] = json.dumps(dict(KW, passage=3.0, det_range=50.0, dz_protect=True, opp_eta=10.0)); assert type(V11.make_policy("va", spec, None)).__name__ == "ActuatedVA"
def t_act_sb():
    p = V11.ActuatedSB(PH, PO, gap=3.0, zone=9.0, **KW)
    # phase 0 green, other phase has a vehicle at the stop bar; phase 0 has nothing -> switch after min green (gap satisfied)
    seq = run(p, [{"A1": [(2.0, 0.0)]}] * 12); fs = first_switch(seq); assert fs is not None and fs + 1 >= 6.684, fs
    # extension: a vehicle in the stop-bar zone of the green phase every second keeps the green until max-out
    p = V11.ActuatedSB(PH, PO, gap=3.0, zone=9.0, **KW); seq = run(p, [{"A1": [(2.0, 0.0)], "A0": [(5.0, 4.0)]}] * 90); fs = first_switch(seq); assert 72 <= fs <= 73, fs
    # call only beyond the zone (advance region) is NOT seen: no switch
    p = V11.ActuatedSB(PH, PO, gap=3.0, zone=9.0, **KW); assert first_switch(run(p, [{"A1": [(30.0, 3.0)]}] * 40)) is None
    # no call at all: rests in green
    p = V11.ActuatedSB(PH, PO, gap=3.0, zone=9.0, **KW); assert first_switch(run(p, [{}] * 100)) is None
    # gap-out needs `gap` seconds without occupancy
    p = V11.ActuatedSB(PH, PO, gap=3.0, zone=9.0, **KW); arrs = [{"A1": [(2.0, 0.0)], "A0": [(5.0, 4.0)]}] * 10 + [{"A1": [(2.0, 0.0)]}] * 6; fs = first_switch(run(p, arrs)); assert 12 <= fs <= 13, fs
def t_va_g():
    rnd = random.Random(3)
    def rarr(): return {a: [(rnd.uniform(1, 60), rnd.choice([0.0, 0.0, 3.0, 6.0])) for _ in range(rnd.randint(0, 5))] for a in ("A0", "A1", "A2", "A3")}
    arrs = [rarr() for _ in range(300)]
    a = V11.ActuatedVAG(PH, PO, wait_guard=40.0, passage=3.0, det_range=50.0, dz_protect=True, opp_eta=10.0, **KW); b = V10.ActuatedVA(PH, PO, passage=3.0, det_range=50.0, dz_protect=True, opp_eta=10.0, **KW)
    assert run(a, arrs) == run(b, arrs)     # guard never fires when waits are small: identical to va
    a = V11.ActuatedVAG(PH, PO, wait_guard=40.0, passage=3.0, det_range=50.0, dz_protect=True, opp_eta=10.0, **KW)
    busy = {"A0": [(5.0, 4.0)], "A2": [(8.0, 4.0)]}
    waits = {i: {"A1": 45.0} for i in range(100)}
    seq = run(a, [busy] * 100, waits); fs = first_switch(seq); assert fs is not None and 6 <= fs <= 7, fs    # guard fires right after min green
    a = V11.ActuatedVAG(PH, PO, wait_guard=40.0, passage=3.0, det_range=50.0, dz_protect=True, opp_eta=10.0, **KW)
    b = V10.ActuatedVA(PH, PO, passage=3.0, det_range=50.0, dz_protect=True, opp_eta=10.0, **KW)
    assert first_switch(run(b, [busy] * 100)) != fs       # the plain va would hold longer
def t_webster_fixed():
    p = V11.WebsterFixed(g0=10.0, g1=8.0); seq = run(p, [{}] * 60); sw = [i for i in range(1, len(seq)) if seq[i][1] and not seq[i - 1][1]]
    assert sw[0] == 9 and seq[sw[0] + 3] == (1, False), (sw, seq[:16])
    assert 9 + 3 + 8 - 1 <= sw[1] <= 9 + 3 + 8 + 1, sw
def t_webster_plan():
    w = P.webster_plan({"A0": 0.3, "A1": 0.15, "A2": 0.08, "A3": 0.04}, {0: ("A0", "A2"), 1: ("A1", "A3")})
    y0, y1 = 0.3 / (1 / 1.5), 0.15 / (1 / 1.5); Y = y0 + y1; C0 = (1.5 * 10 + 5) / (1 - Y)
    assert abs(w["C0"] - C0) < 1e-9 and abs(w["g0"] - round((C0 - 10) * y0 / Y, 1)) < 0.11 and w["g0"] > w["g1"] >= 6.684
    w = P.webster_plan({"A0": 0.7, "A1": 0.7, "A2": 0, "A3": 0}, {0: ("A0", "A2"), 1: ("A1", "A3")}); assert w["C0"] <= 100.0 and w["g0"] == w["g1"]
    w = P.webster_plan({}, {0: ("A0", "A2"), 1: ("A1", "A3")}); assert w["C0"] == 30.0 and w["g0"] == w["g1"] == 10.0
def t_gate():
    r = lambda rho: dict(rho=rho, arr_rate=rho * 10, params=dict(inflow=1, n_traffic=1, any_spawn=False), arr_by_app={})
    good = {"L1": r(0.2), "L2": r(0.45), "L3": r(0.52), "L4": r(0.78), "L5": r(0.95), "L6": r(1.2)}
    ok, ch, msgs = P.gate_eval(10.0, 20.0, good); assert ok and ch["r50"]["rung"] == "L3" and ch["r80"]["rung"] == "L4" and ch["r100"]["rung"] == "L5", (msgs, ch)
    ok, ch, msgs = P.gate_eval(10.0, 20.0, {"L1": r(0.2), "L2": r(0.5), "L3": r(0.8), "L4": r(0.7)}); assert not ok and any("r100" in m for m in msgs)
    ok, ch, msgs = P.gate_eval(10.0, 10.5, good); assert not ok and any("oversaturate" in m for m in msgs)
    ok, ch, msgs = P.gate_eval(10.0, 20.0, {"L1": r(0.2), "L2": r(0.95), "L3": r(1.0)}); assert not ok          # no rung near 0.5 / 0.8
    assert not P.gate_eval(0.0, 5.0, good)[0]
def t_stats():
    assert P.holm([0.01, 0.04, 0.03]) == [0.03, 0.06, 0.06]
    assert P.signflip_p([-1.0] * 12) < 0.001 and P.signflip_p([1.0] * 12) > 0.99 and 0.2 < P.signflip_p([-1, 1, -1, 1, 0.5, -0.5, 1, -1.0]) < 0.8
    assert P.pct([1, 2, 3, 4], 0.75) == 3.25
def fake(policy, env, flags, seed):
    rng = random.Random(hash((policy, json.dumps(flags), seed)) & 0xffffff); inflow = float(flags[flags.index("--inflow") + 1]); sat = inflow >= 2.9
    arr = min(inflow * 11.0, 40.0) * (1 + rng.uniform(-.05, .05)); cap = 14.0
    cross = min(arr, cap) * (1 + rng.uniform(-.03, .03)); base = {"va": 4.0, "va_g": 3.9, "v4": 4.6, "ref": 5.2, "mpc": 4.2, "webster": 5.0}.get(policy, 4.5) * (0.5 + arr / cap)
    turn = 0 if "--straight-only" in flags else 0.3; n = 40; ls = rng.random() < 0.08
    mv = dict(straight=int(n * (1 - turn)), turn_pos=int(n * turn / 2), turn_neg=int(n * turn / 2), unk=2)
    return dict(policy=policy, seed=seed, norm_stopped_s_per_veh=base + rng.gauss(0, .5) + (8 if ls else 0), max_wait_s=10 + rng.random() * 10, norm_stopped_veh_mean=base / 3, norm_crossed_per_min=cross, crossed_main=int(cross * 3.5), crossed_main_per_min=cross,
                arr_main=int(arr * 3.5), arr_rate_main_per_min=arr, arr_by_app={a: int(arr * 3.5 / 4) for a in ("A0", "A1", "A2", "A3")}, stopped_p95=base * 2, n_left=0 if not sat else 3, n_unfinished=0, drain_used_s=20.0, box_jam_s=30.0 if ls else 0.0, switches_per_h=100.0, moves=mv,
                jam_snapshot={"boxveh": [("A0", 60.0, 0.0), ("A1", 3.0, 0.0), ("A2", 2.0, 0.0)]} if ls else None, norm_n_veh=n)
def t_pipeline_fake():
    d = tempfile.mkdtemp(); cwd = os.getcwd()
    try:
        shutil.copy(os.path.join(HERE, "pipeline_e14.py"), d)
        for f in ("carla_runner_v11.py", "e13_core.py"): shutil.copy(os.path.join(HERE, f), d)
        json.dump({"phases": {"0": ["A0", "A2"], "1": ["A1", "A3"]}}, open(os.path.join(d, "junction_spec_town05_idx14.json"), "w"))
        os.chdir(d); Q = load("pipeline_e14_t", os.path.join(d, "pipeline_e14.py")); Q.FAKE = fake; Q.preflight = lambda: None
        sys.argv = ["pipeline_e14.py", "--seeds", "6"]; Q.main()
        assert os.path.exists("pipeline_e14/done.txt") and os.path.exists("calibration_e14.json") and os.path.exists("protocol_e14.json") and os.path.exists("REPORT_E14.md")
        gate = open("pipeline_e14/gate.txt").read(); assert "GATE: PASS" in gate, gate
        rep = open("REPORT_E14.md").read(); assert "va_g - act_sb" in rep and "Holm p" in rep and "Lock diagnosis" in rep, rep[:3000]
        n_runs = sum(len(fs) for _, _, fs in os.walk("e14_runs") if fs); assert n_runs > 100, n_runs
        P0 = json.load(open("protocol_e14.json")); assert P0["straight_ok"] and set(P0["levels"]) == {"r50", "r80", "r100"}
        before = open("REPORT_E14.md").read(); Q.STATE.update(n=0, fails=0, ran=0, done=0); Q.main(); assert open("REPORT_E14.md").read() == before   # resume = same result, no re-run
        open("protocol_e14.json", "a").write(" ")
        try: Q.main(); assert False
        except SystemExit as e: assert "differs" in str(e)
    finally:
        os.chdir(cwd); shutil.rmtree(d, ignore_errors=True)
def t_pipeline_refinement():
    d = tempfile.mkdtemp(); cwd = os.getcwd()
    try:
        shutil.copy(os.path.join(HERE, "pipeline_e14.py"), d); shutil.copy(os.path.join(HERE, "carla_runner_v11.py"), d); json.dump({"phases": {"0": ["A0", "A2"], "1": ["A1", "A3"]}}, open(os.path.join(d, "junction_spec_town05_idx14.json"), "w"))
        os.chdir(d); Q = load("pipeline_e14_r", os.path.join(d, "pipeline_e14.py")); Q.preflight = lambda: None; Q.FAKE = fake
        Q.LADDER = [("L1", 0.2, 16, False), ("L2", 1.3, 64, False), ("L3", 2.2, 80, True)]; sys.argv = ["pipeline_e14.py", "--seeds", "2"]; Q.main()
        gate = open("pipeline_e14/gate.txt").read(); assert "GATE: PASS" in gate and "Rr50_1" in gate, gate
    finally:
        os.chdir(cwd); shutil.rmtree(d, ignore_errors=True)
def t_pipeline_gate_fail_aborts():
    d = tempfile.mkdtemp(); cwd = os.getcwd()
    try:
        shutil.copy(os.path.join(HERE, "pipeline_e14.py"), d); json.dump({"phases": {"0": ["A0", "A2"], "1": ["A1", "A3"]}}, open(os.path.join(d, "junction_spec_town05_idx14.json"), "w"))
        os.chdir(d); Q = load("pipeline_e14_g", os.path.join(d, "pipeline_e14.py")); Q.preflight = lambda: None
        def low(policy, env, flags, seed):
            r = fake(policy, env, flags, seed)
            if float(flags[flags.index("--inflow") + 1]) < 2.9: r["arr_rate_main_per_min"] = min(r["arr_rate_main_per_min"], 8.0)   # spawn-limited: never above ~0.6 C
            return r
        Q.FAKE = low; sys.argv = ["pipeline_e14.py", "--seeds", "2"]
        try: Q.main(); assert False
        except SystemExit as e: assert "gate failed" in str(e)
        assert os.path.exists("pipeline_e14/ABORTED.txt") and not os.path.exists("protocol_e14.json")
    finally:
        os.chdir(cwd); shutil.rmtree(d, ignore_errors=True)
if __name__ == "__main__":
    ts = [(k, v) for k, v in sorted(globals().items()) if k.startswith("t_") and callable(v)]
    for k, v in ts: v(); print("ok", k)
    print("ALL %d TESTS PASSED" % len(ts))
