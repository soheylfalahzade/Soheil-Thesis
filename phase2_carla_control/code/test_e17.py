"""Offline tests for E17: _cam_lists (runner v15) and the three-stage pipeline with a fake runner (needs test_e14b.py, test_e16.py helpers)."""
import json, math, os, random, shutil, sys, tempfile, types
from types import SimpleNamespace as NS
from unittest import mock
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import test_e14b as T
def load_v15():
    import importlib.util
    sys.modules.setdefault("carla", mock.MagicMock())
    for m in ("carla_adapter", "junction_controller", "perception_noise"):
        try: __import__(m)
        except Exception: sys.modules[m] = mock.MagicMock()
    try: import junction_model
    except Exception:
        from dataclasses import dataclass
        jm = types.ModuleType("junction_model"); jm.EMERGENCY_CLASSES = ("ambulance",)
        @dataclass
        class Decision:
            t: float; phase: int; yellow: bool; mode: str; reason: str; a: dict; b: tuple; c: tuple
        jm.Decision = Decision; sys.modules["junction_model"] = jm
    spec = importlib.util.spec_from_file_location("carla_runner_v15", os.path.join(HERE, "carla_runner_v15.py")); m = importlib.util.module_from_spec(spec); sys.modules["carla_runner_v15"] = m; spec.loader.exec_module(m); return m
def t_patch_and_cam_lists():
    import difflib
    R = load_v15(); s14 = open(os.path.join(HERE, "carla_runner_v14.py"), encoding="utf-8").read(); s15 = open(os.path.join(HERE, "carla_runner_v15.py"), encoding="utf-8").read()
    assert not [l for l in difflib.unified_diff(s14.splitlines(), s15.splitlines(), lineterm="", n=0) if l.startswith("-") and not l.startswith("---")] and "--cam-lists" in s15 and "cam_lists=(dict" in s15
    qe = NS(mid=(0.0, 0.0), fwd=(1.0, 0.0), hist={})                      # vehicles drive in +x, stop line at the origin: distance = -x
    dt = 0.2; T0 = 10.0
    qe.hist[1] = [(T0 - dt * (11 - i), -30.0 + 0.6 * dt * 0 - 0.0, 1.0 + random.Random(i).gauss(0, 0.2)) for i in range(12)]            # stopped 30 m before the line (noise 0.2 m)
    qe.hist[2] = [(T0 - dt * (11 - i), -40.0 + 6.0 * dt * i, 0.5) for i in range(12)]                                                  # moving at 6 m/s towards the line
    qe.hist[3] = [(T0, -20.0, 0.0), (T0, -20.0, 0.0)]                                                                                    # young track: speed unknown
    qe.hist[4] = [(T0 - dt * (11 - i), -30.0, 9.0) for i in range(12)]                                                                   # other lane (lateral 9 m)
    qe.hist[5] = [(T0 - 3.0, -10.0, 0.0)]                                                                                                # stale
    qe.hist[6] = [(T0 - dt * (11 - i), 5.0, 0.0) for i in range(12)]                                                                      # past the stop line
    qe.hist[7] = [(T0 - dt * (11 - i), -95.0, 0.0) for i in range(12)]                                                                   # beyond 70 m
    out = sorted(R._cam_lists(qe, T0)); assert len(out) == 3, out
    d1 = next(o for o in out if abs(o[0] - 30.0) < 0.2); assert d1[1] < 0.5, d1                                                          # stopped vehicle recognised as stopped
    d2 = next(o for o in out if o[0] < 40 and abs(o[0] - 30.0) > 0.5 and abs(o[0] - 20.0) > 0.5); assert abs(d2[1] - 6.0) < 0.3, d2   # speed about 6 m/s
    d3 = next(o for o in out if abs(o[0] - 20.0) < 0.1); assert d3[1] == 2.0
def fake(policy, env, flags, seed):
    rng = random.Random(hash((policy, json.dumps(flags), json.dumps(env), seed)) & 0xffffff); cfg = json.loads(env.get("E14_CFG", "{}")); mg = cfg.get("max_green", 72.28); pas = cfg.get("passage", 3.0)
    base = {"va_g": 9.0 + (mg - 30.0) / 20.0 + (0.5 if pas < 3 else 0.0), "act_sb": 10.5, "webster": 9.8, "mp_sm": 9.6}.get(policy, 9.0)
    if "--cam-lists" in flags: base += 0.4
    lock = rng.random() < (0.35 if mg > 60 else 0.1)
    D = base + rng.gauss(0, 0.8) + (20.0 if lock else 0.0)
    r = dict(policy=policy, seed=seed, norm_stopped_s_per_veh=D * .8, max_wait_s=10.0, delay_ng_mean=D, delay_ns_mean=D, stuck_n=1, stopped_p95_ng=D * 3, n_left=0, box_jam_s=40.0 if lock else 0.0, switches_per_h=100.0, wall_s=100.0, moves=dict(straight=20, turn_pos=0, turn_neg=0, unk=1), amb_crossed=False, amb_stopped_s=0.0, amb_time_to_cross_s=None, false_preempt_s=0.0,
             lat_step_ms=dict(n=1, mean=.1, p50=.1, p95=.1, p99=.1, max=.1), lat_obs_ms=None, lat_trk_ms=None, pol_stats=None, cam_lists=None, jam_snapshot=None)
    if "--track-port" in flags: r["lat_trk_ms"] = dict(n=10, mean=60.0, p50=58.0, p95=75.0, p99=90.0, max=120.0)
    if "--cam-lists" in flags: r["cam_lists"] = dict(steps=200, mean_cam=2.1, mean_api=2.4, mae=0.6, stopped_equal_share=0.7)
    return r
