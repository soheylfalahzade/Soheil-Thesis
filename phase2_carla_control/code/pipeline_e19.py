"""E19 (Windows, CARLA): more seeds for the four-camera test and for emergency priority, plus frame recording. Resumable."""
import json, os, subprocess, sys, time
import pipeline_e18 as H

G, E, B = H.G, H.E, H.B
B.OUT, B.PDIR, B.RUNNER = "e19_runs", "pipeline_e19", "carla_runner_v16.py"
B.BASE = B.BASE + ["--tm-port", "8600"]
CAM = ["--cam4-ports", ",".join(map(str, H.PORTS)), "--track-hz", "5"]
CAM_SEEDS, EV_SEEDS = range(8400, 8420), range(8500, 8530)
DIST = {"A0": 45, "A1": 60}       # spawn distances chosen by the E18 probe

def must(*a):
    r = B.run_cell(*a); assert r is not None, "run failed: %s seed %s" % (a[0], a[-2]); return r

def main():
    os.makedirs(B.PDIR, exist_ok=True); P0 = E.load_protocol(); B.CFG14.update(E.CFG); B.single_instance()
    B.STATE.update(t0=time.time(), ran=0, done=0, total=len(CAM_SEEDS) * 6 + len(EV_SEEDS) * 4 + 2)
    env = {"E14_CFG": json.dumps(H.va_cfg())}
    ev_arms = [("va_g_em", "va_g", {"E14_CFG": json.dumps(H.va_cfg(dict(emergency=True)))}),
               ("va_g_fe", "va_g_fe", {"E16_CFG": json.dumps(H.va_cfg(dict(emergency=True)))}),
               ("fva_fe", "fva_fe", {"E16_CFG": json.dumps(H.va_cfg(dict(emergency=True, g_min=0.5, g_max=1.5)))}),
               ("preempt", "preempt", {})]
    for s in EV_SEEDS:            # no cameras: rendering off
        app = "A0" if s % 2 == 0 else "A1"
        fl = E.lvl_flags(P0["levels"]["busy"]) + ["--no-render", "--amb-t", "60", "--amb-jitter", "0", "--amb-dist", str(DIST[app]), "--amb-approach", app]
        for nm, pol, ev in ev_arms:
            must("Fb1_" + nm, pol, ev, fl, s, "EV " + nm)
    for s in CAM_SEEDS:           # simulator-state baseline; weather does not change it
        for lv in ("light", "busy"):
            must("Cam4_api_" + lv, "va_g", env, E.lvl_flags(P0["levels"][lv]) + ["--no-render"], s, "api " + lv)
    assert H.start_4trk("0"), "GPU tracker servers did not start (close other GPU programs)"
    try:
        for s in CAM_SEEDS:
            for lv in ("light", "busy"):
                for w in ("ClearNoon", "Fog"):
                    r = must("Cam4_cam_%s_%s" % (lv, w), "va_g", env, E.lvl_flags(P0["levels"][lv]) + ["--weather", w] + CAM, s, "cam %s %s" % (lv, w))
                    assert r.get("cam4"), "run has no camera statistics"
        subprocess.run(["nvidia-smi", "--query-gpu=name,memory.used,memory.total", "--format=csv"])
        for name, pol, pe, extra in (("cam4", "va_g", env, []),
                                     ("ev", "fva_fe", ev_arms[2][2], ["--amb-t", "45", "--amb-jitter", "0", "--amb-dist", "45", "--amb-approach", "A0"])):
            d = os.path.abspath(os.path.join(B.OUT, "rec_" + name)); os.makedirs(d, exist_ok=True)
            must("rec_" + name, pol, pe, E.lvl_flags(P0["levels"]["busy"]) + CAM + extra +
                 ["--rec-dir", d, "--rec-fps", "5", "--rec-from", "30", "--rec-to", "75"], 8600, "record " + name)
            assert any(f.startswith("top_") for f in os.listdir(d)), "no frames in " + d + "; delete its parent cell folder and rerun"
    finally:
        H.stop_4trk()
    open(os.path.join(B.OUT, "COMPLETE"), "w").write("ok")

if __name__ == "__main__":
    main()
