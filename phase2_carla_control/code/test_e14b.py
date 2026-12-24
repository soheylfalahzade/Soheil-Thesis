"""Offline tests (no CARLA) for E14b: runner v12 patch, level choice, gate aborts, fake end-to-end run of pipeline_e14b."""
import importlib.util, json, os, random, shutil, sys, tempfile, types
from unittest import mock
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
FILES = ("pipeline_e14.py", "pipeline_e14b.py", "carla_runner_v12.py", "e13_core.py")
def spec_json(d): json.dump({"phases": {"0": ["A0", "A2"], "1": ["A1", "A3"]}}, open(os.path.join(d, "junction_spec_town05_idx14.json"), "w"))
def load_in(d):
    for m in ("pipeline_e14", "pipeline_e14b"): sys.modules.pop(m, None)
    sys.path.insert(0, d); import pipeline_e14b as E
    E.B.preflight = lambda: None; return E
def unload(d):
    sys.path.remove(d)
    for m in ("pipeline_e14", "pipeline_e14b"): sys.modules.pop(m, None)
def fake_factory(straight_turn=0.0, lock_all=False):
    def fake(policy, env, flags, seed):
        rng = random.Random(hash((policy, json.dumps(flags), seed)) & 0xffffff); infl = float(flags[flags.index("--inflow") + 1]); so = "--straight-only" in flags; load = infl / 1.6
        k = {"act_sb": 1.0, "va_g": 0.9, "v4": 1.1, "webster": 1.4, "va": 0.9}.get(policy, 1.0); D = (1 + 40 * load ** 3) * k * (1 + rng.uniform(-.05, .05))
        lock = lock_all or ((not so) and load > 0.5 and rng.random() < 0.6); und = load > 0.7
        turn = straight_turn if so else 0.3; n = 40
        mv = dict(straight=int(n * (1 - turn)), turn_pos=int(n * turn / 2), turn_neg=int(n * turn / 2), unk=3)
        srv = min(infl * 14.0, 20.0) * (1 + rng.uniform(-.03, .03))
        return dict(policy=policy, seed=seed, norm_stopped_s_per_veh=D * 0.8, max_wait_s=10 + D, delay_ng_mean=D * 1.1, delay_ns_mean=D, stopped_p95_ns=D * 3, stopped_p95_ng=D * 3, stuck_n=1, n_ng=n, ghost_n=5, n_left=3 if und else 0, box_jam_s=40.0 if lock else 0.0, switches_per_h=90.0, moves=mv,
                    arr_served_main=int(srv * 3.5), arr_served_rate_main_per_min=srv, arr_served_by_app={a: int(srv * 3.5 / 3) for a in ("A0", "A1", "A3")}, jam_snapshot={"boxveh": [("A0", 2.0, 0.0)]} if lock else None)
    return fake
def t_patch_properties():
    s11 = open(os.path.join(HERE, "carla_runner_v11.py"), encoding="utf-8").read(); s12 = open(os.path.join(HERE, "carla_runner_v12.py"), encoding="utf-8").read()
    import difflib
    assert not [l for l in difflib.unified_diff(s11.splitlines(), s12.splitlines(), lineterm="", n=0) if l.startswith("-") and not l.startswith("---")]
    for k in ("delay_ng_mean", "delay_ns_mean", "stuck_n", "gstuck", "stopped_p95_ng", "ghost_n", "arr_served_by_app", "arr_served_rate_main_per_min", "e14_ng_ids"): assert k in s12, k
    import ast; ast.parse(s12)
def mk(D, lock=0.0, und=0.0, infl=0.5, turn=0.0):
    return dict(params=dict(inflow=infl, n_traffic=36), n=4, D=D, p95=D * 3, stuck=0.0, lock=lock, und=und, turn_share=turn, classified=40, served=infl * 14, by_app={})
