"""T6 CARLA experiment (unattended, resumable): HEAVY traffic (n-traffic 40, inflow 0.5 veh/s; T4b showed gridlock in 5 of 20 runs at this level with the default fuzzy policy)
for the controllers of P2, API perception (no camera), seeds 3200-3219 (fresh). Question: is gridlock / failed ambulance crossing specific to a controller or to the traffic level?
Run with the carla_venv python from phase2_bridge. No detector servers are needed."""
import datetime, hashlib, json, os, random, socket, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)
PY = sys.executable
CARLA_EXE = r"E:\CarlaUE4\CarlaUE4.exe"
RUNNER = "carla_runner_v4.py"
PARAMS = "protocol_p2_v2_params.json"
POLICIES = ["maxpressure", "fuzzy", "fixed", "v4_mp_tuned", "v3_fuzzy_tuned", "v1_mp_ev", "preempt"]
SEEDS = list(range(3200, 3220))
ARGS = ["--inflow", "0.5", "--n-traffic", "40", "--all-red", "2"]
METRICS = ["norm_stopped_s_per_veh", "max_wait_s", "norm_crossed_per_min", "box_jam_s", "amb_stopped_s", "switches_per_h", "false_preempt_s"]
PAIRS = [(p, "maxpressure") for p in POLICIES if p != "maxpressure"] + [(p, "fixed") for p in ("maxpressure", "fuzzy", "v4_mp_tuned")]
OUT = "t6_runs"
STATE = {"n": 0, "fails": 0}


def sha(p): return hashlib.sha256(open(p, "rb").read()).hexdigest()


def freeze():
    if os.path.exists("protocol_t6.json"):
        if sha("protocol_t6.json") != open("protocol_t6.sha256").read().split()[0]:
            sys.exit("ABORT: protocol_t6.json differs from its frozen sha256")
        return
    P = dict(name="protocol_t6", frozen_at_local=datetime.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %z"),
             label="CARLA Town05 junction idx14, API perception (no camera), heavy traffic",
             policies=POLICIES, seeds="3200-3219 (fresh; no tuning)", runner=RUNNER, run_args=" ".join(ARGS) + " (no weather preset, no noise; same flags as P2 except --n-traffic 40 and --inflow 0.5)",
             variant_params_file=PARAMS, variant_params_sha256=sha(PARAMS),
             gridlock_run="box_jam_s > 0 (junction box blocked for at least one control step); also reported: ambulance not crossed within the run",
             metrics=METRICS, pairs=[dict(a=a, b=b) for a, b in PAIRS],
             stats="paired by seed, mean difference, 95% bootstrap, 4000 resamples; gridlock counts reported as counts, not tested",
             limits=["one junction, one demand level (heavy), one weather, API perception",
                     "n-traffic 40 yields about 36 spawned vehicles (spawn-point limit); inflow 0.5 is not a measured saturation flow",
                     "gridlock may come from CARLA Traffic Manager behaviour (box blocking) rather than from the signal policy: compare policies, do not read absolute rates",
                     "amb_stopped_s in a run where the ambulance never crossed counts stopped time until the end of the run"])
    open("protocol_t6.json", "w", encoding="utf-8", newline="\n").write(json.dumps(P, indent=1))
    open("protocol_t6.sha256", "w").write(sha("protocol_t6.json"))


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
    for f in (RUNNER, PARAMS):
        if not os.path.exists(f):
            sys.exit("ABORT: missing " + f)
    ps = "protocol_p2_v2_params.sha256"
    if os.path.exists(ps) and sha(PARAMS) != open(ps).read().split()[0]:
        sys.exit("ABORT: %s differs from its frozen sha256" % PARAMS)
    h = subprocess.run([PY, RUNNER, "--help"], capture_output=True, text=True)
    if h.returncode != 0 or "--blocker-gap" not in h.stdout:
        sys.exit("ABORT: %s does not start:\n%s" % (RUNNER, (h.stdout + h.stderr)[-600:]))


