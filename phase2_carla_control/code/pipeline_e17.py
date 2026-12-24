"""E17 (after E16): three stages back to back, resumable, each stage guarded.
 A  tune va_g on DEV seeds (7500-7507): max_green in {72.28 (base), 45, 30, 20}, plus 30 with passage 2.0; two scenarios (stationary busy, non-stationary demand); choice = lowest mean delay_ng over all dev runs; frozen in protocol_e17_tuned.json.
    Why: in E16 stage N the fixed-time plan on the average demand (short cycles) had 0 lock runs and the lowest p95, va_g / act_sb (long greens, max_green 72 s inherited from v4) had 8/16 lock runs.
 B  confirm on FRESH seeds (7600-7615): tuned va_g vs base va_g vs act_sb vs v4 vs Webster on the average demand, both scenarios. Primary (Holm over 4): tuned - webster_avg (nsd), tuned - act_sb (stat), tuned - v4 (nsd), tuned - v4 (stat); delay_ng_mean, paired, one-sided sign-flip, <0 and Holm p < 0.05.
 C  camera lists in the control loop (carla_runner_v15 --cam-lists): va_g (tuned) with the list of the camera approach A0 built from ByteTrack ground-plane tracks vs the same controller on API lists, light / busy x ClearNoon / Fog, 6 seeds (7700-7705); descriptive.
Level busy of protocol_e14b.json, straight-only. Needs carla_runner_v15.py and protocol_e16.json (demand plan, Webster plan)."""
import argparse, datetime, json, os, subprocess, sys, time, traceback
import pipeline_e16 as G
E, B = G.E, G.B
B.OUT, B.PDIR, B.RUNNER = "e17_runs", "pipeline_e17", "carla_runner_v15.py"
TUNE = [("base", {}), ("mg45", dict(max_green=45.0)), ("mg30", dict(max_green=30.0)), ("mg20", dict(max_green=20.0)), ("mg30p2", dict(max_green=30.0, passage=2.0))]
SC = {"stat": [], "nsd": ["--demand-plan", json.dumps(G.PLAN)]}
SEEDS = dict(A=7500, B=7600, C=7700); NS = dict(A=8, B=16, C=6)
mean, med, pdiff, fx = G.mean, G.med, G.pdiff, G.fx


def va_env(over): return {"E14_CFG": json.dumps(dict(B.CFG14["va_g"], **over))}


def arm_env(arm, P, tuned):
    if arm == "tuned": return "va_g", va_env(tuned["cfg"])
    if arm == "base": return "va_g", va_env({})
    if arm in ("act_sb", "v4"): return B.arm_spec(arm, "busy")
    if arm == "webster_avg_stat": return "webster", {"E14_CFG": json.dumps(dict(g0=P["w_stat"]["g0"], g1=P["w_stat"]["g1"]))}
    if arm == "webster_avg_nsd": return "webster", {"E14_CFG": json.dumps(dict(g0=P["w_nsd"]["g0"], g1=P["w_nsd"]["g1"]))}
    raise KeyError(arm)


def status_load():
    f = os.path.join(B.PDIR, "stage_status.json"); return json.load(open(f)) if os.path.exists(f) else {}
def status_save(st): json.dump(st, open(os.path.join(B.PDIR, "stage_status.json"), "w"), indent=1)


def tuned_load():
    if not os.path.exists("protocol_e17_tuned.json"): return None
    if B.sha("protocol_e17_tuned.json") != open("protocol_e17_tuned.sha256").read().split()[0]: sys.exit("ABORT: protocol_e17_tuned.json differs from its frozen sha256")
    return json.load(open("protocol_e17_tuned.json"))