def t_choose_levels():
    d = tempfile.mkdtemp()
    try:
        for f in FILES: shutil.copy(os.path.join(HERE, f), d)
        spec_json(d); os.chdir(d); E = load_in(d)
        L = [("S1", .2, 1.0, 0, 0), ("S2", .3, 1.6, 0, 0), ("S3", .4, 2.5, 0, 0), ("S4", .5, 3.2, 0, 0), ("S5", .7, 4.4, 0, 0), ("S6", .9, 8.0, 0, 0), ("S7", 1.2, 18.0, 0, 1.0), ("S8", 1.6, 41.0, 0.25, 1.0)]
        st = {n: mk(D, lk, und, infl) for n, infl, D, lk, und in L}; ok, lv, fl, m = E.choose_levels(st)
        assert ok and lv == dict(light="S4", busy="S6", sat="S7") and fl == [], (lv, fl, m)
        real = dict(S1=(.2, 3.12, 0, 0), S2=(.3, 3.48, 0, 0), S3=(.4, 3.35, 0, 0), S4=(.5, 4.86, 0, .25), S5=(.7, 11.75, 0, .5), S6=(.9, 21.62, .75, 1.0), S7=(1.2, 38.81, .75, 1.0), S8=(1.6, 55.2, 1.0, 1.0))   # the real E14b calibration (act_sb, straight-only)
        ok, lv, fl, m = E.choose_levels({k: mk(D, lk, und, infl) for k, (infl, D, lk, und) in real.items()}); assert ok and lv == dict(light="S3", busy="S5", sat="S6") and fl == ["sat_locky"], (lv, fl, m)
        st2 = dict(st); st2["S3"] = mk(2.5, turn=0.4, infl=.4); ok, lv, fl, m = E.choose_levels(st2); assert not ok and "straight-only" in m[0]
        st3 = {n: mk(D, 0.5 if infl >= 0.4 else 0.0, und, infl) for n, infl, D, lk, und in L}; ok, lv, fl, m = E.choose_levels(st3); assert not ok and "lock persists" in m[0]
        st4 = {n: mk(D, 0, 0, infl) for n, infl, D, lk, und in L}; ok, lv, fl, m = E.choose_levels(st4); assert ok and "sat_weak" not in fl and lv["sat"] == "S8", (lv, fl)   # D>=30 at S8
        st5 = {n: mk(min(D, 5.0), 0, 0, infl) for n, infl, D, lk, und in L}; ok, lv, fl, m = E.choose_levels(st5); assert ok and "sat_weak" in fl and "busy_fallback" in fl and lv["sat"] == "S8", (lv, fl)
        st6 = {n: mk(9.0, 0, 0, infl) for n, infl, D, lk, und in L}; ok, lv, fl, m = E.choose_levels(st6); assert ok and "light_fallback" in fl and len({lv[x] for x in lv}) == 3
        assert not E.choose_levels({k: v for k, v in list(st.items())[:2]})[0]
        unload(d)
    finally: os.chdir(HERE)
def run_pipeline(kind):
    d = tempfile.mkdtemp(); cwd = os.getcwd()
    try:
        for f in FILES: shutil.copy(os.path.join(HERE, f), d)
        spec_json(d); os.chdir(d); E = load_in(d)
        E.B.FAKE = fake_factory(**kind); sys.argv = ["pipeline_e14b.py", "--seeds", "4"]; return d, E
    except Exception:
        os.chdir(cwd); raise
def t_pipeline_fake():
    cwd = os.getcwd(); d, E = run_pipeline({})
    try:
        E.main()
        assert os.path.exists("pipeline_e14b/done.txt") and os.path.exists("calibration_e14b.json") and os.path.exists("protocol_e14b.json")
        gate = open("pipeline_e14b/gate.txt").read(); assert "GATE: PASS" in gate and '"light": "S4"' in gate and '"busy": "S6"' in gate and '"sat": "S7"' in gate, gate
        rep = open("REPORT_E14B.md").read()
        assert "FINAL: decision rule applies" in rep and "va_g - webster" in rep and "Holm p" in rep and "Robustness: turning mix vs straight-only" in rep and "vs turning mix lock runs" in rep, rep[-2500:]
        P = json.load(open("protocol_e14b.json")); assert set(P["levels"]) == {"light", "busy", "sat"} and P["webster"]["sat"]["g0"] >= 6.684
        runs = sum(len(fs) for _, _, fs in os.walk("e14b_runs") if fs); assert runs == 32 + 4 * 3 * 4 + 2 * 4 + 0, runs      # calibration 8x4 + main 48 + turnmix 8
        before = open("REPORT_E14B.md").read(); E.B.STATE.update(n=0, fails=0, ran=0, done=0); E.main(); assert open("REPORT_E14B.md").read() == before
        open("protocol_e14b.json", "a").write(" ")
        try: E.main(); assert False
        except SystemExit as e: assert "differs" in str(e)
    finally:
        os.chdir(cwd); unload(d); shutil.rmtree(d, ignore_errors=True)
