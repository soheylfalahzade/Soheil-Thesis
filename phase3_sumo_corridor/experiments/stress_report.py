"""Turns runs_stress.csv into README sections, tables and figures. All numbers and verdict counts come from the data."""
from pathlib import Path
import pandas as pd

def table(head, rows):
    return "\n".join(["| " + " | ".join(head) + " |", "|" + " :--- |" * len(head)] + ["| " + " | ".join(map(str, r)) + " |" for r in rows])

def diff(d, col, cond_a, cond_b):
    """Mean paired difference a minus b over (network, seed), with a bootstrap interval."""
    import numpy as np
    k = ["network", "seed"]
    a, b = d[cond_a].set_index(k)[col], d[cond_b].set_index(k)[col]
    x = (a - b).dropna().to_numpy()
    if not len(x):
        return "n/a"
    m = np.random.default_rng(0).choice(x, (4000, len(x))).mean(1)
    return "`%+.1f [%+.1f, %+.1f]`" % (x.mean(), np.percentile(m, 2.5), np.percentile(m, 97.5))

def sections(csv):
    df = pd.read_csv(csv); out = {}
    d = df[df.experiment == "demand"]
    g = d.groupby(["bg_period_s", "controller", "budget_frac"]).agg(delay=("delay_s", "mean"), jam=("teleports", lambda s: (s > 0).mean()))
    cols = sorted({(c, b) for _, c, b in g.index})
    rows = [["%.1f" % p] + ["%.0f (%.0f%%)" % (g.loc[(p, c, b)].delay, 100 * g.loc[(p, c, b)].jam) if (p, c, b) in g.index else "n/a" for c, b in cols]
            for p in sorted({i[0] for i in g.index}, reverse=True)]
    out["demand"] = table(["Seconds between departures"] + ["%s, %d%%" % (c, 100 * b) for c, b in cols], rows) + \
        "\n\nCells show mean delay in seconds and, in brackets, the share of runs where SUMO had to remove a jam."
    d = df[df.experiment == "latency"]; rows = []
    for c in sorted(d.controller.unique()):
        s = d[d.controller == c]; base = (s.obs_delay_s == 0) & (s.ema_alpha == 1.0)
        for (dl, a), grp in s.groupby(["obs_delay_s", "ema_alpha"]):
            cond = (s.obs_delay_s == dl) & (s.ema_alpha == a)
            rows.append([c, dl, a, "%.1f" % grp.delay_s.mean(), diff(s, "delay_s", cond, base)])
    out["latency"] = table(["Controller", "Max sensor delay (s)", "Smoothing weight", "Delay (s)", "Change from no delay, no smoothing"], rows)
    d = df[df.experiment == "fog"]; rows = []
    for c in sorted(d.controller.unique()):
        s = d[d.controller == c]; base = s.fog_sigma == 0
        for sig in sorted(x for x in s.fog_sigma.unique() if x > 0):
            ind, cor = (s.fog_sigma == sig) & (s.fog_len_m < 10), (s.fog_sigma == sig) & (s.fog_len_m >= 10)
            rows.append([c, sig, diff(s, "delay_s", ind, base), diff(s, "delay_s", cor, base), diff(s, "delay_s", cor, ind)])
    out["fog"] = table(["Controller", "Fog strength", "Independent noise vs clear", "Correlated fog vs clear", "Correlated minus independent"], rows)
    d = df[df.experiment == "inject"]; rows = []
    for c in sorted(d.controller.unique()):
        s = d[d.controller == c]; clean = (s.fdi_frac == 0) & (~s.fdi_check)
        for (fr, chk), _ in s.groupby(["fdi_frac", "fdi_check"]):
            rows.append([c, "%d%%" % (100 * fr), "on" if chk else "off", diff(s, "delay_s", (s.fdi_frac == fr) & (s.fdi_check == chk), clean)])
    out["inject"] = table(["Controller", "Cameras attacked", "Speed check", "Delay change (s)"], rows)
    d = df[df.experiment == "fake_ev"]
    g = d.groupby(["fake_ev_rate", "n_confirm"])[["delay_s", "false_preempt_s", "ev_time_s"]].mean()
    out["fake_ev"] = table(["False alarms per signal per second", "Confirmations needed", "Ordinary delay (s)", "Wrong priority time (s)", "Ambulance time (s)"],
                           [[r, n, "%.1f" % v.delay_s, "%.0f" % v.false_preempt_s, "%.1f" % v.ev_time_s] for (r, n), v in g.iterrows()])
    pt = pareto(df)
    out["pareto"] = table(["Confidence threshold", "Confirmations", "Downstream block level", "Ambulance time (s)", "Ordinary delay (s)"],
                          [[r.conf_thr, r.n_confirm, r.spill_block_occ, "%.1f" % r.ev_time_s, "%.1f" % r.delay_s] for r in pt[pt.front].itertuples()])
    out["runs"] = str(len(df))
    return out

