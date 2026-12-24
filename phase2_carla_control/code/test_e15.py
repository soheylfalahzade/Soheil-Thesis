"""Offline tests for E15: runner v13 noise function and a fake end-to-end run (needs test_e14b.py next to it)."""
import collections, importlib.util, json, os, random, shutil, sys, tempfile, types
from unittest import mock
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import test_e14b as T
def load_runner():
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
    spec = importlib.util.spec_from_file_location("carla_runner_v13", os.path.join(HERE, "carla_runner_v13.py")); m = importlib.util.module_from_spec(spec); sys.modules["carla_runner_v13"] = m; spec.loader.exec_module(m); return m
def t_patch_and_noise():
    s12 = open(os.path.join(HERE, "carla_runner_v12.py"), encoding="utf-8").read(); s13 = open(os.path.join(HERE, "carla_runner_v13.py"), encoding="utf-8").read(); import difflib
    assert not [l for l in difflib.unified_diff(s12.splitlines(), s13.splitlines(), lineterm="", n=0) if l.startswith("-") and not l.startswith("---")]
    R = load_runner(); arr = {"A0": [(10.0, 4.0), (20.0, 5.0)], "A1": [(5.0, 0.0)]}; h = collections.deque(); rng = random.Random(1)
    assert R._an_apply(arr, 0.0, {}, rng, h) == arr                                                          # no error configured: identity
    out = R._an_apply(arr, 1.0, dict(sigma_d=3.0, sigma_v=0.5), rng, collections.deque()); assert out != arr and len(out["A0"]) == 2 and all(d >= 0 and v >= 0 for l in out.values() for d, v in l)
    n_in = n_out = 0; rng = random.Random(2)
    for i in range(4000): o = R._an_apply({"A0": [(10.0, 1.0)] * 5}, float(i), dict(p_miss=0.3), rng, collections.deque()); n_out += len(o.get("A0", [])); n_in += 5
    assert abs(n_out / n_in - 0.7) < 0.02, n_out / n_in
    h = collections.deque(); res = []
    for t in range(6): res.append(R._an_apply({"A0": [(float(t), 1.0)]}, float(t), dict(delay_s=2.0), random.Random(0), h))
    assert res[0] == {} and res[1] == {} and res[2]["A0"][0][0] == 0.0 and res[5]["A0"][0][0] == 3.0, res          # list at time t equals the list of t-2
def fake(policy, env, flags, seed):
    rng = random.Random(hash((policy, json.dumps(flags), seed)) & 0xffffff); sev = 0.0
    if "--arr-noise" in flags: c = json.loads(flags[flags.index("--arr-noise") + 1]); sev = c.get("sigma_d", 0) / 4 + c.get("p_miss", 0) * 4 + c.get("delay_s", 0)
    D = 8.0 + sev + rng.gauss(0, 1.0)
    return dict(policy=policy, seed=seed, norm_stopped_s_per_veh=D * .8, max_wait_s=10.0, delay_ng_mean=D, delay_ns_mean=D, stuck_n=1, stopped_p95_ng=D * 3, stopped_p95_ns=D * 3, n_left=0, box_jam_s=0.0, switches_per_h=100.0, moves=dict(straight=20, turn_pos=0, turn_neg=0, unk=1),
                arr_served_by_app={"A0": 10, "A1": 5, "A3": 5}, arr_served_rate_main_per_min=6.0, arr_served_main=20, ghost_n=1, jam_snapshot=None)
def t_e15_fake():
    d = tempfile.mkdtemp(); cwd = os.getcwd()
    try:
        for f in T.FILES + ("pipeline_e15.py", "carla_runner_v13.py"): shutil.copy(os.path.join(HERE, f), d)
        T.spec_json(d); os.chdir(d); E = T.load_in(d); E.B.FAKE = T.fake_factory(); sys.argv = ["pipeline_e14b.py", "--seeds", "4"]; E.main()
        sys.modules.pop("pipeline_e15", None); import pipeline_e15 as P
        P.B.FAKE = fake; P.B.OUT, P.B.PDIR, P.B.RUNNER = "e15_runs", "pipeline_e15", "carla_runner_v13.py"
        with mock.patch("subprocess.run", lambda *a, **k: types.SimpleNamespace(returncode=0, stdout="--arr-noise", stderr="")):
            sys.argv = ["pipeline_e15.py", "--seeds", "4"]; P.main()
        rep = open("REPORT_E15.md").read()
        assert "all variants complete" in rep and "delay2 - act_sb" in rep and "Determinism check" in rep and "sd8 - clean" in rep, rep
        runs = sum(len(fs) for _, _, fs in os.walk("e15_runs") if fs); assert runs == 24, runs
        before = open("REPORT_E15.md").read(); sys.argv = ["pipeline_e15.py", "--report-only"]; P.main(); assert open("REPORT_E15.md").read() == before
    finally:
        os.chdir(cwd); T.unload(d); sys.modules.pop("pipeline_e15", None); shutil.rmtree(d, ignore_errors=True)
if __name__ == "__main__":
    for k, v in sorted(globals().items()):
        if k.startswith("t_") and callable(v): v(); print("ok", k)
    print("ALL TESTS PASSED")
