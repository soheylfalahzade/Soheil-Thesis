"""Final checks: figures exist, math blocks are well formed, wording rules hold, README matches the stored runs."""
import re, sys
from pathlib import Path
R = Path(__file__).resolve().parents[1]
md = (R / "README.md").read_text(encoding="utf-8")

# 1. every figure and local link exists
targets = re.findall(r'src="([^"]+)"', md) + re.findall(r'\]\(([^)#]+)\)', md)
for t in targets:
    if not t.startswith("http"):
        assert (R / t).is_file() and (R / t).stat().st_size > 0, "missing " + t
for f in ("city_30", "city_100", "forest", "load", "pareto"):
    assert (R / "assets/figures/final" / (f + ".png")).is_file(), f

# 2. math: fenced blocks only, balanced
assert "$" not in md
assert md.count("```") % 2 == 0
blocks = re.findall(r"```math\n(.*?)\n```", md, re.S)
assert blocks and len(blocks) == md.count("```math")
for b in blocks:
    bare = b.replace(r"\{", "").replace(r"\}", "")
    assert bare.count("{") == bare.count("}"), b
    assert b.count(r"\left") == b.count(r"\right") and b.count(r"\begin") == b.count(r"\end"), b

# 3. wording
bad = ["the" + "sis", "disser" + "tation", "jour" + "nal", "q1", "q2", "pa" + "per", "manu" + "script", "univer" + "sity", "advi" + "sor",
       "profes" + "sor", "defen" + "se", "refer" + "ences", "biblio" + "graphy", "far" + "shi", "alik" + "hani", "abb" + "asi", "delve",
       "leverage", "pivotal", "underscore", "seamless", "robust", "comprehensive", "tapestry", "moreover"]
hits = [w for w in bad if re.search(r"\b%s\b" % w, md, re.I)]
assert not hits, hits
assert "\u2014" not in md

# 4. the page equals a fresh build from the run tables
sys.path.insert(0, str(R / "phase3_sumo_corridor/experiments"))
import final_build
assert final_build.build(R) == md, "README is stale: run final_build.py"
print("final checks passed: %d links, %d math blocks, %d lines" % (len(targets), len(blocks), md.count("\n")))
