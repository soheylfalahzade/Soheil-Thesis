"""T10 CARLA experiment (unattended, resumable): does a downstream-aware pressure reduce gridlock / delay at high demand without harming moderate demand, and does exit-corridor occupancy
actually precede gridlock? Pressure of an approach = queue - beta * (slow vehicles in its straight-through exit corridor, ground truth from the CARLA API via exit_sense.py).
Configs: ref_d = default queue-pressure (min 10, max 60, margin 0, beta 0) with exit diagnostics ON (also a determinism check against the T8/T9 ref runs on the same seeds);
mpx = same timing, beta 1.0 (single pre-specified value, NOT tuned). Levels: mod (0.25/20), hi2 (0.4/30), heavy (0.5/40). Seeds 3400-3429 (same as T8/T9, so the T8/T9 ref runs are the paired baseline).
PRIMARY: paired J_normal, mpx - ref, at level heavy. NO-HARM criterion: upper 95% bound of paired J_normal, mpx - ref, at level mod is <= +0.5. API perception, no emergency layer.
Run with the carla_venv python from phase2_bridge. Needs carla_runner_v6.py and exit_sense.py."""
import datetime, hashlib, json, os, random, socket, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)
PY = sys.executable
CARLA_EXE = r"E:\CarlaUE4\CarlaUE4.exe"
RUNNER = "carla_runner_v6.py"
SEEDS = list(range(3400, 3430))
CFGS = {"ref_d": dict(min_green=10.0, max_green=60.0, margin=0.0, beta=0.0), "mpx": dict(min_green=10.0, max_green=60.0, margin=0.0, beta=1.0)}
LEVELS = {"mod": ["--inflow", "0.25", "--n-traffic", "20", "--all-red", "2"], "hi2": ["--inflow", "0.4", "--n-traffic", "30", "--all-red", "2"], "heavy": ["--inflow", "0.5", "--n-traffic", "40", "--all-red", "2"]}
CELLS = [("mpx", "mod"), ("ref_d", "hi2"), ("mpx", "hi2"), ("ref_d", "heavy"), ("mpx", "heavy")]
REF_ORIG = {"mod": "t8_runs", "heavy": "t8_runs", "hi2": "t9_runs"}
OUT = "t10_runs"
STATE = {"n": 0, "fails": 0}


def sha(p): return hashlib.sha256(open(p, "rb").read()).hexdigest()


def freeze():
    if os.path.exists("protocol_t10.json"):
        if sha("protocol_t10.json") != open("protocol_t10.sha256").read().split()[0]:
            sys.exit("ABORT: protocol_t10.json differs from its frozen sha256")
        return
    P = dict(name="protocol_t10", frozen_at_local=datetime.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %z"),
             label="CARLA Town05 junction idx14, API perception, queue-pressure family with straight-through exit term (no emergency layer)", runner=RUNNER,
             exit_sensing="exit_sense.py: slow (<3 m/s) vehicles in the straight-through exit corridor of each approach (40 m beyond the far stop line, lateral half-width 5 m, heading within 45 deg); ground truth from the CARLA API",
             configs=CFGS, cells=[list(c) for c in CELLS], levels={k: " ".join(v) for k, v in LEVELS.items()}, seeds="3400-3429 (same as T8/T9)",
             baseline="ref runs of T8 (mod, heavy) and T9 (hi2): same runner family (v5), same seeds; ref_d additionally measures exit occupancy and doubles as a determinism check",
             primary="paired J_normal (norm_stopped_s_per_veh + 0.1 * max_wait_s), mpx - ref, level heavy; 95% bootstrap 4000",
             no_harm="upper 95% bound of paired J_normal, mpx - ref, at level mod <= +0.5",
             secondary=["norm_stopped_s_per_veh", "max_wait_s", "norm_crossed_per_min", "box_jam_s", "amb_stopped_s", "gridlock runs (box_jam_s > 0)", "amb crossed"],
             diagnostic="in ref_d runs: exit_q_mean / exit_q_max / exit_q_before_jam (max over the 10 s before the first box-jam step) in gridlock vs non-gridlock runs; Spearman(exit_q_mean, box_jam_s) per level",
             limits=["only the straight-through exit of each approach is sensed; turning exits are not", "exit sensing is ground truth from the API, not from the camera",
                     "beta = 1.0 is a single pre-specified value, not tuned", "one junction, one weather, API perception, no emergency layer",
                     "levels are flag settings, not measured saturation", "ref baseline comes from earlier pipelines (T8/T9); ref_d reproduces it only if the simulation is deterministic (checked in the report)"])
    open("protocol_t10.json", "w", encoding="utf-8", newline="\n").write(json.dumps(P, indent=1))
    open("protocol_t10.sha256", "w").write(sha("protocol_t10.json"))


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
    for f in (RUNNER, "exit_sense.py", "junction_spec_town05_idx14.json"):
        if not os.path.exists(f):
            sys.exit("ABORT: missing " + f)
    h = subprocess.run([PY, RUNNER, "--help"], capture_output=True, text=True)
    if h.returncode != 0 or "--exit-diag" not in h.stdout:
        sys.exit("ABORT: %s does not start or lacks --exit-diag:\n%s" % (RUNNER, (h.stdout + h.stderr)[-600:]))
    for lv, d in REF_ORIG.items():
        if sum(1 for s in SEEDS if os.path.exists(os.path.join(d, "ref_%s_s%d.jsonl" % (lv, s)))) != len(SEEDS):
            sys.exit("ABORT: baseline runs ref_%s_s*.jsonl incomplete in %s" % (lv, d))


