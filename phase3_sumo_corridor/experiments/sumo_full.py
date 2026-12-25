"""Full SUMO study: parallel, resumable. One JSON file per run; reruns skip valid files.  Usage: sumo_full.py PHASE3_DIR OUT_DIR"""
import hashlib, json, os, subprocess, sys, time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

P3, OUT = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
sys.path.insert(0, str(P3 / "src"))
from rcc.carla_bridge import sync_carla_reports
from rcc.experiments import _build_stage2_graphs, load_config
from rcc.graph import build_synthetic_graph, export_sumo_net
from rcc.sim import SimSpec, run_episode

FAST = os.environ.get("FAST") == "1"          # self-test only; never publish
CTRL = ["fixed", "actuated", "va_g", "maxpressure", "mp_aware", "mp_bias_aware", "mp_tomo_aware", "fuzzy_sugeno"]
PERC = ["oracle", "carla_bytetrack", "heterogeneous_fault"]

def plan(grids, cities, seeds):
    half = seeds[: max(2, len(seeds) // 2)]
    R = []
    def add(exp, g, seed, **kw):
        d = dict(controller="mp_tomo_aware", placement="greedy_coverage", estimator="blind_prior", perception="carla_bytetrack", budget_frac=0.30)
        d.update(kw)
        if "estimator" not in kw:
            d["estimator"] = {"maxpressure": "laplacian_tomography"}.get(d["controller"], "reliability_tomography")
        R.append((exp, g, seed, d))
    for g in cities:
        for s in seeds:
            for pc in PERC:
                for c in CTRL:
                    for b in (0.30, 1.00):
                        add("city", g, s, controller=c, perception=pc, budget_frac=b)
            for pm in ("none", "hard_preempt", "confidence_gated_preempt"):
                add("ev", g, s, ev_preemption=pm)
        for s in half:
            for load, per in (("high", 3.0), ("low", 4.75)):
                for c in ("fixed", "actuated", "maxpressure", "fuzzy_sugeno"):
                    add("demand_" + load, g, s, controller=c, bg_period_s=per)
    for g in grids:
        for s in seeds:
            for pc in PERC:
                for c in CTRL:
                    add("grid", g, s, controller=c, perception=pc)
            for e in ("blind_prior", "neighbor_interp", "laplacian_tomography", "reliability_tomography"):
                add("estimator", g, s, estimator=e, perception="heterogeneous_fault")
        for s in half:
            for p, strict in ((0.0, True), (0.02, True), (0.10, True), (0.10, False)):
                add("safety", g, s, p_exc=p, p_slow=p, slow_ms=300.0, strict_shell=strict)
    return R

def one(job):
    path, exp, g, seed, kw, common = job
    res = run_episode(SimSpec(scenario_name=exp, graph=g, seed=seed, **{**common, **kw}))
    res.update(experiment=exp, p_exc=kw.get("p_exc", 0.0), strict_shell=kw.get("strict_shell", True))
    tmp = Path(str(path) + ".tmp"); tmp.write_text(json.dumps(res)); tmp.replace(path)

def probe_libsumo(job):
    """Use libsumo only if it reproduces the TraCI result on a real episode."""
    path, exp, g, seed, kw, common = job
    code = ("import pickle,sys,json;sys.path.insert(0,%r);from rcc.sim import SimSpec,run_episode;"
            "a=pickle.load(sys.stdin.buffer);r=run_episode(SimSpec(**a));print(json.dumps([r['delay_s'],r['throughput'],r['switches_per_h']]))") % str(P3 / "src")
    import pickle
    args = pickle.dumps({**common, **kw, "scenario_name": "probe", "graph": g, "seed": seed})
    out = []
    for lib in ("0", "1"):
        r = subprocess.run([sys.executable, "-c", code], input=args, capture_output=True, env={**os.environ, "RCC_LIBSUMO": lib})
        if r.returncode:
            print("probe failed (libsumo=%s): %s" % (lib, r.stderr.decode()[-400:])); return False
        out.append(json.loads(r.stdout.decode().strip().splitlines()[-1]))
    return out[0] == out[1]

def main():
    assert os.environ.get("PYTHONHASHSEED") == "0", "set PYTHONHASHSEED=0 (controller results depend on set order)"
    cfg = load_config(P3 / "configs/default.json"); (OUT / "runs").mkdir(parents=True, exist_ok=True)
    cf = OUT / "carla_cells.json"
    if not cf.exists():
        info = sync_carla_reports(cfg["carla_bridge_dir"], OUT / "carla_sync.json")
        assert info["bridge_available"] or FAST, "CARLA bridge folder not found"
        cf.write_text(json.dumps(info["e16_d_cells"]))
    grids = [build_synthetic_graph(n) for n in cfg["stage1_topologies"]]
    cities = [] if FAST else _build_stage2_graphs(cfg["stage2_cities"], cfg)
    if FAST:
        cities = [build_synthetic_graph("grid_5x5")]; cities[0].name = "Yazd"; grids = grids[:1]
    assert all(c.source != "offline_surrogate" for c in cities), "OSM graph cache missing: " + str(cfg["city_cache_dirs"])
    seeds = list(range(3000, 3000 + (3 if FAST else 32)))
    common = dict(duration_s=900.0, demand_end_s=720.0, drain_max_s=5400.0, ev_depart_s=240.0, degrade_start_s=180.0,
                  degrade_end_s=540.0, carla_override=json.loads(cf.read_text()), net_cache_dir=str(OUT / "nets"))
    if FAST:
        common.update(duration_s=150.0, demand_end_s=110.0, ev_depart_s=40.0, degrade_start_s=30.0, degrade_end_s=100.0, drain_max_s=900.0)
    for g in grids + cities:
        net = OUT / "nets" / (g.name + ".net.xml")
        if not net.exists():
            export_sumo_net(g, net)
    code = hashlib.sha1((P3 / "src/rcc/sim.py").read_bytes() + (P3 / "src/rcc/controllers.py").read_bytes()).hexdigest()[:8]
    jobs, keys = [], []
    for exp, g, s, kw in plan(grids, cities, seeds):
        k = hashlib.sha1(json.dumps([code, exp, g.name, s, kw], sort_keys=True).encode()).hexdigest()[:20]
        keys.append(k); jobs.append((OUT / "runs" / (k + ".json"), exp, g, s, kw, common))
    assert len(set(keys)) == len(keys)
    if FAST:
        jobs = [j for j in jobs if j[1] not in ("city", "grid") or (j[4]["perception"] == "carla_bytetrack" and not j[4]["controller"].startswith("mp_"))]
    def valid(p):
        try: return "delay_s" in json.loads(p.read_text())
        except Exception: return False
    todo = [j for j in jobs if not valid(j[0])]
    print("planned %d, to run %d, workers %d" % (len(jobs), len(todo), os.cpu_count()))
    if todo:
        ef = OUT / "engine.txt"           # one engine for the whole study, also after a restart
        if not ef.exists():
            ef.write_text("1" if probe_libsumo(todo[0]) else "0")
        os.environ["RCC_LIBSUMO"] = ef.read_text(); print("libsumo:", ef.read_text() == "1")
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
    pd.DataFrame([json.loads(j[0].read_text()) for j in jobs]).to_csv(OUT / "runs_full.csv", index=False)
    (OUT / "COMPLETE").write_text(str(len(jobs)))

if __name__ == "__main__":
    main()
