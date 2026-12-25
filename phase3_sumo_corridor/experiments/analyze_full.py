"""Statistics, figures and README block for the full SUMO study. Unit of pairing: seed (perception modes averaged)."""
import sys
from pathlib import Path
import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from rcc.stats import build_family_table

def paired(d, a, b, col="delay_s", key="controller"):
    x = d[d[key].isin([a, b])].pivot_table(index=["network", "seed"], columns=key, values=col).dropna()
    return x[a].values, x[b].values

def family(items):
    return pd.DataFrame(build_family_table([(n, a, b) for n, a, b in items], n_boot=10000))

def contrasts(df):
    city = df[df.experiment == "city"]
    items = []
    for net in sorted(city.network.unique()):
        for bud in (0.30, 1.00):
            d = city[(city.network == net) & (city.budget_frac.round(2) == bud)]
            for base in ("maxpressure", "fixed", "va_g", "actuated"):
                items.append(("%s, %d%% cameras, fuzzy minus %s" % (net, bud * 100, base), *paired(d, "fuzzy_sugeno", base)))
    T = family(items)
    ev = df[df.experiment == "ev"]
    E = family([("%s, gated minus %s" % (n, b), *paired(ev[ev.network == n], "confidence_gated_preempt", b, "ev_time_s", "ev_preemption"))
                for n in sorted(ev.network.unique()) for b in ("none", "hard_preempt")])
    return T, E

def table(head, rows):
    return "\n".join(["| " + " | ".join(head) + " |", "|" + " :--- |" * len(head)] + ["| " + " | ".join(map(str, r)) + " |" for r in rows])

def fmt(T):
    return table(["Contrast", "Difference (s), 95% BCa", "Holm p", "Verdict"],
                 [[r.contrast, "`%+.2f [%+.2f, %+.2f]`" % (r.mean_diff, r.bca_lo, r.bca_hi), "%.4f" % r.p_holm, r.verdict] for r in T.itertuples()])

def block(csv):
    df = pd.read_csv(csv); city = df[df.experiment == "city"]; T, E = contrasts(df)
    m = city.groupby(["network", "budget_frac", "controller"])[["delay_s", "teleports", "undrained"]].mean()
    ctr = ["actuated", "fuzzy_sugeno", "maxpressure", "va_g", "fixed"]
    rows = [[n, "%d%%" % (b * 100)] + ["%.1f" % m.loc[(n, b, c)].delay_s for c in ctr] for n, b, _ in sorted({(i[0], i[1], 0) for i in m.index})]
    n_seed = city.seed.nunique(); out = []
    out.append("%d runs. Each run simulates 900 s with 720 s of demand, then continues until the network is empty (cap 5,400 s). "
               "City cells use %d seeds, averaged over three perception modes. The cost is time loss plus departure delay over all trips:" % (len(df), n_seed))
    out.append("The Python hash seed is fixed at 0. Some controllers depend on set iteration order, so another seed shifts individual runs.")
    out.append("```math\nD = \\frac{1}{N}\\sum_{i=1}^{N} (L_i + W_i)\n```")
    out.append(table(["City", "Cameras"] + ctr, rows))
    for base in ("maxpressure", "fixed", "va_g", "actuated"):
        s = T[T.contrast.str.endswith("minus " + base)]
        out.append("- Fuzzy against `%s`: lower delay with support in %d of %d cells, higher delay with support in %d."
                   % (base, (s.verdict == "supported").sum(), len(s), (s.verdict == "harmful").sum()))
    out.append("\n`actuated` is SUMO's built-in controller. It senses every approach directly and bypasses the safety shell, so it is not a like-for-like camera baseline.")
    out.append("Mean teleports per city run: `%.2f`. Runs with unfinished vehicles at the cap: `%d`. A teleport marks a jam that SUMO removed, so cells with many teleports understate delay."
               % (city.teleports.mean(), (city.undrained > 0).sum()))
    out.append("<details><summary>All primary contrasts (one Holm family)</summary>\n\n" + fmt(T) + "\n\n</details>")
    out.append("**Emergency vehicle travel time.** Arrival share: `%.3f`.\n\n" % df[df.experiment == "ev"].ev_crossed.mean() + fmt(E))
    dm = df[df.experiment.str.startswith("demand_")].groupby(["experiment", "controller"]).delay_s.mean().unstack()
    out.append("**Demand sensitivity** (mean delay, s):\n\n" + table(["Demand"] + list(dm.columns), [[i.split("_")[1]] + ["%.1f" % v for v in r] for i, r in dm.iterrows()]))
    es = df[df.experiment == "estimator"].groupby("estimator")[["delay_s", "tomo_mape"]].mean()
    out.append("**Estimators under mixed camera faults:**\n\n" + table(["Estimator", "Delay (s)", "MAPE"], [[i, "%.2f" % r.delay_s, "%.3f" % r.tomo_mape] for i, r in es.iterrows()]))
    sf = df[df.experiment == "safety"].groupby("strict_shell").violations_total.sum()
    out.append("**Safety shell.** Violations with the strict shell: `%d`. Without it: `%d`." % (sf.get(True, 0), sf.get(False, 0)))
    return "\n\n".join(out)

def figures(csv, out):
    import matplotlib; matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    df = pd.read_csv(csv); T, _ = contrasts(df); out = Path(out); out.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(9, 0.28 * len(T) + 1))
    for i, r in enumerate(T.itertuples()):
        c = {"supported": "#1b7f3b", "harmful": "#b3261e"}.get(r.verdict, "#666666")
        ax.plot([r.bca_lo, r.bca_hi], [i, i], color=c); ax.plot(r.mean_diff, i, "o", color=c)
    ax.axvline(0, color="black", lw=.8); ax.set_yticks(range(len(T))); ax.set_yticklabels(T.contrast, fontsize=7); ax.invert_yaxis()
    ax.set_xlabel("delay difference (s), negative favours fuzzy"); fig.tight_layout(); fig.savefig(out / "full_forest.png", dpi=160); plt.close(fig)
    city = df[df.experiment == "city"]
    g = city[city.budget_frac.round(2) == 0.30].groupby(["network", "controller"]).delay_s.mean().unstack()
    ax = g[["fixed", "va_g", "maxpressure", "fuzzy_sugeno", "actuated"]].plot.bar(figsize=(10, 4.5), rot=0)
    ax.set_ylabel("mean delay (s)"); ax.set_xlabel(""); plt.tight_layout(); plt.savefig(out / "full_city_delay.png", dpi=160); plt.close()

if __name__ == "__main__":
    figures(sys.argv[1], sys.argv[2])
    Path(sys.argv[3]).write_text("# Full SUMO study\n\n" + block(sys.argv[1]) + "\n", encoding="utf-8")
