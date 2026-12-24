"""E14 CARLA experiment (unattended, resumable). Chain: calibration gate -> (if passed, immediately) frozen protocol -> main run -> straight-only lock diagnosis -> report.
Question: with demand set as a measured fraction of the junction's saturation throughput (0.5 / 0.8 / 1.0), does the L1 candidate `va_g` (vehicle-actuated with advance detection + starvation guard)
beat realistic baselines (stop-bar actuated `act_sb`, Webster fixed-time `webster`, queue-pressure `v4`)? Vehicle lists = CARLA API (upper bound for a camera); emergency overlay OFF; no ambulance spawned.
Measurement: inflow stops at 240 s, the run continues (drain, <= 90 s) until the approach zones and the box are empty, so delay is not censored by vehicles still queued at the end.
PRIMARY (fixed before the first main run, in protocol_e14.json): norm_stopped_s_per_veh, paired by seed, va_g - X for X in {act_sb, v4, webster} at each of the 3 levels (9 tests): X is beaten when the mean difference < 0 and the Holm-adjusted
one-sided sign-flip p < 0.05. Everything else (J_normal, p95, lock counts, drain, throughput) is secondary/descriptive. The calibration gate: see gate_eval."""
import argparse, datetime, hashlib, json, math, os, random, socket, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__)); os.chdir(HERE)
PY = sys.executable
CARLA_EXE = r"E:\CarlaUE4\CarlaUE4.exe"
RUNNER = "carla_runner_v11.py"
OUT = "e14_runs"
PDIR = "pipeline_e14"
DUR, WARM, DRAIN = 240.0, 30.0, 90.0
BASE = ["--duration", str(DUR), "--warmup", str(WARM), "--drain", str(DRAIN), "--all-red", "2", "--cross-log", "--amb-t", "1000000", "--amb-jitter", "0"]
MING, MAXG = 6.684, 72.28
V4 = dict(min_green=MING, max_green=MAXG, margin=0.0, beta=0.0)
REF = dict(min_green=10.0, max_green=60.0, margin=0.0, beta=0.0)
T4 = dict(min_green=MING, max_green=MAXG, emergency=False)
CFG13 = {"va": dict(T4, passage=3.0, det_range=50.0, dz_protect=True, opp_eta=10.0),
         "mpc": dict(T4, horizon=40.0, lost=5.0, h=1.5, u=2.0, tail=10.0, w_max=0.1, margin=0.5, v_min=2.5, det_range=70.0, zone=20.0, lam_tau=30.0, v_free0=4.8, dz_protect=True)}
CFG14 = {"va_g": dict(T4, passage=3.0, det_range=50.0, dz_protect=True, opp_eta=10.0, wait_guard=40.0), "act_sb": dict(T4, gap=3.0, zone=9.0)}
ARMS_DEFAULT = ["va_g", "v4", "act_sb", "webster"]
ARMS_ALL = ["va_g", "va", "v4", "act_sb", "webster", "mpc", "ref"]
TARGETS = [("r50", 0.5), ("r80", 0.8), ("r100", 1.0)]
LADDER = [("L1", 0.2, 16, False), ("L2", 0.3, 22, False), ("L3", 0.4, 30, False), ("L4", 0.5, 40, False), ("L5", 0.7, 48, False), ("L6", 0.9, 56, False), ("L7", 1.2, 64, False), ("L8", 1.6, 72, True), ("L9", 2.2, 80, True)]
SAT = dict(inflow=3.0, n_traffic=100, any_spawn=True)
SAT_SEEDS, LAD_SEEDS, STRAIGHT_SEED = [4900, 4901, 4902, 4903], [4910, 4911], 4930
S_HEADWAY = 1.5            # measured in E13-D (saturation headway per approach stream, s)
LOST_PER_PHASE = 5.0       # yellow 3 + all-red 2
FAKE = None                # test hook: callable(policy, env, flags, seed) -> result dict
STATE = {"n": 0, "fails": 0, "t0": time.time(), "ran": 0, "total": 0, "done": 0}
LEVELS, WEBSTER, META = {}, {}, {}


