"""E14c: confirmatory run at ONE level. E14b (24 seeds, Holm over 9 tests) did not settle whether va_g beats the realistic stop-bar actuated controller act_sb: at level busy the raw difference was -1.18 s [-2.15, -0.07] (p=0.020, Holm 0.14).
E14c repeats exactly that comparison on FRESH seeds (6024-) with the same frozen busy level, one pre-registered primary test (no multiplicity): delay_ng_mean, va_g - act_sb at level busy, mean < 0 and one-sided sign-flip p < 0.05.
Secondary (Holm over the 2 va_g tests, descriptive): va_g - v4. The E14b busy seeds are pooled only as a descriptive 64-seed estimate. Needs protocol_e14b.json (levels, configs) and carla_runner_v12.py; resumable; no confirmation needed."""
import argparse, datetime, json, os, sys, time
import pipeline_e14b as E
B = E.B
B.OUT, B.PDIR = "e14c_runs", "pipeline_e14c"
ARMS = ["va_g", "act_sb", "v4"]
LEVEL = "busy"


def freeze(P0, nseeds, first):
    P = dict(name="protocol_e14c", frozen_at_local=datetime.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %z"), runner=B.RUNNER, runner_sha256=B.sha(B.RUNNER), e14b_protocol_sha256=B.sha("protocol_e14b.json"), level=LEVEL, level_params=P0["levels"][LEVEL], arms=ARMS,
             seeds=[first, first + nseeds - 1], n_seeds=nseeds, configs=P0["configs"], timing=P0["timing"],
             primary="delay_ng_mean, va_g - act_sb at level busy, paired by seed, fresh seeds only: confirmed when mean < 0 and one-sided sign-flip p < 0.05 (20000 flips); single test, no multiplicity correction",
             secondary="va_g - v4 (Holm over the 2 va_g tests), stuck_n, stopped_p95_ng, box_jam_s, n_left; pooled 24+%d seed estimate (descriptive)" % nseeds,
             limits=P0["limits"] + ["E14c is a confirmation of one E14b comparison chosen AFTER seeing E14b (raw p=0.020); it is a replication on fresh seeds, not a new family of tests"])
    json.dump(P, open("protocol_e14c.json", "w"), indent=1); open("protocol_e14c.sha256", "w").write(B.sha("protocol_e14c.json")); return P


def load_protocol():
    if B.sha("protocol_e14c.json") != open("protocol_e14c.sha256").read().split()[0]: sys.exit("ABORT: protocol_e14c.json differs from its frozen sha256")
    return json.load(open("protocol_e14c.json"))


