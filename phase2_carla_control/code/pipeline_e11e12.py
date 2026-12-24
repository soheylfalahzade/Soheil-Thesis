"""E11 + E12 CARLA experiments in one unattended, resumable pipeline (run with the carla_venv python from phase2_bridge).

E11 - timing parameters scheduled by the instantaneous queue load. Arms (queue-pressure family, API perception, no emergency layer): ref (10/60), v4 (6.684/72.28), sched = soft interpolation between
v4 (light load) and ref (heavy load) with w = clip((L - theta_lo)/(theta_hi - theta_lo), 0, 1), L = EMA(60 s) of the total queue the controller sees. theta is NOT tuned on the test seeds: a calibration phase
(ref, seeds 3400-3409, levels hi2 and heavy) measures the mean L at both levels; theta_lo = mean L at hi2 (where v4 helped in T9), theta_hi = midpoint of the mean L at hi2 and heavy. Test seeds 3500-3529 (fresh),
levels mod (0.25/20), hi2 (0.4/30), heavy (0.5/40).
E12 - queue of the camera approach A0 estimated from ByteTrack output and fed to the controller (other approaches stay API). Development phase (seeds 3700-3709, levels mod and heavy, estimates recorded but NOT
fed) chooses one of 6 estimator variants by pooled MAE against the API queue; test seeds 3600-3629, cells mod/ClearNoon, heavy/ClearNoon, mod/Fog; arms api (no camera) and trkq (camera + tracker, selected variant fed).
Detector/tracker server: port 5611 (run_det_trk.sh), started here. Order: smoke run (E12 dev seed 3700 mod) -> E11 calibration -> E11 test -> E11 report -> E12 dev -> E12 test -> E12 report."""
import datetime, hashlib, json, math, os, random, socket, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)
PY = sys.executable
CARLA_EXE = r"E:\CarlaUE4\CarlaUE4.exe"
RUNNER = "carla_runner_v7.py"
REF = dict(min_green=10.0, max_green=60.0, margin=0.0, beta=0.0)
V4 = dict(min_green=6.684, max_green=72.28, margin=0.0, beta=0.0)
LEVELS = {"mod": ["--inflow", "0.25", "--n-traffic", "20", "--all-red", "2"], "hi2": ["--inflow", "0.4", "--n-traffic", "30", "--all-red", "2"], "heavy": ["--inflow", "0.5", "--n-traffic", "40", "--all-red", "2"]}
CAL_SEEDS, E11_SEEDS, DEV_SEEDS, E12_SEEDS = list(range(3400, 3410)), list(range(3500, 3530)), list(range(3700, 3710)), list(range(3600, 3630))
E11_LEVELS, E11_ARMS = ["mod", "hi2", "heavy"], ["sched", "ref", "v4"]
E12_CELLS = [("mod", "ClearNoon"), ("heavy", "ClearNoon"), ("mod", "Fog")]
TRK = ["--track-port", "5611", "--track-hz", "5", "--track-queue", "--det-conf", "0.5"]
VARIANTS = ["m%d_l%d_t%g" % (n, lag, thr) for (n, lag) in ((3, 5), (5, 10)) for thr in (1.0, 1.5, 2.5)]
D_CAL, D_E11, D_DEV, D_E12 = "e11_runs/cal", "e11_runs/main", "e12_runs/dev", "e12_runs/main"
TOTAL = len(CAL_SEEDS) * 2 + len(E11_SEEDS) * 3 * 3 + len(DEV_SEEDS) * 2 + len(E12_SEEDS) * len(E12_CELLS) * 2
STATE = {"n": 0, "fails": 0, "done": 0}


def sha(p): return hashlib.sha256(open(p, "rb").read()).hexdigest()
def now(): return datetime.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %z")
def mean(x): return sum(x) / len(x)


def write_protocol(name, obj):
    path = name + ".json"
    if os.path.exists(path):
        if sha(path) != open(name + ".sha256").read().split()[0]:
            sys.exit("ABORT: %s differs from its frozen sha256" % path)
        return json.load(open(path, encoding="utf-8"))
    obj = dict(obj, name=name, frozen_at_local=now())
    open(path, "w", encoding="utf-8", newline="\n").write(json.dumps(obj, indent=1))
    open(name + ".sha256", "w").write(sha(path))
    return obj