def sha(p): return hashlib.sha256(open(p, "rb").read()).hexdigest()
def mean(x): return sum(x) / len(x)
def pct(x, q):
    s = sorted(x); k = (len(s) - 1) * q; i = int(math.floor(k)); j = min(i + 1, len(s) - 1); return s[i] + (s[j] - s[i]) * (k - i)


# ------------------------------------------------------------------ calibration logic (pure)
def in_tol(tg, rho): return (0.88 <= rho <= 1.35) if tg >= 1.0 else abs(rho - tg) <= 0.12


def gate_eval(C, sat_arr_rate, rungs, targets=TARGETS):
    """rungs: {name: dict(rho, arr_rate, params)}. Gate: saturation test really oversaturates (offered > 1.1 C); every target level has a distinct rung with rho within +-0.12 (1.0: 0.88 <= rho <= 1.35); rho strictly increasing."""
    msgs, chosen = [], {}
    if not (C and C > 0):
        return False, {}, ["capacity C is not positive"]
    if sat_arr_rate < 1.1 * C:
        msgs.append("saturation test did not oversaturate: offered %.2f veh/min vs C %.2f" % (sat_arr_rate, C))
    used = set()
    for lv, tg in targets:
        cands = sorted(((abs(r["rho"] - tg), n) for n, r in rungs.items() if n not in used))
        if not cands:
            msgs.append("no rung left for %s" % lv); continue
        n = cands[0][1]; r = rungs[n]; used.add(n)
        ok = in_tol(tg, r["rho"])
        if not ok:
            msgs.append("%s (target %.2f): best rung %s has rho %.2f - outside tolerance" % (lv, tg, n, r["rho"]))
        chosen[lv] = dict(rung=n, rho=r["rho"], arr_rate=r["arr_rate"], target=tg, **r["params"], arr_by_app=r.get("arr_by_app", {}))
    rh = [chosen[lv]["rho"] for lv, _ in targets if lv in chosen]
    if len(rh) == len(targets) and not all(rh[i] < rh[i + 1] for i in range(len(rh) - 1)):
        msgs.append("rho is not increasing over the levels: %s" % rh)
    return (not msgs), chosen, msgs


def webster_plan(rates_veh_s, phases, s=1.0 / S_HEADWAY, lost=LOST_PER_PHASE, min_green=MING):
    """Webster: critical flow ratio per phase y_p = max over its approaches of q/s; C0 = (1.5 L + 5)/(1 - Y), L = lost * n_phases, clamped to [30, 100]; green_i = (C0 - L) y_i / Y (>= min_green). Y capped at 0.9."""
    y = {p: max([rates_veh_s.get(a, 0.0) / s for a in apps] or [0.0]) for p, apps in phases.items()}
    Y = sum(y.values()); Yc = min(Y, 0.9)
    L = lost * len(phases)
    C0 = min(100.0, max(30.0, (1.5 * L + 5.0) / (1.0 - Yc)))
    g = {}
    for p in phases:
        share = (y[p] / Y) if Y > 1e-9 else 1.0 / len(phases)
        g[p] = round(max(min_green, (C0 - L) * share), 1)
    return dict(y=y, Y=Y, C0=C0, g0=g[0], g1=g[1])


# ------------------------------------------------------------------ stats (pure)
def boot(d, n=4000):
    rng = random.Random(0); k = len(d)
    ms = sorted(mean([d[rng.randrange(k)] for _ in range(k)]) for _ in range(n))
    return ms[int(0.025 * n)], ms[int(0.975 * n)]


def signflip_p(d, n=20000, null=0.0):
    """one-sided p for H1: mean(d) < null (sign-flip randomisation of d - null)."""
    x = [v - null for v in d]; obs = mean(x); rng = random.Random(1); c = 0
    for _ in range(n):
        if mean([v if rng.random() < 0.5 else -v for v in x]) <= obs + 1e-12:
            c += 1
    return (c + 1) / (n + 1)


