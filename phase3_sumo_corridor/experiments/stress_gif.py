"""One GIF: the same Yazd network under light and heavy demand.  Usage: stress_gif.py PHASE3_DIR OUT_DIR GIF_PATH"""
import json, os, sys, xml.etree.ElementTree as ET
from pathlib import Path
P3, OUT, GIF = map(Path, sys.argv[1:4]); sys.path.insert(0, str(P3 / "src"))
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation, PillowWriter
from matplotlib.collections import LineCollection
import sumolib
from rcc.experiments import _build_stage2_graphs, load_config
from rcc.sim import SimSpec, run_episode

if os.environ.get("FAST") == "1":
    from rcc.graph import build_synthetic_graph
    g = build_synthetic_graph("grid_5x5"); g.name = "Yazd"
else:
    g = _build_stage2_graphs(["Yazd"], load_config(P3 / "configs/default.json"))[0]
traces = {}
for name, per in (("light demand", 5.0), ("heavy demand", 2.0)):
    f = OUT / ("fcd_%d.xml" % per)
    run_episode(SimSpec(scenario_name="gif", graph=g, seed=4000, controller="fuzzy_sugeno", estimator="reliability_tomography",
                        placement="greedy_coverage", perception="carla_bytetrack", budget_frac=0.3, duration_s=600.0, demand_end_s=600.0,
                        bg_period_s=per, fcd_path=str(f), net_cache_dir=str(OUT / "nets")))
    traces[name] = [[(float(v.get("x")), float(v.get("y")), float(v.get("speed"))) for v in ts] for ts in ET.parse(f).getroot()]
lines = [e.getShape() for e in sumolib.net.readNet(str(OUT / "nets" / (g.name + ".net.xml"))).getEdges()]
fig, axes = plt.subplots(1, 2, figsize=(9, 4.6)); dots = []
for ax, name in zip(axes, traces):
    ax.add_collection(LineCollection(lines, colors="#bbbbbb", linewidths=1)); ax.autoscale(); ax.set_aspect("equal"); ax.axis("off"); ax.set_title(name)
    dots.append(ax.scatter([], [], s=9, c=[], cmap="RdYlGn", vmin=0, vmax=12))
stamp = fig.suptitle("")
def draw(i):
    for d, tr in zip(dots, traces.values()):
        v = tr[min(i, len(tr) - 1)]
        d.set_offsets([(x, y) for x, y, _ in v] or [(float("nan"), float("nan"))]); d.set_array([s for *_, s in v] or [0])
    stamp.set_text("Yazd, t = %d s (red: stopped)" % (i * 6))
FuncAnimation(fig, draw, frames=max(map(len, traces.values()))).save(GIF, writer=PillowWriter(fps=10), dpi=70)
