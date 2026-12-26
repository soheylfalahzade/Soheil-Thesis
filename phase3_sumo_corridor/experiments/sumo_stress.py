"""Stress study on the four city networks, parallel and resumable.  Usage: sumo_stress.py PHASE3_DIR OUT_DIR"""
import hashlib, json, os, sys, time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

P3, OUT = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
sys.path.insert(0, str(P3 / "src")); sys.path.insert(0, str(P3 / "experiments"))
import sumo_full as F
from rcc.experiments import _build_stage2_graphs, load_config
from rcc.graph import build_synthetic_graph, export_sumo_net
from rcc.sim import SimSpec, run_episode

FAST = os.environ.get("FAST") == "1"      # self-test only
EST = {"maxpressure": "laplacian_tomography"}

def plan():
    R = []
    def add(exp, c, b, **kw):
        R.append((exp, dict(controller=c, budget_frac=b, estimator=EST.get(c, "reliability_tomography"),
                            placement="greedy_coverage", perception="carla_bytetrack", **kw)))
    both = ("maxpressure", "fuzzy_sugeno")
    for per in (6.0, 5.0, 4.0, 3.5, 3.0, 2.5, 2.0, 1.5):
        for c in both:
            for b in (0.3, 1.0):
                add("demand", c, b, bg_period_s=per)
        for c in ("fixed", "actuated"):
            add("demand", c, 1.0, bg_period_s=per)
    for c in both:
        for d in (0, 1, 2, 5):
            for a in (1.0, 0.5, 0.2):
                add("latency", c, 1.0, obs_delay_s=d, ema_alpha=a)
        for sig, ln in ((0.0, 300.0), (0.5, 1.0), (0.5, 300.0), (1.0, 1.0), (1.0, 300.0)):
            add("fog", c, 1.0, fog_sigma=sig, fog_len_m=ln)
        for frac in (0.0, 0.1, 0.25):
            for chk in (False, True):
                add("inject", c, 1.0, fdi_frac=frac, fdi_check=chk)
    for rate in (0.0, 0.002, 0.01):
        for n in (2, 5, 8):
            add("fake_ev", "mp_tomo_aware", 0.3, fake_ev_rate=rate, n_confirm=n)
    for ct in (0.6, 0.8, 0.9):
        for n in (1, 2, 4):
            for occ in (0.7, 0.9, 1.01):
                add("pareto", "mp_tomo_aware", 0.3, conf_thr=ct, n_confirm=n, spill_block_occ=occ)
    return R

def one(job):
    path, exp, g, seed, kw, common = job
    res = run_episode(SimSpec(scenario_name=exp, graph=g, seed=seed, **{**common, **kw}))
    res.update(kw); res.update(experiment=exp)
    tmp = Path(str(path) + ".tmp"); tmp.write_text(json.dumps(res)); tmp.replace(path)

def valid(p):
    try: return "delay_s" in json.loads(p.read_text())
    except Exception: return False

def main():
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
    jobs = []
    for g in cities:
        for seed in range(4000, 4000 + (1 if FAST else 16)):
            for exp, kw in plan():
                k = hashlib.sha1(json.dumps([code, exp, g.name, seed, kw], sort_keys=True).encode()).hexdigest()[:20]
                jobs.append((OUT / "runs" / (k + ".json"), exp, g, seed, kw, common))
    todo = [j for j in jobs if not valid(j[0])]
    print("planned %d, to run %d, workers %d" % (len(jobs), len(todo), os.cpu_count()))
    ef = OUT / "engine.txt"
    if todo and not ef.exists():
        ef.write_text("1" if F.probe_libsumo(todo[0]) else "0")
    os.environ["RCC_LIBSUMO"] = ef.read_text() if ef.exists() else "0"
    t0, errors = time.time(), []
    with ProcessPoolExecutor(max_workers=os.cpu_count()) as ex:
        futs = {ex.submit(one, j): j for j in todo}
        for i, f in enumerate(as_completed(futs), 1):
            if f.exception(): errors.append("%s %s: %r" % (futs[f][1], futs[f][4], f.exception()))
            if i % 100 == 0 or i == len(todo):
                print("%d/%d  ETA %.0f min  errors %d" % (i, len(todo), (time.time() - t0) / i * (len(todo) - i) / 60, len(errors)), flush=True)
    assert not errors, errors[:3]
    assert all(valid(j[0]) for j in jobs)
    import pandas as pd
    pd.DataFrame([json.loads(j[0].read_text()) for j in jobs]).to_csv(OUT / "runs_stress.csv", index=False)
    (OUT / "COMPLETE").write_text(str(len(jobs)))

if __name__ == "__main__":
    main()
