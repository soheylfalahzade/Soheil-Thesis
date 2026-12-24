"""Random-search tuning of V3 (fuzzy) and V4 (max-pressure) in CARLA on the TUNE seeds. Resumable.
Run with the carla_venv python from phase2_bridge. Aborts unless protocol_p2_v2_tuning.json matches its frozen sha256."""
import hashlib, json, os, random, socket, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)
PY = sys.executable
DRY = os.environ.get("P2_TUNE_DRY") == "1"
CARLA_EXE = r"E:\CarlaUE4\CarlaUE4.exe"
OUT = "tuning"
os.makedirs(OUT, exist_ok=True)
raw = open("protocol_p2_v2_tuning.json", "rb").read()
if hashlib.sha256(raw).hexdigest() != open("protocol_p2_v2_tuning.sha256").read().strip():
    sys.exit("ABORT: tuning protocol does not match its frozen sha256")
P = json.loads(raw.decode("utf-8"))
SEEDS, N = P["tune_seeds"], P["budget_per_variant"]["random_search_evaluations"]
METRICS = ["norm_stopped_s_per_veh", "max_wait_s", "amb_stopped_s", "switches_per_h", "norm_crossed_per_min", "false_preempt_s"]


def r3(x): return round(float(x), 3)


def schedule():
    rng = random.Random(P["rng_seed"])
    sched = []
    for i in range(N + 1):
        for v in ("v3_fuzzy_tuned", "v4_mp_tuned"):
            d = P["variants"][v]; rg = d["ranges"]
            if i == 0:
                params = dict(d["defaults"])
            elif v == "v3_fuzzy_tuned":
                lo, me, hi = sorted(rng.uniform(*b) for b in rg["free_values_sorted_from"])
                params = dict(q_scale=r3(rng.uniform(*rg["q_scale"])), low_free=r3(lo), med_free=r3(me), high_free=r3(hi),
                              wait_long_free=r3(rng.uniform(*rg["wait_long_free"])), switch_margin=r3(rng.uniform(*rg["switch_margin"])),
                              min_green=r3(rng.uniform(*rg["min_green"])), max_green=r3(rng.uniform(*rg["max_green"])))
            else:
                params = dict(min_green=r3(rng.uniform(*rg["min_green"])), max_green=r3(rng.uniform(*rg["max_green"])))
            sched.append((v, i, params))
    return sched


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


def run_seed(v, i, params, seed, state):
    out = os.path.join(OUT, f"out_{v}_{i}_s{seed}.jsonl")
    if os.path.exists(out) and os.path.getsize(out) > 0:
        return json.loads(open(out, encoding="utf-8").read().strip().splitlines()[-1])
    pf = os.path.join(OUT, f"params_{v}_{i}.json")
    json.dump({v: params}, open(pf, "w"))
    for attempt in (1, 2):
        if not carla_ok() or state["n"] >= 10:
            start_carla(); state["n"] = 0
        if DRY:
            h = int(hashlib.sha256((v + str(params) + str(seed)).encode()).hexdigest()[:8], 16) / 0xFFFFFFFF
            rec = dict(policy=v, seed=seed, norm_stopped_s_per_veh=2 + 6 * h, max_wait_s=10 + 30 * h, amb_stopped_s=2 + 3 * h,
                       switches_per_h=100 + 50 * h, norm_crossed_per_min=6.0, false_preempt_s=0.0)
            open(out, "w").write(json.dumps(rec) + "\n")
        else:
            env = dict(os.environ, P2_VARIANT_PARAMS=os.path.abspath(pf))
            with open(os.path.join(OUT, f"log_{v}_{i}_s{seed}.log"), "w") as lg:
                subprocess.run([PY, "-u", "carla_runner_v.py", "--policies", v, "--seeds", str(seed), "--inflow", "0.25",
                                "--n-traffic", "20", "--all-red", "2", "--out", out], stdout=lg, stderr=subprocess.STDOUT, env=env)
        state["n"] += 1
        if os.path.exists(out) and os.path.getsize(out) > 0:
            return json.loads(open(out, encoding="utf-8").read().strip().splitlines()[-1])
        start_carla(); state["n"] = 0
    return None


def main():
    ev_path = os.path.join(OUT, "evals.jsonl")
    done = set()
    if os.path.exists(ev_path):
        for l in open(ev_path, encoding="utf-8"):
            if l.strip():
                r = json.loads(l); done.add((r["variant"], r["idx"]))
    state = {"n": 0}
    for v, i, params in schedule():
        if (v, i) in done:
            continue
        recs = [run_seed(v, i, params, s, state) for s in SEEDS]
        ok = all(r is not None and all(r.get(m) is not None for m in METRICS[:3]) for r in recs)
        row = dict(variant=v, idx=i, params=params, n=len([r for r in recs if r]), ok=ok)
        if ok:
            for m in METRICS:
                vals = [r[m] for r in recs if r.get(m) is not None]
                row[m] = sum(vals) / len(vals)
            row["J"] = row["norm_stopped_s_per_veh"] + 0.1 * row["max_wait_s"] + 0.5 * row["amb_stopped_s"]
        open(ev_path, "a", encoding="utf-8").write(json.dumps(row) + "\n")
        print(time.strftime("%H:%M:%S"), v, i, "ok" if ok else "FAILED", "J=%.3f" % row["J"] if ok else "", flush=True)
    print("ALL DONE", flush=True)
    open(os.path.join(OUT, "done.txt"), "w").write("done")


main()