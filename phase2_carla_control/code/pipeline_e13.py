"""E13 CARLA experiment (unattended, resumable; carla_venv python from phase2_bridge): do vehicle-level information (moving vehicles approaching the stop line) and predictive/actuated logic beat the best
simple baseline (v4 timing, queue-pressure), and does a box-clearance interlock remove gridlock? API perception = ground truth (UPPER BOUND for what a camera could give; E12b shows a tracker queue is not yet
controller-ready at light load). Seeds 4000-4029 (fresh). Normal-traffic comparison only: the candidates run with the emergency overlay OFF, like ref and v4 (amb outcomes are not evaluated here).
Arms (all with v4's timing bounds min 6.684 / max 72.28 unless noted; model constants MEASURED in E13-D: saturation headway h = 1.5 s, start-up 2.0 s, crossing speed 4.8 m/s, lost time 5 s):
  ref     queue-pressure, 10/60 (reference of T8-T10)         v4     queue-pressure, 6.684/72.28 (current best simple baseline)
  mp_arr  same rule, pressure counts stopped + moving vehicles with ETA <= 6 s (information only)        va   vehicle-actuated gap-out/max-out, passage 3 s
  mpc     delay-rollout predictive controller (horizon 40 s)                                            v4_il  v4 + box-clearance interlock (extend all-red while a vehicle is stopped in the box, <= 8 s), hi2 and heavy only
PRIMARY (fixed in advance): for X in {mp_arr, va, mpc}: mod and hi2: upper 95% bound of paired J_normal (X - v4) < 0; heavy: upper bound <= +2.0 (non-inferiority; low power expected: gridlock-driven noise).
v4_il: upper 95% bound of paired J_normal (v4_il - v4) at heavy < 0. Decomposition: mp_arr - v4 = information, mpc - mp_arr = algorithm."""
import datetime, hashlib, json, os, random, socket, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__)); os.chdir(HERE)
PY = sys.executable
CARLA_EXE = r"E:\CarlaUE4\CarlaUE4.exe"
RUNNER = "carla_runner_v10.py"
REF = dict(min_green=10.0, max_green=60.0, margin=0.0, beta=0.0)
V4 = dict(min_green=6.684, max_green=72.28, margin=0.0, beta=0.0)
T4 = dict(min_green=6.684, max_green=72.28, emergency=False)
CFG = {"mp_arr": dict(T4, t_pred=6.0),
       "va": dict(T4, passage=3.0, det_range=50.0, dz_protect=True, opp_eta=10.0),
       "mpc": dict(T4, horizon=40.0, lost=5.0, h=1.5, u=2.0, tail=10.0, w_max=0.1, margin=0.5, v_min=2.5, det_range=70.0, zone=20.0, lam_tau=30.0, v_free0=4.8, dz_protect=True)}
LEVELS = {"mod": ["--inflow", "0.25", "--n-traffic", "20", "--all-red", "2"], "hi2": ["--inflow", "0.4", "--n-traffic", "30", "--all-red", "2"], "heavy": ["--inflow", "0.5", "--n-traffic", "40", "--all-red", "2"]}
ARMS = ["mpc", "va", "mp_arr", "v4", "ref", "v4_il"]
ARM_LEVELS = {a: ["mod", "hi2", "heavy"] for a in ARMS}; ARM_LEVELS["v4_il"] = ["hi2", "heavy"]
SEEDS = list(range(4000, 4030))
OUT = "e13_runs"
TOTAL = sum(len(v) for v in ARM_LEVELS.values()) * len(SEEDS)
STATE = {"n": 0, "fails": 0, "done": 0}


def sha(p): return hashlib.sha256(open(p, "rb").read()).hexdigest()
def mean(x): return sum(x) / len(x)