# ------------------------------------------------------------------ stage A
def stage_A(P):
    seeds = list(range(SEEDS["A"], SEEDS["A"] + NS["A"])); R = {}
    for s in seeds:
        for sc, fl in SC.items():
            for name, over in TUNE:
                B.run_cell("A_%s_%s" % (sc, name), "va_g", va_env(over), E.lvl_flags(P["level"]) + fl, s, "A %s %s" % (sc, name))
    for sc in SC:
        for name, _ in TUNE: R[(sc, name)] = B.load_cell("A_%s_%s" % (sc, name), seeds)
    score = {name: mean([r["delay_ng_mean"] for sc in SC for r in R[(sc, name)].values()]) for name, _ in TUNE if all(R[(sc, name)] for sc in SC)}
    if not score: raise RuntimeError("no tuning results")
    best = min(score, key=score.get); over = dict(TUNE)[best]
    L = ["# Stage A - tuning of va_g on dev seeds %d-%d (level busy, straight-only)" % (seeds[0], seeds[-1]), "", "| config | override | mean delay_ng (both scenarios) | stat | nsd | lock runs (stat / nsd) | p95_ng (stat / nsd) |", "|---|---|---|---|---|---|---|"]
    for name, o in TUNE:
        if name in score:
            f = lambda sc, k: mean([r[k] for r in R[(sc, name)].values()])
            L.append("| %s | %s | %.2f | %.2f | %.2f | %d / %d | %.1f / %.1f |" % (name, json.dumps(o), score[name], f("stat", "delay_ng_mean"), f("nsd", "delay_ng_mean"), sum(1 for r in R[("stat", name)].values() if r["box_jam_s"] > 0), sum(1 for r in R[("nsd", name)].values() if r["box_jam_s"] > 0), f("stat", "stopped_p95_ng"), f("nsd", "stopped_p95_ng")))
    L += ["", "**Chosen (lowest mean delay_ng): %s %s**" % (best, json.dumps(over)), ""]
    T = dict(chosen=best, cfg=over, score=score, dev_seeds=[seeds[0], seeds[-1]], frozen_at_local=datetime.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %z"))
    if not G.REPORT_ONLY:   # never freeze from a partial report-only pass
        json.dump(T, open("protocol_e17_tuned.json", "w"), indent=1); open("protocol_e17_tuned.sha256", "w").write(B.sha("protocol_e17_tuned.json"))
    return L


# ------------------------------------------------------------------ stage B
def stage_B(P):
    tuned = tuned_load()
    if tuned is None: raise RuntimeError("stage A has not produced protocol_e17_tuned.json")
    seeds = list(range(SEEDS["B"], SEEDS["B"] + NS["B"])); same = tuned["chosen"] == "base"
    arms = (["tuned"] if not same else ["tuned"]) + ([] if same else ["base"]) + ["act_sb", "v4", "webster_avg"]
    def run(sc, arm, s):
        a = "webster_avg_" + sc if arm == "webster_avg" else arm; pol, env = arm_env(a, P, tuned)
        B.run_cell("B_%s_%s" % (sc, arm), pol, env, E.lvl_flags(P["level"]) + SC[sc], s, "B %s %s" % (sc, arm))
    for s in seeds:
        for sc in SC:
            for a in arms: run(sc, a, s)
    R = {(sc, a): B.load_cell("B_%s_%s" % (sc, a), seeds) for sc in SC for a in arms}
    full = all(len(v) == len(seeds) for v in R.values())
    L = ["# Stage B - confirmation on fresh seeds %d-%d; tuned va_g = %s %s%s" % (seeds[0], seeds[-1], tuned["chosen"], json.dumps(tuned["cfg"]), " (the base configuration won: 'tuned' is the base va_g)" if same else ""), ""]
    for sc, title in (("stat", "stationary busy"), ("nsd", "non-stationary demand")):
        L += ["## " + title, ""] + G.table({a: R[(sc, a)] for a in arms}, arms) + [""]
    L += ["## Pre-declared primary contrasts (delay_ng_mean, paired; Holm over 4; X better when mean < 0 and Holm p < 0.05)", ""]
    tests = [("tuned - webster_avg (nsd)", "nsd", "webster_avg"), ("tuned - act_sb (stat)", "stat", "act_sb"), ("tuned - v4 (nsd)", "nsd", "v4"), ("tuned - v4 (stat)", "stat", "v4")]
    ps = [(n, pdiff(R[(sc, "tuned")], R[(sc, o)])) for n, sc, o in tests]; ok = [(n, p) for n, p in ps if p]; adj = B.holm([p["p"] for _, p in ok]) if ok else []
    for (n, p), ap in zip(ok, adj): L.append("- **%s**: %s, p=%.4f, Holm p=%.4f -> **%s**" % (n, fx(p), p["p"], ap, ("supported" if (p["mean"] < 0 and ap < 0.05) else "not shown") if full else "interim"))
    L += ["", "## Descriptive", ""] + (["- tuned - base (stat): %s" % fx(pdiff(R[("stat", "tuned")], R[("stat", "base")])), "- tuned - base (nsd): %s" % fx(pdiff(R[("nsd", "tuned")], R[("nsd", "base")]))] if not same else []) + ["- tuned - webster_avg (stat): %s" % fx(pdiff(R[("stat", "tuned")], R[("stat", "webster_avg")])), "- tuned - act_sb (nsd): %s" % fx(pdiff(R[("nsd", "tuned")], R[("nsd", "act_sb")]))]
    return L


# ------------------------------------------------------------------ stage C
def stage_C(P0, P):
    tuned = tuned_load()
    if tuned is None: raise RuntimeError("stage A has not produced protocol_e17_tuned.json")
    seeds = list(range(SEEDS["C"], SEEDS["C"] + NS["C"])); cells = [(lv, w) for lv in ("light", "busy") for w in ("ClearNoon", "Fog")]
    if not G.REPORT_ONLY and not G.start_tracker(): raise RuntimeError("tracker server on port %d did not start" % G.TRK_PORT)
    env_q = va_env(tuned["cfg"]); env_q["E12_QCFG"] = json.dumps({"variant": "m3_l5_t1_w3.5"})
    try:
        for s in seeds:
            for lv, w in cells:
                base = E.lvl_flags(P0["levels"][lv]) + ["--track-port", str(G.TRK_PORT), "--track-queue", "--q-dev", "--track-hz", "5", "--weather", w]
                B.run_cell("C_api_%s_%s" % (lv, w), "va_g", env_q, base, s, "C api %s %s" % (lv, w))
                B.run_cell("C_cam_%s_%s" % (lv, w), "va_g", env_q, base + ["--cam-lists"], s, "C cam %s %s" % (lv, w))
    finally:
        if not G.REPORT_ONLY: G.stop_tracker()
    L = ["# Stage C - camera lists in the control loop (va_g %s %s; camera approach A0 from ByteTrack ground-plane tracks, other approaches API; straight-only)" % (tuned["chosen"], json.dumps(tuned["cfg"])), "", "| level | weather | n | delay_ng API | delay_ng camera | camera - API (mean [CI] / median) | listed vehicles A0 cam / API | count MAE | stopped count equal | tracker p99 ms | lock runs API / cam |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    allA, allC = {}, {}
    for lv, w in cells:
        A = B.load_cell("C_api_%s_%s" % (lv, w), seeds); C = B.load_cell("C_cam_%s_%s" % (lv, w), seeds); p = pdiff(C, A)
        for s in A:
            if s in C: allA[(lv, w, s)], allC[(lv, w, s)] = A[s], C[s]
        cl = [r["cam_lists"] for r in C.values() if r.get("cam_lists")]
        if A and C: L.append("| %s | %s | %d | %.2f | %.2f | %s | %.2f / %.2f | %.2f | %.2f | %s | %d / %d |" % (lv, w, len(C), mean([r["delay_ng_mean"] for r in A.values()]), mean([r["delay_ng_mean"] for r in C.values()]), "n/a" if p is None else "%+.2f [%+.2f, %+.2f] / %+.2f" % (p["mean"], p["lo"], p["hi"], p["med"]),
                                                                                                                                                  mean([x["mean_cam"] for x in cl]) if cl else 0, mean([x["mean_api"] for x in cl]) if cl else 0, mean([x["mae"] for x in cl]) if cl else 0, mean([x["stopped_equal_share"] for x in cl]) if cl else 0,
                                                                                                                                                  "%.0f" % mean([r["lat_trk_ms"]["p99"] for r in C.values() if r.get("lat_trk_ms")] or [0]), sum(1 for r in A.values() if r["box_jam_s"] > 0), sum(1 for r in C.values() if r["box_jam_s"] > 0)))
    pa, pc = {}, {}
    for k in allA: pa[k], pc[k] = allA[k], allC[k]
    pp = pdiff(pc, pa); L += ["", "Pooled over all cells (paired, n=%d): camera - API %s" % (len(pa), fx(pp)), "", "(descriptive; the camera sees only A0; ground-plane tracks from the simulator camera, detector fine-tuned on CARLA images)"]
    return L


# ------------------------------------------------------------------ chain
STAGES = ["A", "B", "C"]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--stages", default="A,B,C"); ap.add_argument("--report-only", action="store_true"); a = ap.parse_args()
    os.makedirs(B.PDIR, exist_ok=True)
    for f in ("protocol_e14b.json", "protocol_e16.json"):
        if not os.path.exists(f): sys.exit("ABORT: %s missing" % f)
    P0 = E.load_protocol(); P16 = G.load_protocol()
    P = dict(level=P16["level"], w_stat=P0["webster"]["busy"], w_nsd=P16["webster"]["wavg"]); B.CFG14.update(E.CFG)
    if not os.path.exists("protocol_e17.json"):
        json.dump(dict(name="protocol_e17", frozen_at_local=datetime.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %z"), runner=B.RUNNER, runner_sha256=B.sha(B.RUNNER) if os.path.exists(B.RUNNER) else None, tune=dict(TUNE), scenarios=list(SC), seeds=SEEDS, n_seeds=NS,
                       selection="stage A: lowest mean delay_ng_mean over all dev runs (both scenarios)", primary="stage B: Holm over 4 contrasts (see pipeline_e17 docstring)", limits=P0["limits"]), open("protocol_e17.json", "w"), indent=1)
        open("protocol_e17.sha256", "w").write(B.sha("protocol_e17.json"))
    st = status_load(); want = [x for x in a.stages.split(",") if x in STAGES]
    if a.report_only: G.REPORT_ONLY = True; B.run_cell = lambda *x, **k: None
    else:
        if not os.path.exists(B.RUNNER): sys.exit("ABORT: missing " + B.RUNNER)
        h = subprocess.run([B.PY, B.RUNNER, "--help"], capture_output=True, text=True)
        if h.returncode != 0 or "--cam-lists" not in h.stdout: sys.exit("ABORT: %s does not start or lacks --cam-lists" % B.RUNNER)
        B.single_instance()
    B.STATE.update(t0=time.time(), ran=0, done=0, total=sum(NS[x] * {"A": 10, "B": 10, "C": 8}[x] for x in want))
    for attempt in (1, 2):
        for s in want:
            if st.get(s, {}).get("state") == "done" and not a.report_only: continue
            if a.report_only and s == "A" and tuned_load() is not None: continue
            fn = {"A": lambda: stage_A(P), "B": lambda: stage_B(P), "C": lambda: stage_C(P0, P)}[s]
            try:
                lines = fn(); open("REPORT_E17_%s.md" % s, "w", encoding="utf-8", newline="\n").write("\n".join(lines) + "\n")
                if not a.report_only: st[s] = dict(state="done", at=time.strftime("%Y-%m-%d %H:%M:%S"))
            except SystemExit as e:
                if a.report_only:
                    if "differs" in str(e): raise
                    continue
                st[s] = dict(state="failed", why=str(e)[:300], at=time.strftime("%Y-%m-%d %H:%M:%S")); B.STATE["fails"] = 0
                try: os.remove(os.path.join(B.PDIR, "ABORTED.txt"))
                except OSError: pass
                if not B.FAKE: B.start_carla()
            except Exception as e:
                if a.report_only: print("report of stage %s not possible yet: %s" % (s, e)); continue
                st[s] = dict(state="failed", why=("%s: %s" % (type(e).__name__, e))[:300], trace=traceback.format_exc()[-600:], at=time.strftime("%Y-%m-%d %H:%M:%S"))
            if not a.report_only: status_save(st); print("stage %s -> %s" % (s, st[s]["state"]), flush=True)
        if a.report_only or all(st.get(x, {}).get("state") == "done" for x in want): break
    out = ["# E17 summary (stages A tuning, B confirmation, C camera lists)", "", "Stage status: %s" % json.dumps({s: st.get(s, {}).get("state", "not run") + (" - " + st[s]["why"] if st.get(s, {}).get("state") == "failed" else "") for s in STAGES}), ""]
    for s in STAGES:
        f = "REPORT_E17_%s.md" % s
        if os.path.exists(f): out += [open(f, encoding="utf-8").read(), ""]
    open("REPORT_E17.md", "w", encoding="utf-8", newline="\n").write("\n".join(out) + "\n"); print("report written: REPORT_E17.md", flush=True)
    if not a.report_only: open(os.path.join(B.PDIR, "done.txt"), "w").write("done"); print("E17 DONE", flush=True)


if __name__ == "__main__":
    main()