def t_pipeline_abort_straight_invalid():
    cwd = os.getcwd(); d, E = run_pipeline(dict(straight_turn=0.5))
    try:
        try: E.main(); assert False
        except SystemExit as e: assert "gate failed" in str(e)
        assert os.path.exists("pipeline_e14b/ABORTED.txt") and not os.path.exists("protocol_e14b.json") and "straight-only did not hold" in open("pipeline_e14b/gate.txt").read()
    finally:
        os.chdir(cwd); unload(d); shutil.rmtree(d, ignore_errors=True)
def t_pipeline_abort_lock_everywhere():
    cwd = os.getcwd(); d, E = run_pipeline(dict(lock_all=True))
    try:
        try: E.main(); assert False
        except SystemExit as e: assert "gate failed" in str(e)
        assert "lock persists" in open("pipeline_e14b/gate.txt").read() and not os.path.exists("protocol_e14b.json")
    finally:
        os.chdir(cwd); unload(d); shutil.rmtree(d, ignore_errors=True)
def t_restart_every_4_runs():
    d = tempfile.mkdtemp(); cwd = os.getcwd()
    try:
        for f in FILES: shutil.copy(os.path.join(HERE, f), d)
        spec_json(d); os.chdir(d); E = load_in(d); B = E.B; B.FAKE = None; B.STATE.update(n=4, fails=0, ran=0, done=0, total=1); popen = []; runs = []
        def fake_run(cmd, *a, **k):
            if isinstance(cmd, list) and "--out" in cmd:
                out = cmd[cmd.index("--out") + 1]; open(out, "w").write(json.dumps(dict(norm_stopped_s_per_veh=1.0, max_wait_s=1.0)) + "\n"); runs.append(1)
            return types.SimpleNamespace(returncode=0, stdout="", stderr="")
        with mock.patch("subprocess.run", fake_run), mock.patch("subprocess.Popen", lambda *a, **k: popen.append(a)), mock.patch("time.sleep", lambda s: None), mock.patch.object(E, "_ok0", lambda: True):
            r = B.run_cell("t", "act_sb", {}, ["--inflow", "0.3", "--n-traffic", "20"], 1, "x")
            assert r is not None and len(popen) == 1 and len(runs) == 1 and B.STATE["n"] == 1, (r, popen, runs, B.STATE)   # n>=4 -> one CARLA restart that returns, counter reset, run done
            for i in range(2, 5): B.run_cell("t", "act_sb", {}, ["--inflow", "0.3", "--n-traffic", "20"], i, "x")
            assert len(popen) == 1 and B.STATE["n"] == 4
            B.run_cell("t", "act_sb", {}, ["--inflow", "0.3", "--n-traffic", "20"], 5, "x"); assert len(popen) == 2 and B.STATE["n"] == 1
        unload(d)
    finally:
        os.chdir(cwd); shutil.rmtree(d, ignore_errors=True)
def t_single_instance_guard():
    import ctypes
    d = tempfile.mkdtemp(); cwd = os.getcwd()
    try:
        for f in FILES: shutil.copy(os.path.join(HERE, f), d)
        spec_json(d); os.chdir(d); E = load_in(d); B = E.B; B.single_instance()    # no-op off Windows
        state = {"n": 0, "err": 0}
        class K:
            def __init__(self, *a, **k): self.CreateMutexW = types.SimpleNamespace(restype=None); self.CreateMutexW = self._cm
            def _cm(self, *a): state["n"] += 1; state["err"] = 183 if state["n"] > 1 else 0; return 1234
        K._cm.restype = None
        with mock.patch.object(ctypes, "WinDLL", create=True, new=lambda *a, **k: types.SimpleNamespace(CreateMutexW=types.SimpleNamespace(restype=None))), mock.patch.object(ctypes, "get_last_error", create=True, new=lambda: state["err"]):
            fake_k = types.SimpleNamespace(CreateMutexW=None)
            def cm(*a): state["n"] += 1; state["err"] = 183 if state["n"] > 1 else 0; return 1234
            cm.restype = None; fake_k.CreateMutexW = cm
            with mock.patch.object(ctypes, "WinDLL", create=True, new=lambda *a, **k: fake_k):
                B.single_instance(platform_nt=True)                  # first instance gets the mutex
                try: B.single_instance(platform_nt=True); assert False
                except SystemExit as e: assert "single-instance" in str(e)
        unload(d)
    finally:
        os.chdir(cwd); shutil.rmtree(d, ignore_errors=True)
if __name__ == "__main__":
    ts = [(k, v) for k, v in sorted(globals().items()) if k.startswith("t_") and callable(v)]
    for k, v in ts: v(); print("ok", k)
    print("ALL %d TESTS PASSED" % len(ts))