def design_e11():
    return write_protocol("protocol_e11_design", dict(
        label="E11 scheduled timing parameters; CARLA Town05 idx14, API perception, queue-pressure family, no emergency layer", runner=RUNNER,
        arms=dict(ref=REF, v4=V4, sched="soft interpolation v4 (w=0) -> ref (w=1); w = clip((L-theta_lo)/(theta_hi-theta_lo),0,1); L = EMA(tau 60 s) of total queue seen by the controller"),
        levels={k: " ".join(v) for k, v in LEVELS.items()}, calibration="ref, seeds 3400-3409, levels hi2 and heavy: mean per-run q_ema60_mean; theta_lo = mean(hi2); theta_hi = (mean(hi2) + mean(heavy))/2; must satisfy theta_hi > theta_lo",
        test_seeds="3500-3529 (fresh)", J_normal="norm_stopped_s_per_veh + 0.1 * max_wait_s",
        criteria=["mod: upper 95% bound of paired J_normal (sched - v4) <= +0.5", "hi2: upper 95% bound of paired J_normal (sched - v4) <= +1.5",
                  "heavy: upper 95% bound of paired J_normal (sched - ref) <= +2.0 (expected to be inconclusive: heavy-level J is dominated by seed-driven gridlock, SD of paired differences about 14 in T8)"],
        secondary=["norm_stopped_s_per_veh", "max_wait_s", "norm_crossed_per_min", "box_jam_s", "gridlock runs (box_jam_s > 0)", "amb crossed", "sched_w_mean"],
        stats="paired by seed, mean difference, 95% bootstrap 4000",
        limits=["theta rule is a heuristic from one level contrast (T9: v4 better at 0.4/30, worse at 0.5/40)", "two parameter sets only; one junction; one weather; API perception", "levels are flag settings, not measured saturation"]))


def design_e12():
    return write_protocol("protocol_e12_design", dict(
        label="E12 queue of approach A0 from ByteTrack output fed to the controller; CARLA Town05 idx14", runner=RUNNER, controller=REF,
        estimator="queue_est.py: bottom-centre of confirmed tracks (conf >= 0.5) back-projected to the ground plane at the stop-line height; counted if inside the A0 queue region (<= 50 m behind the stop line, lateral <= 7 m) and stationary (median-position displacement < thr over lag frames); variants " + ", ".join(VARIANTS),
        development="seeds 3700-3709, levels mod and heavy, ClearNoon, estimates recorded not fed; choose the variant with the smallest pooled MAE vs the API queue of A0 (tie: smaller |bias|)",
        test_seeds="3600-3629", cells=[list(c) for c in E12_CELLS], arms=dict(api="no camera, API queues", trkq="camera + ByteTrack 5 fps; A0 queue from the selected variant, other approaches from the API"),
        endpoints=["queue accuracy of A0 (pooled MAE, bias, Pearson r) in trkq cells", "paired J_normal trkq - api per cell", "no-harm: upper 95% bound of paired J_normal (trkq - api) at mod/ClearNoon <= +0.5"],
        stats="paired by seed, mean difference, 95% bootstrap 4000",
        limits=["only approach A0 (the camera approach) is estimated; the other three come from the API", "ground-plane projection from a single camera; ground height from the map at the stop line",
                "stationary test needs a track history (an ID switch restarts it)", "the 'API queue' is the definition the controller always used (speed < 0.5 m/s, <= 50 m), not a human count",
                "estimator constants other than the variant are fixed in advance and not tuned"]))


# ---------------------------------------------------------------------------------- infrastructure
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


def det_alive(port):
    try:
        s = socket.create_connection(("127.0.0.1", port), timeout=10); s.sendall(b"PING")
        ok = s.recv(4) == b"PONG"; s.close(); return ok
    except Exception:
        return False


def ensure_tracker():
    if det_alive(5611):
        return
    subprocess.Popen(["wsl", "bash", "/mnt/c/Users/Admin/Documents/phase2_bridge/run_det_trk.sh"], creationflags=0x08000000)
    for _ in range(60):
        time.sleep(5)
        if det_alive(5611):
            return
    sys.exit("ABORT: tracker server on port 5611 did not come up")


