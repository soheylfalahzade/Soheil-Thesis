"""Side-by-side GIF of two controllers on a real city net, from FCD traces.  Usage: sumo_gif.py PHASE3_DIR OUT_DIR GIF_DIR"""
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

cfg = load_config(P3 / "configs/default.json"); GIF.mkdir(parents=True, exist_ok=True)
for city in ("Yazd", "Amsterdam"):
    if os.environ.get("FAST") == "1":
        from rcc.graph import build_synthetic_graph
        g = build_synthetic_graph("grid_5x5"); g.name = city
    else:
        g = _build_stage2_graphs([city], cfg)[0]
    traces = {}
    for c, est in (("maxpressure", "laplacian_tomography"), ("fuzzy_sugeno", "reliability_tomography")):
        f = OUT / ("fcd_%s_%s.xml" % (city, c))
        run_episode(SimSpec(scenario_name="gif", graph=g, seed=3000, controller=c, estimator=est, placement="greedy_coverage",
                            perception="carla_bytetrack", budget_frac=0.3, duration_s=600.0, demand_end_s=600.0, fcd_path=str(f),
                            carla_override=json.loads((OUT / "carla_cells.json").read_text()), net_cache_dir=str(OUT / "nets")))
        traces[c] = [[(float(v.get("x")), float(v.get("y")), float(v.get("speed")), v.get("id")) for v in ts] for ts in ET.parse(f).getroot()]
    net = sumolib.net.readNet(str(OUT / "nets" / (g.name + ".net.xml")))
    lines = [e.getShape() for e in net.getEdges()]
    fig, axes = plt.subplots(1, 2, figsize=(9, 4.6))
    dots = []
    for ax, name in zip(axes, traces):
        ax.add_collection(LineCollection(lines, colors="#bbbbbb", linewidths=1)); ax.autoscale(); ax.set_aspect("equal"); ax.axis("off"); ax.set_title(name)
        dots.append(ax.scatter([], [], s=9, c=[], cmap="RdYlGn", vmin=0, vmax=12))
    stamp = fig.suptitle("")
    def draw(i):
        for d, tr in zip(dots, traces.values()):
            v = tr[min(i, len(tr) - 1)]
            d.set_offsets([(x, y) for x, y, _, _ in v] or [(float("nan"), float("nan"))])
            d.set_array([s for _, _, s, _ in v] or [0]); d.set_sizes([60 if n == "ev_0" else 9 for *_, n in v] or [0])
        stamp.set_text("%s, t = %d s, colour = speed (red: stopped)" % (city, i * 6))
    FuncAnimation(fig, draw, frames=min(map(len, traces.values()))).save(GIF / ("sumo_%s.gif" % city.lower()), writer=PillowWriter(fps=10), dpi=70)
    plt.close(fig)
