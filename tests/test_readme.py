"""README checks: links, math, wording, and numbers against stored results."""
import csv, json, re, statistics as st
from pathlib import Path
R = Path(__file__).resolve().parents[1]
md = (R / "README.md").read_text(encoding="utf-8")

# links and images
targets = re.findall(r'src="([^"]+)"', md) + re.findall(r'\]\(([^)#]+)\)', md)
for t in targets:
    if not t.startswith("http"):
        assert (R / t).is_file() and (R / t).stat().st_size > 0, "broken link " + t

# math: fenced blocks only, no inline or $$ math
assert "$" not in md, "use ```math fences"
for block in re.findall(r"```math\n(.*?)```", md, re.S):
    assert block.count("{") == block.count("}") and block.count(r"\left") == block.count(r"\right")

# wording
bad = ["the" + "sis", "disser" + "tation", "jour" + "nal", "q1", "q2", "pa" + "per", "manu" + "script", "univer" + "sity",
       "advi" + "sor", "profes" + "sor", "defen" + "se", "refer" + "ences", "biblio" + "graphy", "far" + "shi", "alik" + "hani",
       "abb" + "asi", "soh" + "eil", "delve", "leverage", "pivotal", "underscore", "seamless", "robust", "comprehensive",
       "tapestry", "moreover"]
hits = [w for w in bad if re.search(r"\b%s\b" % w, md, re.I)]
assert not hits, hits
assert "\u2014" not in md

def has(s): assert s in md, "number missing or wrong: " + s

J = R / "phase1_perception/results_json"
b = json.loads((J / "latency/image_cascade_bench2.json").read_text())
for k in ["light", "heavy", "cascade_a0.015", "cascade_a0.02", "cascade_a0.03"]:
    has("%.2f" % b[k]["ms_mean_median_over_rounds"]); has("%.2f" % b[k]["ms_p95_median"])

ft = list(csv.DictReader(open(R / "phase2_carla_control/results/detector_finetune.csv")))
for col in ["mAP50(B)", "mAP50-95(B)", "precision(B)", "recall(B)"]:
    has("%.3f" % float(ft[-1]["metrics/" + col]))

import sys
sys.path.insert(0, str(R / "phase3_sumo_corridor/experiments"))
import analyze_full
assert analyze_full.block(R / "phase3_sumo_corridor/results/runs_full.csv") in md, "SUMO block is stale"
assert md.count("```math") == len(re.findall(r"```math\n.*?\n```", md, re.S))

import stress_report
stress = R / "phase3_sumo_corridor/results/runs_stress.csv"
for part in list(stress_report.findings(stress).values()) + [v for k, v in stress_report.sections(stress).items() if k != "runs"]:
    assert part in md, "stress section is stale"
import round4_report
assert round4_report.block(R / "phase3_sumo_corridor/results/runs_round4.csv") in md, "round 4 block is stale"
assert not re.search(r"anti-spillback|impedance matcher|60 meters", md, re.I)
C = R / "reports/carla"
# (report, text in report, text in README)
for f, a, b in [("E17_B", "5.07", "5.07"), ("E17_B", "10.67", "10.67"), ("E17_B", "9.53", "9.53"), ("E17_B", "0.0475", "0.0475"),
                ("E17_GAP", "+1.03 [+0.18, +2.02]", "+1.03 s [+0.18, +2.02]"),
                ("E18_T1b", "-2.01 [-2.75, -1.30]", "-2.01 s [-2.75, -1.30]"),
                ("E18_Fb", "-4.37 [-7.23, -1.84]", "-4.37 s [-7.23, -1.84]"),
                ("E18_Fb", "-0.42 [-2.40, +1.32]", "-0.42 s [-2.40, +1.32]"),
                ("E18_Cam4", "+0.56 [+0.28, +0.87]", "+0.56 [+0.28, +0.87]"),
                ("E18_Cam4", "+1.49 [-0.74, +3.72]", "+1.49 [-0.74, +3.72]"),
                ("E18_Cam4", "+0.93 [+0.12, +1.72]", "+0.93 s [+0.12, +1.72]")]:
    assert a in (C / ("REPORT_%s.md" % f)).read_text(encoding="utf-8"), (f, a)
    has(b)
print("README checks passed: %d local links" % len(targets))