def preflight():
    for f in (RUNNER, "queue_est.py", "vision_bridge_trk3.py", "vision_bridge_trk2.py", "vision_bridge_trk.py", "vision_bridge.py", "exit_sense.py", "run_det_trk.sh", "junction_spec_town05_idx14.json"):
        if not os.path.exists(f):
            sys.exit("ABORT: missing " + f)
    h = subprocess.run([PY, RUNNER, "--help"], capture_output=True, text=True)
    if h.returncode != 0 or "--track-queue" not in h.stdout:
        sys.exit("ABORT: %s does not start or lacks --track-queue:\n%s" % (RUNNER, (h.stdout + h.stderr)[-600:]))


def run_one(d, name, policy, env_extra, flags, seed, needs_tracker=False):
    os.makedirs(d, exist_ok=True)
    out = os.path.join(d, "%s_s%d.jsonl" % (name, seed))
    if os.path.exists(out) and os.path.getsize(out) > 0:
        return
    env = dict(os.environ); env.update(env_extra)
    for attempt in (1, 2):
        if not carla_ok() or STATE["n"] >= 8:
            start_carla(); STATE["n"] = 0
        if needs_tracker:
            ensure_tracker()
        cmd = [PY, "-u", RUNNER, "--policies", policy, "--seeds", str(seed)] + flags + ["--out", out]
        try:
            with open(out.replace(".jsonl", ".log"), "w") as lg:
                subprocess.run(cmd, stdout=lg, stderr=subprocess.STDOUT, env=env, timeout=1800)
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
        open("pipeline_e11e12/ABORTED.txt", "w").write("3 consecutive runs without output; last: %s seed %d in %s; see %s\n" % (name, seed, d, out.replace(".jsonl", ".log")))
        sys.exit("ABORT: 3 consecutive runs without output (see %s/*.log)" % d)


