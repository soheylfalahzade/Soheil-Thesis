"""Builds REPORT_T3_abstract.md from t3_results.csv (ABSTRACT queue model, not CARLA). Paired by seed; 95% bootstrap (4000 resamples)."""
import csv, os, sys, time
import numpy as np

SRC = sys.argv[1] if len(sys.argv) > 1 else "t3_results.csv"
OUT = sys.argv[2] if len(sys.argv) > 2 else "REPORT_T3_abstract.md"
R = list(csv.DictReader(open(SRC, newline="")))
for r in R:
    for k in r:
        if k not in ("topo", "policy"):
            r[k] = float(r[k])
ORDER = ["Fixed-time", "Fixed+preempt", "Max-pressure", "Fuzzy K=0", "Fuzzy K=1", "Fuzzy K=2", "Fuzzy K=3", "Fuzzy K=4"]
M = ["ord_delay_s", "em_delay_mean", "spillback_per_h", "throughput_vph", "false_preempt_s", "max_wait_s", "switches_per_h", "em_incomplete"]
rng = np.random.default_rng(0)


def sel(topo, lam, pol, d=0.0, q=0.0):
    return {int(r["seed"]): r for r in R if r["topo"] == topo and r["lam"] == lam and r["policy"] == pol and r["delay_s"] == d and r["drop_p"] == q}


def diff(a, b, m):
    s = sorted(set(a) & set(b))
    x = np.array([a[i][m] - b[i][m] for i in s], float)
    x = x[np.isfinite(x)]
    if len(x) < 2:
        return "n/a"
    bs = np.sort(rng.choice(x, size=(4000, len(x))).mean(axis=1))
    return "%+.2f [%+.2f, %+.2f]" % (x.mean(), bs[100], bs[3899])


def mean(a, m):
    v = np.array([r[m] for r in a.values()], float)
    return np.nanmean(v) if len(v) else float("nan")


L = ["# T3 - K-hop coordination on corridor and grid networks (ABSTRACT queue model, not CARLA)", "",
     "Generated %s from %s (%d rows). Seeds paired; intervals are 95%% bootstrap of the mean paired difference." % (time.strftime("%Y-%m-%d %H:%M"), os.path.basename(SRC), len(R)),
     "Corridor: only the through direction A1 is connected. Grid: four directions, through movements only; emergencies enter at an external entry and go straight.",
     "K = 0: no communication. K = 1..4: neighbours up to K junctions away (state and advance notices). Hop weight default (1, 0.5, 0.25, 0.125).", ""]
topos = sorted({r["topo"] for r in R}, key=lambda t: ["corridor5", "corridor7", "grid2", "grid3"].index(t) if t in ("corridor5", "corridor7", "grid2", "grid3") else 9)
lams = sorted({r["lam"] for r in R})
for tp in topos:
    for lam in lams:
        base = {p: sel(tp, lam, p) for p in ORDER}
        if not all(base[p] for p in ORDER):
            continue
        L += ["## %s, lam = %.2f veh/s per external approach (no message loss)" % (tp, lam), "", "| policy | " + " | ".join(M) + " |", "|---|" + "---|" * len(M)]
        for p in ORDER:
            L.append("| %s | %s |" % (p, " | ".join("%.2f" % mean(base[p], m) for m in M)))
        L += ["", "Paired difference, mean [95% bootstrap]:", "", "| comparison | ord_delay_s | em_delay_mean | spillback_per_h | false_preempt_s | max_wait_s |", "|---|---|---|---|---|---|"]
        for a, b in (("Fuzzy K=1", "Fuzzy K=0"), ("Fuzzy K=2", "Fuzzy K=1"), ("Fuzzy K=3", "Fuzzy K=1"), ("Fuzzy K=4", "Fuzzy K=1"),
                     ("Fuzzy K=1", "Max-pressure"), ("Fuzzy K=2", "Max-pressure"), ("Fuzzy K=4", "Max-pressure"), ("Fuzzy K=2", "Fixed+preempt")):
            L.append("| %s - %s | %s |" % (a, b, " | ".join(diff(base[a], base[b], m) for m in ("ord_delay_s", "em_delay_mean", "spillback_per_h", "false_preempt_s", "max_wait_s"))))
        L.append("")
        imp = [(d, q) for d in (0.0, 2.0) for q in (0.0, 0.2, 0.5) if (d == 0.0 or q == 0.0)]
        if sel(tp, lam, "Fuzzy K=2", 2.0, 0.0):
            L += ["Message impairment (K-hop minus K=1 under the same impairment; K=1 absolute in brackets):", "", "| delay s | drop | K | ord_delay_s | em_delay_mean | false_preempt_s |", "|---|---|---|---|---|---|"]
            for d, q in ((2.0, 0.0), (0.0, 0.2), (0.0, 0.5)):
                k1 = sel(tp, lam, "Fuzzy K=1", d, q)
                L.append("| %.0f | %.1f | 1 | %.2f | %.2f | %.2f |" % (d, q, mean(k1, "ord_delay_s"), mean(k1, "em_delay_mean"), mean(k1, "false_preempt_s")))
                for K in (2, 3, 4):
                    kk = sel(tp, lam, "Fuzzy K=%d" % K, d, q)
                    L.append("| %.0f | %.1f | %d | %s | %s | %s |" % (d, q, K, diff(kk, k1, "ord_delay_s"), diff(kk, k1, "em_delay_mean"), diff(kk, k1, "false_preempt_s")))
            L.append("")
open(OUT, "w", encoding="utf-8", newline="\n").write("\n".join(L) + "\n")
print("wrote", OUT)
