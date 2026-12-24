"""T7 CARLA screening (unattended, resumable): response of max-pressure to its three timing parameters (min_green, max_green, switch margin) at two demand levels.
This is a SCREENING DESIGN, not tuning: 13 configurations (default MP, the frozen v4 values, 11 Latin-hypercube points from RNG seed 7) x 2 levels x 10 fresh seeds (3300-3309).
Questions: does the switch margin matter; does the ranking of configurations at moderate demand carry over to heavy demand (rank correlation); how big are the effects against the noise.
No emergency layer is involved (plain max-pressure family). API perception. Run with the carla_venv python from phase2_bridge."""
import datetime, hashlib, json, os, random, socket, subprocess, sys, time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)
PY = sys.executable
CARLA_EXE = r"E:\CarlaUE4\CarlaUE4.exe"
RUNNER = "carla_runner_v5.py"
SEEDS = list(range(3300, 3310))
LEVELS = {"mod": ["--inflow", "0.25", "--n-traffic", "20", "--all-red", "2"], "heavy": ["--inflow", "0.5", "--n-traffic", "40", "--all-red", "2"]}
RANGES = dict(min_green=(6.0, 20.0), max_green=(30.0, 80.0), margin=(0.0, 6.0))
OUT = "t7_runs"
STATE = {"n": 0, "fails": 0}


def make_configs():
    rng = random.Random(7); n = 11
    cols = {}
    for k, (lo, hi) in RANGES.items():
        perm = list(range(n)); rng.shuffle(perm)
        cols[k] = [round(lo + (hi - lo) * (perm[i] + rng.random()) / n, 3) for i in range(n)]
    cfgs = {"ref": dict(min_green=10.0, max_green=60.0, margin=0.0), "v4": dict(min_green=6.684, max_green=72.28, margin=0.0)}
    for i in range(n):
        cfgs["c%02d" % i] = {k: cols[k][i] for k in RANGES}
    return cfgs


CFGS = make_configs()


def j_normal(r): return r["norm_stopped_s_per_veh"] + 0.1 * r["max_wait_s"]


def sha(p): return hashlib.sha256(open(p, "rb").read()).hexdigest()


def freeze():
    if os.path.exists("protocol_t7.json"):
        if sha("protocol_t7.json") != open("protocol_t7.sha256").read().split()[0]:
            sys.exit("ABORT: protocol_t7.json differs from its frozen sha256")
        return
    P = dict(name="protocol_t7", frozen_at_local=datetime.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %z"),
             label="CARLA Town05 junction idx14, API perception, plain max-pressure family (no emergency layer)", runner=RUNNER,
             policy="mp_sm: switch only if pressure(other) > pressure(current) + margin (queued vehicles), after min_green; forced switch at max_green",
             configs=CFGS, ranges=RANGES, lhs_rng_seed=7, seeds="3300-3309 (fresh)", levels={k: " ".join(v) for k, v in LEVELS.items()},
             J_normal="norm_stopped_s_per_veh + 0.1 * max_wait_s (defined here for this screening; not the P2 J)",
             metrics=["J_normal", "norm_stopped_s_per_veh", "max_wait_s", "norm_crossed_per_min", "switches_per_h", "box_jam_s", "gridlock run = box_jam_s > 0"],
             stats="paired by seed against ref, mean difference, 95% bootstrap 4000; Spearman rank correlation of per-configuration mean J_normal between levels; least-squares main effects on standardized parameters (descriptive, 13 points, no interval)",
             limits=["10 seeds per cell: intervals will be wide; this screens, it does not select a controller",
                     "one junction, two demand levels, one weather, API perception",
                     "gridlock in heavy traffic is largely seed-driven (T6); J_normal in heavy includes gridlock seeds; a gridlock-free-seed view is reported as exploratory (chosen by outcome)",
                     "no configuration here is a candidate for deployment; nothing is tuned on these seeds"])
    open("protocol_t7.json", "w", encoding="utf-8", newline="\n").write(json.dumps(P, indent=1))
    open("protocol_t7.sha256", "w").write(sha("protocol_t7.json"))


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
        open("pipeline_t7/ABORTED.txt", "w").write("3 consecutive runs without output; last: %s %s seed %d; see %s\n" % (cfg, level, seed, out.replace(".jsonl", ".log")))
        sys.exit("ABORT: 3 consecutive runs without output (see t7_runs/*.log)")


def mean(x): return sum(x) / len(x)


def boot(d, n=4000):
    rng = random.Random(0); k = len(d)
    ms = sorted(mean([d[rng.randrange(k)] for _ in range(k)]) for _ in range(n))
    return ms[int(0.025 * n)], ms[int(0.975 * n)]


def last_rec(p): return json.loads(open(p, encoding="utf-8").read().strip().splitlines()[-1])


def load():
    R = {lv: {} for lv in LEVELS}
    for lv in LEVELS:
        for c in CFGS:
            for s in SEEDS:
                f = os.path.join(OUT, "%s_%s_s%d.jsonl" % (c, lv, s))
                if os.path.exists(f) and os.path.getsize(f) > 0:
                    r = last_rec(f); r["J"] = j_normal(r); R[lv].setdefault(c, {})[s] = r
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
    num = sum((x - ma) * (y - mb) for x, y in zip(ra, rb)); den = (sum((x - ma) ** 2 for x in ra) * sum((y - mb) ** 2 for y in rb)) ** 0.5
    return num / den if den else float("nan")


