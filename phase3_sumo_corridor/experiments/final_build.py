"""Builds README.md and 300 dpi figures from the stored run tables.  Usage: final_build.py REPO [BRIDGE] [--no-figures]"""
import json, re, sys
from pathlib import Path
import numpy as np
import pandas as pd

def setup(repo):
    sys.path[:0] = [str(repo / "phase3_sumo_corridor/experiments"), str(repo / "phase3_sumo_corridor/src")]

def table(head, rows):
    return "\n".join(["| " + " | ".join(head) + " |", "|" + " :--- |" * len(head)] + ["| " + " | ".join(map(str, r)) + " |" for r in rows])

CLEAN = [("\u2014", "-"), (r"(?i)\brobustness\b", "reliability"), (r"(?i)\brobust\b", "reliable"), (r"(?i)\breferences\b", "sources"),
         (r"(?i)\bpapers?\b", "study"), (r"(?i)\bleverag\w*\b", "use"), (r"(?i)\bcomprehensive\b", "full"), (r"(?i)\bdefen[sc]e\b", "protection"),
         (r"\$", "")]
def clean(s):
    for a, b in CLEAN:
        s = re.sub(a, b, s)
    return s

def demote(path):
    """A stored report as a sub-section: drop its title, turn its headings into bold lines."""
    t = path.read_text(encoding="utf-8").split("\n", 1)[1]
    return clean(re.sub(r"(?m)^#{1,6}\s+(.*)$", r"**\1**", t)).strip()

def contrast(rows):
    """rows: (label, series_a, series_b) indexed alike. One Holm family, BCa intervals."""
    from rcc.stats import build_family_table
    items = []
    for name, a, b in rows:
        x = pd.concat([a, b], axis=1, join="inner").dropna()
        items.append((name, x.iloc[:, 0].values, x.iloc[:, 1].values))
    return pd.DataFrame(build_family_table(items, n_boot=10000))

WORD = {"supported": "lower delay", "harmful": "**higher delay**", "non-inferior": "neutral (within margin)", "inconclusive": "inconclusive"}
def rows_of(T):
    return [[r.contrast, "`%+.1f [%+.1f, %+.1f]`" % (r.mean_diff, r.bca_lo, r.bca_hi), "%.4f" % r.p_holm, WORD.get(r.verdict, r.verdict)] for r in T.itertuples()]
HEAD = ["Comparison (first minus second)", "Delay change (s), 95% BCa", "Holm p", "Reading"]

def arm(e, c, b=1.0, hyb=False, exp="eval_tuned"):
    s = e[(e.controller == c) & (e.experiment == exp) & (e.budget_frac.round(2) == b) & (e.hybrid.astype(str) == str(hyb))]
    return s.set_index(["network", "seed"]).delay_s

def claims(d4):
    rows = []
    for b in (0.3, 1.0):
        p = "%d%% cameras: " % (100 * b)
        rows += [(p + "fuzzy_sugeno minus maxpressure", arm(d4, "fuzzy_sugeno", b), arm(d4, "maxpressure", b)),
                 (p + "fuzzy_down minus fuzzy_sugeno", arm(d4, "fuzzy_down", b), arm(d4, "fuzzy_sugeno", b)),
                 (p + "va_g minus fuzzy_sugeno", arm(d4, "va_g", b), arm(d4, "fuzzy_sugeno", b)),
                 (p + "fuzzy_sugeno minus fixed timing", arm(d4, "fuzzy_sugeno", b), arm(d4, "fixed")),
                 (p + "fuzzy_sugeno minus actuated", arm(d4, "fuzzy_sugeno", b), arm(d4, "actuated"))]
    rows += [("loops plus 30% cameras minus 30% cameras only (fuzzy_sugeno)", arm(d4, "fuzzy_sugeno", 0.3, True), arm(d4, "fuzzy_sugeno", 0.3)),
             ("loops plus 30% cameras minus actuated everywhere (fuzzy_sugeno)", arm(d4, "fuzzy_sugeno", 0.3, True), arm(d4, "actuated"))]
    return contrast(rows)

