"""End-to-end decision latency probe (T1b). Wraps carla_runner_v.main() with timers; behaviour is unchanged.
Usage (from phase2_bridge, carla_venv python):  python latency_run.py <carla_runner_v.py arguments...>
Env: P2_LAT_TAG = output tag. Writes latency56/lat_<tag>.json (raw per-step ms + summary).
Stages (ms): frame_wait (sensor frame for the current tick), detect_rtt (frame serialise + TCP + detector + reply),
project (actor projection for association), obs_total (all of VisionObserver.step), controller (controller.step).
decision = (obs_total - frame_wait) + controller = what happens AFTER the camera frame exists.
NOT measured: real camera exposure/encode/transport, actuation of the signal head."""
import atexit, json, os, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
os.chdir(HERE)
os.makedirs("latency56", exist_ok=True)
TAG = os.environ.get("P2_LAT_TAG", "run")
T = {k: [] for k in ("frame_wait", "detect_rtt", "project", "obs_total", "controller")}
PING = []


def pct(a, p):
    s = sorted(a)
    return s[min(len(s) - 1, int(round(p / 100.0 * (len(s) - 1))))]


def summ(a, skip=3, thr=(500.0, 1000.0)):
    a = a[skip:]
    if not a:
        return {}
    d = dict(n=len(a), mean=sum(a) / len(a), p50=pct(a, 50), p95=pct(a, 95), p99=pct(a, 99), max=max(a))
    for t in thr:
        d["frac_over_%dms" % t] = sum(1 for x in a if x > t) / len(a)
    return d


def dump():
    out = dict(tag=TAG, argv=sys.argv[1:], raw={k: [round(x, 3) for x in v] for k, v in T.items()}, ping_rtt_ms=[round(x, 3) for x in PING])
    sm = {k: summ(v) for k, v in T.items() if v}
    if PING:
        sm["ping_rtt"] = summ(PING, skip=2)
    n = min(len(T["obs_total"]), len(T["frame_wait"]), len(T["controller"]))
    if n and len(T["obs_total"]) == len(T["frame_wait"]) == len(T["controller"]):
        dec = [T["obs_total"][i] - T["frame_wait"][i] + T["controller"][i] for i in range(n)]
        out["raw"]["decision"] = [round(x, 3) for x in dec]
        sm["decision"] = summ(dec)
    else:
        sm["decision"] = dict(note="length mismatch obs_total=%d frame_wait=%d controller=%d" % (len(T["obs_total"]), len(T["frame_wait"]), len(T["controller"])))
    out["summary"] = sm
    json.dump(out, open(os.path.join("latency56", "lat_%s.json" % TAG), "w"))


def wrap(cls, name, key):
    f = getattr(cls, name)

    def g(*a, **k):
        t0 = time.perf_counter()
        try:
            return f(*a, **k)
        finally:
            T[key].append((time.perf_counter() - t0) * 1000.0)
    setattr(cls, name, g)


def main():
    args = sys.argv[1:]
    atexit.register(dump)
    import carla_runner_v
    import junction_controller
    import vision_bridge
    wrap(vision_bridge.DetClient, "detect", "detect_rtt")
    wrap(vision_bridge.VisionObserver, "_frame", "frame_wait")
    wrap(vision_bridge.VisionObserver, "_projected", "project")
    wrap(vision_bridge.VisionObserver, "step", "obs_total")
    wrap(junction_controller.FuzzyJunctionController, "step", "controller")
    if "--hybrid-port" in args:
        port = int(args[args.index("--hybrid-port") + 1])
        host = args[args.index("--det-host") + 1] if "--det-host" in args else "127.0.0.1"
        c = vision_bridge.DetClient(host, port)
        for _ in range(100):
            t0 = time.perf_counter()
            c.ping()
            PING.append((time.perf_counter() - t0) * 1000.0)
        c.close()
        time.sleep(1.0)
    sys.argv = ["carla_runner_v.py"] + args
    carla_runner_v.main()


main()
