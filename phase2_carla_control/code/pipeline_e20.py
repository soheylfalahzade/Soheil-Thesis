"""E20 (Windows, CARLA): four cameras at night and in heavy rain, on the E19 seeds so the E19 simulator-state runs are the baseline."""
import os, socket
import pipeline_e18 as H

G, E, B = H.G, H.E, H.B
B.OUT, B.PDIR, B.RUNNER = "e20_runs", "pipeline_e20", "carla_runner_v16.py"
CAM = ["--cam4-ports", ",".join(map(str, H.PORTS)), "--track-hz", "5"]
SEEDS, WEATHER = range(8400, 8412), ("ClearNight", "HardRainNoon")

def free_port():
    for p in range(8600, 8900):
        with socket.socket() as s:
            try:
                s.bind(("0.0.0.0", p)); return str(p)
            except OSError:
                pass
    raise SystemExit("no free traffic manager port")

def main():
    assert os.path.exists("e19_runs/COMPLETE"), "E19 baseline missing"
    os.makedirs(B.PDIR, exist_ok=True); P0 = E.load_protocol(); B.CFG14.update(E.CFG); B.single_instance()
    B.BASE = B.BASE + ["--tm-port", free_port()]
    B.STATE.update(t0=__import__("time").time(), ran=0, done=0, total=len(SEEDS) * 2 * len(WEATHER))
    env = {"E14_CFG": __import__("json").dumps(H.va_cfg())}
    assert H.start_4trk("0"), "GPU tracker servers did not start"
    try:
        for s in SEEDS:
            for lv in ("light", "busy"):
                for w in WEATHER:
                    r = B.run_cell("Cam4_cam_%s_%s" % (lv, w), "va_g", env, E.lvl_flags(P0["levels"][lv]) + ["--weather", w] + CAM, s, "cam %s %s" % (lv, w))
                    assert r is not None and r.get("cam4"), "run failed: %s %s seed %d (see its .log)" % (lv, w, s)
    finally:
        H.stop_4trk()
    open(os.path.join(B.OUT, "COMPLETE"), "w").write("ok")

if __name__ == "__main__":
    main()