def run_one(pol, seed):
    os.makedirs(OUT, exist_ok=True)
    out = os.path.join(OUT, "%s_s%d.jsonl" % (pol, seed))
    if os.path.exists(out) and os.path.getsize(out) > 0:
        return
    env = dict(os.environ); env["P2_VARIANT_PARAMS"] = os.path.abspath(PARAMS)
    for attempt in (1, 2):
        if not carla_ok() or STATE["n"] >= 8:
            start_carla(); STATE["n"] = 0
        cmd = [PY, "-u", RUNNER, "--policies", pol, "--seeds", str(seed)] + ARGS + ["--out", out]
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
        open("pipeline_t6/ABORTED.txt", "w").write("3 consecutive runs without output; last: %s seed %d; see %s\n" % (pol, seed, out.replace(".jsonl", ".log")))
        sys.exit("ABORT: 3 consecutive runs without output (see t6_runs/*.log)")


def mean(x): return sum(x) / len(x)


def boot(d, n=4000):
    rng = random.Random(0); k = len(d)
    ms = sorted(mean([d[rng.randrange(k)] for _ in range(k)]) for _ in range(n))
    return ms[int(0.025 * n)], ms[int(0.975 * n)]


def last_rec(p): return json.loads(open(p, encoding="utf-8").read().strip().splitlines()[-1])


def load():
    R = {}
    for p in POLICIES:
        for s in SEEDS:
            f = os.path.join(OUT, "%s_s%d.jsonl" % (p, s))
            if os.path.exists(f) and os.path.getsize(f) > 0:
                R.setdefault(p, {})[s] = last_rec(f)
    return R


def report():
    R = load()
    L = ["# T6 - heavy traffic (n-traffic 40, inflow 0.5), API perception, CARLA", "",
         "Generated %s. protocol_t6.json sha256 %s... Seeds 3200-3219. Gridlock run = box_jam_s > 0. Absolute gridlock rates may reflect CARLA Traffic Manager box blocking; compare policies." % (time.strftime("%Y-%m-%d %H:%M"), sha("protocol_t6.json")[:12] if os.path.exists("protocol_t6.json") else "?"), "",
         "## Policies (means over runs)", ""]
    cols = METRICS
    L += ["| policy | runs | amb crossed | gridlock runs | amb_stopped median (s) | " + " | ".join(cols) + " |", "|---|---|---|---|---|" + "---|" * len(cols)]
    for p, rs in R.items():
        v = list(rs.values())
        med = sorted(r["amb_stopped_s"] for r in v); med = med[(len(med) - 1) // 2]
        cells = ["%.3f" % mean([r[c] for r in v if r.get(c) is not None]) if any(r.get(c) is not None for r in v) else "-" for c in cols]
        L.append("| %s | %d | %d | %d | %.1f | %s |" % (p, len(v), sum(1 for r in v if r.get("amb_crossed")), sum(1 for r in v if (r.get("box_jam_s") or 0) > 0), med, " | ".join(cells)))
    L += ["", "## Paired differences a - b (mean [95% bootstrap]; an interval containing 0 is 'difference not detected', not 'equal')", ""]
    for a, b in PAIRS:
        if a not in R or b not in R:
            L.append("- %s - %s: no data" % (a, b)); continue
        seeds = sorted(set(R[a]) & set(R[b]))
        cells = []
        for m in METRICS:
            d = [R[a][s][m] - R[b][s][m] for s in seeds if R[a][s].get(m) is not None and R[b][s].get(m) is not None]
            if len(d) >= 2:
                lo, hi = boot(d); cells.append("%s %+.3f [%+.3f, %+.3f]" % (m, mean(d), lo, hi))
        L.append("- **%s - %s** (n=%d): %s" % (a, b, len(seeds), "; ".join(cells)))
    L += ["", "## Gridlock seeds (box_jam_s > 0) per policy", ""]
    for p, rs in R.items():
        L.append("- %s: %s" % (p, sorted(s for s, r in rs.items() if (r.get("box_jam_s") or 0) > 0)))
    L.append("")
    open("REPORT_T6_carla.md", "w", encoding="utf-8", newline="\n").write("\n".join(L) + "\n")
    print("report written: REPORT_T6_carla.md", flush=True)


def main():
    preflight()
    freeze()
    jobs = [(p, s) for s in SEEDS for p in POLICIES]
    os.makedirs("pipeline_t6", exist_ok=True)
    for k, (p, s) in enumerate(jobs):
        open("pipeline_t6/status.txt", "w").write("%s | run %d/%d %s seed %d\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), k + 1, len(jobs), p, s))
        run_one(p, s)
    report()
    open("pipeline_t6/done.txt", "w").write("done")
    print("T6 DONE", flush=True)


if __name__ == "__main__":
    main()
