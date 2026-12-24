"""T3d (ABSTRACT queue model, not CARLA): K-independent disturbance metrics. toy_sim's false_preempt_s excludes junctions inside the policy's own K-hop window,
so it is NOT comparable across K. Here: emerg_mode_s = junction-seconds in emergency mode; false_preempt_h1_s = junction-seconds in emergency mode at junctions that are
neither occupied by an emergency vehicle nor the next junction on its line (fixed window 1 for every K). Usage: python run_t3d.py [--seeds 10] -> t3d_results.csv, REPORT_T3d_abstract.md"""
import argparse, csv, os, sys, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from network_sim import net_policy, run_net
from toy_sim import Scenario
from topology import corridor, grid

POL = ("Fixed+preempt", "Fuzzy K=0", "Fuzzy K=1", "Fuzzy K=2", "Fuzzy K=3", "Fuzzy K=4")
M = ["ord_delay_s", "em_delay_mean", "emerg_mode_s", "false_preempt_h1_s", "throughput_vph"]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--seeds", type=int, default=10); a = ap.parse_args()
    rows, t0 = [], time.time()
    for tn, net in (("corridor5", corridor(5)), ("corridor7", corridor(7)), ("grid5", grid(5, 5))):
        for lam in (0.12, 0.2, 0.28):
            for seed in range(a.seeds):
                sc = Scenario(n_junc=net.n, duration_s=900.0, lam=lam, n_emergency=4, corridor_share=1.0)
                for p in POL:
                    m, _ = run_net(net, net_policy(p, net, seed), sc, seed)
                    rows.append(dict(topo=tn, lam=lam, policy=p, seed=seed, **{k: m[k] for k in M}))
            print("%s lam %.2f done (%.0f s)" % (tn, lam, time.time() - t0), flush=True)
    with open("t3d_results.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    rng = np.random.default_rng(0)
    sel = lambda tn, lam, p: {r["seed"]: r for r in rows if r["topo"] == tn and r["lam"] == lam and r["policy"] == p}
    mean = lambda d, m: float(np.mean([r[m] for r in d.values()]))

    def diff(d, ref, m):
        x = np.array([d[i][m] - ref[i][m] for i in sorted(set(d) & set(ref))], float)
        bs = np.sort(rng.choice(x, size=(4000, len(x))).mean(axis=1)); return "%+.2f [%+.2f, %+.2f]" % (x.mean(), bs[100], bs[3899])

    L = ["# T3d - K-independent disturbance metrics (ABSTRACT queue model, not CARLA)", "",
         "emerg_mode_s: junction-seconds in emergency mode. false_preempt_h1_s: the same at junctions that are neither occupied by an emergency vehicle nor the next junction on its line. "
         "Cells after the absolute K=1 row: paired difference to Fuzzy K=1, mean [95% bootstrap].", ""]
    for tn in ("corridor5", "corridor7", "grid5"):
        for lam in (0.12, 0.2, 0.28):
            k1 = sel(tn, lam, "Fuzzy K=1")
            L += ["## %s, lam %.2f" % (tn, lam), "", "| policy | " + " | ".join(M) + " |", "|---|" + "---|" * len(M),
                  "| Fuzzy K=1 (absolute) | " + " | ".join("%.2f" % mean(k1, m) for m in M) + " |"]
            for p in POL:
                if p != "Fuzzy K=1":
                    L.append("| %s | %s |" % (p, " | ".join(diff(sel(tn, lam, p), k1, m) for m in M)))
            L.append("")
    open("REPORT_T3d_abstract.md", "w", encoding="utf-8", newline="\n").write("\n".join(L) + "\n")
    print("wrote t3d_results.csv REPORT_T3d_abstract.md")


if __name__ == "__main__":
    main()
