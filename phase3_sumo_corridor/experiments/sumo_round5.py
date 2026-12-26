"""Evaluate fuzzy_gp: tune on tuning seeds, test on fresh seeds, eight networks.  Usage: sumo_round5.py PHASE3_DIR OUT_DIR  (resumable)"""
import hashlib, json, os, sys
from pathlib import Path
P3, OUT = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
sys.path.insert(0, str(P3 / "src")); sys.path.insert(0, str(P3 / "experiments"))
import sumo_round4 as R
from rcc.experiments import _build_stage2_graphs, load_config
from rcc.graph import build_synthetic_graph, export_sumo_net

def main():
    import pandas as pd
    assert os.environ.get("PYTHONHASHSEED") == "0"
    cfg = load_config(P3 / "configs/default.json"); (OUT / "runs").mkdir(parents=True, exist_ok=True)
    cells = Path(os.environ.get("CELLS", Path.home() / "sumo_full/carla_cells.json"))
    grids = [build_synthetic_graph(n) for n in cfg["stage1_topologies"]]
    if R.FAST:
        cities = [build_synthetic_graph("grid_5x5")]; cities[0].name = "Yazd"; grids = grids[:1]
    else:
        cities = _build_stage2_graphs(cfg["stage2_cities"], cfg)
        assert all(c.source != "offline_surrogate" for c in cities) and cells.is_file()
    common = dict(duration_s=900.0, demand_end_s=720.0, drain_max_s=5400.0, ev_depart_s=240.0, degrade_start_s=180.0, degrade_end_s=540.0,
                  carla_override=json.loads(cells.read_text()) if cells.is_file() else None, net_cache_dir=str(OUT / "nets"))
    if R.FAST:
        common.update(duration_s=150.0, demand_end_s=110.0, ev_depart_s=40.0, degrade_start_s=30.0, degrade_end_s=100.0, drain_max_s=900.0)
    for g in cities + grids:
        if not (OUT / "nets" / (g.name + ".net.xml")).exists():
            export_sumo_net(g, OUT / "nets" / (g.name + ".net.xml"))
    code = hashlib.sha1((P3 / "src/rcc/sim.py").read_bytes() + (P3 / "src/rcc/controllers.py").read_bytes()).hexdigest()[:8]
    def job(exp, g, seed, k):
        h = hashlib.sha1(json.dumps([code, exp, g.name, seed, k], sort_keys=True).encode()).hexdigest()[:20]
        return (OUT / "runs" / (h + ".json"), exp, g, seed, k, common)
    grid = {"fuzzy_gp": [{"gp_down": d, "gp_hold": h} for d in (0.0, 0.5, 1.0) for h in (2.0, 4.0, 6.0)],
            "maxpressure": R.GRID["maxpressure"], "fuzzy_sugeno": R.GRID["fuzzy_sugeno"]}
    tune = [job("tune", g, s, R.kw(c, b, p)) for g in cities for s in range(5000, 5001 if R.FAST else 5008)
            for c, ps in grid.items() for p in (ps[:2] if R.FAST else ps) for b in (0.3, 1.0)]
    t = pd.DataFrame(R.execute(tune))
    t["rel"] = t.delay_s / t.groupby(["network", "budget_frac"]).delay_s.transform("mean")
    best = {c: json.loads(t[t.controller == c].groupby("params").rel.mean().idxmin()) for c in grid}
    (OUT / "best_params.json").write_text(json.dumps(best, indent=1))
    ev = []
    for g in cities + grids:
        kind = "city" if g in cities else "grid"
        for s in range(7000, 7002 if R.FAST else 7024):
            ev.append(job("test_" + kind, g, s, R.kw("actuated", 1.0)))
            for b in (0.3, 1.0):
                for c in grid:
                    ev.append(job("test_" + kind, g, s, R.kw(c, b, best[c])))
                ev.append(job("ablation_" + kind, g, s, R.kw("fuzzy_gp", b, {**best["fuzzy_gp"], "gp_down": 0.0})))
    pd.DataFrame(R.execute(ev)).to_csv(OUT / "runs_round5.csv", index=False)
    (OUT / "COMPLETE").write_text(str(len(tune) + len(ev)))

if __name__ == "__main__":
    main()