def holm(ps):
    idx = sorted(range(len(ps)), key=lambda i: ps[i]); m = len(ps); adj = [0.0] * m; run = 0.0
    for r, i in enumerate(idx):
        run = max(run, min(1.0, (m - r) * ps[i])); adj[i] = run
    return adj


# ------------------------------------------------------------------ run machinery
def sh_carla_ok():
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


def rd(f):
    r = json.loads(open(f, encoding="utf-8").read().strip().splitlines()[-1])
    if r.get("norm_stopped_s_per_veh") is None:   # no vehicle seen: invalid run, kept visible
        r["norm_stopped_s_per_veh"], r["invalid"] = 0.0, True
    r["J"] = r["norm_stopped_s_per_veh"] + 0.1 * r["max_wait_s"]
    return r


def status(msg):
    os.makedirs(PDIR, exist_ok=True)
    el = time.time() - STATE["t0"]; eta = ""
    if STATE["ran"] >= 3 and STATE["total"] > STATE["done"]:
        eta = " | ETA %.1f h" % (el / STATE["ran"] * (STATE["total"] - STATE["done"]) / 3600.0)
    open(os.path.join(PDIR, "status.txt"), "w").write("%s | %s | job %d/%d%s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), msg, STATE["done"], STATE["total"], eta))


def run_cell(sub, policy, env_extra, flags, seed, label):
    d = os.path.join(OUT, sub); os.makedirs(d, exist_ok=True)
    out = os.path.join(d, "s%d.jsonl" % seed)
    STATE["done"] += 1; status("%s seed %d" % (label, seed))
    if os.path.exists(out) and os.path.getsize(out) > 0:
        return rd(out)
    if FAKE is not None:
        rec = FAKE(policy, env_extra, flags, seed); open(out, "w").write(json.dumps(rec) + "\n"); STATE["ran"] += 1; return rd(out)
    env = dict(os.environ); env.update(env_extra)
    for attempt in (1, 2):
        if not sh_carla_ok() or STATE["n"] >= 8:
            start_carla(); STATE["n"] = 0
        cmd = [PY, "-u", RUNNER, "--policies", policy, "--seeds", str(seed)] + BASE + flags + ["--out", out]
        try:
            with open(out.replace(".jsonl", ".log"), "w") as lg:
                subprocess.run(cmd, stdout=lg, stderr=subprocess.STDOUT, env=env, timeout=1800)
        except subprocess.TimeoutExpired:
            subprocess.run(["taskkill", "/F", "/IM", "CarlaUE4*"], capture_output=True)
        STATE["n"] += 1
        if os.path.exists(out) and os.path.getsize(out) > 0:
            STATE["fails"] = 0; STATE["ran"] += 1
            return rd(out)
        if os.path.exists(out):
            os.remove(out)
        start_carla(); STATE["n"] = 0
    STATE["fails"] += 1
    if STATE["fails"] >= 3:
        open(os.path.join(PDIR, "ABORTED.txt"), "w").write("3 consecutive runs without output; last: %s seed %d; see %s\n" % (label, seed, out.replace(".jsonl", ".log")))
        sys.exit("ABORT: 3 consecutive runs without output")
    return None


def arm_spec(arm, level):
    """-> (policy, env_extra)"""
    if arm == "webster":
        w = WEBSTER[level]; return "webster", {"E14_CFG": json.dumps(dict(g0=w["g0"], g1=w["g1"]))}
    if arm in CFG14:
        return arm, {"E14_CFG": json.dumps(CFG14[arm])}
    if arm in CFG13:
        return arm, {"E13_CFG": json.dumps(CFG13[arm])}
    return "mp_sm", {"P7_MP_CFG": json.dumps(REF if arm == "ref" else V4)}


def lvl_flags(p): return ["--inflow", str(p["inflow"]), "--n-traffic", str(p["n_traffic"])] + (["--any-spawn"] if p.get("any_spawn") else [])


_MUTEX = None


def single_instance(platform_nt=None):
    """Only one pipeline may drive CARLA at a time (two clients on one simulator contaminate the runs and crash it: 'Assertion failed ... session == _session.load()')."""
    global _MUTEX
    nt = (os.name == "nt") if platform_nt is None else platform_nt
    if not nt:
        return
    import ctypes
    k = ctypes.WinDLL("kernel32", use_last_error=True); k.CreateMutexW.restype = ctypes.c_void_p
    _MUTEX = k.CreateMutexW(None, False, "Local\\phase2_bridge_carla_pipeline")
    if ctypes.get_last_error() == 183:
        sys.exit("ABORT: another pipeline instance is already running (single-instance guard)")


def preflight():
    single_instance()
    for f in (RUNNER, "e13_core.py", "junction_spec_town05_idx14.json"):
        if not os.path.exists(f):
            sys.exit("ABORT: missing " + f)
    h = subprocess.run([PY, RUNNER, "--help"], capture_output=True, text=True)
    if h.returncode != 0 or "--drain" not in h.stdout or "--straight-only" not in h.stdout:
        sys.exit("ABORT: %s does not start or lacks --drain/--straight-only:\n%s" % (RUNNER, (h.stdout + h.stderr)[-600:]))


# ------------------------------------------------------------------ calibration + gate
def calibrate():
    os.makedirs(PDIR, exist_ok=True)
    spec = json.load(open("junction_spec_town05_idx14.json")); phases = {int(k): tuple(v) for k, v in spec["phases"].items()}
    main_s = DUR - WARM
    STATE["total"] = 2 + len(SAT_SEEDS) + len(LADDER) * len(LAD_SEEDS) + 1
    for arm, env in (("act_sb", {"E14_CFG": json.dumps(CFG14["act_sb"])}), ("webster", {"E14_CFG": json.dumps(dict(g0=20.0, g1=20.0))})):   # first CARLA use of these policies: fail early
        r = run_cell("cal/smoke_%s" % arm, arm, env, lvl_flags(dict(inflow=0.5, n_traffic=40, any_spawn=False)), 4940, "smoke %s" % arm)
        if not r or r.get("switches_per_h", 0) <= 0 or r.get("drain_used_s") is None or r.get("arr_rate_main_per_min") is None:
            open(os.path.join(PDIR, "ABORTED.txt"), "w").write("smoke run of %s failed or produced no phase switches / new result keys: %s\n" % (arm, json.dumps(r)[:500] if r else "no output")); sys.exit("ABORT: smoke run of %s failed (see pipeline_e14/ABORTED.txt, e14_runs/cal/smoke_%s)" % (arm, arm))
    sat = [run_cell("cal/sat", "va", {"E13_CFG": json.dumps(CFG13["va"])}, lvl_flags(SAT), s, "calib saturation") for s in SAT_SEEDS]
    sat = [r for r in sat if r]
    C = pct([r["crossed_main_per_min"] for r in sat], 0.75) if sat else 0.0
    sat_arr = mean([r["arr_rate_main_per_min"] for r in sat]) if sat else 0.0
    rungs = {}
    for name, inflow, nt, anyp in LADDER:
        p = dict(inflow=inflow, n_traffic=nt, any_spawn=anyp)
        rs = [r for r in (run_cell("cal/%s" % name, "va_g", {"E14_CFG": json.dumps(CFG14["va_g"])}, lvl_flags(p), s, "calib rung %s" % name) for s in LAD_SEEDS) if r]
        if not rs:
            continue
        ab = {a: mean([r["arr_by_app"].get(a, 0) for r in rs]) / main_s for a in ("A0", "A1", "A2", "A3")}
        ar = mean([r["arr_rate_main_per_min"] for r in rs])
        rungs[name] = dict(rho=ar / C if C > 0 else 0.0, arr_rate=ar, params=p, arr_by_app=ab, box_jam=mean([r["box_jam_s"] for r in rs]))
    ok, chosen, msgs = gate_eval(C, sat_arr, rungs)
    for rnd in (1, 2):   # refinement: interpolate parameters between the bracketing rungs for targets without a rung inside the tolerance
        if ok or not C > 0:
            break
        for lv, tg in TARGETS:
            if any(in_tol(tg, r["rho"]) and abs(r["rho"] - tg) <= 0.12 + 1e-9 for r in rungs.values()) and lv in chosen and in_tol(tg, chosen[lv]["rho"]):
                continue
            lo = [r for r in rungs.values() if r["rho"] < tg]; hi = [r for r in rungs.values() if r["rho"] >= tg]
            if not lo or not hi:
                continue
            a, b = max(lo, key=lambda r: r["rho"]), min(hi, key=lambda r: r["rho"]); f = (tg - a["rho"]) / max(b["rho"] - a["rho"], 1e-9)
            p = dict(inflow=round(a["params"]["inflow"] + f * (b["params"]["inflow"] - a["params"]["inflow"]), 2), n_traffic=int(round(a["params"]["n_traffic"] + f * (b["params"]["n_traffic"] - a["params"]["n_traffic"]))), any_spawn=b["params"]["any_spawn"])
            name = "R%s_%d" % (lv, rnd)
            rs = [r for r in (run_cell("cal/%s" % name, "va_g", {"E14_CFG": json.dumps(CFG14["va_g"])}, lvl_flags(p), s, "calib refine %s" % name) for s in LAD_SEEDS) if r]
            if rs:
                ab = {x: mean([r["arr_by_app"].get(x, 0) for r in rs]) / main_s for x in ("A0", "A1", "A2", "A3")}; ar = mean([r["arr_rate_main_per_min"] for r in rs])
                rungs[name] = dict(rho=ar / C, arr_rate=ar, params=p, arr_by_app=ab, box_jam=mean([r["box_jam_s"] for r in rs]))
        ok, chosen, msgs = gate_eval(C, sat_arr, rungs)
    # straight-only validity (non-blocking)
    st_ok, st_frac = False, None
    if chosen:
        p0 = {k: chosen["r50"][k] for k in ("inflow", "n_traffic")}; p0["any_spawn"] = chosen["r50"].get("any_spawn", False)
        r = run_cell("cal/straight", "va_g", {"E14_CFG": json.dumps(CFG14["va_g"])}, lvl_flags(p0) + ["--straight-only"], STRAIGHT_SEED, "calib straight-only smoke")
        if r:
            m = r["moves"]; n = m["straight"] + m["turn_pos"] + m["turn_neg"]
            st_frac = (m["turn_pos"] + m["turn_neg"]) / n if n else None
            st_ok = (n >= 8 and st_frac is not None and st_frac <= 0.10)
    L = ["E14 calibration gate  %s" % time.strftime("%Y-%m-%d %H:%M:%S"), "capacity C (75th pct of va crossing rate under saturation, main window): %.2f veh/min; saturation offered load %.2f veh/min" % (C, sat_arr),
         "straight-only smoke: turning share %s -> %s" % ("n/a" if st_frac is None else "%.3f" % st_frac, "usable" if st_ok else "NOT usable (lock diagnosis will be skipped)"), "",
         "| rung | inflow | n_traffic | any_spawn | offered veh/min | rho | box_jam_s |", "|---|---|---|---|---|---|---|"]
    for n, r in rungs.items():
        L.append("| %s | %s | %s | %s | %.2f | %.2f | %.1f |" % (n, r["params"]["inflow"], r["params"]["n_traffic"], r["params"]["any_spawn"], r["arr_rate"], r["rho"], r["box_jam"]))
    L += ["", "chosen: " + json.dumps({k: dict(rung=v["rung"], rho=round(v["rho"], 3)) for k, v in chosen.items()}), "GATE: " + ("PASS" if ok else "FAIL"), ""] + ["- " + m for m in msgs]
    open(os.path.join(PDIR, "gate.txt"), "w", encoding="utf-8").write("\n".join(L) + "\n"); print("\n".join(L), flush=True)
    if not ok:
        open(os.path.join(PDIR, "ABORTED.txt"), "w").write("calibration gate FAILED; see gate.txt\n"); sys.exit("ABORT: calibration gate failed (see pipeline_e14/gate.txt)")
    web = {lv: webster_plan({a: c["arr_by_app"].get(a, 0.0) for a in ("A0", "A1", "A2", "A3")}, phases) for lv, c in chosen.items()}
    cal = dict(C_veh_per_min=C, sat_arr_rate=sat_arr, levels=chosen, webster=web, straight_ok=st_ok, straight_turn_share=st_frac, headway_s=S_HEADWAY, lost_per_phase_s=LOST_PER_PHASE)
    json.dump(cal, open("calibration_e14.json", "w"), indent=1)
    return cal


def freeze(cal, arms, seeds):
    P = dict(name="protocol_e14", frozen_at_local=datetime.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %z"), runner=RUNNER, runner_sha256=sha(RUNNER),
             seeds="%d-%d (fresh)" % (seeds[0], seeds[-1]), arms=arms, timing=dict(duration=DUR, warmup=WARM, drain_max=DRAIN, all_red=2), levels=cal["levels"], webster=cal["webster"], C_veh_per_min=cal["C_veh_per_min"],
             configs=dict(v4=V4, ref=REF, **CFG14, **CFG13), straight_ok=cal["straight_ok"],
             primary="norm_stopped_s_per_veh paired by seed: va_g - X, X in {act_sb, v4, webster}, 3 levels = 9 tests; X is beaten when mean difference < 0 and Holm-adjusted one-sided sign-flip p < 0.05 (20000 flips)",
             secondary=["J_normal = norm_stopped_s_per_veh + 0.1*max_wait_s", "norm_stopped_veh_mean", "stopped_p95", "crossed_main_per_min", "box_jam_s / lock runs (box_jam_s > 0)", "n_unfinished / n_left / drain_used_s", "moves (turn share)", "jam_snapshot.boxveh"],
             lock_diagnosis="straight-only spawns at level r100, arms v4 and va_g, first 16 seeds: descriptive (low power)",
             limits=["API vehicle lists = ground truth (upper bound for a camera)", "one junction, two phases, no protected left, no pedestrians", "demand level = measured offered load at the 70 m approach boundary relative to the saturation throughput of va under the same horizon; Traffic Manager vehicles",
                     "emergency overlay OFF, no ambulance", "Webster plan computed from the calibration arrivals of the level (oracle demand)", "code of act_sb / va_g / webster / drain ran on CARLA for the first time in this experiment"])
    json.dump(P, open("protocol_e14.json", "w"), indent=1); open("protocol_e14.sha256", "w").write(sha("protocol_e14.json"))
    return P


def load_protocol():
    if sha("protocol_e14.json") != open("protocol_e14.sha256").read().split()[0]:
        sys.exit("ABORT: protocol_e14.json differs from its frozen sha256")
    return json.load(open("protocol_e14.json"))


# ------------------------------------------------------------------ report
def load_cell(sub, seeds):
    out = {}
    for s in seeds:
        f = os.path.join(OUT, sub, "s%d.jsonl" % s)
        if os.path.exists(f) and os.path.getsize(f) > 0:
            out[s] = rd(f)
    return out


def paired(a, b, key):
    seeds = sorted(set(a) & set(b)); d = [a[s][key] - b[s][key] for s in seeds if a[s].get(key) is not None and b[s].get(key) is not None]
    if len(d) < 3:
        return None
    lo, hi = boot(d); return dict(mean=mean(d), lo=lo, hi=hi, n=len(d), p=signflip_p(d))


def fm(p): return "n/a" if p is None else "%+.3f [%+.3f, %+.3f]" % (p["mean"], p["lo"], p["hi"])


def report(P, seeds, arms):
    lv = list(P["levels"]); C = P["C_veh_per_min"]
    R = {(a, l): load_cell("%s_%s" % (a, l), seeds) for a in arms for l in lv}
    L = ["# E14 - realistic baselines, measured load levels, drained measurement (CARLA, API vehicle lists = upper bound)", "",
         "Generated %s. protocol_e14.json sha256 %s... Seeds %s. Capacity C = %.2f veh/min (saturation throughput of va, this horizon). Emergency overlay OFF, no ambulance." % (time.strftime("%Y-%m-%d %H:%M"), sha("protocol_e14.json")[:12], P["seeds"], C), "",
         "## Levels", ""]
    for l in lv:
        c = P["levels"][l]; rr = [r["arr_rate_main_per_min"] for a in arms for r in R[(a, l)].values()]
        L.append("- %s: target rho %.2f, calibration rho %.2f (rung %s: inflow %s, n_traffic %s, any_spawn %s); realised rho in this run (all arms) %s" % (l, c["target"], c["rho"], c["rung"], c["inflow"], c["n_traffic"], c.get("any_spawn", False), "%.2f" % (mean(rr) / C) if rr else "n/a"))
    L += ["", "## Cells (means)", "", "| level | arm | runs | stopped/veh (primary) | p95 stopped | J_normal | stopped_veh_mean | crossed/min (main) | offered/min | undrained runs | unfinished veh | drain s | box_jam_s | lock runs | switches/h |", "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for l in lv:
        for a in arms:
            v = list(R[(a, l)].values())
            if v:
                L.append("| %s | %s | %d | %.2f | %.1f | %.2f | %.2f | %.2f | %.2f | %d | %.1f | %.0f | %.1f | %d | %.0f |" % (l, a, len(v), mean([r["norm_stopped_s_per_veh"] for r in v]), mean([r["stopped_p95"] or 0.0 for r in v]), mean([r["J"] for r in v]), mean([r["norm_stopped_veh_mean"] for r in v]),
                         mean([r["crossed_main_per_min"] for r in v]), mean([r["arr_rate_main_per_min"] for r in v]), sum(1 for r in v if r["n_left"] > 0), mean([r["n_unfinished"] for r in v]), mean([r["drain_used_s"] for r in v]), mean([r["box_jam_s"] for r in v]), sum(1 for r in v if r["box_jam_s"] > 0), mean([r["switches_per_h"] for r in v])))
    L += ["", "## Primary: va_g - X on norm_stopped_s_per_veh (paired by seed; mean [95% bootstrap]; Holm over the 9 tests)", ""]
    tests = []
    for l in lv:
        for x in ("act_sb", "v4", "webster"):
            if "va_g" in arms and x in arms:
                tests.append((l, x, paired(R[("va_g", l)], R[(x, l)], "norm_stopped_s_per_veh")))
    ok = [t for t in tests if t[2] is not None]; adj = holm([t[2]["p"] for t in ok]) if ok else []
    for (l, x, p), ap in zip(ok, adj):
        L.append("- **%s: va_g - %s**: %s (n=%d), p=%.4f, Holm p=%.4f -> **%s**" % (l, x, fm(p), p["n"], p["p"], ap, "X beaten" if (p["mean"] < 0 and ap < 0.05) else "not shown"))
    L += ["", "## Secondary paired differences (mean [95% bootstrap]; descriptive)", ""]
    for l in lv:
        for a, b in (("va_g", "act_sb"), ("va_g", "v4"), ("va_g", "webster"), ("va_g", "va"), ("va_g", "mpc"), ("act_sb", "v4")):
            if a in arms and b in arms:
                cells = ["%s %s" % (m, fm(paired(R[(a, l)], R[(b, l)], m))) for m in ("J", "stopped_p95", "norm_stopped_veh_mean", "crossed_main_per_min", "box_jam_s", "n_unfinished")]
                L.append("- **%s: %s - %s**: %s" % (l, a, b, "; ".join(cells)))
    L += ["", "## Lock (box_jam_s > 0) and turning composition", ""]
    for l in lv:
        for a in arms:
            v = R[(a, l)]
            if v:
                tot = {k: sum(r["moves"][k] for r in v.values()) for k in ("straight", "turn_pos", "turn_neg", "unk")}; n = tot["straight"] + tot["turn_pos"] + tot["turn_neg"]
                L.append("- %s %s: lock runs %d/%d (seeds %s); turning share of classified vehicles %s" % (l, a, sum(1 for r in v.values() if r["box_jam_s"] > 0), len(v), sorted(s for s, r in v.items() if r["box_jam_s"] > 0), "%.3f" % ((tot["turn_pos"] + tot["turn_neg"]) / n) if n else "n/a"))
    snaps = [(a, l, s, r["jam_snapshot"]["boxveh"]) for a in arms for l in lv for s, r in R[(a, l)].items() if r.get("jam_snapshot") and r["jam_snapshot"].get("boxveh")]
    if snaps:
        nb = sum(len(x[3]) for x in snaps); nt = sum(1 for x in snaps for e in x[3] if abs(e[1]) >= 35.0)
        L.append("- at the first jam (%d jammed runs): %d vehicles in the box, %d of them turning (|yaw change| >= 35 deg so far) = %.2f; compare with the turning share above" % (len(snaps), nb, nt, nt / nb if nb else 0.0))
    top = lv[-1]
    if P.get("straight_ok"):
        L += ["", "## Lock diagnosis: straight-only vs normal turning mix (level %s, same seeds; descriptive, low power)" % top, ""]
        for a in ("v4", "va_g"):
            n_ = load_cell("%s_%s" % (a, top), seeds[:16]); s_ = load_cell("lockdiag_%s_%s" % (a, top), seeds[:16]); cs = sorted(set(n_) & set(s_))
            if cs:
                L.append("- %s: turning mix lock runs %d/%d (mean box_jam_s %.1f) vs straight-only %d/%d (%.1f); straight-only turning share %.3f" % (a, sum(1 for s in cs if n_[s]["box_jam_s"] > 0), len(cs), mean([n_[s]["box_jam_s"] for s in cs]), sum(1 for s in cs if s_[s]["box_jam_s"] > 0), len(cs), mean([s_[s]["box_jam_s"] for s in cs]),
                         (lambda t: (t["turn_pos"] + t["turn_neg"]) / max(1, t["straight"] + t["turn_pos"] + t["turn_neg"]))({k: sum(s_[s]["moves"][k] for s in cs) for k in ("straight", "turn_pos", "turn_neg")})))
    else:
        L += ["", "Lock diagnosis skipped: the straight-only smoke run did not give a (near) straight-only flow."]
    L.append("")
    open("REPORT_E14.md", "w", encoding="utf-8", newline="\n").write("\n".join(L) + "\n"); print("report written: REPORT_E14.md", flush=True)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--arms", default=",".join(ARMS_DEFAULT)); ap.add_argument("--seeds", type=int, default=20); a = ap.parse_args()
    arms = [x for x in a.arms.split(",") if x in ARMS_ALL]; seeds = list(range(5000, 5000 + a.seeds))
    preflight(); os.makedirs(PDIR, exist_ok=True)
    if os.path.exists("protocol_e14.json"):
        P = load_protocol(); arms = P["arms"]
    else:
        cal = calibrate()   # gate: on PASS the chain goes on at once, no confirmation
        P = freeze(cal, arms, seeds)
    LEVELS.update(P["levels"]); WEBSTER.update({k: v for k, v in P["webster"].items()})
    STATE["t0"], STATE["ran"], STATE["done"] = time.time(), 0, 0
    lock_n = (2 * 16) if P.get("straight_ok") else 0
    STATE["total"] = len(seeds) * len(LEVELS) * len(arms) + lock_n
    for s in seeds:
        for lv in LEVELS:
            for arm in arms:
                pol, env = arm_spec(arm, lv); run_cell("%s_%s" % (arm, lv), pol, env, lvl_flags(LEVELS[lv]), s, "main %s %s" % (arm, lv))
    top = list(LEVELS)[-1]
    if P.get("straight_ok"):
        for s in seeds[:16]:
            for arm in ("v4", "va_g"):
                pol, env = arm_spec(arm, top); run_cell("lockdiag_%s_%s" % (arm, top), pol, env, lvl_flags(LEVELS[top]) + ["--straight-only"], s, "lockdiag %s %s" % (arm, top))
    report(P, seeds, arms)
    open(os.path.join(PDIR, "done.txt"), "w").write("done"); print("E14 DONE", flush=True)


if __name__ == "__main__":
    main()
