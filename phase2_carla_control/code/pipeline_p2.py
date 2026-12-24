"""Unattended pipeline (resumable): wait for tuning -> select on SELECT seeds -> freeze params -> FINAL runs -> report.
Run with the carla_venv python from phase2_bridge. Every stage skips work whose output file already exists.
Aborts if protocol_p2_v2.json / protocol_p2_v2_tuning.json no longer match their frozen sha256."""
import datetime, hashlib, json, os, random, socket, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)
PY = sys.executable
DRY = os.environ.get("P2_TUNE_DRY") == "1"
CARLA_EXE = r"E:\CarlaUE4\CarlaUE4.exe"
METRICS = ["amb_stopped_s", "norm_stopped_s_per_veh", "max_wait_s", "switches_per_h", "norm_crossed_per_min", "false_preempt_s"]
SELECT_SEEDS, FINAL_SEEDS = list(range(130, 150)), list(range(1000, 1030))
ALL_POL = ["fixed", "preempt", "maxpressure", "fuzzy", "v1_mp_ev", "v2_fuzzy_dq", "v3_fuzzy_tuned", "v4_mp_tuned"]
EM_POL = ["preempt", "fuzzy", "v1_mp_ev", "v2_fuzzy_dq", "v3_fuzzy_tuned"]      # policies that have an emergency layer
STATE = {"n": 0}


def sha(path): return hashlib.sha256(open(path, "rb").read()).hexdigest()


def check_frozen():
    for j, s in (("protocol_p2_v2.json", "protocol_p2_v2.sha256"), ("protocol_p2_v2_tuning.json", "protocol_p2_v2_tuning.sha256")):
        if sha(j) != open(s).read().split()[0].strip():
            sys.exit("ABORT: %s differs from its frozen sha256" % j)