def by_load(stress):
    d = stress[stress.experiment == "demand"].copy()
    d["load"] = np.where(d.bg_period_s >= 5, "light", np.where(d.bg_period_s >= 3, "medium", "heavy"))
    g = d.groupby(["load", "controller", "budget_frac", "network", "seed"]).delay_s.mean()
    rows = []
    for load in ("light", "medium", "heavy"):
        for label, a, b in (("fuzzy minus maxpressure, 30%", ("fuzzy_sugeno", 0.3), ("maxpressure", 0.3)),
                            ("fuzzy minus maxpressure, 100%", ("fuzzy_sugeno", 1.0), ("maxpressure", 1.0)),
                            ("fuzzy 30% minus fixed timing", ("fuzzy_sugeno", 0.3), ("fixed", 1.0)),
                            ("fuzzy 100% minus actuated", ("fuzzy_sugeno", 1.0), ("actuated", 1.0))):
            rows.append(("%s load: %s" % (load, label), g.loc[(load,) + a], g.loc[(load,) + b]))
    return contrast(rows)

def figures(repo, d4, d5, stress):
    import matplotlib; matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    out = repo / "assets/figures/final"; out.mkdir(parents=True, exist_ok=True)
    def save(n):
        plt.tight_layout(); plt.savefig(out / n, dpi=300); plt.close()
    nets = sorted(d4.network.unique())
    for b, name in ((0.3, "city_30.png"), (1.0, "city_100.png")):
        arms = [("fuzzy_sugeno", False), ("fuzzy_down", False), ("maxpressure", False), ("va_g", False)]
        data = {c: [arm(d4, c, b, h).loc[n].mean() for n in nets] for c, h in arms}
        if b == 0.3:
            data["fuzzy + loops"] = [arm(d4, "fuzzy_sugeno", 0.3, True).loc[n].mean() for n in nets]
        data["actuated, all loops"] = [arm(d4, "actuated").loc[n].mean() for n in nets]
        ax = pd.DataFrame(data, index=nets).plot.bar(figsize=(9, 4.2), rot=0)
        ax.set_yscale("log"); ax.set_ylabel("mean delay (s), log scale"); ax.set_title("%d%% of junctions with cameras" % (100 * b)); ax.legend(fontsize=7, ncol=2); save(name)
    T = claims(d4)
    plt.figure(figsize=(10, 5))
    for i, r in enumerate(T.itertuples()):
        col = {"supported": "#1b7f3b", "harmful": "#b3261e"}.get(r.verdict, "#666666")
        plt.plot([r.bca_lo, r.bca_hi], [i, i], color=col); plt.plot(r.mean_diff, i, "o", color=col)
    plt.axvline(0, color="black", lw=.8); plt.yticks(range(len(T)), T.contrast, fontsize=7); plt.gca().invert_yaxis()
    plt.xscale("symlog", linthresh=10); plt.xlabel("delay change (s); left of zero favours the first arm"); save("forest.png")
    d = stress[stress.experiment == "demand"]
    fig, axes = plt.subplots(1, len(nets), figsize=(12, 3.4), squeeze=False)
    for ax, n in zip(axes[0], nets):
        for c, b in (("fuzzy_sugeno", 0.3), ("maxpressure", 0.3), ("fixed", 1.0), ("actuated", 1.0)):
            m = d[(d.network == n) & (d.controller == c) & (d.budget_frac.round(2) == b)].groupby("bg_period_s").delay_s.mean()
            ax.plot(3600 / m.index, m.values, marker=".", label="%s %d%%" % (c, 100 * b))
        ax.set_title(n); ax.set_yscale("log"); ax.set_xlabel("vehicles per hour")
    axes[0][0].set_ylabel("mean delay (s)"); axes[0][-1].legend(fontsize=6); save("load.png")
    import stress_report
    g = stress_report.pareto(stress); f = g[g.front]
    plt.figure(figsize=(6, 4)); plt.scatter(g.ev_time_s, g.delay_s, color="#999999"); plt.plot(f.ev_time_s, f.delay_s, "o-", color="#1f5fa8")
    plt.xlabel("ambulance travel time (s)"); plt.ylabel("ordinary delay (s)"); save("pareto.png")
    if d5 is not None:
        x = d5[d5.experiment.str.startswith("test_")].groupby(["network", "budget_frac", "controller"]).delay_s.mean().unstack()
        for b in (0.3, 1.0):
            ax = x.xs(b, level=1)[["fuzzy_gp", "maxpressure", "fuzzy_sugeno"]].plot.bar(figsize=(10, 4), rot=20)
            ax.set_yscale("log"); ax.set_ylabel("mean delay (s)"); ax.set_xlabel(""); ax.set_title("%d%% cameras" % (100 * b)); save("gp_%d.png" % (100 * b))