def run_one(cfg, level, seed):
    os.makedirs(OUT, exist_ok=True)
    out = os.path.join(OUT, "%s_%s_s%d.jsonl" % (cfg, level, seed))
    if os.path.exists(out) and os.path.getsize(out) > 0:
        return
    env = dict(os.environ); env["P7_MP_CFG"] = json.dumps(CFGS[cfg])
    for attempt in (1, 2):
        if not carla_ok() or STATE["n"] >= 8:
            start_carla(); STATE["n"] = 0
        cmd = [PY, "-u", RUNNER, "--policies", "mp_sm", "--seeds", str(seed), "--exit-diag"] + LEVELS[level] + ["--out", out]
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
        open("pipeline_t10/ABORTED.txt", "w").write("3 consecutive runs without output; last: %s %s seed %d; see %s\n" % (cfg, level, seed, out.replace(".jsonl", ".log")))
        sys.exit("ABORT: 3 consecutive runs without output (see t10_runs/*.log)")


def mean(x): return sum(x) / len(x)


def boot(d, n=4000):
    rng = random.Random(0); k = len(d)
    ms = sorted(mean([d[rng.randrange(k)] for _ in range(k)]) for _ in range(n))
    return ms[int(0.025 * n)], ms[int(0.975 * n)]


def rd(f):
    r = json.loads(open(f, encoding="utf-8").read().strip().splitlines()[-1]); r["J_normal"] = r["norm_stopped_s_per_veh"] + 0.1 * r["max_wait_s"]; return r


def load():
    R = {}
    for lv in LEVELS:
        for c in ("ref", "ref_d", "mpx"):
            for s in SEEDS:
                f = os.path.join(REF_ORIG[lv], "ref_%s_s%d.jsonl" % (lv, s)) if c == "ref" else os.path.join(OUT, "%s_%s_s%d.jsonl" % (c, lv, s))
                if os.path.exists(f) and os.path.getsize(f) > 0:
                    R.setdefault((c, lv), {})[s] = rd(f)
    return R


def ranks(x):
    o = sorted(range(len(x)), key=lambda i: x[i]); r = [0.0] * len(x); i = 0
    while i < len(o):
        j = i
        while j + 1 < len(o) and x[o[j + 1]] == x[o[i]]:
            j += 1
        for k in range(i, j + 1):
            r[o[k]] = (i + j) / 2.0 + 1
        i = j + 1
    return r


def spearman(a, b):
    ra, rb = ranks(a), ranks(b); ma, mb = mean(ra), mean(rb)
    den = (sum((x - ma) ** 2 for x in ra) * sum((y - mb) ** 2 for y in rb)) ** 0.5
    return sum((x - ma) * (y - mb) for x, y in zip(ra, rb)) / den if den else float("nan")


def fm(v, f="%.2f"): return f % v if v is not None else "-"


