"""T9 CARLA demand sweep (unattended, resumable): where does the benefit of the v4 timing parameters (min_green 6.684, max_green 72.28) over the default (10, 60) turn into harm?
T8 (seeds 3400-3429) found v4 better at inflow 0.25 / n-traffic 20 and worse at 0.5 / 40. T9 adds two intermediate levels on the SAME 30 seeds (hi: 0.35/20, hi2: 0.4/30); T8 runs are reused for mod and heavy.
Descriptive: the shape of the paired difference against demand; no new hypothesis test. API perception, no emergency layer."""
import datetime, hashlib, json, os, random, socket, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)
PY = sys.executable
CARLA_EXE = r"E:\CarlaUE4\CarlaUE4.exe"
RUNNER = "carla_runner_v5.py"
SEEDS = list(range(3400, 3430))
CFGS = {"ref": dict(min_green=10.0, max_green=60.0, margin=0.0), "v4": dict(min_green=6.684, max_green=72.28, margin=0.0)}
LEVELS = {"hi": ["--inflow", "0.35", "--n-traffic", "20", "--all-red", "2"], "hi2": ["--inflow", "0.4", "--n-traffic", "30", "--all-red", "2"]}
T8_LEVELS = ["mod", "heavy"]
METRICS = ["norm_crossed_per_min", "norm_stopped_s_per_veh", "max_wait_s", "J_normal", "norm_n_veh", "switches_per_h", "box_jam_s"]
OUT = "t9_runs"
OUT8 = "t8_runs"
STATE = {"n": 0, "fails": 0}


def sha(p): return hashlib.sha256(open(p, "rb").read()).hexdigest()


def freeze():
    if os.path.exists("protocol_t9.json"):
        if sha("protocol_t9.json") != open("protocol_t9.sha256").read().split()[0]:
            sys.exit("ABORT: protocol_t9.json differs from its frozen sha256")
        return
    P = dict(name="protocol_t9", frozen_at_local=datetime.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %z"),
             label="CARLA Town05 junction idx14, API perception, queue-pressure family (no emergency layer)", runner=RUNNER, configs=CFGS, seeds="3400-3429 (same seeds as T8; T8 runs reused for mod and heavy)",
             levels={k: " ".join(v) for k, v in LEVELS.items()}, primary="none: descriptive demand sweep of the paired difference v4 - ref (95% bootstrap, 4000)",
             secondary=METRICS, J_normal="norm_stopped_s_per_veh + 0.1 * max_wait_s",
             stats="paired by seed, mean difference, 95% bootstrap 4000; gridlock counts reported (box_jam_s > 0); a gridlock-free-seed view is reported as exploratory",
             limits=["norm_crossed_per_min depends on how many vehicles reach the window (norm_n_veh); it is reported next to norm_n_veh, not interpreted alone",
                     "levels are flag settings, not measured saturation; norm_n_veh is reported as the realized load", "one junction, one weather, API perception", "gridlock in heavy traffic is largely seed-driven (T6)", "mod and heavy come from T8 (same runner, configs and seeds)"])
    open("protocol_t9.json", "w", encoding="utf-8", newline="\n").write(json.dumps(P, indent=1))
    open("protocol_t9.sha256", "w").write(sha("protocol_t9.json"))


def carla_ok():
    try:
        import carla
        c = carla.Client("127.0.0.1", 2000); c.set_timeout(20); c.get_world().get_map().name
        return True
    except Exception:
        return False


def start_carla():
    subprocess.run(["taskkill", "/F", "/IM", "CarlaUE4*"], capture_output=True); time.sleep(5)
    subprocess.Popen([CARLA_EXE, "-windowed", "-ResX=1280", "-ResY=720"])
    for _ in range(120):
        try:
            socket.create_connection(("127.0.0.1", 2000), 2).close(); break
        except OSError:
            time.sleep(5)
    time.sleep(30)


def preflight():
    if not os.path.exists(RUNNER):
        sys.exit("ABORT: missing " + RUNNER)
    h = subprocess.run([PY, RUNNER, "--help"], capture_output=True, text=True)
    if h.returncode != 0 or "--blocker-gap" not in h.stdout:
        sys.exit("ABORT: %s does not start:\n%s" % (RUNNER, (h.stdout + h.stderr)[-600:]))


def run_one(cfg, level, seed):
    os.makedirs(OUT, exist_ok=True)
    out = os.path.join(OUT, "%s_%s_s%d.jsonl" % (cfg, level, seed))
    if os.path.exists(out) and os.path.getsize(out) > 0:
        return
    env = dict(os.environ); env["P7_MP_CFG"] = json.dumps(CFGS[cfg])
    for attempt in (1, 2):
        if not carla_ok() or STATE["n"] >= 8:
            start_carla(); STATE["n"] = 0
        cmd = [PY, "-u", RUNNER, "--policies", "mp_sm", "--seeds", str(seed)] + LEVELS[level] + ["--out", out]
        try:
            with open(out.replace(".jsonl", ".log"), "w") as lg:
                subprocess.run(cmd, stdout=lg, stderr=subprocess.STDOUT, env=env, timeout=1500)
        except subprocess.TimeoutExpired:
            subprocess.run(["taskkill", "/F", "/IM", "CarlaUE4*"], capture_output=True)
        STATE["n"] += 1
        if os.path.exists(out) and os.path.getsize(out) > 0:
            STATE["fails"] = 0
            return
        if os.path.exists(out):
            os.remove(out)
        start_carla(); STATE["n"] = 0
    STATE["fails"] += 1
    if STATE["fails"] >= 3:
        open("pipeline_t9/ABORTED.txt", "w").write("3 consecutive runs without output; last: %s %s seed %d; see %s\n" % (cfg, level, seed, out.replace(".jsonl", ".log")))
        sys.exit("ABORT: 3 consecutive runs without output (see t9_runs/*.log)")