def run(stages="A,B,C", seeds=3):
    d = tempfile.mkdtemp(); cwd = os.getcwd()
    try:
        for f in T.FILES + ("pipeline_e16.py", "pipeline_e17.py", "carla_runner_v14.py", "carla_runner_v15.py"): shutil.copy(os.path.join(HERE, f), d)
        T.spec_json(d); os.chdir(d); E = T.load_in(d); E.B.FAKE = T.fake_factory(); sys.argv = ["pipeline_e14b.py", "--seeds", "4"]; E.main()
        sys.modules.pop("pipeline_e16", None); sys.modules.pop("pipeline_e17", None); import pipeline_e16 as G
        G.freeze(E.load_protocol(), G.webster_plans(E.load_protocol())); sys.modules.pop("pipeline_e16", None); sys.modules.pop("pipeline_e17", None)
        import pipeline_e17 as P
        G = P.G; G.TRACKER_HOOK = lambda a: True; G.REPORT_ONLY = False
        P.B.FAKE = fake
        for k in P.NS: P.NS[k] = seeds
        with mock.patch("subprocess.run", lambda *a, **k: types.SimpleNamespace(returncode=0, stdout="--cam-lists", stderr="")):
            sys.argv = ["pipeline_e17.py", "--stages", stages]; P.main()
        return d, P, {s: (open("REPORT_E17_%s.md" % s).read() if os.path.exists("REPORT_E17_%s.md" % s) else None) for s in "ABC"}, json.load(open("pipeline_e17/stage_status.json")), (json.load(open("protocol_e17_tuned.json")) if os.path.exists("protocol_e17_tuned.json") else None)
    finally:
        os.chdir(cwd); T.unload(d)
        for m in ("pipeline_e16", "pipeline_e17"): sys.modules.pop(m, None)
        shutil.rmtree(d, ignore_errors=True)
def t_three_stages():
    d, P, R, st, tuned = run()
    assert all(v["state"] == "done" for v in st.values()), st
    assert tuned["chosen"] in ("mg20", "mg30", "mg30p2", "mg45") and tuned["chosen"] != "base", tuned                # the fake rewards shorter max green
    assert "Chosen" in R["A"] and "Holm p" in R["B"] and "tuned - webster_avg (nsd)" in R["B"] and "camera - API" in R["C"] and "Pooled over all cells" in R["C"], (R["A"], R["B"], R["C"])
def t_resume_and_report_only_no_premature_freeze():
    d = tempfile.mkdtemp(); cwd = os.getcwd()
    try:
        for f in T.FILES + ("pipeline_e16.py", "pipeline_e17.py", "carla_runner_v14.py", "carla_runner_v15.py"): shutil.copy(os.path.join(HERE, f), d)
        T.spec_json(d); os.chdir(d); E = T.load_in(d); E.B.FAKE = T.fake_factory(); sys.argv = ["pipeline_e14b.py", "--seeds", "4"]; E.main()
        sys.modules.pop("pipeline_e16", None); import pipeline_e16 as G0; G0.freeze(E.load_protocol(), G0.webster_plans(E.load_protocol())); sys.modules.pop("pipeline_e16", None); sys.modules.pop("pipeline_e17", None)
        import pipeline_e17 as P; P.G.TRACKER_HOOK = lambda a: True; P.B.FAKE = fake
        for k in P.NS: P.NS[k] = 2
        with mock.patch("subprocess.run", lambda *a, **k: types.SimpleNamespace(returncode=0, stdout="--cam-lists", stderr="")):
            orig = P.B.run_cell
            sys.argv = ["pipeline_e17.py", "--report-only", "--stages", "A"]; P.main(); assert not os.path.exists("protocol_e17_tuned.json")        # nothing run yet: no freeze, no crash
            P.B.run_cell = orig; P.G.REPORT_ONLY = False
            sys.argv = ["pipeline_e17.py", "--stages", "A,B"]; P.main(); n1 = sum(len(f) for _, _, f in os.walk("e17_runs") if f); before = open("REPORT_E17.md").read()
            P.B.STATE.update(n=0, fails=0, ran=0, done=0); sys.argv = ["pipeline_e17.py", "--stages", "A,B"]; P.main(); assert sum(len(f) for _, _, f in os.walk("e17_runs") if f) == n1
            tuned = open("protocol_e17_tuned.json").read(); sys.argv = ["pipeline_e17.py", "--report-only", "--stages", "A,B"]; P.main(); assert open("protocol_e17_tuned.json").read() == tuned; P.B.run_cell = orig; P.G.REPORT_ONLY = False
        open("protocol_e17_tuned.json", "a").write(" ")
        try: sys.argv = ["pipeline_e17.py", "--report-only", "--stages", "B"]; P.main(); assert False
        except SystemExit as e: assert "differs" in str(e)
    finally:
        os.chdir(cwd); T.unload(d)
        for m in ("pipeline_e16", "pipeline_e17"): sys.modules.pop(m, None)
        shutil.rmtree(d, ignore_errors=True)
if __name__ == "__main__":
    for k, v in sorted(globals().items()):
        if k.startswith("t_") and callable(v): v(); print("ok", k)
    print("ALL TESTS PASSED")
