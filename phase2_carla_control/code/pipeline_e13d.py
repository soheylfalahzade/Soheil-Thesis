"""E13-D: physics diagnostics of the CARLA junction (unattended, resumable; run with the carla_venv python from phase2_bridge). NO new controller: the reference queue-pressure controller
(10/60/0, API perception) is run with the instrumentation of carla_runner_v8.py (--cross-log) so that the quantities the predictive controllers need are MEASURED, not tuned:
saturation headway, start-up lost time, crossing speed, arrival rates, how often vehicles cross during yellow / all-red, how many vehicles are in the box when a switch starts, and what the box
looks like when a gridlock begins. The same runs sweep the all-red interval (2, 3, 4 s) on the same seeds as T8 (3400-3429), because the 2 s clearance may be too short for the CARLA junction (box about
38 m between stop lines): the question is whether a longer clearance reduces gridlock, not whether dead time is a cost. Cells: heavy (0.5/40) all-red 2/3/4 x 30 seeds, mod (0.25/20) all-red 2/3/4 x 10 seeds."""
import datetime, hashlib, json, math, os, random, socket, statistics as st, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)
PY = sys.executable
CARLA_EXE = r"E:\CarlaUE4\CarlaUE4.exe"
RUNNER = "carla_runner_v8.py"
REF = dict(min_green=10.0, max_green=60.0, margin=0.0, beta=0.0)
LEVELS = {"mod": ["--inflow", "0.25", "--n-traffic", "20"], "heavy": ["--inflow", "0.5", "--n-traffic", "40"]}
CELLS = [("heavy", 2, 30), ("heavy", 3, 30), ("heavy", 4, 30), ("mod", 2, 10), ("mod", 3, 10), ("mod", 4, 10)]
SEEDS0 = 3400
OUT = "e13d_runs"
SPEC = "junction_spec_town05_idx14.json"
BASE = {"mod": "t8_runs", "heavy": "t8_runs"}          # T8 ref runs (all-red 2) on the same seeds
STATE = {"n": 0, "fails": 0}


def sha(p): return hashlib.sha256(open(p, "rb").read()).hexdigest()
def mean(x): return sum(x) / len(x)
def med(x): return st.median(x) if x else float("nan")


def freeze():
    if os.path.exists("protocol_e13d.json"):
        if sha("protocol_e13d.json") != open("protocol_e13d.sha256").read().split()[0]:
            sys.exit("ABORT: protocol_e13d.json differs from its frozen sha256")
        return
    P = dict(name="protocol_e13d", frozen_at_local=datetime.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %z"), runner=RUNNER, controller=REF,
             cells=[dict(level=l, all_red=a, seeds="%d-%d" % (SEEDS0, SEEDS0 + n - 1)) for l, a, n in CELLS], levels={k: " ".join(v) for k, v in LEVELS.items()},
             measured=["saturation headway (bursts of >= 4 green crossings, 1 s resolution)", "start-up delay of the first crossing after a green onset with queue >= 2", "crossing speed", "arrival rate per approach",
                       "fraction of crossings during yellow / all-red", "vehicles in the box and approaching/dilemma vehicles when a switch starts", "box snapshot and 12-step history at the first gridlock"],
             all_red_sweep="paired by seed against the T8 ref runs (all-red 2); J_normal = norm_stopped_s_per_veh + 0.1 * max_wait_s; gridlock runs = box_jam_s > 0; descriptive, no success criterion fixed in advance",
             determinism_check="all-red 2 runs with instrumentation vs T8 ref on the same seeds",
             limits=["crossing time has 1 s resolution (control step)", "'crossing' = first step the vehicle is no longer assigned to the approach after being within 12 m of the stop line",
                     "headway/start-up estimates describe CARLA Traffic Manager vehicles on this junction only", "30 (heavy) and 10 (mod) seeds per cell: gridlock counts are small numbers"])
    open("protocol_e13d.json", "w", encoding="utf-8", newline="\n").write(json.dumps(P, indent=1))
    open("protocol_e13d.sha256", "w").write(sha("protocol_e13d.json"))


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
    for f in (RUNNER, "e13_core.py", SPEC):
        if not os.path.exists(f):
            sys.exit("ABORT: missing " + f)
    h = subprocess.run([PY, RUNNER, "--help"], capture_output=True, text=True)
    if h.returncode != 0 or "--cross-log" not in h.stdout:
        sys.exit("ABORT: %s does not start or lacks --cross-log:\n%s" % (RUNNER, (h.stdout + h.stderr)[-600:]))
    for lv in LEVELS:
        if sum(1 for s in range(SEEDS0, SEEDS0 + 30) if os.path.exists(os.path.join(BASE[lv], "ref_%s_s%d.jsonl" % (lv, s)))) < (30 if lv == "heavy" else 10):
            sys.exit("ABORT: T8 baseline ref_%s runs missing in %s" % (lv, BASE[lv]))