def status(msg):
    os.makedirs("pipeline", exist_ok=True)
    open("pipeline/status.txt", "w", encoding="utf-8").write("%s | %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), msg))
    print(time.strftime("%H:%M:%S"), msg, flush=True)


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


def last_rec(path):
    return json.loads(open(path, encoding="utf-8").read().strip().splitlines()[-1])


def run_one(outdir, key, pol, seed, inflow, fp, params_path):
    os.makedirs(outdir, exist_ok=True)
    out = os.path.join(outdir, "%s_s%d.jsonl" % (key, seed))
    if os.path.exists(out) and os.path.getsize(out) > 0:
        return last_rec(out)
    for attempt in (1, 2):
        if not carla_ok() or STATE["n"] >= 10:
            start_carla(); STATE["n"] = 0
        if DRY:
            h = int(hashlib.sha256((key + str(seed)).encode()).hexdigest()[:8], 16) / 0xFFFFFFFF
            rec = dict(policy=pol, seed=seed, norm_stopped_s_per_veh=2 + 6 * h, max_wait_s=10 + 30 * h, amb_stopped_s=2 + 3 * h,
                       switches_per_h=100 + 50 * h, norm_crossed_per_min=6.0, false_preempt_s=fp * h)
            open(out, "w").write(json.dumps(rec) + "\n")
        else:
            env = dict(os.environ)
            if params_path: env["P2_VARIANT_PARAMS"] = os.path.abspath(params_path)
            cmd = [PY, "-u", "carla_runner_v.py", "--policies", pol, "--seeds", str(seed), "--inflow", str(inflow),
                   "--n-traffic", "20", "--all-red", "2", "--out", out]
            if fp > 0: cmd += ["--fp-per-min", str(fp), "--hold-s", "2.0"]
            with open(out.replace(".jsonl", ".log"), "w") as lg:
                subprocess.run(cmd, stdout=lg, stderr=subprocess.STDOUT, env=env)
        STATE["n"] += 1
        if os.path.exists(out) and os.path.getsize(out) > 0:
            return last_rec(out)
        start_carla(); STATE["n"] = 0
    return None


def J(r): return r["norm_stopped_s_per_veh"] + 0.1 * r["max_wait_s"] + 0.5 * r["amb_stopped_s"]


def mean(x): return sum(x) / len(x)


# ----------------------------------------------------------------------------- stage 1/2: select + freeze params
def stage_select():
    pf = "protocol_p2_v2_params.json"
    if os.path.exists(pf):
        return
    rows = [json.loads(l) for l in open("tuning/evals.jsonl", encoding="utf-8") if l.strip()]
    chosen, table = {}, {}
    for v in ("v3_fuzzy_tuned", "v4_mp_tuned"):
        cand = sorted([r for r in rows if r["variant"] == v and r["ok"]], key=lambda r: r["J"])[:3]
        if not cand: sys.exit("ABORT: no valid tuning evaluations for " + v)
        res = []
        for c in cand:
            ppath = "tuning/params_%s_%d.json" % (v, c["idx"])
            recs = []
            for k, s in enumerate(SELECT_SEEDS):
                status("select %s idx %d seed %d" % (v, c["idx"], s))
                recs.append(run_one("select", "%s_%d" % (v, c["idx"]), v, s, 0.25, 0.0, ppath))
            good = [r for r in recs if r and all(r.get(m) is not None for m in ("norm_stopped_s_per_veh", "max_wait_s", "amb_stopped_s"))]
            if len(good) < len(SELECT_SEEDS):
                continue
            res.append(dict(idx=c["idx"], params=c["params"], J_tune=c["J"], J_select=mean([J(r) for r in good]),
                            **{m: mean([r[m] for r in good]) for m in METRICS}))
        if not res: sys.exit("ABORT: no complete select evaluation for " + v)
        best = min(res, key=lambda r: r["J_select"])
        chosen[v] = best["params"]; table[v] = res
    out = dict(chosen)
    out["rule"] = "top-3 per variant by J on tune seeds; re-run on select seeds 130-149; lowest J on select seeds is frozen"
    out["frozen_at_local"] = datetime.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %z")
    out["selection_table"] = table
    open(pf, "w", encoding="utf-8", newline="\n").write(json.dumps(out, indent=1))
    open("protocol_p2_v2_params.sha256", "w").write(sha(pf))
    status("params frozen: " + json.dumps(chosen))


# ----------------------------------------------------------------------------- stage 3: final runs
def final_jobs():
    jobs = []
    for regime, infl, pols in (("clean", 0.25, ALL_POL), ("fp", 0.25, EM_POL), ("clean", 0.15, ALL_POL), ("clean", 0.35, ALL_POL),
                               ("fp", 0.15, EM_POL), ("fp", 0.35, EM_POL)):
        for s in FINAL_SEEDS:
            for p in pols:
                jobs.append((regime, infl, p, s))
    return jobs


def stage_final():
    pf = "protocol_p2_v2_params.json"
    jobs = final_jobs()
    for k, (regime, infl, p, s) in enumerate(jobs):
        if sha(pf) != open("protocol_p2_v2_params.sha256").read().strip():
            sys.exit("ABORT: protocol_p2_v2_params.json changed after freezing")
        status("final %d/%d %s inflow %.2f %s seed %d" % (k + 1, len(jobs), regime, infl, p, s))
        run_one("finals", "%s_%.2f_%s" % (regime, infl, p), p, s, infl, 1.0 if regime == "fp" else 0.0, pf)


# ----------------------------------------------------------------------------- stage 4: report
def boot(d, n=4000):
    rng = random.Random(0); k = len(d)
    ms = sorted(mean([d[rng.randrange(k)] for _ in range(k)]) for _ in range(n))
    return ms[int(0.025 * n)], ms[int(0.975 * n)]


def load_finals():
    R = {}
    if not os.path.isdir("finals"): return R
    for f in sorted(os.listdir("finals")):
        if not f.endswith(".jsonl") or os.path.getsize(os.path.join("finals", f)) == 0: continue
        regime, infl, rest = f.split("_", 2)
        pol = rest.rsplit("_s", 1)[0]
        r = last_rec(os.path.join("finals", f))
        R.setdefault((regime, infl), {}).setdefault(pol, {})[r["seed"]] = r
    return R


def make_report():
    L = ["# Phase 2 - controller variants, final evaluation (CARLA, Town05 single junction)", "",
         "Generated %s. Seeds 1000-1029 (FINAL), never used for tuning or selection." % time.strftime("%Y-%m-%d %H:%M"),
         "Frozen files: protocol_p2_v2.json sha256 %s..., protocol_p2_v2_tuning.json %s..., protocol_p2_v2_params.json %s..." % (
             sha("protocol_p2_v2.json")[:12], sha("protocol_p2_v2_tuning.json")[:12], sha("protocol_p2_v2_params.json")[:12]), ""]
    P = json.load(open("protocol_p2_v2_params.json", encoding="utf-8"))
    L += ["## Frozen parameters", "", "```", json.dumps({k: P[k] for k in ("v3_fuzzy_tuned", "v4_mp_tuned")}, indent=1), "```", "",
          "## Selection table (select seeds 130-149)", "",
          "| variant | idx | J tune | J select | norm stop | max wait | amb stop |", "|---|---|---|---|---|---|---|"]
    for v, rs in P["selection_table"].items():
        for r in rs:
            L.append("| %s | %d | %.2f | %.2f | %.2f | %.1f | %.2f |" % (v, r["idx"], r["J_tune"], r["J_select"], r["norm_stopped_s_per_veh"], r["max_wait_s"], r["amb_stopped_s"]))
    R = load_finals()
    for (regime, infl), pols in sorted(R.items()):
        L += ["", "## %s regime, inflow %s" % ("false-alarm stress (fp 1.0/min, hold 2 s)" if regime == "fp" else "clean", infl), "",
              "| policy | n | " + " | ".join(METRICS) + " |", "|---|---|" + "---|" * len(METRICS)]
        for p in ALL_POL:
            if p in pols:
                L.append("| %s | %d | %s |" % (p, len(pols[p]), " | ".join("%.2f" % mean([r[m] for r in pols[p].values() if r.get(m) is not None] or [float("nan")]) for m in METRICS)))
        for ref in ("maxpressure", "fuzzy", "preempt"):
            if ref not in pols: continue
            L += ["", "Paired difference (policy - %s), mean [95%% bootstrap]:" % ref, "", "| policy | n | norm stop | max wait | amb stop | false preempt |", "|---|---|---|---|---|---|"]
            for p in ALL_POL:
                if p == ref or p not in pols: continue
                seeds = sorted(set(pols[p]) & set(pols[ref])); cells = []
                for m in ("norm_stopped_s_per_veh", "max_wait_s", "amb_stopped_s", "false_preempt_s"):
                    d = [pols[p][s][m] - pols[ref][s][m] for s in seeds if pols[p][s].get(m) is not None and pols[ref][s].get(m) is not None]
                    if len(d) >= 2:
                        lo, hi = boot(d); cells.append("%+.2f [%+.2f, %+.2f]" % (mean(d), lo, hi))
                    else:
                        cells.append("n/a")
                L.append("| %s | %d | %s |" % (p, len(seeds), " | ".join(cells)))
    open("REPORT_P2_v2.md", "w", encoding="utf-8", newline="\n").write("\n".join(L) + "\n")
    status("report written: REPORT_P2_v2.md")


def main():
    check_frozen()
    status("waiting for tuning to finish (tuning/done.txt)")
    while not os.path.exists("tuning/done.txt"):
        time.sleep(30 if not DRY else 0.1)
    stage_select()
    stage_final()
    make_report()
    open("pipeline/done.txt", "w").write("done")
    status("PIPELINE DONE")


main()
