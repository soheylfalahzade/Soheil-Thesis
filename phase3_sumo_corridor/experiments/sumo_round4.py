"""Tune every controller on tuning seeds, then compare on fresh seeds.  Usage: sumo_round4.py PHASE3_DIR OUT_DIR  (resumable)"""
import hashlib, json, os, sys, time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

P3, OUT = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
sys.path.insert(0, str(P3 / "src"))
from rcc.experiments import _build_stage2_graphs, load_config
from rcc.graph import build_synthetic_graph, export_sumo_net
from rcc.sim import SimSpec, run_episode

FAST = os.environ.get("FAST") == "1"
GRID = {"fixed": [{"fixed_green_s": v} for v in (12, 18, 24, 30, 40)],
        "actuated": [{"act_max_gap": v} for v in (2.0, 3.0, 4.0)],
        "va_g": [{"passage_s": v} for v in (2.0, 3.0, 4.0, 5.0)],
        "maxpressure": [{"switch_margin": v} for v in (0.0, 1.0, 3.0, 6.0)],
        "fuzzy_sugeno": [{"fz_lo": a, "fz_span": b} for a, b in ((1, 6), (2, 10), (3, 15), (4, 20))],
        "fuzzy_down": [{"fz_lo": a, "fz_span": b} for a, b in ((1, 6), (2, 10), (3, 15), (4, 20))]}
CAMERA = ("va_g", "maxpressure", "fuzzy_sugeno", "fuzzy_down")

def kw(c, b, params=None, hybrid=False):
    return dict(controller=c, budget_frac=b, ctrl_params=params, hybrid=hybrid, placement="greedy_coverage", perception="carla_bytetrack",
                estimator="laplacian_tomography" if c == "maxpressure" else "reliability_tomography")

def one(job):
    path, exp, g, seed, k, common = job
    res = run_episode(SimSpec(scenario_name=exp, graph=g, seed=seed, **{**common, **k}))
    res.update(experiment=exp, controller=k["controller"], budget_frac=k["budget_frac"], hybrid=k["hybrid"], params=json.dumps(k["ctrl_params"], sort_keys=True))
    tmp = Path(str(path) + ".tmp"); tmp.write_text(json.dumps(res)); tmp.replace(path)

def valid(p):
    try: return "co2_kg" in json.loads(p.read_text())
    except Exception: return False

def execute(jobs):
    todo = [j for j in jobs if not valid(j[0])]
    print("planned %d, to run %d, workers %d" % (len(jobs), len(todo), os.cpu_count()), flush=True)
    t0, errors = time.time(), []
    with ProcessPoolExecutor(max_workers=os.cpu_count()) as ex:
        futs = {ex.submit(one, j): j for j in todo}
        for i, f in enumerate(as_completed(futs), 1):
            if f.exception(): errors.append("%s %s: %r" % (futs[f][1], futs[f][4], f.exception()))
            if i % 100 == 0 or i == len(todo):
                print("%d/%d  ETA %.0f min  errors %d" % (i, len(todo), (time.time() - t0) / i * (len(todo) - i) / 60, len(errors)), flush=True)
    assert not errors, errors[:3]
    return [json.loads(j[0].read_text()) for j in jobs]

def main():
    import pandas as pd
    assert os.environ.get("PYTHONHASHSEED") == "0"
    cfg = load_config(P3 / "configs/default.json"); (OUT / "runs").mkdir(parents=True, exist_ok=True)
    cells = Path(os.environ.get("CELLS", Path.home() / "sumo_full/carla_cells.json"))
    if FAST:
        g = build_synthetic_graph("grid_5x5"); g.name = "Yazd"; cities = [g]
    else:
        cities = _build_stage2_graphs(cfg["stage2_cities"], cfg)
        assert all(c.source != "offline_surrogate" for c in cities), "OSM graph cache missing"
        assert cells.is_file(), "missing " + str(cells)
    common = dict(duration_s=900.0, demand_end_s=720.0, drain_max_s=5400.0, ev_depart_s=240.0, degrade_start_s=180.0, degrade_end_s=540.0,
                  carla_override=json.loads(cells.read_text()) if cells.is_file() else None, net_cache_dir=str(OUT / "nets"))
    if FAST:
        common.update(duration_s=150.0, demand_end_s=110.0, ev_depart_s=40.0, degrade_start_s=30.0, degrade_end_s=100.0, drain_max_s=900.0)
    for g in cities:
        if not (OUT / "nets" / (g.name + ".net.xml")).exists():
            export_sumo_net(g, OUT / "nets" / (g.name + ".net.xml"))
    code = hashlib.sha1((P3 / "src/rcc/sim.py").read_bytes() + (P3 / "src/rcc/controllers.py").read_bytes()).hexdigest()[:8]
    def job(exp, g, seed, k):
        h = hashlib.sha1(json.dumps([code, exp, g.name, seed, k], sort_keys=True).encode()).hexdigest()[:20]
        return (OUT / "runs" / (h + ".json"), exp, g, seed, k, common)
    tune = [job("tune", g, s, kw(c, 1.0, p)) for g in cities for s in range(5000, 5001 if FAST else 5008) for c, ps in GRID.items() for p in (ps[:2] if FAST else ps)]
    t = pd.DataFrame(execute(tune))
    # one setting per controller, chosen by mean delay relative to each city, on tuning seeds only
    t["rel"] = t.delay_s / t.groupby("network").delay_s.transform("mean")
    best = {c: json.loads(t[t.controller == c].groupby("params").rel.mean().idxmin()) for c in GRID}
    (OUT / "best_params.json").write_text(json.dumps(best, indent=1))
    ev = []
    for g in cities:
        for s in range(6000, 6002 if FAST else 6024):
            for c in GRID:
                for b in ((0.3, 1.0) if c in CAMERA else (1.0,)):
                    ev += [job("eval_default", g, s, kw(c, b)), job("eval_tuned", g, s, kw(c, b, best[c]))]
                if c in CAMERA:
                    ev.append(job("eval_tuned", g, s, kw(c, 0.3, {**best[c], "act_max_gap": best["actuated"]["act_max_gap"]}, True)))
    # second arm: every controller calibrated per city, still on the tuning seeds only
    for g in cities:
        local = {c: json.loads(t[(t.controller == c) & (t.network == g.name)].groupby("params").delay_s.mean().idxmin()) for c in GRID}
        for s in range(6000, 6002 if FAST else 6024):
            for c in ("maxpressure", "fuzzy_sugeno", "fuzzy_down"):
                for b in (0.3, 1.0):
                    ev.append(job("eval_city", g, s, kw(c, b, local[c])))
    pd.DataFrame(t.to_dict("records") + execute(ev)).to_csv(OUT / "runs_round4.csv", index=False)
    (OUT / "COMPLETE").write_text(str(len(tune) + len(ev)))

if __name__ == "__main__":
    main()
