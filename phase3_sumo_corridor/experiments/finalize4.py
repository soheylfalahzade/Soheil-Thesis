"""Adds the development log, round 4 and E20 to README and removes unsupported statements. Rerunnable.  Usage: finalize4.py REPO OUT BRIDGE"""
import json, re, shutil, sys
from pathlib import Path
import pandas as pd
here, repo, out, br = Path(__file__).resolve().parent, *map(Path, sys.argv[1:4])
assert (out / "COMPLETE").exists(), "round 4 not finished"
exp = repo / "phase3_sumo_corridor/experiments"
for f in ("patch_sim3.py", "sumo_round4.py", "round4_report.py", "finalize4.py", "devlog.md"):
    if (here / f).resolve() != (exp / f).resolve():
        shutil.copyfile(here / f, exp / f)
shutil.copyfile(here / "pipeline_e20.py", repo / "phase2_carla_control/code/pipeline_e20.py")
csv = repo / "phase3_sumo_corridor/results/runs_round4.csv"
shutil.copyfile(out / "runs_round4.csv", csv)
sys.path[:0] = [str(exp), str(repo / "phase3_sumo_corridor/src")]
import round4_report
from rcc.stats import build_family_table
body = "**17. Fair tuning, downstream-aware fuzzy, loops plus cameras, stops and CO2.** *Why:* untuned baselines and a camera-only design would not survive review. *Result:*\n\n" + round4_report.block(csv)
e20 = br / "e20_runs"
if (e20 / "COMPLETE").exists():
    def load(root, cell):
        return {int(f.stem[1:]): json.loads(f.read_text(encoding="utf-8").strip().splitlines()[-1])["delay_ng_mean"] for f in (root / cell).glob("s*.jsonl")}
    items = []
    for lv in ("light", "busy"):
        base = load(br / "e19_runs", "Cam4_api_" + lv)
        for w in ("ClearNight", "HardRainNoon"):
            cam = load(e20, "Cam4_cam_%s_%s" % (lv, w)); s = sorted(set(cam) & set(base)); assert len(s) == 12, (lv, w, len(s))
            items.append(("cameras minus simulator state, %s %s" % (lv, w), [cam[i] for i in s], [base[i] for i in s]))
    T = pd.DataFrame(build_family_table(items, n_boot=10000))
    e20md = round4_report.table(["Contrast", "Difference (s), 95% BCa", "Holm p", "Verdict"],
                                [[r.contrast, "`%+.2f [%+.2f, %+.2f]`" % (r.mean_diff, r.bca_lo, r.bca_hi), "%.4f" % r.p_holm, r.verdict] for r in T.itertuples()])
    (repo / "reports/carla/REPORT_E20.md").write_text("# E20: night and heavy rain\n\n12 seeds per cell. Margin 2 s.\n\n" + e20md + "\n", encoding="utf-8")
    body += "\n\n**18. Night and heavy rain (E20).** *Why:* clear and foggy daylight were the only conditions tested. *Result:*\n\n" + e20md
(repo / "reports/sumo/REPORT_ROUND4.md").write_text("# Round 4\n\n" + round4_report.block(csv) + "\n", encoding="utf-8")

readme = repo / "README.md"; md = readme.read_text(encoding="utf-8")
fixes = [
 (r"a fuzzy Sugeno anti-spillback controller suppresses network-wide gridlock in three large districts relative to vanilla Max-Pressure",
  "the fuzzy Sugeno controller, which reads only incoming queues, has lower delay than Max-Pressure in three large districts"),
 (r"Recent regulatory field studies in municipal testbeds \(such as Leipzig[^\n]*?inductive loops\.",
  "A digital-twin study of one signalised intersection in Leipzig (Zhou et al., 2026) reports larger simulated benefits from camera-based detection than from loop or LiDAR detection under the existing control logic."),
 (r"Fuzzy Sugeno Anti-Spillback", "Fuzzy Sugeno Controller"),
 (r"Signal controllers communicate local saturation metrics[^\n]*?downstream link occupancy\.", "The Sugeno module sets green time from incoming queues; it does not read downstream occupancy."),
 (r"substantially outperformed Max-Pressure by mitigating downstream queue spillback", "had lower mean delay than Max-Pressure"),
 (r"prevents downstream queue spillback \(red = stopped vehicles\) and cuts mean delay from <code>1,238\.3 s</code> to <code>528\.6 s</code>",
  "has a mean delay of <code>528.6 s</code> against <code>1,238.3 s</code> (red = stopped vehicles in one run)"),
 (r"smooth Sugeno coordination acts as an impedance matcher, preventing queue spillback from overwhelming feeder corridors\.",
  "the Sugeno controller has lower delay than Max-Pressure; the mechanism behind this has not been isolated."),
 (r"fuzzy coordination resolves this conflict by dampening traffic surges toward saturated downstream links\.",
  "the fuzzy controller reads no downstream signal, so its advantage over Max-Pressure is not explained by spillback damping.")]
for old, new in fixes:
    md = re.sub(old, lambda _: new, md)
assert not re.search(r"anti-spillback|impedance matcher|60 meters", md, re.I), "unsupported statement still present"
log = "<!--DEVLOG-->\n" + (here / "devlog.md").read_text(encoding="utf-8") + "\n" + body + "\n<!--/DEVLOG-->\n\n"
if "<!--DEVLOG-->" in md:
    md = re.sub(r"<!--DEVLOG-->.*?<!--/DEVLOG-->\n\n", lambda _: log, md, flags=re.S)
else:
    i = md.index("## 10. Claims Ledger"); md = md[:i] + log + md[i:]
readme.write_text(md, encoding="utf-8")
tp = repo / "tests/test_readme.py"; t = tp.read_text(encoding="utf-8")
if "round4_report" not in t:
    mark = 'C = R / "reports/carla"'
    t = t.replace(mark, 'import round4_report\nassert round4_report.block(R / "phase3_sumo_corridor/results/runs_round4.csv") in md, "round 4 block is stale"\n'
                  'assert not re.search(r"anti-spillback|impedance matcher|60 meters", md, re.I)\n' + mark, 1)
    tp.write_text(t, encoding="utf-8")