def report(P, seeds, old_seeds):
    R = {a: B.load_cell("%s_%s" % (a, LEVEL), seeds) for a in ARMS}
    full = all(len(R[a]) == len(seeds) for a in ARMS)
    L = ["# E14c - confirmation at level %s, fresh seeds %d-%d (CARLA, API vehicle lists = upper bound)" % (LEVEL, seeds[0], seeds[-1]), "",
         "Generated %s. protocol_e14c.json sha256 %s... **%s**" % (time.strftime("%Y-%m-%d %H:%M"), B.sha("protocol_e14c.json")[:12], "FINAL: the pre-registered rule applies" if full else "INTERIM: descriptive only"), "",
         "## Cells (means)", "", "| arm | runs | delay_ng (primary) | p95_ng | delay_ns | stuck veh/run | served/min | undrained runs | lock runs | box_jam_s | switches/h |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    for a in ARMS:
        v = list(R[a].values())
        if v: L.append("| %s | %d | %.2f | %.1f | %.2f | %.2f | %.2f | %d | %d | %.1f | %.0f |" % (a, len(v), B.mean([r["delay_ng_mean"] for r in v]), B.mean([r["stopped_p95_ng"] or 0.0 for r in v]), B.mean([r["delay_ns_mean"] for r in v]), B.mean([r["stuck_n"] for r in v]), B.mean([r["arr_served_rate_main_per_min"] for r in v]),
                                                                                      sum(1 for r in v if r["n_left"] > 0), sum(1 for r in v if r["box_jam_s"] > 0), B.mean([r["box_jam_s"] for r in v]), B.mean([r["switches_per_h"] for r in v])))
    p1 = B.paired(R["va_g"], R["act_sb"], "delay_ng_mean"); p2 = B.paired(R["va_g"], R["v4"], "delay_ng_mean")
    L += ["", "## PRIMARY (single pre-registered test): va_g - act_sb, delay_ng_mean, level %s" % LEVEL, ""]
    if p1: L.append("- %s (n=%d), one-sided sign-flip p=%.4f -> **%s**" % (B.fm(p1), p1["n"], p1["p"], ("CONFIRMED" if (p1["mean"] < 0 and p1["p"] < 0.05) else "NOT confirmed") if full else "interim"))
    L += ["", "## Secondary (Holm over 2)", ""]
    ok = [(n, p) for n, p in (("va_g - v4", p2),) if p]; tests = [("va_g - act_sb", p1)] + ok if p1 else ok; adj = B.holm([p["p"] for _, p in tests]) if tests else []
    for (n, p), ap in zip(tests, adj): L.append("- %s: %s (n=%d), p=%.4f, Holm p=%.4f" % (n, B.fm(p), p["n"], p["p"], ap))
    for m in ("delay_ns_mean", "stuck_n", "stopped_p95_ng", "box_jam_s", "n_left"):
        L.append("- va_g - act_sb on %s: %s; va_g - v4: %s" % (m, B.fm(B.paired(R["va_g"], R["act_sb"], m)), B.fm(B.paired(R["va_g"], R["v4"], m))))
    old = {a: B.load_cell_dir("%s_%s" % (a, LEVEL), "e14b_runs", old_seeds) for a in ARMS}
    pool = {a: {**old[a], **R[a]} for a in ARMS}; q1 = B.paired(pool["va_g"], pool["act_sb"], "delay_ng_mean"); q2 = B.paired(pool["va_g"], pool["v4"], "delay_ng_mean")
    L += ["", "## Pooled with E14b busy seeds (descriptive; includes the seeds on which the question was raised)", ""]
    if q1: L.append("- va_g - act_sb: %s (n=%d)" % (B.fm(q1), q1["n"]))
    if q2: L.append("- va_g - v4: %s (n=%d)" % (B.fm(q2), q2["n"]))
    L.append(""); open("REPORT_E14C.md", "w", encoding="utf-8", newline="\n").write("\n".join(L) + "\n"); print("report written: REPORT_E14C.md", flush=True)


def _load_cell_dir(sub, root, seeds):
    out = {}
    for s in seeds:
        f = os.path.join(root, sub, "s%d.jsonl" % s)
        if os.path.exists(f) and os.path.getsize(f) > 0: out[s] = B.rd(f)
    return out


B.load_cell_dir = _load_cell_dir


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--seeds", type=int, default=40); ap.add_argument("--report-only", action="store_true"); a = ap.parse_args()
    os.makedirs(B.PDIR, exist_ok=True)
    if not os.path.exists("protocol_e14b.json"): sys.exit("ABORT: protocol_e14b.json missing (E14b must be complete)")
    P0 = E.load_protocol(); first = E.SEED0 + P0["n_seeds"]; old_seeds = list(range(E.SEED0, first))
    if a.report_only:
        P = load_protocol(); report(P, list(range(P["seeds"][0], P["seeds"][1] + 1)), old_seeds); return
    B.preflight()
    P = load_protocol() if os.path.exists("protocol_e14c.json") else freeze(P0, a.seeds, first)
    seeds = list(range(P["seeds"][0], P["seeds"][1] + 1)); B.CFG14.update(E.CFG)
    B.STATE.update(t0=time.time(), ran=0, done=0, total=len(seeds) * len(ARMS))
    for s in seeds:
        for arm in ARMS:
            pol, env = B.arm_spec(arm, LEVEL); B.run_cell("%s_%s" % (arm, LEVEL), pol, env, E.lvl_flags(P["level_params"]), s, "e14c %s %s" % (arm, LEVEL))
    report(P, seeds, old_seeds); open(os.path.join(B.PDIR, "done.txt"), "w").write("done"); print("E14c DONE", flush=True)


if __name__ == "__main__":
    main()