def run_one(level, ar, seed):
    d = os.path.join(OUT, "%s_ar%d" % (level, ar)); os.makedirs(d, exist_ok=True)
    out = os.path.join(d, "s%d.jsonl" % seed)
    if os.path.exists(out) and os.path.getsize(out) > 0:
        return
    env = dict(os.environ); env["P7_MP_CFG"] = json.dumps(REF)
    for attempt in (1, 2):
        if not carla_ok() or STATE["n"] >= 8:
            start_carla(); STATE["n"] = 0
        cmd = [PY, "-u", RUNNER, "--policies", "mp_sm", "--seeds", str(seed), "--all-red", str(ar), "--cross-log"] + LEVELS[level] + ["--out", out]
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
        open("pipeline_e13d/ABORTED.txt", "w").write("3 consecutive runs without output; last: %s all-red %d seed %d; see %s\n" % (level, ar, seed, out.replace(".jsonl", ".log")))
        sys.exit("ABORT: 3 consecutive runs without output")


# ------------------------------------------------------------------------------ analysis
def rd(f):
    r = json.loads(open(f, encoding="utf-8").read().strip().splitlines()[-1]); r["J"] = r["norm_stopped_s_per_veh"] + 0.1 * r["max_wait_s"]; return r


def load_cell(level, ar):
    d = os.path.join(OUT, "%s_ar%d" % (level, ar)); out = {}
    for s in range(SEEDS0, SEEDS0 + 30):
        f = os.path.join(d, "s%d.jsonl" % s)
        if os.path.exists(f) and os.path.getsize(f) > 0:
            out[s] = rd(f)
    return out


def load_base(level):
    out = {}
    for s in range(SEEDS0, SEEDS0 + 30):
        f = os.path.join(BASE[level], "ref_%s_s%d.jsonl" % (level, s))
        if os.path.exists(f) and os.path.getsize(f) > 0:
            out[s] = rd(f)
    return out


def boot(d, n=4000):
    rng = random.Random(0); k = len(d)
    ms = sorted(mean([d[rng.randrange(k)] for _ in range(k)]) for _ in range(n))
    return ms[int(0.025 * n)], ms[int(0.975 * n)]


def physics(runs, phase_of, warm=20.0):
    """runs: list of result dicts with cross_events / green_events / switch_events. Returns a dict of measured quantities."""
    bursts, first_delay, v_cross, rates = [], [], [], {a: [] for a in phase_of}
    n_cross = n_green = n_yellow = n_red = 0
    for r in runs:
        ev = [e for e in (r.get("cross_events") or []) if e[0] >= warm]
        win = max(r["duration_s"] - warm, 1.0)
        for a in phase_of:
            rates[a].append(sum(1 for e in ev if e[1] == a) / win)
        for t, a, v, ph, yel, red in ev:
            if a is None:
                continue
            n_cross += 1
            if red: n_red += 1
            elif yel and phase_of[a] == ph: n_yellow += 1
            elif phase_of[a] == ph and not yel: n_green += 1
            if v is not None and v > 3.0: v_cross.append(v)
        for a in phase_of:
            ts = sorted(e[0] for e in ev if e[1] == a and phase_of[a] == e[3] and not e[4] and not e[5])
            cur = []
            for t in ts:
                if cur and t - cur[-1] > 3.0:
                    if len(cur) >= 4: bursts.append((cur[-1] - cur[0]) / (len(cur) - 1))
                    cur = []
                cur.append(t)
            if len(cur) >= 4: bursts.append((cur[-1] - cur[0]) / (len(cur) - 1))
        for t0, ph, t_eff, q in (r.get("green_events") or []):
            if t0 < warm or q < 2:
                continue
            cr = [e[0] for e in (r.get("cross_events") or []) if e[0] >= t_eff and e[1] is not None and phase_of[e[1]] == ph and not e[4] and not e[5]]
            if cr:
                first_delay.append(min(cr) - t_eff)
    sw = [e for r in runs for e in (r.get("switch_events") or []) if e[0] >= warm]
    return dict(n_runs=len(runs), n_cross=n_cross, frac_green=n_green / max(n_cross, 1), frac_yellow=n_yellow / max(n_cross, 1), frac_allred=n_red / max(n_cross, 1),
                headway_med=med(bursts), headway_q=(st.quantiles(bursts, n=4) if len(bursts) >= 4 else None), n_bursts=len(bursts),
                startup_first_cross_med=med(first_delay), n_startup=len(first_delay), v_cross_mean=(mean(v_cross) if v_cross else None),
                rate_per_approach={a: (mean(v) if v else None) for a, v in rates.items()},
                n_switch=len(sw), box_n_at_switch=(mean([e[2] for e in sw]) if sw else None), frac_switch_box_ge1=(sum(1 for e in sw if e[2] >= 1) / len(sw) if sw else None),
                moving_close_at_switch=(mean([e[4] for e in sw]) if sw else None), dilemma_at_switch=(mean([e[5] for e in sw]) if sw else None),
                frac_switch_dilemma_ge1=(sum(1 for e in sw if e[5] >= 1) / len(sw) if sw else None), queue_at_switch=(mean([e[6] for e in sw]) if sw else None))


