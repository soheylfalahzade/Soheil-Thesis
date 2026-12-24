"""Part A: E13 addendum from the raw run files (pure Python). Dual metric (lock probability + J on lock-free seeds, exploratory), Holm over the 10 pre-registered criteria (sign-flip p), 99.5% bounds, % vs ref.
Usage: python analyze_e13_addendum.py <runs_dir> [out.md]   (layouts: <dir>/<arm>_<level>/s<seed>.jsonl  or  <dir>/<arm>_<level>_s<seed>.jsonl)"""
import glob, json, math, os, random, re, sys
RUNS = sys.argv[1] if len(sys.argv) > 1 else "e13_runs"
OUTF = sys.argv[2] if len(sys.argv) > 2 else "REPORT_E13_ADDENDUM.md"
LV = ("mod", "hi2", "heavy")
def mean(x): return sum(x) / len(x)
def load():
    R = {}
    for f in glob.glob(os.path.join(RUNS, "**", "*.jsonl"), recursive=True):
        n = f.replace("\\", "/"); m = re.search(r"/([A-Za-z0-9_]+)_(mod|hi2|heavy)/s(\d+)\.jsonl$", n) or re.search(r"/([A-Za-z0-9_]+)_(mod|hi2|heavy)_s(\d+)\.jsonl$", n)
        if not m or os.path.getsize(f) == 0: continue
        r = json.loads(open(f, encoding="utf-8").read().strip().splitlines()[-1]); r["J"] = r["norm_stopped_s_per_veh"] + 0.1 * r["max_wait_s"]
        R[(m.group(1), m.group(2), int(m.group(3)))] = r
    return R
def boot(d, q=(2.5, 97.5), n=4000):
    rng = random.Random(0); k = len(d); ms = sorted(mean([d[rng.randrange(k)] for _ in range(k)]) for _ in range(n))
    return [ms[min(n - 1, int(n * x / 100))] for x in q]
def flip_p(d, null=0.0, n=20000):
    x = [v - null for v in d]; o = mean(x); rng = random.Random(1); c = sum(1 for _ in range(n) if mean([v if rng.random() < .5 else -v for v in x]) <= o + 1e-12); return (c + 1) / (n + 1)
def holm(ps):
    idx = sorted(range(len(ps)), key=lambda i: ps[i]); m = len(ps); a = [0.0] * m; run = 0.0
    for r, i in enumerate(idx): run = max(run, min(1.0, (m - r) * ps[i])); a[i] = run
    return a
def fisher(a, b, c, d):
    n = a + b + c + d; r1, c1 = a + b, a + c
    def pr(x): return math.comb(r1, x) * math.comb(n - r1, c1 - x) / math.comb(n, c1)
    p0 = pr(a); return sum(pr(x) for x in range(max(0, c1 - (n - r1)), min(r1, c1) + 1) if pr(x) <= p0 + 1e-12)
R = load(); arms = sorted({k[0] for k in R}); seeds = lambda a, l: sorted(s for (x, y, s) in R if x == a and y == l)
def pair(a, b, l, key="J", sel=None):
    ss = [s for s in sorted(set(seeds(a, l)) & set(seeds(b, l))) if sel is None or s in sel]; d = [R[(a, l, s)][key] - R[(b, l, s)][key] for s in ss]; return d
L = ["# E13 addendum (Part A): dual metric, multiplicity, lock-free view", "", "Source: %s, %d run files. Pre-registered criteria are untouched; this adds a multiplicity correction and exploratory views. Anything labelled EXPLORATORY was chosen after seeing the outcomes." % (RUNS, len(R)), "", "## 1. Lock (box_jam_s > 0) per arm and level", "", "| level | arm | runs | lock runs | seeds |", "|---|---|---|---|---|"]
for l in LV:
    for a in arms:
        ss = seeds(a, l)
        if ss: lk = [s for s in ss if R[(a, l, s)]["box_jam_s"] > 0]; L.append("| %s | %s | %d | %d | %s |" % (l, a, len(ss), len(lk), lk))