def pareto(df):
    g = df[df.experiment == "pareto"].groupby(["conf_thr", "n_confirm", "spill_block_occ"])[["ev_time_s", "delay_s"]].mean().reset_index()
    g["front"] = [not (((g.ev_time_s <= r.ev_time_s) & (g.delay_s <= r.delay_s) & ((g.ev_time_s < r.ev_time_s) | (g.delay_s < r.delay_s))).any()) for r in g.itertuples()]
    return g.sort_values("ev_time_s")

def figures(csv, out):
    import matplotlib; matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    df = pd.read_csv(csv); out = Path(out); out.mkdir(parents=True, exist_ok=True)
    def save(name):
        plt.tight_layout(); plt.savefig(out / name, dpi=150); plt.close()
    d = df[df.experiment == "demand"]; nets = sorted(d.network.unique())
    fig, axes = plt.subplots(1, len(nets), figsize=(3.4 * len(nets), 3.2), squeeze=False)
    for ax, n in zip(axes[0], nets):
        for (c, b), s in d[d.network == n].groupby(["controller", "budget_frac"]):
            m = s.groupby("bg_period_s").delay_s.mean()
            ax.plot(3600 / m.index, m.values, marker=".", label="%s %d%%" % (c, 100 * b))
        ax.set_title(n); ax.set_xlabel("background vehicles per hour"); ax.set_yscale("log")
    axes[0][0].set_ylabel("mean delay (s)"); axes[0][-1].legend(fontsize=6); save("stress_demand.png")
    g = pareto(df); plt.figure(figsize=(6, 4))
    plt.scatter(g.ev_time_s, g.delay_s, color="#999999", s=18)
    f = g[g.front]; plt.plot(f.ev_time_s, f.delay_s, "o-", color="#1f5fa8")
    plt.xlabel("ambulance travel time (s)"); plt.ylabel("ordinary delay (s)"); save("stress_pareto.png")

def findings(csv):
    df = pd.read_csv(csv); F = {}
    d = df[(df.experiment == "demand") & (df.budget_frac.round(2) == 1.0)]
    parts = []
    for c, s in d.groupby("controller"):
        jam = s.groupby("bg_period_s").teleports.apply(lambda x: (x > 0).mean())
        ok = [p for p in sorted(jam.index, reverse=True) if jam[p] <= 0.05]
        first_bad = [p for p in sorted(jam.index, reverse=True) if jam[p] > 0.05]
        parts.append("`%s` %s" % (c, "first jams in more than 5%% of runs at one departure every %.1f s" % first_bad[0] if first_bad else "stays below 5%% jammed runs down to %.1f s" % min(ok)))
    F["demand"] = "Demand was raised step by step. With cameras or detectors on every signal: " + "; ".join(parts) + "."
    d = df[(df.experiment == "latency") & (df.controller == "fuzzy_sugeno")]
    base = (d.obs_delay_s == 0) & (d.ema_alpha == 1.0)
    F["latency"] = "For `fuzzy_sugeno`, a delay of up to 5 s changes mean delay by %s s without smoothing and %s s with a smoothing weight of 0.2." % (
        diff(d, "delay_s", (d.obs_delay_s == 5) & (d.ema_alpha == 1.0), base), diff(d, "delay_s", (d.obs_delay_s == 5) & (d.ema_alpha == 0.2), base))
    d = df[(df.experiment == "fog") & (df.controller == "fuzzy_sugeno")]
    F["fog"] = "At strength 1.0, `fuzzy_sugeno` under correlated fog differs from independent noise by %s s." % diff(
        d, "delay_s", (d.fog_sigma == 1.0) & (d.fog_len_m >= 10), (d.fog_sigma == 1.0) & (d.fog_len_m < 10))
    d = df[(df.experiment == "inject") & (df.controller == "fuzzy_sugeno")]
    clean = (d.fdi_frac == 0) & (~d.fdi_check)
    F["inject"] = "With a quarter of the cameras attacked, `fuzzy_sugeno` delay changes by %s s without the check and %s s with it." % (
        diff(d, "delay_s", (d.fdi_frac == 0.25) & (~d.fdi_check), clean), diff(d, "delay_s", (d.fdi_frac == 0.25) & d.fdi_check, clean))
    g = df[(df.experiment == "fake_ev") & (df.fake_ev_rate == 0.01)].groupby("n_confirm")[["false_preempt_s", "ev_time_s"]].mean()
    F["fake_ev"] = "At the highest false alarm rate, going from 2 to 8 confirmations changes wrong priority time from `%.0f` to `%.0f s` and ambulance time from `%.1f` to `%.1f s`." % (
        g.false_preempt_s[2], g.false_preempt_s[8], g.ev_time_s[2], g.ev_time_s[8])
    f = pareto(df); f = f[f.front]
    F["pareto"] = ("A grid of 27 priority settings was searched instead of one chosen by hand. %d are not beaten on both measures; "
                   "they span ambulance times of `%.1f` to `%.1f s` and ordinary delay of `%.1f` to `%.1f s`.") % (
        len(f), f.ev_time_s.min(), f.ev_time_s.max(), f.delay_s.min(), f.delay_s.max())
    return F
