"""Round 5 tables. Unit of pairing: seed within a network; one Holm family per baseline."""
import pandas as pd
from rcc.stats import build_family_table

def table(head, rows):
    return "\n".join(["| " + " | ".join(head) + " |", "|" + " :--- |" * len(head)] + ["| " + " | ".join(map(str, r)) + " |" for r in rows])

def block(csv):
    df = pd.read_csv(csv); test = df[df.experiment.str.startswith("test_")]; abl = df[df.experiment.str.startswith("ablation_")]
    x = test.pivot_table(index=["network", "budget_frac", "seed"], columns="controller", values="delay_s")
    a = abl.set_index(["network", "budget_frac", "seed"]).delay_s
    out = ["%d test runs on 24 new seeds, eight networks. Settings were chosen on city tuning seeds only." % len(df)]
    m = x.groupby(level=[0, 1]).mean()
    act = m.xs(1.0, level=1)["actuated"]
    out.append(table(["Network", "Cameras", "fuzzy_gp", "maxpressure", "fuzzy_sugeno", "actuated (all sensed)"],
                     [[n, "%d%%" % (100 * b), "%.1f" % r.fuzzy_gp, "%.1f" % r.maxpressure, "%.1f" % r.fuzzy_sugeno, "%.1f" % act[n]] for (n, b), r in m.iterrows()]))
    def family(label, base, budgets=(0.3, 1.0)):
        items = []
        for (n, b), s in x.groupby(level=[0, 1]):
            if round(b, 2) not in budgets:
                continue
            if base == "ablation":
                other = a.loc[s.index]
            elif base == "actuated":
                other = x.xs((n, 1.0), level=(0, 1))["actuated"]
            else:
                other = s[base]
            items.append(("%s, %d%%" % (n, 100 * b), s["fuzzy_gp"].values, other.values))
        T = pd.DataFrame(build_family_table(items, n_boot=10000))
        out.append("**%s** Lower delay with support in %d of %d cells, higher with support in %d."
                   % (label, (T.verdict == "supported").sum(), len(T), (T.verdict == "harmful").sum()))
        out.append(table(["Cell", "Difference (s), 95% BCa", "Holm p", "Verdict"],
                         [[r.contrast, "`%+.1f [%+.1f, %+.1f]`" % (r.mean_diff, r.bca_lo, r.bca_hi), "%.4f" % r.p_holm, r.verdict] for r in T.itertuples()]))
    family("`fuzzy_gp` minus `maxpressure`.", "maxpressure")
    family("`fuzzy_gp` minus `fuzzy_sugeno`.", "fuzzy_sugeno")
    family("`fuzzy_gp` minus `actuated`, full cameras.", "actuated", (1.0,))
    family("Effect of the exit-queue term (`fuzzy_gp` minus the same rule without it).", "ablation")
    return "\n\n".join(out)
