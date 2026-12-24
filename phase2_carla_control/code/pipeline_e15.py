"""E15: how much sensing error can va_g (advance detection from vehicle lists) take before its edge disappears? Level busy (frozen in protocol_e14b.json), straight-only, va_g with injected errors on the vehicle lists:
  clean | sd3: distance noise 3 m + speed noise 0.5 m/s | sd8: 8 m + 1 m/s | miss20: 20% of vehicles dropped per step | miss50: 50% | delay2: lists 2 s old.
Clean va_g is re-run here (runner v13) so every variant is paired with it on the same seeds; act_sb and v4 come from the E14b/E14c busy runs of the same seeds. DESCRIPTIVE (dose-response); outcome heavy-tailed, so medians and paired fractions are reported next to means.
Resumable; needs protocol_e14b.json and carla_runner_v13.py."""
import argparse, datetime, json, os, random, sys, time
import pipeline_e14b as E
B = E.B
B.OUT, B.PDIR, B.RUNNER = "e15_runs", "pipeline_e15", "carla_runner_v13.py"
LEVEL = "busy"
VARIANTS = [("clean", {}), ("sd3", dict(sigma_d=3.0, sigma_v=0.5)), ("sd8", dict(sigma_d=8.0, sigma_v=1.0)), ("miss20", dict(p_miss=0.2)), ("miss50", dict(p_miss=0.5)), ("delay2", dict(delay_s=2.0))]
BASE_DIRS = ["e14b_runs", "e14c_runs"]


def base_cell(arm, seeds):
    out = {}
    for root in BASE_DIRS:
        for s in seeds:
            f = os.path.join(root, "%s_%s" % (arm, LEVEL), "s%d.jsonl" % s)
            if s not in out and os.path.exists(f) and os.path.getsize(f) > 0: out[s] = B.rd(f)
    return out


