"""README text for round 4, computed from runs_round4.csv."""
import json
import pandas as pd
from rcc.stats import build_family_table

def table(head, rows):
    return "\n".join(["| " + " | ".join(head) + " |", "|" + " :--- |" * len(head)] + ["| " + " | ".join(map(str, r)) + " |" for r in rows])

def block(csv):
    df = pd.read_csv(csv); e = df[df.experiment != "tune"]; out = []
    def arm(c, exp="eval_tuned", b=1.0, hyb=False):
        s = e[(e.controller == c) & (e.experiment == exp) & (e.budget_frac.round(2) == b) & (e.hybrid.astype(str) == str(hyb))]
        return s.set_index(["network", "seed"]).delay_s
    items = []
    def add(name, a, b):
        x = pd.concat([a, b], axis=1, join="inner"); items.append((name, x.iloc[:, 0].values, x.iloc[:, 1].values))
    cams = ("va_g", "maxpressure", "fuzzy_sugeno", "fuzzy_down")
    for c in ("fixed", "actuated") + cams:
        add("%s tuned minus default" % c, arm(c), arm(c, "eval_default"))
    for b in (0.3, 1.0):
        add("fuzzy_down minus fuzzy_sugeno, %d%% cameras" % (100 * b), arm("fuzzy_down", b=b), arm("fuzzy_sugeno", b=b))
    for c in cams:
        add("hybrid minus camera only, %s, 30%% cameras" % c, arm(c, b=0.3, hyb=True), arm(c, b=0.3))
        add("hybrid %s at 30%% cameras minus tuned actuated everywhere" % c, arm(c, b=0.3, hyb=True), arm("actuated"))
        add("%s at 100%% cameras minus tuned actuated" % c, arm(c), arm("actuated"))
    T = pd.DataFrame(build_family_table(items, n_boot=10000))
    best = e[e.experiment == "eval_tuned"].groupby("controller").params.first()
    out.append("%d runs. Each controller got one setting, picked on 8 tuning seeds, then tested on 24 other seeds. All values are pooled over the four cities." % len(df))
    out.append(table(["Controller", "Chosen setting"], [[c, "`%s`" % ", ".join("%s=%s" % kv for kv in json.loads(p).items() if not (kv[0] == "act_max_gap" and c != "actuated"))] for c, p in best.items()]))
    g = e[e.experiment == "eval_tuned"].groupby(["controller", "budget_frac", "hybrid"])[["delay_s", "delay_p95_s", "stops", "co2_kg", "teleports"]].mean()
    out.append(table(["Controller", "Cameras", "Loops elsewhere", "Delay (s)", "p95 (s)", "Stops per vehicle", "CO2 per vehicle (kg)", "Teleports"],
                     [[c, "%d%%" % (100 * b), "yes" if str(h) == "True" else "no", "%.1f" % r.delay_s, "%.1f" % r.delay_p95_s, "%.2f" % r.stops, "%.3f" % r.co2_kg, "%.2f" % r.teleports]
                      for (c, b, h), r in g.iterrows()]))
    out.append(table(["Contrast (delay, s)", "Difference, 95% BCa", "Holm p", "Verdict"],
                     [[r.contrast, "`%+.1f [%+.1f, %+.1f]`" % (r.mean_diff, r.bca_lo, r.bca_hi), "%.4f" % r.p_holm, r.verdict] for r in T.itertuples()]))
    c = df[df.experiment == "eval_city"]
    x = c.pivot_table(index=["network", "budget_frac", "seed"], columns="controller", values="delay_s")
    cells = [("%s, %d%%, %s minus maxpressure" % (n, 100 * b, f), s[f].values, s["maxpressure"].values)
             for (n, b), s in x.groupby(level=[0, 1]) for f in ("fuzzy_sugeno", "fuzzy_down")]
    C = pd.DataFrame(build_family_table(cells, n_boot=10000))
    out.append("**Calibrated per city.** Max-Pressure and both fuzzy controllers each got their own setting for each city, chosen on the tuning seeds. Negative favours fuzzy.")
    out.append(table(["Contrast (delay, s)", "Difference, 95% BCa", "Holm p", "Verdict"],
                     [[r.contrast, "`%+.1f [%+.1f, %+.1f]`" % (r.mean_diff, r.bca_lo, r.bca_hi), "%.4f" % r.p_holm, r.verdict] for r in C.itertuples()]))
    return "\n\n".join(out)
