"""T2 CARLA experiment (unattended, resumable): two same-priority ambulances in OPPOSITE phases (A0 and A1) with equal / near ETA.
Policies: fuzzy (legacy tie-break), fuzzy_fair (fair_eps 3), fuzzy_credit (credit_gain 16), preempt. Seeds 2000-2019. No tuning on these seeds.
Run with the carla_venv python from phase2_bridge. Writes protocol_t2.json (+ sha256) once, runs, then REPORT_T2_carla.md."""
import datetime, hashlib, json, os, random, socket, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)
PY = sys.executable
DRY = os.environ.get("P2_TUNE_DRY") == "1"
CARLA_EXE = r"E:\CarlaUE4\CarlaUE4.exe"
SEEDS = list(range(2000, 2020))
POLS = ["fuzzy", "fuzzy_fair", "fuzzy_credit", "preempt"]
SCEN = {"equal": 30.0, "second_closer": 20.0, "second_farther": 40.0}     # --amb2-dist (first ambulance: --amb-dist 30)
OUT = "t2_runs"
STATE = {"n": 0}


def sha(p): return hashlib.sha256(open(p, "rb").read()).hexdigest()


def freeze():
    if os.path.exists("protocol_t2.json"):
        if sha("protocol_t2.json") != open("protocol_t2.sha256").read().split()[0]:
            sys.exit("ABORT: protocol_t2.json differs from its frozen sha256")
        return
    P = dict(name="protocol_t2", frozen_at_local=datetime.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %z"),
             label="CARLA, ground-truth perception, single junction Town05 idx14, two ambulances on A0 and A1 (opposite phases)",
             seeds="2000-2019 (never used for any tuning)", scenarios={k: "second ambulance spawn distance %.0f m (first 30 m), same time" % v for k, v in SCEN.items()},
             policies=POLS, rule_parameters=dict(fuzzy_fair=dict(tie_rule="fair", fair_eps=3.0), fuzzy_credit=dict(tie_rule="credit", credit_gain=16.0),
                                                  note="values taken from the abstract-model sweep (S7), NOT tuned in CARLA"),
             run_args="--inflow 0.25 --n-traffic 20 --all-red 2 --amb2-approach A1 --amb2-dt 0",
             metrics=["amb_stopped_s", "amb2_stopped_s", "amb_gap_s", "amb_sum_stopped_s", "norm_stopped_s_per_veh", "switches_per_h"],
             valid_run="both ambulances spawned and crossed", stats="paired by seed, 95% bootstrap, 4000 resamples",
             limits="one pair per run: rotation across repeated events is NOT testable here (only in the abstract model)")
    open("protocol_t2.json", "w", encoding="utf-8", newline="\n").write(json.dumps(P, indent=1))
    open("protocol_t2.sha256", "w").write(sha("protocol_t2.json"))


def carla_ok():
    if DRY: return True
    try:
        import carla
        c = carla.Client("127.0.0.1", 2000); c.set_timeout(20); c.get_world().get_map().name
        return True
    except Exception:
        return False


def start_carla():
    if DRY: return
    subprocess.run(["taskkill", "/F", "/IM", "CarlaUE4*"], capture_output=True)
    time.sleep(5)
    subprocess.Popen([CARLA_EXE, "-windowed", "-ResX=1280", "-ResY=720"])
    for _ in range(120):
        try:
            socket.create_connection(("127.0.0.1", 2000), 2).close(); break
        except OSError:
            time.sleep(5)
    time.sleep(30)


def last_rec(p): return json.loads(open(p, encoding="utf-8").read().strip().splitlines()[-1])


def run_one(scen, d2, pol, seed):
    os.makedirs(OUT, exist_ok=True)
    out = os.path.join(OUT, "%s_%s_s%d.jsonl" % (scen, pol, seed))
    if os.path.exists(out) and os.path.getsize(out) > 0:
        return
    for attempt in (1, 2):
        if not carla_ok() or STATE["n"] >= 10:
            start_carla(); STATE["n"] = 0
        if DRY:
            h = int(hashlib.sha256((scen + pol + str(seed)).encode()).hexdigest()[:8], 16) / 0xFFFFFFFF
            a, b = 2 + 3 * h, 2 + 3 * (1 - h)
            open(out, "w").write(json.dumps(dict(policy=pol, seed=seed, amb_spawned=True, amb_crossed=True, amb2_spawned=True, amb2_crossed=True,
                                                  amb_stopped_s=a, amb2_stopped_s=b, amb_gap_s=abs(a - b), amb_sum_stopped_s=a + b,
                                                  norm_stopped_s_per_veh=3 + h, switches_per_h=100 + 20 * h, amb_first="A")) + "\n")
        else:
            env = dict(os.environ, P2_CREDIT_GAIN="16")
            cmd = [PY, "-u", "carla_runner_v2.py", "--policies", pol, "--seeds", str(seed), "--inflow", "0.25", "--n-traffic", "20", "--all-red", "2",
                   "--amb2-approach", "A1", "--amb2-dt", "0", "--amb2-dist", str(d2), "--out", out]
            try:
                with open(out.replace(".jsonl", ".log"), "w") as lg:
                    subprocess.run(cmd, stdout=lg, stderr=subprocess.STDOUT, env=env, timeout=420)
            except subprocess.TimeoutExpired:
                subprocess.run(["taskkill", "/F", "/IM", "CarlaUE4*"], capture_output=True)
                if os.path.exists(out) and os.path.getsize(out) == 0:
                    os.remove(out)
        STATE["n"] += 1
        if os.path.exists(out) and os.path.getsize(out) > 0:
            return
        start_carla(); STATE["n"] = 0