def report():
    R = load()
    L = ["# T10 - downstream-aware pressure (straight-through exit term) and exit occupancy before gridlock (CARLA)", "",
         "Generated %s. protocol_t10.json sha256 %s... Seeds 3400-3429. ref = T8/T9 runs; ref_d = same controller with exit diagnostics (determinism check); mpx = beta 1.0. PRIMARY: J_normal mpx - ref at heavy. NO-HARM: upper bound at mod <= +0.5." % (
             time.strftime("%Y-%m-%d %H:%M"), sha("protocol_t10.json")[:12] if os.path.exists("protocol_t10.json") else "?"), "", "## Cells (means)", "",
         "| level | config | runs | J_normal | norm_stopped | max_wait | crossed/min | box_jam_s | gridlock runs | amb crossed | exit_q_mean | exit_q_max | exit_q_before_jam (gridlock runs) |", "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for lv in LEVELS:
        for c in ("ref", "ref_d", "mpx"):
            v = list(R.get((c, lv), {}).values())
            if not v:
                continue
            ex = lambda k: [r[k] for r in v if r.get(k) is not None]
            bj = ex("exit_q_before_jam")
            L.append("| %s | %s | %d | %.2f | %.2f | %.1f | %.2f | %.1f | %d | %d | %s | %s | %s |" % (lv, c, len(v), mean([r["J_normal"] for r in v]), mean([r["norm_stopped_s_per_veh"] for r in v]), mean([r["max_wait_s"] for r in v]),
                     mean([r["norm_crossed_per_min"] for r in v]), mean([r["box_jam_s"] for r in v]), sum(1 for r in v if (r.get("box_jam_s") or 0) > 0), sum(1 for r in v if r.get("amb_crossed")),
                     fm(mean(ex("exit_q_mean")) if ex("exit_q_mean") else None), fm(mean(ex("exit_q_max")) if ex("exit_q_max") else None), fm(mean(bj) if bj else None)))
    L += ["", "## Determinism check: ref_d - ref (same controller, same seeds; only diagnostics differ)", ""]
    for lv in ("hi2", "heavy"):
        a, b = R.get(("ref_d", lv), {}), R.get(("ref", lv), {})
        seeds = sorted(set(a) & set(b))
        if seeds:
            d = [a[s]["J_normal"] - b[s]["J_normal"] for s in seeds]
            L.append("- %s: %d seeds, identical J_normal on %d, mean |diff| %.4f, mean diff %+.4f" % (lv, len(seeds), sum(1 for x in d if abs(x) < 1e-9), mean([abs(x) for x in d]), mean(d)))
    L += ["", "## Paired mpx - ref (mean [95% bootstrap])", ""]
    for lv in LEVELS:
        a, b = R.get(("mpx", lv), {}), R.get(("ref", lv), {})
        seeds = sorted(set(a) & set(b))
        if len(seeds) < 2:
            continue
        cells = []
        for m in ("J_normal", "norm_stopped_s_per_veh", "max_wait_s", "norm_crossed_per_min", "box_jam_s", "amb_stopped_s"):
            d = [a[s][m] - b[s][m] for s in seeds if a[s].get(m) is not None and b[s].get(m) is not None]
            if len(d) >= 2:
                lo, hi = boot(d); tag = " (PRIMARY)" if (lv == "heavy" and m == "J_normal") else (" (NO-HARM)" if (lv == "mod" and m == "J_normal") else "")
                cells.append("%s%s %+.3f [%+.3f, %+.3f]" % (m, tag, mean(d), lo, hi))
                if lv == "mod" and m == "J_normal":
                    nh = hi <= 0.5
        L.append("- **%s** (n=%d): %s" % (lv, len(seeds), "; ".join(cells)))
        if lv == "mod" and "nh" in dir():
            L.append("  - no-harm criterion (upper bound <= +0.5): **%s**" % ("met" if nh else "NOT met"))
    L += ["", "## Exit occupancy and gridlock in ref_d runs (diagnostic)", ""]
    for lv in ("hi2", "heavy"):
        a = R.get(("ref_d", lv), {})
        if not a:
            continue
        g = [r for r in a.values() if (r.get("box_jam_s") or 0) > 0]; n = [r for r in a.values() if (r.get("box_jam_s") or 0) == 0]
        L.append("- %s: gridlock runs %d, others %d" % (lv, len(g), len(n)))
        for k in ("exit_q_mean", "exit_q_max", "exit_q_frac_ge4"):
            gv = [r[k] for r in g if r.get(k) is not None]; nv = [r[k] for r in n if r.get(k) is not None]
            L.append("  - %s: gridlock %s | no gridlock %s" % (k, fm(mean(gv) if gv else None, "%.3f"), fm(mean(nv) if nv else None, "%.3f")))
        bj = sorted(r["exit_q_before_jam"] for r in g if r.get("exit_q_before_jam") is not None)
        L.append("  - exit_q_before_jam in gridlock runs (sorted): %s" % bj)
        xs = [r["exit_q_mean"] for r in a.values() if r.get("exit_q_mean") is not None]; ys = [r["box_jam_s"] for r in a.values() if r.get("exit_q_mean") is not None]
        if len(xs) >= 5:
            L.append("  - Spearman(exit_q_mean, box_jam_s) over %d runs: %.2f" % (len(xs), spearman(xs, ys)))
    L.append("")
    open("REPORT_T10_carla.md", "w", encoding="utf-8", newline="\n").write("\n".join(L) + "\n")
    print("report written: REPORT_T10_carla.md", flush=True)


def main():
    preflight()
    freeze()
    jobs = [(c, lv, s) for s in SEEDS for (c, lv) in CELLS]
    os.makedirs("pipeline_t10", exist_ok=True)
    for k, (c, lv, s) in enumerate(jobs):
        open("pipeline_t10/status.txt", "w").write("%s | run %d/%d %s %s seed %d\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), k + 1, len(jobs), c, lv, s))
        run_one(c, lv, s)
    report()
    open("pipeline_t10/done.txt", "w").write("done")
    print("T10 DONE", flush=True)


if __name__ == "__main__":
    main()
