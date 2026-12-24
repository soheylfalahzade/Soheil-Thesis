"""Offline tests for pipeline_e16 (fake runner)."""
import json, os, random, shutil, sys, tempfile, types
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import test_e14b as T
def fake(mode=None):
    def f(policy, env, flags, seed):
        rng = random.Random(hash((policy, json.dumps(flags), seed)) & 0xffffff); fl = " ".join(flags)
        if mode == "F_abort" and "--amb-t" in flags: raise SystemExit("ABORT: 3 consecutive runs without output")
        k = {"fva": .92, "va_g": 1.0, "act_sb": 1.1, "v4": 1.05, "webster": 1.2, "webster_tod": 1.0, "va_g_fe": .95, "fva_fe": .9, "va_t": 1.0, "va_s": .97, "fuzzy": 1.2, "preempt": 1.3}.get(policy, 1.0)
        D = 8.0 * k + rng.gauss(0, .8) + (3.0 if "arr-noise" in fl and policy in ("va_g",) else 0.0)
        r = dict(policy=policy, seed=seed, norm_stopped_s_per_veh=D * .8, max_wait_s=10.0, delay_ng_mean=D, delay_ns_mean=D, stuck_n=1, stopped_p95_ng=D * 3, n_left=0, box_jam_s=0.0, switches_per_h=100.0, wall_s=100.0,
                 moves=dict(straight=20, turn_pos=0, turn_neg=0, unk=1), amb_crossed=True, amb_stopped_s=1.0 + (0.3 if policy.endswith("_fe") else 0.0) + rng.random(), amb_time_to_cross_s=9.0, false_preempt_s=0.0,
                 lat_step_ms=dict(n=240, mean=.05, p50=.04, p95=.08, p99=.1, max=.9), lat_obs_ms=dict(n=240, mean=4.0, p50=3.9, p95=5.0, p99=6.0, max=9.0), lat_trk_ms=None, pol_stats=None, q_dev_mae=0.3 + rng.random() * .1, q_dev_bias=-0.1, tracker_frames=100)
        if policy in ("va_t", "va_s"): r["pol_stats"] = dict(trust_mean=.8, fallback_share=.2, inconsistency_mean=.3) if mode != "T_nostats" else None
        if policy == "fva": r["pol_stats"] = dict(g_mean=1.05)
        if policy in ("va_g_fe", "fva_fe"): r["pol_stats"] = dict(deferred_steps=3)
        if "--shell" in flags:
            cfg = json.loads(flags[flags.index("--shell") + 1]); fo = 5 if cfg else 0
            r["pol_stats"] = dict(shell=dict(steps=240, failovers=fo, exceptions=fo // 2, deadline_misses=fo - fo // 2, violations=dict(phase_jump=0, short_yellow=0, short_green=0), policy_ms=dict(n=240, mean=.05, p50=.04, p95=.08, p99=.1, max=.9)))
        if "--track-port" in flags: r["lat_trk_ms"] = dict(n=48, mean=60.0, p50=58.0, p95=75.0, p99=90.0, max=120.0)
        return r
    return f
def run(mode=None, stages="N,F,T,D"):
    d = tempfile.mkdtemp(); cwd = os.getcwd()
    try:
        for f in T.FILES + ("pipeline_e16.py", "carla_runner_v14.py"): shutil.copy(os.path.join(HERE, f), d)
        T.spec_json(d); os.chdir(d); E = T.load_in(d); E.B.FAKE = T.fake_factory(); sys.argv = ["pipeline_e14b.py", "--seeds", "4"]; E.main()
        sys.modules.pop("pipeline_e16", None); import pipeline_e16 as P
        P.B.FAKE = fake(mode); P.B.OUT, P.B.PDIR, P.B.RUNNER = "e16_runs", "pipeline_e16", "carla_runner_v14.py"; P.TRACKER_HOOK = lambda a: True; P.REPORT_ONLY = False
        for k in P.NSEEDS: P.NSEEDS[k] = 4
        from unittest import mock
        with mock.patch("subprocess.run", lambda *a, **k: types.SimpleNamespace(returncode=0, stdout="--demand-plan --shell", stderr="")):
            sys.argv = ["pipeline_e16.py", "--stages", stages]; P.main()
        return d, P, {s: (open("REPORT_E16_%s.md" % s).read() if os.path.exists("REPORT_E16_%s.md" % s) else None) for s in "NFTD"}, json.load(open("pipeline_e16/stage_status.json")), open("REPORT_E16.md").read()
    finally:
        os.chdir(cwd); T.unload(d); sys.modules.pop("pipeline_e16", None); shutil.rmtree(d, ignore_errors=True)
def t_all_stages():
    d, P, R, st, summ = run()
    assert all(v["state"] == "done" for v in st.values()), st
    assert "Holm p" in R["N"] and "va_g - webster_tod" in R["N"] and "g_mean(fva)" in R["N"], R["N"]
    assert "benefit" in R["F"] and "non-inferior" in R["F"] and "EV stopped" in R["F"], R["F"]
    assert "T3 safety shell" in R["T"] and "T4 wall-clock" in R["T"] and "va_s - va_t (blackouts)" in R["T"] and "shell10" in R["T"] and "trust 0.80" in R["T"], R["T"]
    assert "ClearNoon" in R["D"] and "Fog" in R["D"] and "q_dev_mae" in R["D"] and "latency of the tracker call" in R["D"] and "p99 90.00" in R["D"], R["D"]
    assert "E16 summary" in summ and "Stage N" in summ and "Stage D" in summ
def t_failure_isolation():
    d, P, R, st, summ = run("F_abort")
    assert st["F"]["state"] == "failed" and "3 consecutive" in st["F"]["why"] and st["N"]["state"] == st["T"]["state"] == st["D"]["state"] == "done", st
    assert R["F"] is None and "failed" in summ
def t_smoke_gate():
    d, P, R, st, summ = run("T_nostats")
    assert st["T"]["state"] == "failed" and "smoke gate failed" in st["T"]["why"] and st["N"]["state"] == "done", st
def t_resume_and_report_only():
    d = tempfile.mkdtemp(); cwd = os.getcwd()
    try:
        for f in T.FILES + ("pipeline_e16.py", "carla_runner_v14.py"): shutil.copy(os.path.join(HERE, f), d)
        T.spec_json(d); os.chdir(d); E = T.load_in(d); E.B.FAKE = T.fake_factory(); sys.argv = ["pipeline_e14b.py", "--seeds", "4"]; E.main()
        sys.modules.pop("pipeline_e16", None); import pipeline_e16 as P; from unittest import mock
        P.B.FAKE = fake(); P.B.OUT, P.B.PDIR, P.B.RUNNER = "e16_runs", "pipeline_e16", "carla_runner_v14.py"; P.TRACKER_HOOK = lambda a: True
        for k in P.NSEEDS: P.NSEEDS[k] = 3
        with mock.patch("subprocess.run", lambda *a, **k: types.SimpleNamespace(returncode=0, stdout="--demand-plan --shell", stderr="")):
            sys.argv = ["pipeline_e16.py", "--stages", "N,T"]; P.main(); n1 = sum(len(f) for _, _, f in os.walk("e16_runs") if f); before = open("REPORT_E16.md").read()
            P.B.STATE.update(n=0, fails=0, ran=0, done=0); sys.argv = ["pipeline_e16.py", "--stages", "N,T"]; P.main(); assert sum(len(f) for _, _, f in os.walk("e16_runs") if f) == n1
            orig = P.B.run_cell; sys.argv = ["pipeline_e16.py", "--report-only", "--stages", "N,T"]; P.main(); assert open("REPORT_E16.md").read() == before
        open("protocol_e16.json", "a").write(" ")
        try: sys.argv = ["pipeline_e16.py", "--report-only"]; P.main(); assert False
        except SystemExit as e: assert "differs" in str(e)
    finally:
        os.chdir(cwd); T.unload(d); sys.modules.pop("pipeline_e16", None); shutil.rmtree(d, ignore_errors=True)
if __name__ == "__main__":
    for k, v in sorted(globals().items()):
        if k.startswith("t_") and callable(v): v(); print("ok", k)
    print("ALL TESTS PASSED")
