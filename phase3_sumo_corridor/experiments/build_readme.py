"""Builds README, stress report, figures and the test from the run tables.  Usage: build_readme.py REPO STRESS_OUT"""
import re, shutil, sys
from pathlib import Path
here = Path(__file__).resolve().parent
repo, out = Path(sys.argv[1]), Path(sys.argv[2])
assert (out / "COMPLETE").exists(), "stress study not finished"
exp = repo / "phase3_sumo_corridor/experiments"
for f in ("patch_sim2.py", "sumo_stress.py", "stress_report.py", "stress_gif.py", "build_readme.py", "README.tmpl.md"):
    if (here / f).resolve() != (exp / f).resolve():
        shutil.copyfile(here / f, exp / f)
csv = repo / "phase3_sumo_corridor/results/runs_stress.csv"
shutil.copyfile(out / "runs_stress.csv", csv)
sys.path[:0] = [str(exp), str(repo / "phase3_sumo_corridor/src")]
import analyze_full, stress_report as S
S.figures(csv, repo / "assets/figures/phase3")
sec, F = S.sections(csv), S.findings(csv)
e19 = (repo / "reports/carla/REPORT_E19.md").read_text(encoding="utf-8").split("\n", 1)[1].strip()
md = (here / "README.tmpl.md").read_text(encoding="utf-8")
values = {"E19": e19, "SUMO_BLOCK": analyze_full.block(repo / "phase3_sumo_corridor/results/runs_full.csv"), **sec, **{"F_" + k: v for k, v in F.items()}}
md = re.sub(r"\{\{(\w+)\}\}", lambda m: values[m.group(1)], md)
(repo / "README.md").write_text(md, encoding="utf-8")
(repo / "reports/sumo/REPORT_STRESS.md").write_text("# Stress study\n\n" + "\n\n".join("## %s\n\n%s\n\n%s" % (k, F[k], sec[k]) for k in F) + "\n", encoding="utf-8")
tp = repo / "tests/test_readme.py"; t = tp.read_text(encoding="utf-8")
if "stress_report" not in t:
    mark = 'C = R / "reports/carla"'
    t = t.replace(mark, 'import stress_report\nstress = R / "phase3_sumo_corridor/results/runs_stress.csv"\n'
                  'for part in list(stress_report.findings(stress).values()) + [v for k, v in stress_report.sections(stress).items() if k != "runs"]:\n'
                  '    assert part in md, "stress section is stale"\n' + mark, 1)
    tp.write_text(t, encoding="utf-8")