def freeze():
    if os.path.exists("protocol_e13.json"):
        if sha("protocol_e13.json") != open("protocol_e13.sha256").read().split()[0]:
            sys.exit("ABORT: protocol_e13.json differs from its frozen sha256")
        return
    cal = json.load(open("e13_calibration.json")) if os.path.exists("e13_calibration.json") else None
    P = dict(name="protocol_e13", frozen_at_local=datetime.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %z"), runner=RUNNER, seeds="4000-4029 (fresh)",
             levels={k: " ".join(v) for k, v in LEVELS.items()}, arms={a: ARM_LEVELS[a] for a in ARMS}, ref=REF, v4=V4, candidate_configs=CFG, calibration_source=cal,
             calibration_note="h = 1.5 s, start-up 2.0 s, v_free 4.8 m/s from E13-D (heavy, all-red 2): measured, not tuned on outcomes; lost = yellow 3 + all-red 2 = 5 s",
             primary=["for X in {mp_arr, va, mpc}: mod and hi2: upper 95% bound of paired J_normal (X - v4) < 0; heavy: upper bound <= +2.0", "v4_il: upper 95% bound of paired J_normal (v4_il - v4) at heavy < 0"],
             J_normal="norm_stopped_s_per_veh + 0.1 * max_wait_s", secondary=["norm_stopped_veh_mean (time-average stopped vehicles, uncensored)", "norm_crossed_per_min", "box_jam_s", "gridlock runs (box_jam_s > 0)", "il_ext_steps"],
             stats="paired by seed, mean difference, 95% bootstrap 4000",
             limits=["vehicle lists come from the CARLA API (ground truth): an upper bound for camera-based sensing", "emergency overlay OFF for all arms: this is the normal-traffic comparison",
                     "one junction, ClearNoon default, three load levels given by flags (not measured saturation)", "E13-D: even the heavy level uses roughly a third of the junction's measured capacity; delay there is dominated by gridlock events",
                     "candidate code ran on CARLA for the first time in this experiment (offline tests only before)"])
    open("protocol_e13.json", "w", encoding="utf-8", newline="\n").write(json.dumps(P, indent=1))
    open("protocol_e13.sha256", "w").write(sha("protocol_e13.json"))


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
    for f in (RUNNER, "e13_core.py", "junction_spec_town05_idx14.json"):
        if not os.path.exists(f):
            sys.exit("ABORT: missing " + f)
    h = subprocess.run([PY, RUNNER, "--help"], capture_output=True, text=True)
    if h.returncode != 0 or "--box-interlock" not in h.stdout:
        sys.exit("ABORT: %s does not start or lacks --box-interlock:\n%s" % (RUNNER, (h.stdout + h.stderr)[-600:]))