L += ["", "Fisher exact (heavy, lock vs ref):", ""]
for a in arms:
    if a != "ref" and seeds(a, "heavy") and seeds("ref", "heavy"):
        x = sum(1 for s in seeds(a, "heavy") if R[(a, "heavy", s)]["box_jam_s"] > 0); y = len(seeds(a, "heavy")) - x; u = sum(1 for s in seeds("ref", "heavy") if R[("ref", "heavy", s)]["box_jam_s"] > 0); v = len(seeds("ref", "heavy")) - u
        L.append("- %s: %d/%d vs ref %d/%d, p = %.2f" % (a, x, x + y, u, u + v, fisher(x, y, u, v)))
L += ["", "Share of total J contributed by lock runs (heavy): " + ", ".join("%s %.0f%%" % (a, 100 * sum(R[(a, "heavy", s)]["J"] for s in seeds(a, "heavy") if R[(a, "heavy", s)]["box_jam_s"] > 0) / sum(R[(a, "heavy", s)]["J"] for s in seeds(a, "heavy"))) for a in arms if seeds(a, "heavy")), ""]
L += ["## 2. Pre-registered criteria with Holm correction (10 tests; one-sided sign-flip p; heavy: non-inferiority, H0: difference >= +2.0)", "", "| test | mean diff J | 95% CI | 99.5% CI | p | Holm p | verdict |", "|---|---|---|---|---|---|---|"]
tests = []
for x in ("mp_arr", "va", "mpc"):
    for l in LV:
        d = pair(x, "v4", l)
        if len(d) >= 3: tests.append(("%s - v4 @ %s%s" % (x, l, " (<= +2.0)" if l == "heavy" else ""), d, 2.0 if l == "heavy" else 0.0))
d = pair("v4_il", "v4", "heavy")
if len(d) >= 3: tests.append(("v4_il - v4 @ heavy (< 0)", d, 0.0))
adj = holm([flip_p(d, nl) for _, d, nl in tests]) if tests else []
for (nm, d, nl), ap in zip(tests, adj):
    lo, hi = boot(d); l5, h5 = boot(d, (0.25, 99.75)); L.append("| %s | %+.3f | [%+.3f, %+.3f] | [%+.3f, %+.3f] | %.4f | %.4f | %s |" % (nm, mean(d), lo, hi, l5, h5, flip_p(d, nl), ap, "supported" if (mean(d) < nl and ap < 0.05) else "NOT supported after Holm"))
L += ["", "## 3. EXPLORATORY: seeds without any lock in ref, v4, mp_arr, va, mpc (same seeds for all arms)", ""]
for l in LV:
    ok = [s for s in seeds("ref", l) if all(R.get((a, l, s)) and R[(a, l, s)]["box_jam_s"] == 0 for a in ("ref", "v4", "mp_arr", "va", "mpc"))]
    if len(ok) < 5: continue
    parts = []
    for a, b in (("va", "v4"), ("va", "ref"), ("mpc", "va"), ("mp_arr", "v4")):
        d = pair(a, b, l, sel=set(ok)); lo, hi = boot(d); parts.append("%s - %s %+.3f [%+.3f, %+.3f]" % (a, b, mean(d), lo, hi))
    ja, jr = mean([R[("va", l, s)]["J"] for s in ok]), mean([R[("ref", l, s)]["J"] for s in ok])
    L.append("- %s (n=%d lock-free seeds): %s; va vs ref %.0f%%" % (l, len(ok), "; ".join(parts), 100 * (ja / jr - 1)))
L += ["", "## 4. v4 vs ref over time (J, ref - v4; positive = v4 better)", "", "- earlier sets (from the hand-off, T8/T9/E11): mod about +1.15, hi2 about +2.91", "- E13 fresh seeds: " + "; ".join("%s %+.3f [%+.3f, %+.3f]" % ((l,) + (lambda d: (mean(d),) + tuple(boot(d)))(pair("ref", "v4", l))) for l in LV if len(pair("ref", "v4", l)) >= 3), ""]
open(OUTF, "w", encoding="utf-8", newline="\n").write("\n".join(L) + "\n"); print("written", OUTF, "(", len(R), "runs )")