def mean(x): return sum(x) / len(x)


def boot(d, n=4000):
    rng = random.Random(0); k = len(d)
    ms = sorted(mean([d[rng.randrange(k)] for _ in range(k)]) for _ in range(n))
    return ms[int(0.025 * n)], ms[int(0.975 * n)]


def load():
    R = {lv: {c: {} for c in CFGS} for lv in LEVELS}
    for lv in LEVELS:
        for c in CFGS:
            for s in SEEDS:
                f = os.path.join(OUT, "%s_%s_s%d.jsonl" % (c, lv, s))
                if os.path.exists(f) and os.path.getsize(f) > 0:
                    r = json.loads(open(f, encoding="utf-8").read().strip().splitlines()[-1]); r["J_normal"] = r["norm_stopped_s_per_veh"] + 0.1 * r["max_wait_s"]; R[lv][c][s] = r
    return R


def report():
    R = load()
    R8 = {lv: {c: {} for c in CFGS} for lv in T8_LEVELS}
    for lv in T8_LEVELS:
        for c in CFGS:
            for sd in SEEDS:
                f = os.path.join(OUT8, "%s_%s_s%d.jsonl" % (c, lv, sd))
                if os.path.exists(f) and os.path.getsize(f) > 0:
                    r = json.loads(open(f, encoding="utf-8").read().strip().splitlines()[-1]); r["J_normal"] = r["norm_stopped_s_per_veh"] + 0.1 * r["max_wait_s"]; R8[lv][c][sd] = r
    ALL = {}
    for lv in ["mod", "hi", "hi2", "heavy"]:
        ALL[lv] = R8[lv] if lv in R8 else R[lv]
    L = ["# T9 - demand sweep of the v4 - ref difference (CARLA)", "",
         "Generated %s. protocol_t9.json sha256 %s... Same 30 seeds (3400-3429) at every level; mod and heavy are the T8 runs. Descriptive: levels are flag settings, realized load is norm_n_veh." % (time.strftime("%Y-%m-%d %H:%M"), sha("protocol_t9.json")[:12] if os.path.exists("protocol_t9.json") else "?"), "",
         "## Paired v4 - ref by level (mean [95% bootstrap]); levels ordered by flags", "",
         "| level | flags | seeds | norm_n_veh (ref) | J_normal | norm_stopped | max_wait | crossed/min | box_jam_s | gridlock runs ref / v4 | amb crossed ref / v4 |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    flags = {"mod": "0.25 / 20", "hi": "0.35 / 20", "hi2": "0.4 / 30", "heavy": "0.5 / 40"}
    for lv in ["mod", "hi", "hi2", "heavy"]:
        a, b = ALL[lv]["ref"], ALL[lv]["v4"]
        seeds = sorted(set(a) & set(b))
        if len(seeds) < 2:
            L.append("| %s | %s | %d | - | no data | | | | | | |" % (lv, flags[lv], len(seeds))); continue
        cells = []
        for m in ("J_normal", "norm_stopped_s_per_veh", "max_wait_s", "norm_crossed_per_min", "box_jam_s"):
            d = [b[s][m] - a[s][m] for s in seeds]; lo, hi_ = boot(d); cells.append("%+.2f [%+.2f, %+.2f]" % (mean(d), lo, hi_))
        gl = lambda x: sum(1 for s in seeds if (x[s].get("box_jam_s") or 0) > 0)
        ac = lambda x: sum(1 for s in seeds if x[s].get("amb_crossed"))
        L.append("| %s | %s | %d | %.1f | %s | %d / %d | %d / %d |" % (lv, flags[lv], len(seeds), mean([a[s]["norm_n_veh"] for s in seeds]), " | ".join(cells), gl(a), gl(b), ac(a), ac(b)))
    L.append("")
    open("REPORT_T9_carla.md", "w", encoding="utf-8", newline="\n").write("\n".join(L) + "\n")
    print("report written: REPORT_T9_carla.md", flush=True)


def main():
    preflight()
    freeze()
    jobs = [(c, lv, s) for s in SEEDS for lv in LEVELS for c in CFGS]
    os.makedirs("pipeline_t9", exist_ok=True)
    for k, (c, lv, s) in enumerate(jobs):
        open("pipeline_t9/status.txt", "w").write("%s | run %d/%d %s %s seed %d\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), k + 1, len(jobs), c, lv, s))
        run_one(c, lv, s)
    report()
    open("pipeline_t9/done.txt", "w").write("done")
    print("T9 DONE", flush=True)


if __name__ == "__main__":
    main()