def status(msg):
    os.makedirs("pipeline_e11e12", exist_ok=True)
    STATE["done"] += 1
    open("pipeline_e11e12/status.txt", "w").write("%s | job %d/%d %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), min(STATE["done"], TOTAL), TOTAL, msg))


# ---------------------------------------------------------------------------------- jobs
def mp_env(cfg): return {"P7_MP_CFG": json.dumps(cfg)}


def job_cal(seed, level):
    status("E11 calibration ref %s seed %d" % (level, seed))
    run_one(D_CAL, "ref_%s" % level, "mp_sm", mp_env(REF), LEVELS[level], seed)


def job_e11(seed, level, arm, th):
    status("E11 %s %s seed %d" % (arm, level, seed))
    if arm == "sched":
        run_one(D_E11, "sched_%s" % level, "mp_sched", {"E11_CFG": json.dumps(dict(a=V4, b=REF, theta_lo=th["theta_lo"], theta_hi=th["theta_hi"], tau=60.0))}, LEVELS[level], seed)
    else:
        run_one(D_E11, "%s_%s" % (arm, level), "mp_sm", mp_env(REF if arm == "ref" else V4), LEVELS[level], seed)


def job_dev(seed, level):
    status("E12 dev trkq %s seed %d" % (level, seed))
    run_one(D_DEV, "dev_%s" % level, "mp_sm", dict(mp_env(REF), E12_QCFG="{}"), LEVELS[level] + ["--weather", "ClearNoon"] + TRK + ["--q-dev"], seed, needs_tracker=True)


def job_e12(seed, level, weather, arm, variant):
    tag = "%s_%s_%s" % (arm, level, weather)
    status("E12 %s seed %d" % (tag, seed))
    if arm == "api":
        run_one(D_E12, tag, "mp_sm", mp_env(REF), LEVELS[level] + ["--weather", weather], seed)
    else:
        run_one(D_E12, tag, "mp_sm", dict(mp_env(REF), E12_QCFG=json.dumps(dict(variant=variant))), LEVELS[level] + ["--weather", weather] + TRK, seed, needs_tracker=True)


# ---------------------------------------------------------------------------------- analysis helpers
def rd(f):
    r = json.loads(open(f, encoding="utf-8").read().strip().splitlines()[-1]); r["J"] = r["norm_stopped_s_per_veh"] + 0.1 * r["max_wait_s"]; return r


def load(d, name, seeds):
    out = {}
    for s in seeds:
        f = os.path.join(d, "%s_s%d.jsonl" % (name, s))
        if os.path.exists(f) and os.path.getsize(f) > 0:
            out[s] = rd(f)
    return out


def boot(d, n=4000):
    rng = random.Random(0); k = len(d)
    ms = sorted(mean([d[rng.randrange(k)] for _ in range(k)]) for _ in range(n))
    return ms[int(0.025 * n)], ms[int(0.975 * n)]


def paired(a, b, key):
    seeds = sorted(set(a) & set(b))
    d = [a[s][key] - b[s][key] for s in seeds if a[s].get(key) is not None and b[s].get(key) is not None]
    if len(d) < 2:
        return None
    lo, hi = boot(d); return mean(d), lo, hi, len(d)


def fmt(p): return "n/a" if p is None else "%+.3f [%+.3f, %+.3f]" % p[:3]


def pooled(runs, variant):
    keys = ("n", "sum_err", "sum_abs", "sum_sq", "sum_est", "sum_api", "sum_est2", "sum_api2", "sum_cross")
    s = {k: 0.0 for k in keys}
    for r in runs:
        q = (r.get("qest") or {}).get(variant)
        if q:
            for k in keys:
                s[k] += q[k]
    return s


def stats_of(s):
    n = s["n"]
    if not n:
        return None
    den = math.sqrt(max(n * s["sum_est2"] - s["sum_est"] ** 2, 0) * max(n * s["sum_api2"] - s["sum_api"] ** 2, 0))
    r = (n * s["sum_cross"] - s["sum_est"] * s["sum_api"]) / den if den > 0 else float("nan")
    return dict(n=int(n), mae=s["sum_abs"] / n, bias=s["sum_err"] / n, rmse=math.sqrt(s["sum_sq"] / n), r=r, mean_api=s["sum_api"] / n, mean_est=s["sum_est"] / n)


# ---------------------------------------------------------------------------------- calibration / selection
def calibrate():
    vals = {}
    for lv in ("hi2", "heavy"):
        runs = load(D_CAL, "ref_%s" % lv, CAL_SEEDS)
        vals[lv] = [r["q_ema60_mean"] for r in runs.values() if r.get("q_ema60_mean") is not None]
        if len(vals[lv]) < len(CAL_SEEDS):
            sys.exit("ABORT: calibration incomplete or q_ema60_mean missing at level " + lv)
    m_hi2, m_heavy = mean(vals["hi2"]), mean(vals["heavy"])
    lo, hi = m_hi2, 0.5 * (m_hi2 + m_heavy)
    if not hi > lo:
        open("pipeline_e11e12/ABORTED.txt", "w").write("calibration: mean L at heavy (%.3f) is not above hi2 (%.3f); theta_hi <= theta_lo\n" % (m_heavy, m_hi2))
        sys.exit("ABORT: calibration not separable")
    return write_protocol("protocol_e11", dict(design="protocol_e11_design.json", design_sha256=sha("protocol_e11_design.json"), theta_lo=lo, theta_hi=hi, tau=60.0,
                                                 calibration=dict(mean_L_hi2=m_hi2, mean_L_heavy=m_heavy, n_per_level=len(CAL_SEEDS), per_run_hi2=vals["hi2"], per_run_heavy=vals["heavy"])))


def select_variant():
    best = None; table = {}
    for v in VARIANTS:
        s = stats_of(pooled([r for lv in ("mod", "heavy") for r in load(D_DEV, "dev_%s" % lv, DEV_SEEDS).values()], v))
        table[v] = s
        if s and (best is None or (s["mae"], abs(s["bias"])) < (table[best]["mae"], abs(table[best]["bias"]))):
            best = v
    if best is None:
        sys.exit("ABORT: no estimator statistics in the development runs (qest missing)")
    return write_protocol("protocol_e12", dict(design="protocol_e12_design.json", design_sha256=sha("protocol_e12_design.json"), variant=best, dev_table=table))


# ---------------------------------------------------------------------------------- reports
def report_e11(th):
    R = {(a, lv): load(D_E11, "%s_%s" % (a, lv), E11_SEEDS) for a in E11_ARMS for lv in E11_LEVELS}
    L = ["# E11 - timing parameters scheduled by queue load (CARLA)", "",
         "Generated %s. protocol_e11.json sha256 %s... theta_lo %.3f, theta_hi %.3f (calibration mean L: hi2 %.3f, heavy %.3f). Test seeds 3500-3529. J_normal = norm_stopped + 0.1 * max_wait." % (
             time.strftime("%Y-%m-%d %H:%M"), sha("protocol_e11.json")[:12], th["theta_lo"], th["theta_hi"], th["calibration"]["mean_L_hi2"], th["calibration"]["mean_L_heavy"]), "",
         "## Cells (means)", "", "| level | arm | runs | J | norm_stopped | max_wait | crossed/min | box_jam_s | gridlock runs | amb crossed | L (q_ema60 mean) | w mean |", "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for lv in E11_LEVELS:
        for a in E11_ARMS:
            v = list(R[(a, lv)].values())
            if v:
                mw = [r["sched_w_mean"] for r in v if r.get("sched_w_mean") is not None]
                L.append("| %s | %s | %d | %.2f | %.2f | %.1f | %.2f | %.1f | %d | %d | %.2f | %s |" % (lv, a, len(v), mean([r["J"] for r in v]), mean([r["norm_stopped_s_per_veh"] for r in v]), mean([r["max_wait_s"] for r in v]),
                         mean([r["norm_crossed_per_min"] for r in v]), mean([r["box_jam_s"] for r in v]), sum(1 for r in v if (r.get("box_jam_s") or 0) > 0), sum(1 for r in v if r.get("amb_crossed")),
                         mean([r["q_ema60_mean"] for r in v]), "%.2f" % mean(mw) if mw else "-"))
    L += ["", "## Paired differences (mean [95% bootstrap])", ""]
    for lv in E11_LEVELS:
        for a, b in (("sched", "v4"), ("sched", "ref"), ("v4", "ref")):
            cells = ["%s %s" % (m, fmt(paired(R[(a, lv)], R[(b, lv)], m))) for m in ("J", "norm_stopped_s_per_veh", "max_wait_s", "norm_crossed_per_min", "box_jam_s")]
            L.append("- **%s: %s - %s**: %s" % (lv, a, b, "; ".join(cells)))
    L += ["", "## Pre-registered criteria", ""]
    for lv, a, b, lim in (("mod", "sched", "v4", 0.5), ("hi2", "sched", "v4", 1.5), ("heavy", "sched", "ref", 2.0)):
        p = paired(R[(a, lv)], R[(b, lv)], "J")
        L.append("- %s: upper bound of J (%s - %s) <= +%.1f: %s" % (lv, a, b, lim, "no data" if p is None else "**%s** (upper bound %+.3f)" % ("met" if p[2] <= lim else "NOT met", p[2])))
    L.append("")
    open("REPORT_E11.md", "w", encoding="utf-8", newline="\n").write("\n".join(L) + "\n")
    print("report written: REPORT_E11.md", flush=True)


def report_e12(pr):
    var = pr["variant"]
    L = ["# E12 - queue of approach A0 from ByteTrack output, fed to the controller (CARLA)", "",
         "Generated %s. protocol_e12.json sha256 %s... selected variant **%s** (development seeds 3700-3709, pooled MAE vs API queue). Test seeds 3600-3629. Only A0 is estimated; other approaches come from the API." % (time.strftime("%Y-%m-%d %H:%M"), sha("protocol_e12.json")[:12], var), "",
         "## Development: estimator variants (A0 queue, estimate - API; both in vehicles)", "", "| variant | steps | MAE | bias | RMSE | Pearson r | mean API | mean estimate |", "|---|---|---|---|---|---|---|---|"]
    for v, s in pr["dev_table"].items():
        if s:
            L.append("| %s%s | %d | %.3f | %+.3f | %.3f | %.3f | %.2f | %.2f |" % (v, " (selected)" if v == var else "", s["n"], s["mae"], s["bias"], s["rmse"], s["r"], s["mean_api"], s["mean_est"]))
    L += ["", "## Test cells (means over runs)", "", "| cell | arm | runs | J | norm_stopped | max_wait | crossed/min | box_jam_s | gridlock runs | amb crossed | ID switches (all) | steps with replaced queue |", "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    R = {}
    for lv, wx in E12_CELLS:
        for arm in ("api", "trkq"):
            R[(lv, wx, arm)] = load(D_E12, "%s_%s_%s" % (arm, lv, wx), E12_SEEDS)
            v = list(R[(lv, wx, arm)].values())
            if v:
                sw = [r["trk_id_switches_all"] for r in v if r.get("trk_id_switches_all") is not None]
                rp = [r["qest_replaced"] for r in v if r.get("qest_replaced") is not None]
                L.append("| %s/%s | %s | %d | %.2f | %.2f | %.1f | %.2f | %.1f | %d | %d | %s | %s |" % (lv, wx, arm, len(v), mean([r["J"] for r in v]), mean([r["norm_stopped_s_per_veh"] for r in v]), mean([r["max_wait_s"] for r in v]),
                         mean([r["norm_crossed_per_min"] for r in v]), mean([r["box_jam_s"] for r in v]), sum(1 for r in v if (r.get("box_jam_s") or 0) > 0), sum(1 for r in v if r.get("amb_crossed")),
                         "%.1f" % mean(sw) if sw else "-", "%.0f" % mean(rp) if rp else "-"))
    L += ["", "## Queue accuracy of the selected variant in the test cells (A0, estimate - API)", "", "| cell | steps | MAE | bias | RMSE | Pearson r | mean API | mean estimate |", "|---|---|---|---|---|---|---|---|"]
    for lv, wx in E12_CELLS:
        s = stats_of(pooled(R[(lv, wx, "trkq")].values(), var))
        if s:
            L.append("| %s/%s | %d | %.3f | %+.3f | %.3f | %.3f | %.2f | %.2f |" % (lv, wx, s["n"], s["mae"], s["bias"], s["rmse"], s["r"], s["mean_api"], s["mean_est"]))
    L += ["", "## Paired trkq - api (mean [95% bootstrap])", ""]
    for lv, wx in E12_CELLS:
        a, b = R[(lv, wx, "trkq")], R[(lv, wx, "api")]
        cells = ["%s %s" % (m, fmt(paired(a, b, m))) for m in ("J", "norm_stopped_s_per_veh", "max_wait_s", "norm_crossed_per_min", "box_jam_s")]
        L.append("- **%s/%s**: %s" % (lv, wx, "; ".join(cells)))
    p = paired(R[("mod", "ClearNoon", "trkq")], R[("mod", "ClearNoon", "api")], "J")
    L += ["", "## Pre-registered no-harm criterion", "", "- mod/ClearNoon: upper bound of J (trkq - api) <= +0.5: %s" % ("no data" if p is None else "**%s** (upper bound %+.3f)" % ("met" if p[2] <= 0.5 else "NOT met", p[2])), ""]
    open("REPORT_E12.md", "w", encoding="utf-8", newline="\n").write("\n".join(L) + "\n")
    print("report written: REPORT_E12.md", flush=True)


# ---------------------------------------------------------------------------------- main
def main():
    preflight()
    design_e11(); design_e12()
    job_dev(DEV_SEEDS[0], "mod")                                         # smoke run of the E12 code path first (counts as a development run)
    for s in CAL_SEEDS:
        for lv in ("hi2", "heavy"):
            job_cal(s, lv)
    th = calibrate()
    for s in E11_SEEDS:
        for lv in E11_LEVELS:
            for a in E11_ARMS:
                job_e11(s, lv, a, th)
    report_e11(th)
    open("pipeline_e11e12/e11_done.txt", "w").write("done")
    for s in DEV_SEEDS:
        for lv in ("mod", "heavy"):
            job_dev(s, lv)
    pr = select_variant()
    for s in E12_SEEDS:
        for lv, wx in E12_CELLS:
            for arm in ("trkq", "api"):
                job_e12(s, lv, wx, arm, pr["variant"])
    report_e12(pr)
    open("pipeline_e11e12/done.txt", "w").write("done")
    print("E11+E12 DONE", flush=True)


if __name__ == "__main__":
    main()