def med(x): s = sorted(x); n = len(s); return s[n // 2] if n % 2 else 0.5 * (s[n // 2 - 1] + s[n // 2])


def boot_med(d, n=4000):
    rng = random.Random(0); k = len(d); ms = sorted(med([d[rng.randrange(k)] for _ in range(k)]) for _ in range(n)); return ms[int(0.025 * n)], ms[int(0.975 * n)]


def pdiff(a, b, key="delay_ng_mean"):
    ss = sorted(set(a) & set(b)); d = [a[s][key] - b[s][key] for s in ss]
    if len(d) < 3: return None
    lo, hi = B.boot(d); mlo, mhi = boot_med(d); return dict(n=len(d), mean=B.mean(d), lo=lo, hi=hi, med=med(d), mlo=mlo, mhi=mhi, frac_neg=sum(1 for v in d if v < 0) / len(d))


def fx(p): return "n/a" if p is None else "mean %+.2f [%+.2f, %+.2f] | median %+.2f [%+.2f, %+.2f] | first better in %.0f%% (n=%d)" % (p["mean"], p["lo"], p["hi"], p["med"], p["mlo"], p["mhi"], 100 * p["frac_neg"], p["n"])


def freeze(P0, nseeds):
    P = dict(name="protocol_e15", frozen_at_local=datetime.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %z"), runner=B.RUNNER, runner_sha256=B.sha(B.RUNNER), e14b_protocol_sha256=B.sha("protocol_e14b.json"), level=LEVEL, level_params=P0["levels"][LEVEL],
             seeds=[E.SEED0, E.SEED0 + nseeds - 1], n_seeds=nseeds, variants=dict(VARIANTS), arm="va_g", configs=P0["configs"], timing=P0["timing"], baselines=BASE_DIRS,
             analysis="descriptive dose-response: per variant mean / median / p90 of delay_ng_mean; paired variant - clean, variant - act_sb, variant - v4 (mean [95% bootstrap], median [95% bootstrap], share of seeds where the first is better); clean runs vs stored E14b/E14c va_g runs as a determinism check",
             limits=P0["limits"] + ["injected errors are idealised: Gaussian noise and independent per-step misses on the API lists, not a real detector/tracker; act_sb and v4 see no noise (act_sb uses only the stop-bar zone, v4 reads queue counts)"])
    json.dump(P, open("protocol_e15.json", "w"), indent=1); open("protocol_e15.sha256", "w").write(B.sha("protocol_e15.json")); return P


def load_protocol():
    if B.sha("protocol_e15.json") != open("protocol_e15.sha256").read().split()[0]: sys.exit("ABORT: protocol_e15.json differs from its frozen sha256")
    return json.load(open("protocol_e15.json"))


def report(P, seeds):
    V = {n: B.load_cell(n, seeds) for n, _ in VARIANTS}; act, v4 = base_cell("act_sb", seeds), base_cell("v4", seeds); old = base_cell("va_g", seeds); clean = V["clean"]
    full = all(len(V[n]) == len(seeds) for n, _ in VARIANTS)
    L = ["# E15 - va_g under injected sensing errors, level %s (CARLA, straight-only; descriptive)" % LEVEL, "", "Generated %s. protocol_e15.json sha256 %s... Seeds %d-%d. **%s**" % (time.strftime("%Y-%m-%d %H:%M"), B.sha("protocol_e15.json")[:12], seeds[0], seeds[-1], "all variants complete" if full else "INCOMPLETE"), "",
         "## Distribution of delay_ng_mean (s)", "", "| variant | runs | mean | median | p90 | stuck veh/run | lock runs | undrained runs | switches/h |", "|---|---|---|---|---|---|---|---|---|"]
    rows = [(n, V[n]) for n, _ in VARIANTS] + [("act_sb (E14b/c)", {s: r for s, r in act.items() if s in seeds}), ("v4 (E14b/c)", {s: r for s, r in v4.items() if s in seeds})]
    for n, c in rows:
        v = [r for s, r in sorted(c.items())]
        if v:
            x = sorted(r["delay_ng_mean"] for r in v); L.append("| %s | %d | %.2f | %.2f | %.1f | %.2f | %d | %d | %.0f |" % (n, len(v), B.mean(x), med(x), x[int(0.9 * (len(x) - 1))], B.mean([r["stuck_n"] for r in v]), sum(1 for r in v if r["box_jam_s"] > 0), sum(1 for r in v if r["n_left"] > 0), B.mean([r["switches_per_h"] for r in v])))
    L += ["", "## Paired differences (negative = first is better)", ""]
    for n, _ in VARIANTS[1:]:
        L += ["- **%s - clean**: %s" % (n, fx(pdiff(V[n], clean))), "- **%s - act_sb**: %s" % (n, fx(pdiff(V[n], act))), "- **%s - v4**: %s" % (n, fx(pdiff(V[n], v4)))]
    L += ["- **clean - act_sb**: %s" % fx(pdiff(clean, act)), "- **clean - v4**: %s" % fx(pdiff(clean, v4)), "", "## Determinism check: clean va_g (v13) vs stored va_g (E14b/E14c, v12)", ""]
    ss = sorted(set(clean) & set(old))
    if ss:
        dd = [abs(clean[s]["delay_ng_mean"] - old[s]["delay_ng_mean"]) for s in ss]; L.append("- %d seeds: %d identical (|diff| < 1e-6), max |diff| %.3f s, mean |diff| %.3f s" % (len(ss), sum(1 for v in dd if v < 1e-6), max(dd), B.mean(dd)))
    L.append(""); open("REPORT_E15.md", "w", encoding="utf-8", newline="\n").write("\n".join(L) + "\n"); print("report written: REPORT_E15.md", flush=True)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--seeds", type=int, default=24); ap.add_argument("--report-only", action="store_true"); a = ap.parse_args()
    os.makedirs(B.PDIR, exist_ok=True)
    if not os.path.exists("protocol_e14b.json"): sys.exit("ABORT: protocol_e14b.json missing")
    P0 = E.load_protocol()
    if a.report_only:
        P = load_protocol(); report(P, list(range(P["seeds"][0], P["seeds"][1] + 1))); return
    B.single_instance()
    if not os.path.exists(B.RUNNER): sys.exit("ABORT: missing " + B.RUNNER)
    import subprocess; h = subprocess.run([B.PY, B.RUNNER, "--help"], capture_output=True, text=True)
    if h.returncode != 0 or "--arr-noise" not in h.stdout: sys.exit("ABORT: %s does not start or lacks --arr-noise" % B.RUNNER)
    P = load_protocol() if os.path.exists("protocol_e15.json") else freeze(P0, a.seeds)
    seeds = list(range(P["seeds"][0], P["seeds"][1] + 1)); B.CFG14.update(E.CFG); B.STATE.update(t0=time.time(), ran=0, done=0, total=len(seeds) * len(VARIANTS))
    pol, env = B.arm_spec("va_g", LEVEL)
    for s in seeds:
        for name, cfg in VARIANTS:
            fl = E.lvl_flags(P["level_params"]) + (["--arr-noise", json.dumps(cfg)] if cfg else [])
            B.run_cell(name, pol, env, fl, s, "e15 %s" % name)
    report(P, seeds); open(os.path.join(B.PDIR, "done.txt"), "w").write("done"); print("E15 DONE", flush=True)


if __name__ == "__main__":
    main()