def mean(x): return sum(x) / len(x)


def boot(d, n=4000):
    rng = random.Random(0); k = len(d)
    ms = sorted(mean([d[rng.randrange(k)] for _ in range(k)]) for _ in range(n))
    return ms[int(0.025 * n)], ms[int(0.975 * n)]


def report():
    L = ["# T2 - two same-priority ambulances in opposite phases (CARLA, ground-truth perception)", "",
         "Generated %s. protocol_t2.json sha256 %s... Seeds 2000-2019. Valid run = both ambulances spawned and crossed." % (time.strftime("%Y-%m-%d %H:%M"), sha("protocol_t2.json")[:12]), ""]
    M = ("amb_stopped_s", "amb2_stopped_s", "amb_gap_s", "amb_sum_stopped_s", "norm_stopped_s_per_veh", "switches_per_h")
    for scen in SCEN:
        R = {}
        for pol in POLS:
            for s in SEEDS:
                f = os.path.join(OUT, "%s_%s_s%d.jsonl" % (scen, pol, s))
                if os.path.exists(f) and os.path.getsize(f) > 0:
                    r = last_rec(f)
                    R.setdefault(pol, {})[s] = r
        L += ["## scenario: %s (second ambulance spawn distance %.0f m)" % (scen, SCEN[scen]), "",
              "| policy | runs | valid | A stop | B stop | gap (abs A-B) | sum A+B | norm stop/veh | switches/h | A first |", "|---|---|---|---|---|---|---|---|---|---|"]
        V = {}
        for pol, rs in R.items():
            v = {s: r for s, r in rs.items() if r.get("amb_spawned") and r.get("amb_crossed") and r.get("amb2_spawned") and r.get("amb2_crossed")}
            V[pol] = v
            if v:
                L.append("| %s | %d | %d | %s | %.1f%% |" % (pol, len(rs), len(v), " | ".join("%.2f" % mean([r[m] for r in v.values()]) for m in M),
                                                           100.0 * sum(1 for r in v.values() if r.get("amb_first") == "A") / len(v)))
        for ref in ("fuzzy", "preempt"):
            if ref not in V: continue
            L += ["", "Paired difference (policy - %s), mean [95%% bootstrap], seeds valid for both:" % ref, "", "| policy | n | gap | sum | norm stop/veh |", "|---|---|---|---|---|"]
            for pol in POLS:
                if pol == ref or pol not in V: continue
                seeds = sorted(set(V[pol]) & set(V[ref]))
                cells = []
                for m in ("amb_gap_s", "amb_sum_stopped_s", "norm_stopped_s_per_veh"):
                    d = [V[pol][s][m] - V[ref][s][m] for s in seeds if V[pol][s].get(m) is not None and V[ref][s].get(m) is not None]
                    if len(d) >= 2:
                        lo, hi = boot(d); cells.append("%+.2f [%+.2f, %+.2f]" % (mean(d), lo, hi))
                    else:
                        cells.append("n/a")
                L.append("| %s | %d | %s |" % (pol, len(seeds), " | ".join(cells)))
        L.append("")
    open("REPORT_T2_carla.md", "w", encoding="utf-8", newline="\n").write("\n".join(L) + "\n")
    print("report written: REPORT_T2_carla.md", flush=True)


def main():
    freeze()
    jobs = [(sc, d, p, s) for sc, d in SCEN.items() for s in SEEDS for p in POLS]
    os.makedirs("pipeline_t2", exist_ok=True)
    for k, (sc, d, p, s) in enumerate(jobs):
        open("pipeline_t2/status.txt", "w").write("%s | run %d/%d %s %s seed %d\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), k + 1, len(jobs), sc, p, s))
        run_one(sc, d, p, s)
    report()
    open("pipeline_t2/done.txt", "w").write("done")
    print("T2 DONE", flush=True)


main()