def report():
    R = load()
    L = ["# T7 - max-pressure timing parameters: screening at two demand levels (CARLA)", "",
         "Generated %s. protocol_t7.json sha256 %s... Seeds 3300-3309 (10 per cell). J_normal = norm_stopped_s_per_veh + 0.1 * max_wait_s. Screening only: nothing here selects a controller." % (time.strftime("%Y-%m-%d %H:%M"), sha("protocol_t7.json")[:12] if os.path.exists("protocol_t7.json") else "?"), ""]
    means = {lv: {} for lv in LEVELS}
    for lv in LEVELS:
        L += ["## Level: %s (%s)" % (lv, " ".join(LEVELS[lv])), "",
              "| config | min_green | max_green | margin | runs | J_normal | norm_stopped | max_wait | crossed/min | switches/h | gridlock runs | J - ref [95%] (n) |", "|---|---|---|---|---|---|---|---|---|---|---|---|"]
        ref = R[lv].get("ref", {})
        for c in CFGS:
            rs = R[lv].get(c, {})
            if not rs:
                continue
            v = list(rs.values()); means[lv][c] = mean([r["J"] for r in v])
            seeds = sorted(set(rs) & set(ref)); d = [rs[s]["J"] - ref[s]["J"] for s in seeds]
            cmp_ = "%+.2f [%+.2f, %+.2f] (%d)" % ((mean(d),) + boot(d) + (len(d),)) if len(d) >= 2 and c != "ref" else "-"
            L.append("| %s | %.2f | %.2f | %.2f | %d | %.2f | %.2f | %.1f | %.2f | %.0f | %d | %s |" % (
                c, CFGS[c]["min_green"], CFGS[c]["max_green"], CFGS[c]["margin"], len(v), means[lv][c], mean([r["norm_stopped_s_per_veh"] for r in v]), mean([r["max_wait_s"] for r in v]),
                mean([r["norm_crossed_per_min"] for r in v]), mean([r["switches_per_h"] for r in v]), sum(1 for r in v if (r.get("box_jam_s") or 0) > 0), cmp_))
        L.append("")
    L += ["## Transfer of the ranking between levels", ""]
    common = [c for c in CFGS if c in means["mod"] and c in means["heavy"]]
    if len(common) >= 4:
        L.append("- Spearman rank correlation of per-configuration mean J_normal, mod vs heavy: **%.2f** over %d configurations (10 seeds each; with 13 points |rho| below about 0.56 is not distinguishable from 0)." % (spearman([means["mod"][c] for c in common], [means["heavy"][c] for c in common]), len(common)))
    L += ["", "## Main effects (least squares on standardized parameters, descriptive; 13 points, no interval)", ""]
    for lv in LEVELS:
        cs = [c for c in CFGS if c in means[lv]]
        if len(cs) < 6:
            continue
        X = np.array([[CFGS[c][k] for k in RANGES] for c in cs], float); mu, sd = X.mean(0), X.std(0); sd[sd == 0] = 1
        A = np.column_stack([np.ones(len(cs)), (X - mu) / sd]); y = np.array([means[lv][c] for c in cs])
        beta = np.linalg.lstsq(A, y, rcond=None)[0]
        L.append("- %s: J_normal change per +1 SD of %s" % (lv, "; ".join("%s %+.2f" % (k, b) for k, b in zip(RANGES, beta[1:]))))
    L += ["", "## Gridlock-free seeds view (exploratory: seeds chosen by outcome)", ""]
    for lv in LEVELS:
        free = [s for s in SEEDS if all(((R[lv][c].get(s) or {}).get("box_jam_s") or 0) == 0 and s in R[lv].get(c, {}) for c in CFGS if c in R[lv])]
        ref = R[lv].get("ref", {})
        L.append("- %s: %d seeds without gridlock in any configuration: %s" % (lv, len(free), free))
        if len(free) >= 3:
            for c in CFGS:
                if c in R[lv] and c != "ref":
                    d = [R[lv][c][s]["J"] - ref[s]["J"] for s in free]
                    L.append("  - %s - ref: %+.2f [%+.2f, %+.2f] (n=%d)" % ((c, mean(d)) + boot(d) + (len(d),)))
    L.append("")
    open("REPORT_T7_carla.md", "w", encoding="utf-8", newline="\n").write("\n".join(L) + "\n")
    print("report written: REPORT_T7_carla.md", flush=True)


def main():
    preflight()
    freeze()
    jobs = [(c, lv, s) for s in SEEDS for lv in LEVELS for c in CFGS]
    os.makedirs("pipeline_t7", exist_ok=True)
    for k, (c, lv, s) in enumerate(jobs):
        open("pipeline_t7/status.txt", "w").write("%s | run %d/%d %s %s seed %d\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), k + 1, len(jobs), c, lv, s))
        run_one(c, lv, s)
    report()
    open("pipeline_t7/done.txt", "w").write("done")
    print("T7 DONE", flush=True)


if __name__ == "__main__":
    main()