def run_one(arm, level, seed):
    d = os.path.join(OUT, "%s_%s" % (arm, level)); os.makedirs(d, exist_ok=True)
    out = os.path.join(d, "s%d.jsonl" % seed)
    STATE["done"] += 1
    os.makedirs("pipeline_e13", exist_ok=True)
    open("pipeline_e13/status.txt", "w").write("%s | job %d/%d %s %s seed %d\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), min(STATE["done"], TOTAL), TOTAL, arm, level, seed))
    if os.path.exists(out) and os.path.getsize(out) > 0:
        return
    env = dict(os.environ)
    if arm in CFG:
        policy, flags = arm, LEVELS[level]; env["E13_CFG"] = json.dumps(CFG[arm])
    else:
        policy, flags = "mp_sm", LEVELS[level] + (["--box-interlock", "8"] if arm == "v4_il" else []); env["P7_MP_CFG"] = json.dumps(REF if arm == "ref" else V4)
    for attempt in (1, 2):
        if not carla_ok() or STATE["n"] >= 8:
            start_carla(); STATE["n"] = 0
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
        open("pipeline_e13/ABORTED.txt", "w").write("3 consecutive runs without output; last: %s %s seed %d; see %s\n" % (arm, level, seed, out.replace(".jsonl", ".log")))
        sys.exit("ABORT: 3 consecutive runs without output")


def boot(d, n=4000):
    rng = random.Random(0); k = len(d)
    ms = sorted(mean([d[rng.randrange(k)] for _ in range(k)]) for _ in range(n))
    return ms[int(0.025 * n)], ms[int(0.975 * n)]


def rd(f):
    r = json.loads(open(f, encoding="utf-8").read().strip().splitlines()[-1]); r["J"] = r["norm_stopped_s_per_veh"] + 0.1 * r["max_wait_s"]; return r


def load(arm, level):
    out = {}
    for s in SEEDS:
        f = os.path.join(OUT, "%s_%s" % (arm, level), "s%d.jsonl" % s)
        if os.path.exists(f) and os.path.getsize(f) > 0:
            out[s] = rd(f)
    return out


def paired(a, b, key):
    seeds = sorted(set(a) & set(b)); d = [a[s][key] - b[s][key] for s in seeds if a[s].get(key) is not None and b[s].get(key) is not None]
    if len(d) < 2:
        return None
    lo, hi = boot(d); return mean(d), lo, hi, len(d)


def fmt(p): return "n/a" if p is None else "%+.3f [%+.3f, %+.3f]" % p[:3]


def report():
    R = {(a, lv): load(a, lv) for a in ARMS for lv in ARM_LEVELS[a]}
    L = ["# E13 - information and predictive control vs the best simple baseline (CARLA, API vehicle lists = upper bound)", "",
         "Generated %s. protocol_e13.json sha256 %s... Seeds 4000-4029 (fresh). J_normal = norm_stopped + 0.1 * max_wait. All arms: emergency overlay OFF (normal-traffic comparison)." % (time.strftime("%Y-%m-%d %H:%M"), sha("protocol_e13.json")[:12]), "",
         "## Cells (means)", "", "| level | arm | runs | J | norm_stopped | max_wait | stopped_veh_mean | crossed/min | box_jam_s | gridlock runs | switches/h | il_ext_steps |", "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for lv in ("mod", "hi2", "heavy"):
        for a in ARMS:
            v = list(R.get((a, lv), {}).values())
            if v:
                il = [r["il_ext_steps"] for r in v if r.get("il_ext_steps") is not None]
                L.append("| %s | %s | %d | %.2f | %.2f | %.1f | %.2f | %.2f | %.1f | %d | %.0f | %s |" % (lv, a, len(v), mean([r["J"] for r in v]), mean([r["norm_stopped_s_per_veh"] for r in v]), mean([r["max_wait_s"] for r in v]),
                         mean([r["norm_stopped_veh_mean"] for r in v]), mean([r["norm_crossed_per_min"] for r in v]), mean([r["box_jam_s"] for r in v]), sum(1 for r in v if (r.get("box_jam_s") or 0) > 0), mean([r["switches_per_h"] for r in v]), "%.1f" % mean(il) if il else "-"))
    L += ["", "## Paired differences a - b (mean [95% bootstrap])", ""]
    pairs = [("ref", "v4"), ("mp_arr", "v4"), ("va", "v4"), ("mpc", "v4"), ("mpc", "mp_arr"), ("mpc", "va"), ("v4_il", "v4")]
    for lv in ("mod", "hi2", "heavy"):
        for a, b in pairs:
            if (a, lv) in R and (b, lv) in R:
                cells = ["%s %s" % (m, fmt(paired(R[(a, lv)], R[(b, lv)], m))) for m in ("J", "norm_stopped_s_per_veh", "max_wait_s", "norm_stopped_veh_mean", "norm_crossed_per_min", "box_jam_s")]
                L.append("- **%s: %s - %s**: %s" % (lv, a, b, "; ".join(cells)))
    L += ["", "## Pre-registered criteria", ""]
    for x in ("mp_arr", "va", "mpc"):
        res = []
        for lv, lim in (("mod", 0.0), ("hi2", 0.0), ("heavy", 2.0)):
            p = paired(R.get((x, lv), {}), R.get(("v4", lv), {}), "J")
            res.append("%s: %s" % (lv, "no data" if p is None else "upper %+.3f -> **%s**" % (p[2], "met" if p[2] < lim or (lim > 0 and p[2] <= lim) else "NOT met")))
        L.append("- %s vs v4 (superiority at mod/hi2, non-inferiority <= +2.0 at heavy): %s" % (x, "; ".join(res)))
    p = paired(R.get(("v4_il", "heavy"), {}), R.get(("v4", "heavy"), {}), "J")
    L.append("- v4_il vs v4 at heavy (upper bound < 0): %s" % ("no data" if p is None else "upper %+.3f -> **%s**" % (p[2], "met" if p[2] < 0 else "NOT met")))
    L.append("")
    open("REPORT_E13.md", "w", encoding="utf-8", newline="\n").write("\n".join(L) + "\n")
    print("report written: REPORT_E13.md", flush=True)


def main():
    preflight(); freeze()
    for s in SEEDS:
        for lv in ("mod", "hi2", "heavy"):
            for a in ARMS:
                if lv in ARM_LEVELS[a]:
                    run_one(a, lv, s)
    report()
    open("pipeline_e13/done.txt", "w").write("done")
    print("E13 DONE", flush=True)


if __name__ == "__main__":
    main()