def e20(bridge):
    root = bridge / "e20_runs" if bridge else None
    if not root or not (root / "COMPLETE").exists():
        return None
    def load(r, cell):
        return pd.Series({int(f.stem[1:]): json.loads(f.read_text(encoding="utf-8").strip().splitlines()[-1])["delay_ng_mean"] for f in (r / cell).glob("s*.jsonl")})
    rows = []
    for lv in ("light", "busy"):
        base = load(bridge / "e19_runs", "Cam4_api_" + lv)
        for w in ("ClearNight", "HardRainNoon"):
            cam = load(root, "Cam4_cam_%s_%s" % (lv, w)); assert len(cam) == 12, (lv, w, len(cam))
            rows.append(("cameras minus simulator state, %s load, %s" % (lv, w), cam, base))
    return "# E20\n\n12 seeds per cell, 2 s margin.\n\n" + table(HEAD, rows_of(contrast(rows))) + "\n"

def img(path, alt, w="95%"):
    return '<p align="center"><img src="%s" width="%s" alt="%s"/></p>' % (path, w, alt)

def build(repo):
    setup(repo)
    import analyze_full, stress_report, round4_report
    res = repo / "phase3_sumo_corridor/results"
    d4 = pd.read_csv(res / "runs_round4.csv"); d4 = d4[d4.experiment != "tune"]
    stress = pd.read_csv(res / "runs_stress.csv")
    five = (res / "runs_round5.csv").exists()
    T = claims(d4); L = by_load(stress)
    city = d4[d4.experiment == "eval_city"].set_index(["network", "seed"])
    per = []
    for n in sorted(city.index.get_level_values(0).unique()):
        for b in (0.3, 1.0):
            s = city[city.budget_frac.round(2) == b].loc[[n]]
            per.append(("%s, %d%% cameras: fuzzy_sugeno minus maxpressure" % (n, 100 * b), s[s.controller == "fuzzy_sugeno"].delay_s, s[s.controller == "maxpressure"].delay_s))
    P = contrast(per)
    sw = d4[(d4.experiment == "eval_tuned") & (d4.network == "Amsterdam") & (d4.hybrid.astype(str) == "False")].groupby(["controller", "budget_frac"])[["delay_s", "switches_per_h"]].mean()
    a_f, a_m = sw.loc[("fuzzy_sugeno", 1.0)], sw.loc[("maxpressure", 1.0)]
    m = lambda c, b=1.0, h=False: arm(d4, c, b, h).mean()
    R = repo / "reports"
    md = []
    add = md.append
    add('<div align="center">\n\n<img src="assets/banner.svg" width="100%" alt="Traffic signal control with camera perception"/>\n\n# Keeping a city junction out of gridlock with a few cameras\n\nVehicle detection, a four-layer signal controller, and a district-scale test of what it can and cannot do.\n\n</div>')
    add(img("assets/figures/phase2/carla_cam4.gif", "Signals driven by four cameras"))
    add("## In short\n\n" + "\n".join([
        "- At one CARLA junction, four cameras can drive the signal with delay close to control from exact simulator positions.",
        "- In four city districts with cameras on 30%% of junctions, mean delay is `%.0f s` for the fuzzy controller, `%.0f s` for the downstream-aware variant, `%.0f s` for arrival-time control and `%.0f s` for Max-Pressure." % (m("fuzzy_sugeno", .3), m("fuzzy_down", .3), m("va_g", .3), m("maxpressure", .3)),
        "- At 30%% cameras the fuzzy controller is only `%.0f s` below plain fixed timing (`%.0f s`) on average, so sparse cameras alone buy little." % (m("fixed") - m("fuzzy_sugeno", .3), m("fixed")),
        "- The fuzzy controller does not win everywhere. In Amsterdam it is slower than Max-Pressure at both camera budgets.",
        "- Actuated control with loop sensors on every approach (`%.0f s`) beats the first camera-only controllers in the four cities." % m("actuated"),
        "- A revised rule `fuzzy_gp` has lower delay than Max-Pressure in 12 of 16 network and camera settings, including all 8 with cameras everywhere, and higher delay in 3, all with 30% cameras.",
        "- The four-layer stack was tested at one junction. The district runs test controllers one at a time, not the whole stack."]))
    add("[Problem](#1-the-gridlock-problem) · [Method](#2-methodology) · [Results](#3-results) · [Claims](#4-claims-and-evidence) · [Limitations](#5-limitations) · [Future work](#6-future-work) · [Run it](#7-run-it) · [Full record](#8-full-record)")
    add("## 1. The gridlock problem\n\nA junction jams when vehicles arrive faster than green time can clear them. In a district the queue then reaches the junction upstream, which cannot discharge into a full road even on green. Three things make this harder with cameras: most junctions have none, the ones that do see only part of the queue, and an ambulance may need the green at the worst moment.\n\nThe first answer was a fuzzy controller over measured queues. Testing showed where that was not enough, and each failure added a layer or a correction.")
    add(img("assets/figures/phase3/stress_demand.gif", "The same network under light and heavy demand", "85%"))
    add("## 2. Methodology\n\n### 2.1 Four layers at one junction\n\n```mermaid\nflowchart TB\n    C[Cameras and tracker] --> L3[L3 sensor trust]\n    L3 --> L1[L1 arrival-time actuation]\n    C --> L2[L2 ambulance priority]\n    L1 --> L0[L0 safety shell]\n    L2 --> L0\n    L0 --> S[Signal heads]\n```")
    add("#### L0: safety shell\n\nThe controller only proposes a phase. The shell changes the lights. If the proposal raises an error or arrives after the 150 ms deadline, the shell falls back to the current green, or to the next phase in the cycle once maximum green has passed:\n\n```math\np_{t} = \\begin{cases} p_{\\mathrm{ctrl}} & \\text{valid and on time} \\\\ p_{t-1} & \\text{failed and } \\tau < G_{\\max} \\\\ \\mathrm{next}(p_{t-1}) & \\text{failed and } \\tau \\ge G_{\\max} \\end{cases}\n```\n\nA change is allowed only after minimum green, and always passes through yellow and all-red:\n\n```math\n\\tau \\ge G_{\\min} \\;\\Rightarrow\\; \\text{green} \\to \\text{yellow (3 s)} \\to \\text{all red (2 s)} \\to \\text{new green}\n```")
    add("#### L1: arrival-time actuation\n\nA stopped vehicle within detector range, or a moving one that will reach the line within the passage time, keeps the green:\n\n```math\n\\mathrm{call}(\\phi) = \\exists i \\in \\phi: \\; d_i \\le D \\;\\wedge\\; \\left( v_i < 0.5 \\;\\lor\\; \\frac{d_i}{\\max(v_i, v_{\\min})} \\le h \\right)\n```\n\nThe green moves when the other side has demand and either maximum green is reached, or minimum green has passed, the current phase has no call and no vehicle is in the dilemma zone.")
    add("#### L2: ambulance priority with TSK rules\n\nPriority starts when the spare time before the ambulance arrives falls below a margin:\n\n```math\n\\mathrm{slack} = \\frac{d}{\\max(v,2)} - \\left( t_{\\mathrm{switch}} + 1.5 + 2 n_q \\right) \\le M\n```\n\nThe margin is a zero-order TSK system over detector confidence (c) and cross-traffic cost (k), with memberships ramping from 0 to 1 over confidence 0.6 to 0.9 and 1 to 5 moving vehicles:\n\n```math\nM = \\frac{6\\,(1-c) + 3\\,c\\,(1-k) + 1.5\\,c\\,k}{(1-c) + c\\,(1-k) + c\\,k}\n```\n\n| If | then margin |\n| :--- | :--- |\n| confidence is low | 6 s |\n| confidence is high and cross traffic is cheap | 3 s |\n| confidence is high and cross traffic is costly | 1.5 s |")
    add("#### L3: sensor trust\n\nThe camera list of approaching vehicles is checked against an independent stop-line count. Trust (T) falls with disagreement or silence, and the switch decision is a weighted vote of the arrival-time rule (a) and a queue-pressure rule (q):\n\n```math\n\\mathrm{switch} \\iff T\\,a + (1-T)\\,q \\ge 0.5\n```")
    add("### 2.2 District controllers\n\n**Sugeno green split.** With served queue and strongest competing queue mapped to a membership that rises over a span:\n\n```math\n\\mu(q) = \\min\\left(1, \\max\\left(0, \\frac{q - q_{lo}}{s}\\right)\\right)\n```\n\n```math\ng = \\frac{(1-\\mu_s)(1-\\mu_c)(G_{\\min}+2) + (1-\\mu_s)\\mu_c G_{\\min} + \\mu_s(1-\\mu_c)G_{\\max} + \\mu_s \\mu_c \\frac{G_{\\min}+G_{\\max}}{2}}{(1-\\mu_s)(1-\\mu_c) + (1-\\mu_s)\\mu_c + \\mu_s(1-\\mu_c) + \\mu_s \\mu_c}\n```\n\n**Downstream discount** used by `fuzzy_down`, from the exit-road occupancy (o):\n\n```math\nr(o) = \\min\\left(1, \\max\\left(0, \\frac{o - 0.55}{0.30}\\right)\\right), \\qquad q' = q\\,(1 - r(o))\n```\n\n**Max-Pressure** picks the phase with the largest difference between incoming and outgoing queues and switches only if the gain exceeds a margin.")
    if five:
        add("**`fuzzy_gp`** values a phase as discounted incoming queue minus a share (w) of the exit queue, and moves the green when a rival beats it by a fuzzy margin that shrinks with green age. An empty green ends at once; a junction without cameras keeps the plain Sugeno rule.\n\n```math\nV_p = q_p\\,(1 - r(o_p)) - w\\,q^{out}_p\n```\n\n```math\n\\Delta = \\left[(1-\\mu_s)(1-\\mu_c) + \\mu_s(1-\\mu_c) H + \\mu_s \\mu_c \\frac{H}{2}\\right]\\left(1 - \\frac{\\tau}{G_{\\max}}\\right)\n```")
    add((here / "perception.md").read_text(encoding="utf-8").replace("### 3.1 Perception", "## 3. Results\n\n### 3.1 Perception"))
    add("### 3.2 One junction\n\nArrival-time control (`va_g`) beat its baselines on straight-only traffic. The safety shell held under injected faults. The trust layer helped during camera blackout, but a plain threshold did as well as fuzzy trust. Fuzzy priority beat plain preemption and showed no gain over non-fuzzy priority.\n\n" + img("assets/figures/phase2/fig_p2_e17b_controllers.png", "Junction controller comparison") + "\n" + img("assets/figures/phase2/carla_ev.gif", "Ambulance priority run"))
    add("### 3.3 Four districts\n\n" + img("assets/figures/final/city_30.png", "Delay by city with 30 percent cameras") + "\n" + img("assets/figures/final/city_100.png", "Delay by city with cameras everywhere") + "\n\nWith 30% cameras the fuzzy controllers are far ahead of camera-only Max-Pressure in Barcelona, Manhattan and Yazd, and behind it in Amsterdam. Keeping loop actuation at junctions without cameras cuts delay sharply, yet still does not beat loops everywhere: in these runs, cameras did not add value where loops already existed.\n\n" + img("assets/figures/final/forest.png", "Paired contrasts"))
    add("### 3.4 Why Amsterdam is lost\n\nWith cameras everywhere, the fuzzy controller there switches `%.0f` times per junction per hour for `%.1f s` delay; Max-Pressure switches `%.0f` times for `%.1f s`. Every switch costs yellow and all-red time. Calibrating the fuzzy thresholds city by city did not remove the gap, so the searched parameters are not enough. Switch count alone does not explain it: the later `fuzzy_gp` rule switches more than Max-Pressure there and still has lower delay. The likely cause is that `fuzzy_sugeno` holds a preset green after its queue has cleared. This was not isolated by a separate test. Minimum green, yellow and all-red times were not tuned." % (a_f.switches_per_h, a_f.delay_s, a_m.switches_per_h, a_m.delay_s))
    add("### 3.5 Light, medium and heavy load\n\nFrom the separate demand sweep (default settings, not the tuned ones). Light is one departure every 5 to 6 s, medium 3 to 4 s, heavy 1.5 to 2.5 s.\n\n" + img("assets/figures/final/load.png", "Delay against demand") + "\n\n" + table(HEAD, rows_of(L)))
    add("### 3.6 Ambulance priority against ordinary delay\n\nThese settings were compared in congested 30% camera networks, so they show the trade-off and are not a recommendation.\n\n" + img("assets/figures/final/pareto.png", "Ambulance time against ordinary delay", "70%"))
    if five:
        import round5_report
        add("### 3.7 A revised rule: fuzzy_gp\n\nThe rule was designed after the results above and tried first on the synthetic grids, so neither network set is untouched; only the test seeds are new. Tuning chose an exit-queue weight of zero, so the final rule uses no exit-queue subtraction and the ablation below is identical by construction. It still discounts a queue whose exit road is nearly full. Against `actuated` with full cameras it is lower in 3 of 8 networks, higher in 3 and within the margin in 2.\n\n" + img("assets/figures/final/gp_30.png", "fuzzy_gp with 30 percent cameras") + "\n" + img("assets/figures/final/gp_100.png", "fuzzy_gp with cameras everywhere") + "\n\n" + round5_report.block(res / "runs_round5.csv"))
    add("## 4. Claims and evidence\n\nDistrict rows use the tuned settings on 24 test seeds, pooled over four cities. Intervals are BCa bootstrap with Holm correction inside each table. Negative favours the first arm.\n\n" + table(HEAD, rows_of(T)) + "\n\n**Per city, each controller calibrated for that city:**\n\n" + table(HEAD, rows_of(P)))
    add("**Junction and perception claims:**\n\n" + table(["Claim", "Evidence", "Reading"], [
        ["Cascade halves mean detector latency", "27.05 to 12.84-13.08 ms; p95 rises", "holds, with a cost"],
        ["Stacking beats the best detector on emergency images", "+0.0003 [-0.0088, +0.0081] mAP50", "neutral"],
        ["Trust layer lowers blackout delay", "-2.01 s [-2.75, -1.30]", "holds; fuzziness not needed"],
        ["Fuzzy priority beats plain preemption (new seeds)", "-5.42 s [-6.81, -3.77]", "holds"],
        ["Fuzzy priority beats non-fuzzy priority (new seeds)", "+0.27 s [-0.33, +1.50]", "**does not hold**"],
        ["fuzzy_gp beats Max-Pressure, cameras everywhere", "8 of 8 networks, new seeds", "holds in simulation"],
        ["fuzzy_gp beats Max-Pressure, 30% cameras", "4 of 8 lower, 3 higher, 1 inconclusive", "**does not hold in general**"],
        ["fuzzy_gp beats actuated control", "3 lower, 3 higher, 2 within margin", "**does not hold in general**"],
        ["The exit-queue term helps fuzzy_gp", "tuned weight was zero", "**does not hold**"],
        ["Four cameras replace simulator state", "pooled +0.06 s [-0.24, +0.37]", "holds within 2 s in clear, fog, night and heavy rain (simulator)"]]))
    add("## 5. Limitations\n\n- Everything is simulation or image data. No field test.\n- One CARLA junction with straight-only traffic, no pedestrians and no protected turns.\n- Demand is synthetic and each city is a small district.\n- `actuated` senses every approach, bypasses the safety shell, and its gap setting had no effect under the simulation library used, so it is effectively untuned.\n- SUMO removes long jams (teleports), which understates delay in the worst cells.\n- `fuzzy_gp` was designed after seeing results on these networks, and with 30% cameras it is slower than the plain fuzzy rule in several of them.\n- The full four-layer stack has not been run at district scale.\n- One image group holds 67.2% of the emergency holdout.")
    add("## 6. Future work\n\n1. Run the whole layered stack at district scale, so that the architecture claim is tested as one system.\n2. Test on measured demand counts and on networks never looked at during design.\n3. Add pedestrians, protected turns and a yellow and all-red sensitivity test.\n4. Give `actuated` a working, tuned detector setup.\n5. Validate detection on night and rain footage from real cameras.")
    add("## 7. Run it\n\n```bash\npip install -r requirements.txt\npython tests/test_final.py\n(cd phase3_sumo_corridor && pip install -e . && python -m pytest)\n```\n\nDatasets, weights and simulators are not included.")
    rec = ["## 8. Full record", clean((here / "devlog.md").read_text(encoding="utf-8")).replace("## Development log", "### Development log").replace("\n### Perception", "\n#### Perception").replace("\n### One junction", "\n#### One junction").replace("\n### A district", "\n#### A district"),
           "**17. Fair tuning, downstream-aware fuzzy, loops plus cameras.**\n\n" + round4_report.block(res / "runs_round4.csv"),
           "### All junction experiments"]
    for f in sorted((R / "carla").glob("REPORT_E1[789]*.md")) + sorted((R / "carla").glob("REPORT_E20.md")):
        rec.append("#### %s\n\n%s" % (f.stem.replace("REPORT_", ""), demote(f)))
    rec += ["### District study, 10,880 runs", analyze_full.block(res / "runs_full.csv")]
    sec, F = stress_report.sections(res / "runs_stress.csv"), stress_report.findings(res / "runs_stress.csv")
    rec.append("### Stress study, 8,320 runs")
    for k, title in (("demand", "Demand sweep"), ("latency", "Late sensors"), ("fog", "Correlated fog"), ("inject", "Phantom vehicles"), ("fake_ev", "False ambulance calls"), ("pareto", "Priority settings")):
        rec.append("#### %s\n\n%s\n\n%s" % (title, "" if k == "pareto" else F[k], sec[k]))
    md += rec
    return "\n\n".join(x.strip() for x in md) + "\n"

here = Path(__file__).resolve().parent

if __name__ == "__main__":
    repo = Path(sys.argv[1]).resolve(); setup(repo)
    bridge = Path(sys.argv[2]) if len(sys.argv) > 2 and not sys.argv[2].startswith("--") else None
    night = e20(bridge)
    if night:
        (repo / "reports/carla/REPORT_E20.md").write_text(night, encoding="utf-8")
    res = repo / "phase3_sumo_corridor/results"
    d4 = pd.read_csv(res / "runs_round4.csv"); d5 = res / "runs_round5.csv"
    if "--no-figures" not in sys.argv:
        figures(repo, d4[d4.experiment != "tune"], pd.read_csv(d5) if d5.exists() else None, pd.read_csv(res / "runs_stress.csv"))
    (repo / "README.md").write_text(build(repo), encoding="utf-8")
