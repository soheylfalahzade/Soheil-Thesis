"""T8 CARLA confirmation (unattended, resumable): the timing parameters frozen in v4_mp_tuned (min_green 6.684, max_green 72.28, margin 0) against the default queue-pressure
controller (min_green 10, max_green 60, margin 0), 30 fresh paired seeds (3400-3429) at two demand levels. The hypothesis comes from T7 (exploratory: v4 - ref throughput at the moderate level
+1.37 vehicles/min [+0.77, +2.06], 10 seeds) and from P2 (v4 J gain at 0.25). PRIMARY: paired norm_crossed_per_min at level mod. Everything else is secondary/descriptive.
API perception, no emergency layer. Run with the carla_venv python from phase2_bridge."""
import datetime, hashlib, json, os, random, socket, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)
PY = sys.executable
CARLA_EXE = r"E:\CarlaUE4\CarlaUE4.exe"
RUNNER = "carla_runner_v5.py"
SEEDS = list(range(3400, 3430))
CFGS = {"ref": dict(min_green=10.0, max_green=60.0, margin=0.0), "v4": dict(min_green=6.684, max_green=72.28, margin=0.0)}
LEVELS = {"mod": ["--inflow", "0.25", "--n-traffic", "20", "--all-red", "2"], "heavy": ["--inflow", "0.5", "--n-traffic", "40", "--all-red", "2"]}
METRICS = ["norm_crossed_per_min", "norm_stopped_s_per_veh", "max_wait_s", "J_normal", "norm_n_veh", "switches_per_h", "box_jam_s"]
OUT = "t8_runs"
STATE = {"n": 0, "fails": 0}


def sha(p): return hashlib.sha256(open(p, "rb").read()).hexdigest()


def freeze():
    if os.path.exists("protocol_t8.json"):
        if sha("protocol_t8.json") != open("protocol_t8.sha256").read().split()[0]:
            sys.exit("ABORT: protocol_t8.json differs from its frozen sha256")
        return
    P = dict(name="protocol_t8", frozen_at_local=datetime.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %z"),
             label="CARLA Town05 junction idx14, API perception, queue-pressure family (no emergency layer)", runner=RUNNER, configs=CFGS, seeds="3400-3429 (fresh)",
             levels={k: " ".join(v) for k, v in LEVELS.items()}, primary="paired difference v4 - ref of norm_crossed_per_min at level mod (95% bootstrap, 4000)",
             secondary=METRICS, J_normal="norm_stopped_s_per_veh + 0.1 * max_wait_s",
             stats="paired by seed, mean difference, 95% bootstrap 4000; gridlock counts reported (box_jam_s > 0); a gridlock-free-seed view is reported as exploratory",
             limits=["norm_crossed_per_min depends on how many vehicles reach the window (norm_n_veh); it is reported next to norm_n_veh, not interpreted alone",
                     "one junction, two demand levels, one weather, API perception", "gridlock in heavy traffic is largely seed-driven (T6)"])
    open("protocol_t8.json", "w", encoding="utf-8", newline="\n").write(json.dumps(P, indent=1))
    open("protocol_t8.sha256", "w").write(sha("protocol_t8.json"))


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
        open("pipeline_t8/ABORTED.txt", "w").write("3 consecutive runs without output; last: %s %s seed %d; see %s\n" % (cfg, level, seed, out.replace(".jsonl", ".log")))
        sys.exit("ABORT: 3 consecutive runs without output (see t8_runs/*.log)")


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
    L = ["# T8 - confirmation: v4 timing parameters vs default, 30 fresh paired seeds (CARLA)", "",
         "Generated %s. protocol_t8.json sha256 %s... Seeds 3400-3429. PRIMARY: v4 - ref, norm_crossed_per_min, level mod. Others secondary." % (time.strftime("%Y-%m-%d %H:%M"), sha("protocol_t8.json")[:12] if os.path.exists("protocol_t8.json") else "?"), ""]
    for lv in LEVELS:
        L += ["## Level: %s" % lv, "", "| config | runs | " + " | ".join(METRICS) + " | gridlock runs | amb crossed |", "|---|---|" + "---|" * (len(METRICS) + 2)]
        for c in CFGS:
            v = list(R[lv][c].values())
            if v:
                L.append("| %s | %d | %s | %d | %d |" % (c, len(v), " | ".join("%.2f" % mean([r[m] for r in v]) for m in METRICS), sum(1 for r in v if (r.get("box_jam_s") or 0) > 0), sum(1 for r in v if r.get("amb_crossed"))))
        seeds = sorted(set(R[lv]["ref"]) & set(R[lv]["v4"]))
        L += ["", "Paired v4 - ref (n=%d seeds):" % len(seeds), ""]
        for m in METRICS:
            d = [R[lv]["v4"][s][m] - R[lv]["ref"][s][m] for s in seeds]
            if len(d) >= 2:
                lo, hi = boot(d); L.append("- %s%s: %+.3f [%+.3f, %+.3f]" % (m, " (PRIMARY)" if (lv == "mod" and m == "norm_crossed_per_min") else "", mean(d), lo, hi))
        free = [s for s in seeds if all((R[lv][c][s].get("box_jam_s") or 0) == 0 for c in CFGS)]
        L.append("- gridlock-free seeds (exploratory, chosen by outcome): %d" % len(free))
        for m in ("norm_crossed_per_min", "J_normal"):
            d = [R[lv]["v4"][s][m] - R[lv]["ref"][s][m] for s in free]
            if len(d) >= 2:
                lo, hi = boot(d); L.append("  - %s on those seeds: %+.3f [%+.3f, %+.3f]" % (m, mean(d), lo, hi))
        L.append("")
    open("REPORT_T8_carla.md", "w", encoding="utf-8", newline="\n").write("\n".join(L) + "\n")
    print("report written: REPORT_T8_carla.md", flush=True)


def main():
    preflight()
    freeze()
    jobs = [(c, lv, s) for s in SEEDS for lv in LEVELS for c in CFGS]
    os.makedirs("pipeline_t8", exist_ok=True)
    for k, (c, lv, s) in enumerate(jobs):
        open("pipeline_t8/status.txt", "w").write("%s | run %d/%d %s %s seed %d\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), k + 1, len(jobs), c, lv, s))
        run_one(c, lv, s)
    report()
    open("pipeline_t8/done.txt", "w").write("done")
    print("T8 DONE", flush=True)


if __name__ == "__main__":
    main()