def axis(yaw): return "EW" if abs(math.sin(math.radians(yaw))) < 0.5 else "NS"


def jam_anatomy(runs):
    out = []
    for r in runs:
        j = r.get("jam_snapshot")
        if not j:
            continue
        veh = j["veh"]; ax = {"EW": [0, 0], "NS": [0, 0]}
        for x, y, yaw, v in veh:
            ax[axis(yaw)][0 if v < 0.3 else 1] += 1            # [stopped, moving]
        greens = [g for g in (r.get("green_events") or []) if g[0] <= j["t"]]
        since = (j["t"] - greens[-1][0]) if greens else None
        out.append(dict(file=r.get("file", ""), seed=r["seed"], t=j["t"], phase=j["phase"], yellow=j["yellow"], allred=j["allred"], t_in_phase=j["t_in_phase"], n_box=len(veh),
                        EW_stopped=ax["EW"][0], EW_moving=ax["EW"][1], NS_stopped=ax["NS"][0], NS_moving=ax["NS"][1], both_axes=(ax["EW"][0] + ax["EW"][1] > 0 and ax["NS"][0] + ax["NS"][1] > 0),
                        since_green_onset=since, box_stop_series=[h[2] for h in j["hist"]]))
    return out


def report():
    spec = json.load(open(SPEC, encoding="utf-8")); phase_of = {a: int(p) for p, apps in spec["phases"].items() for a in apps}
    L = ["# E13-D - physics of the CARLA junction and the all-red sweep (reference controller, instrumented)", "",
         "Generated %s. protocol_e13d.json sha256 %s... Reference controller (10/60/0), API perception, seeds 3400-3429 (heavy) and 3400-3409 (mod). J_normal = norm_stopped + 0.1 * max_wait." % (
             time.strftime("%Y-%m-%d %H:%M"), sha("protocol_e13d.json")[:12] if os.path.exists("protocol_e13d.json") else "?"), ""]
    cells = {(l, a): load_cell(l, a) for l, a, n in CELLS}
    L += ["## All-red sweep (paired by seed against the T8 ref runs, all-red 2)", "", "| level | all-red | runs | J | norm_stopped | max_wait | crossed/min | box_jam_s | gridlock runs | amb crossed | switches/h | J - ref(ar2) [95%] |", "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for lv, ar, n in CELLS:
        c = cells[(lv, ar)]; v = list(c.values()); base = load_base(lv)
        if not v:
            continue
        seeds = sorted(set(c) & set(base)); d = [c[s]["J"] - base[s]["J"] for s in seeds]
        cmp_ = "%+.3f [%+.3f, %+.3f] (n=%d)" % ((mean(d),) + boot(d) + (len(d),)) if len(d) >= 2 else "-"
        L.append("| %s | %d | %d | %.2f | %.2f | %.1f | %.2f | %.1f | %d | %d | %.0f | %s |" % (lv, ar, len(v), mean([r["J"] for r in v]), mean([r["norm_stopped_s_per_veh"] for r in v]), mean([r["max_wait_s"] for r in v]),
                 mean([r["norm_crossed_per_min"] for r in v]), mean([r["box_jam_s"] for r in v]), sum(1 for r in v if (r.get("box_jam_s") or 0) > 0), sum(1 for r in v if r.get("amb_crossed")), mean([r["switches_per_h"] for r in v]), cmp_))
    L += ["", "## Determinism check (instrumented all-red 2 vs T8 ref, same seeds)", ""]
    for lv in ("heavy", "mod"):
        c, base = cells[(lv, 2)], load_base(lv); seeds = sorted(set(c) & set(base))
        if seeds:
            L.append("- %s: %d seeds, identical J on %d, mean |diff| %.4f" % (lv, len(seeds), sum(1 for s in seeds if abs(c[s]["J"] - base[s]["J"]) < 1e-9), mean([abs(c[s]["J"] - base[s]["J"]) for s in seeds])))
    L += ["", "## Measured physics (all runs of a cell, warm-up excluded)", "", "| cell | crossings | on green | during yellow | during all-red | headway median s [Q1,Q3] (bursts) | start-up: first crossing after green onset, median s (n) | mean crossing speed m/s | switches | vehicles in box at switch start | switches with box >= 1 | moving within 30 m at switch | dilemma vehicles at switch | queue at switch |", "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    calib = {}
    for lv, ar, n in CELLS:
        runs = list(cells[(lv, ar)].values())
        if not runs:
            continue
        p = physics(runs, phase_of)
        hq = p["headway_q"]; f = lambda x, s="%.2f": (s % x) if x is not None else "-"
        L.append("| %s ar%d | %d | %.2f | %.2f | %.2f | %s [%s, %s] (%d) | %s (%d) | %s | %d | %s | %s | %s | %s | %s |" % (lv, ar, p["n_cross"], p["frac_green"], p["frac_yellow"], p["frac_allred"], f(p["headway_med"]), f(hq[0]) if hq else "-", f(hq[2]) if hq else "-", p["n_bursts"],
                 f(p["startup_first_cross_med"]), p["n_startup"], f(p["v_cross_mean"]), p["n_switch"], f(p["box_n_at_switch"]), f(p["frac_switch_box_ge1"]), f(p["moving_close_at_switch"]), f(p["dilemma_at_switch"]), f(p["queue_at_switch"])))
        if ar == 2 and lv == "heavy":
            calib = dict(h=p["headway_med"], startup_first_cross=p["startup_first_cross_med"], v_free=p["v_cross_mean"], rate_per_approach=p["rate_per_approach"], source="E13-D heavy all-red 2")
    L += ["", "## Gridlock anatomy (first-jam snapshot; all-red 2 runs, heavy and mod)", ""]
    an = [a for lv in ("heavy", "mod") for a in jam_anatomy(list(cells[(lv, 2)].values()))]
    if not an:
        L.append("- no gridlock in the instrumented all-red 2 runs")
    for a in an:
        L.append("- %s seed %d: first jam t=%.0f s, phase %d (yellow %s, all-red %s), %.0f s after the last green onset; box vehicles %d (EW stopped/moving %d/%d, NS stopped/moving %d/%d); both axes in the box: %s; stopped-in-box series (last 12 steps): %s" % (
            a["file"], a["seed"], a["t"], a["phase"], a["yellow"], a["allred"], a["since_green_onset"] if a["since_green_onset"] is not None else -1, a["n_box"], a["EW_stopped"], a["EW_moving"], a["NS_stopped"], a["NS_moving"], a["both_axes"], a["box_stop_series"]))
    if calib:
        json.dump(calib, open("e13_calibration.json", "w"), indent=1)
        L += ["", "Calibration written to e13_calibration.json (headway h, start-up estimate, crossing speed, arrival rates): inputs for the predictive controller's model constants, measured, not tuned on outcomes.", ""]
    open("REPORT_E13D.md", "w", encoding="utf-8", newline="\n").write("\n".join(L) + "\n")
    print("report written: REPORT_E13D.md", flush=True)


def main():
    preflight(); freeze()
    jobs = [(lv, ar, SEEDS0 + k) for k in range(30) for (lv, ar, n) in CELLS if k < n]
    os.makedirs("pipeline_e13d", exist_ok=True)
    for i, (lv, ar, s) in enumerate(jobs):
        open("pipeline_e13d/status.txt", "w").write("%s | run %d/%d %s all-red %d seed %d\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), i + 1, len(jobs), lv, ar, s))
        run_one(lv, ar, s)
    report()
    open("pipeline_e13d/done.txt", "w").write("done")
    print("E13-D DONE", flush=True)


if __name__ == "__main__":
    main()
