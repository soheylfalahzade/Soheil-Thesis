"""T3c (ABSTRACT queue model, not CARLA): (1) 5x5 grid, where chains of 3-4 hops exist, K = 0..4; (2) mechanism ablation on corridors:
for K = 2, 3, 4 split the hop-h coordination into state-only (occupancy in the downstream input, no advance notices), notices-only (hop weights 0 beyond hop 1,
notices on) and both. Usage: python run_t3c.py [--seeds-grid 10] [--seeds-mech 20]  -> t3c_grid5.csv, t3c_mech.csv, REPORT_T3c_abstract.md"""
import argparse, csv, os, sys, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from network_sim import net_policy, run_net
from toy_sim import Scenario
from topology import corridor, grid

METRICS = ["ord_delay_s", "ord_queue_per_approach", "em_delay_mean", "spillback_per_h", "throughput_vph", "false_preempt_s", "max_wait_s",
           "switches_per_h", "em_incomplete", "arrivals"]
VAR = {"state-only": dict(hop2_notices=False), "notices-only": dict(hop_weights=(1.0, 0.0, 0.0, 0.0)), "both": {}}


def write(path, rows):
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds-grid", type=int, default=10)
    ap.add_argument("--seeds-mech", type=int, default=20)
    ap.add_argument("--lams", default="0.12,0.2,0.28")
    a = ap.parse_args()
    lams = [float(x) for x in a.lams.split(",")]
    t0, rows = time.time(), []
    net = grid(5, 5)
    for lam in lams:
        for seed in range(a.seeds_grid):
            sc = Scenario(n_junc=net.n, duration_s=900.0, lam=lam, n_emergency=4, corridor_share=1.0)
            for pol in ("Fixed-time", "Fixed+preempt", "Max-pressure", "Fuzzy K=0", "Fuzzy K=1", "Fuzzy K=2", "Fuzzy K=3", "Fuzzy K=4"):
                m, _ = run_net(net, net_policy(pol, net, seed), sc, seed)
                rows.append(dict(topo="grid5", lam=lam, policy=pol, delay_s=0.0, drop_p=0.0, seed=seed, **{k: m[k] for k in METRICS}))
        print("grid5 lam %.2f done (%.0f s)" % (lam, time.time() - t0), flush=True)
    write("t3c_grid5.csv", rows)
    mech = []
    for tn, net in (("corridor5", corridor(5)), ("corridor7", corridor(7))):
        for lam in lams:
            for seed in range(a.seeds_mech):
                sc = Scenario(n_junc=net.n, duration_s=900.0, lam=lam, n_emergency=4, corridor_share=1.0)
                m, _ = run_net(net, net_policy("Fuzzy K=1", net, seed), sc, seed)
                mech.append(dict(topo=tn, lam=lam, K=1, variant="K=1", seed=seed, **{k: m[k] for k in METRICS}))
                for K in (2, 3, 4):
                    for vn, kw in VAR.items():
                        m, _ = run_net(net, net_policy("Fuzzy K=%d" % K, net, seed, **kw), sc, seed)
                        mech.append(dict(topo=tn, lam=lam, K=K, variant=vn, seed=seed, **{k: m[k] for k in METRICS}))
            print("%s lam %.2f mechanism done (%.0f s)" % (tn, lam, time.time() - t0), flush=True)
    write("t3c_mech.csv", mech)
    rng = np.random.default_rng(0)

    def sel(tn, lam, K, vn):
        return {int(r["seed"]): r for r in mech if r["topo"] == tn and r["lam"] == lam and r["K"] == K and r["variant"] == vn}

    def mean(d, m):
        return float(np.mean([r[m] for r in d.values()]))

    def diff(d, ref, m):
        s = sorted(set(d) & set(ref)); x = np.array([d[i][m] - ref[i][m] for i in s], float)
        bs = np.sort(rng.choice(x, size=(4000, len(x))).mean(axis=1))
        return "%+.2f [%+.2f, %+.2f]" % (x.mean(), bs[100], bs[3899])

    L = ["# T3c - mechanism ablation of K-hop coordination (ABSTRACT queue model, not CARLA)", "",
         "Each cell: paired difference to Fuzzy K=1, mean [95% bootstrap]. state-only = hop-h occupancy enters the downstream input (weights 1, .5, .25, .125), no advance notices beyond hop 1; "
         "notices-only = advance notices to K junctions ahead, hop-h occupancy weight 0; both = default.", ""]
    for tn in ("corridor5", "corridor7"):
        for lam in lams:
            k1 = sel(tn, lam, 1, "K=1")
            L += ["## %s, lam %.2f" % (tn, lam), "", "| K | variant | ord_delay_s | em_delay_mean | spillback_per_h | false_preempt_s | throughput_vph |", "|---|---|---|---|---|---|---|"]
            L.append("| 1 | K=1 (absolute) | %.2f | %.2f | %.2f | %.2f | %.0f |" % tuple(mean(k1, m) for m in ("ord_delay_s", "em_delay_mean", "spillback_per_h", "false_preempt_s", "throughput_vph")))
            for K in (2, 3, 4):
                for vn in VAR:
                    d = sel(tn, lam, K, vn)
                    L.append("| %d | %s | %s |" % (K, vn, " | ".join(diff(d, k1, m) for m in ("ord_delay_s", "em_delay_mean", "spillback_per_h", "false_preempt_s", "throughput_vph"))))
            L.append("")
    open("REPORT_T3c_abstract.md", "w", encoding="utf-8", newline="\n").write("\n".join(L) + "\n")
    print("wrote t3c_grid5.csv t3c_mech.csv REPORT_T3c_abstract.md")


if __name__ == "__main__":
    main()
