"""T3 experiments on the ABSTRACT queue model (not CARLA): K = 0..4 neighbourhood size, corridor and grid topologies, three demand levels,
message delay/loss, paired by seed. Usage: python run_t3_experiments.py --out t3_results.csv [--seeds 20] [--topos corridor5,corridor7,grid2,grid3]"""
import argparse, csv, itertools, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from network_sim import net_policy, run_net
from toy_sim import Scenario
from topology import corridor, grid

METRICS = ["ord_delay_s", "ord_queue_per_approach", "em_delay_mean", "spillback_per_h", "throughput_vph", "false_preempt_s", "max_wait_s",
           "switches_per_h", "em_incomplete", "arrivals"]
TOPOS = {"corridor5": lambda: corridor(5), "corridor7": lambda: corridor(7), "grid2": lambda: grid(2, 2), "grid3": lambda: grid(3, 3)}
BASE = ("Fixed-time", "Fixed+preempt", "Max-pressure", "Fuzzy K=0")
KS = ("Fuzzy K=1", "Fuzzy K=2", "Fuzzy K=3", "Fuzzy K=4")
IMPAIR = ((0.0, 0.0), (2.0, 0.0), (0.0, 0.2), (0.0, 0.5))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="t3_results.csv")
    ap.add_argument("--seeds", type=int, default=20)
    ap.add_argument("--duration", type=float, default=900.0)
    ap.add_argument("--lams", default="0.12,0.2,0.28")
    ap.add_argument("--impair-lams", default="0.12,0.28")
    ap.add_argument("--topos", default="corridor5,corridor7,grid2,grid3")
    a = ap.parse_args()
    lams = [float(x) for x in a.lams.split(",")]
    imp_lams = {float(x) for x in a.impair_lams.split(",")}
    rows, t0 = [], time.time()
    for tn in a.topos.split(","):
        net = TOPOS[tn]()
        for lam in lams:
            for seed in range(a.seeds):
                sc = Scenario(n_junc=net.n, duration_s=a.duration, lam=lam, n_emergency=4, corridor_share=1.0)
                jobs = [(p, 0.0, 0.0) for p in BASE] + [(p, d, q) for p in KS for (d, q) in IMPAIR if (d, q) == (0.0, 0.0) or lam in imp_lams]
                for pol, d, q in jobs:
                    kw = dict(delay_s=d, drop_p=q) if pol.startswith("Fuzzy K=") and pol != "Fuzzy K=0" else {}
                    m, _ = run_net(net, net_policy(pol, net, seed, **kw), sc, seed)
                    rows.append(dict(topo=tn, lam=lam, policy=pol, delay_s=d, drop_p=q, seed=seed, **{k: m[k] for k in METRICS}))
            print("%s lam %.2f done (%.0f s)" % (tn, lam, time.time() - t0), flush=True)
    with open(a.out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)
    print("wrote", a.out, len(rows), "rows")


if __name__ == "__main__":
    main()
