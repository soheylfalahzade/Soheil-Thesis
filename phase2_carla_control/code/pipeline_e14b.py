"""E14b (replaces the E14 main run). Why: E14's gate passed on arrival numbers but the regimes were not controlled saturation: (1) the two upper levels came from any_spawn rungs (280-350 vehicles on the map, 5-16 min per run) where seed 5002 collapsed for every
controller (network-wide Traffic Manager congestion, not the signal); (2) turning-mix gridlock hit about 60% of runs at inflow >= 0.4 (box_jam 113-282 s); (3) the arrival count included 'ghost' vehicles that never reach the stop line.
E14b: straight-only flows (no conflicting turns) on the 36 normal spawn points; levels chosen from the OUTCOME of the industry-style reference controller act_sb (light / busy / saturated by delay and by queues that survive the drain), not from a ratio of arrivals;
primary metric delay_ng_mean (non-ghost vehicles); gate aborts when straight-only does not hold or no usable rung exists; then main run, then a turning-mix robustness cell (descriptive).
PRIMARY (frozen in protocol_e14b.json before the first main run): delay_ng_mean paired by seed, va_g - X for X in {act_sb, v4, webster}, 3 levels = 9 tests; X is beaten when mean difference < 0 and Holm-adjusted one-sided sign-flip p < 0.05; final only when all N seeds are complete in every cell."""
import argparse, datetime, json, os, subprocess, sys, time
import pipeline_e14 as B

B.OUT, B.PDIR, B.RUNNER = "e14b_runs", "pipeline_e14b", "carla_runner_v12.py"
SEED0 = 6000
CAL_SEEDS = [4910, 4911, 4912, 4913]
LADDER = [("S1", 0.2, 16), ("S2", 0.3, 22), ("S3", 0.4, 30), ("S4", 0.5, 36), ("S5", 0.7, 36), ("S6", 0.9, 36), ("S7", 1.2, 36), ("S8", 1.6, 36)]
ARMS = ["va_g", "act_sb", "v4", "webster"]
LEVEL_NAMES = ["light", "busy", "sat"]
TURN_MAX, LOCK_MAX = 0.30, 0.25   # straight-only halves the turning share (E14: ~45% -> ~24%) but does not remove it; lock share is the real gate
LIGHT_D, BUSY_D, SAT_D, SAT_UND = 4.0, (6.0, 20.0), 30.0, 0.5
SAT_LOCK_MAX = 0.75   # E14b calibration: without turns the lock share is 0 up to inflow 0.7 and 0.75-1.0 from 0.9 up -> saturation of this junction in CARLA coincides with box gridlock; the sat level may be lock-dominated (flag sat_locky)
TURNMIX_SEEDS = 12
CFG = B.CFG14


def start_carla2():
    for attempt in range(3):
        for n in ("CarlaUE4-Win64-Shipping.exe", "CarlaUE4.exe"):
            subprocess.run(["taskkill", "/F", "/IM", n], capture_output=True)
        time.sleep(10)
        subprocess.Popen([B.CARLA_EXE, "-windowed", "-ResX=1280", "-ResY=720"])
        t0 = time.time()
        while time.time() - t0 < 420:
            time.sleep(10)
            if _ok0():   # the ORIGINAL health check (the wrapped one answers False while STATE["n"] >= 4)
                time.sleep(20); return
    open(os.path.join(B.PDIR, "ABORTED.txt"), "w").write("CARLA did not come up after 3 launches\n"); sys.exit("ABORT: CARLA does not start")


B.start_carla = start_carla2
_ok0 = B.sh_carla_ok


def _ok2():
    if B.STATE["n"] >= 4:    # restart CARLA every 4 runs (the base logic restarts when this check is False)
        return False
    return _ok0()


B.sh_carla_ok = _ok2
_rd0 = B.rd


def _rd2(f):
    r = _rd0(f)
    for k in ("delay_ng_mean", "delay_ns_mean"):
        if r.get(k) is None:   # no vehicle seen: invalid run, kept visible
            r[k], r["invalid"] = 0.0, True
    return r


B.rd = _rd2


# ------------------------------------------------------------------ pure logic (tested offline)
def rung_stats(runs, params):
    n = len(runs); mv = {k: sum(r["moves"][k] for r in runs) for k in ("straight", "turn_pos", "turn_neg")}; cl = sum(mv.values())
    return dict(params=params, n=n, D=B.mean([r["delay_ng_mean"] for r in runs]), p95=B.mean([r["stopped_p95_ng"] or 0.0 for r in runs]), stuck=B.mean([r["stuck_n"] for r in runs]), lock=sum(1 for r in runs if r["box_jam_s"] > 0) / n, und=sum(1 for r in runs if r["n_left"] > 0) / n,
                turn_share=((mv["turn_pos"] + mv["turn_neg"]) / cl) if cl else None, classified=cl, served=B.mean([r["arr_served_rate_main_per_min"] for r in runs]),
                by_app={a: B.mean([r["arr_served_by_app"].get(a, 0) for r in runs]) / (B.DUR - B.WARM) for a in ("A0", "A1", "A2", "A3")})


def choose_levels(st):
    """st: {rung: rung_stats}. Returns (ok, {level: rung}, flags, msgs). Hard failures: straight-only violated; fewer than 3 distinct usable rungs."""
    msgs, flags = [], []
    bad = [k for k, s in st.items() if s["turn_share"] is not None and s["turn_share"] > TURN_MAX]
    if bad:
        return False, {}, flags, ["straight-only did not hold (turning share > %.2f) at rungs %s" % (TURN_MAX, bad)]
    order = sorted(st, key=lambda k: st[k]["params"]["inflow"]); use = [k for k in order if st[k]["lock"] <= LOCK_MAX]
    if len(use) < 3:
        return False, {}, flags, ["fewer than 3 usable rungs (lock share <= %.2f): usable %s; lock shares %s -> lock persists without turns" % (LOCK_MAX, use, {k: st[k]["lock"] for k in order})]
    c = [k for k in use if st[k]["D"] <= LIGHT_D]
    if c: light = c[-1]
    else: light = use[0]; flags.append("light_fallback")
    rest = [k for k in use if order.index(k) > order.index(light)]
    c = [k for k in rest if BUSY_D[0] <= st[k]["D"] <= BUSY_D[1]]
    if c: busy = min(c, key=lambda k: abs(st[k]["D"] - 12.0))
    elif rest: busy = min(rest, key=lambda k: abs(st[k]["D"] - 12.0)); flags.append("busy_fallback")
    else: return False, {}, flags, ["no rung above light"]
    above = [k for k in order if order.index(k) > order.index(busy)]
    c = [k for k in above if st[k]["lock"] <= SAT_LOCK_MAX + 1e-9 and (st[k]["und"] >= SAT_UND or st[k]["D"] >= SAT_D)]
    if c: sat = c[0]
    elif [k for k in above if k in use]: sat = [k for k in above if k in use][-1]; flags.append("sat_weak")
    else: return False, {}, flags, ["no rung above busy"]
    if st[sat]["lock"] > LOCK_MAX: flags.append("sat_locky")
    return True, dict(light=light, busy=busy, sat=sat), flags, msgs


def lvl_flags(p): return ["--inflow", str(p["inflow"]), "--n-traffic", str(p["n_traffic"]), "--straight-only"]


# ------------------------------------------------------------------ calibration
def calibrate():
    os.makedirs(B.PDIR, exist_ok=True); phases = {0: ("A0", "A2"), 1: ("A1", "A3")}
    B.STATE["total"] = len(LADDER) * len(CAL_SEEDS) + 1; B.STATE["done"] = 0; env = {"E14_CFG": json.dumps(CFG["act_sb"])}; st = {}
    for name, inflow, nt in LADDER:
        p = dict(inflow=inflow, n_traffic=nt)
        rs = [r for r in (B.run_cell("cal/%s" % name, "act_sb", env, lvl_flags(p), s, "calib %s" % name) for s in CAL_SEEDS) if r]
        if rs and name == LADDER[0][0] and any(r.get("delay_ns_mean") is None or "arr_served_by_app" not in r for r in rs):
            open(os.path.join(B.PDIR, "ABORTED.txt"), "w").write("runner output lacks delay_ns_mean / arr_served_by_app (is carla_runner_v12.py the patched file?)\n"); sys.exit("ABORT: v12 keys missing")
        if rs: st[name] = rung_stats(rs, p)
    ok, lv, flags, msgs = choose_levels(st)
    L = ["E14b calibration gate  %s" % time.strftime("%Y-%m-%d %H:%M:%S"), "reference controller act_sb, straight-only, seeds %s" % CAL_SEEDS, "",
         "| rung | inflow | n_traffic | delay_ng_mean | p95_ng | lock share | undrained share | turn share | served/min | stuck veh/run |", "|---|---|---|---|---|---|---|---|---|---|"]
    for k, s in st.items():
        L.append("| %s | %s | %s | %.2f | %.1f | %.2f | %.2f | %s | %.2f | %.2f |" % (k, s["params"]["inflow"], s["params"]["n_traffic"], s["D"], s["p95"], s["lock"], s["und"], "n/a" if s["turn_share"] is None else "%.3f" % s["turn_share"], s["served"], s["stuck"]))
    L += ["", "levels: " + json.dumps(lv), "flags: " + json.dumps(flags), "GATE: " + ("PASS" if ok else "FAIL"), ""] + ["- " + m for m in msgs]
    open(os.path.join(B.PDIR, "gate.txt"), "w", encoding="utf-8").write("\n".join(L) + "\n"); print("\n".join(L), flush=True)
    if not ok:
        open(os.path.join(B.PDIR, "ABORTED.txt"), "w").write("calibration gate FAILED; see gate.txt\n"); sys.exit("ABORT: calibration gate failed (see pipeline_e14b/gate.txt)")
    levels = {n: dict(rung=lv[n], **st[lv[n]]["params"], D_act_sb=st[lv[n]]["D"], und_act_sb=st[lv[n]]["und"], lock_act_sb=st[lv[n]]["lock"], served_per_min=st[lv[n]]["served"], by_app=st[lv[n]]["by_app"]) for n in LEVEL_NAMES}
    web = {n: B.webster_plan(levels[n]["by_app"], phases) for n in LEVEL_NAMES}
    cal = dict(levels=levels, webster=web, flags=flags, ladder={k: {x: v for x, v in s.items() if x != "params"} for k, s in st.items()})
    json.dump(cal, open("calibration_e14b.json", "w"), indent=1); return cal


def freeze(cal, nseeds):
    P = dict(name="protocol_e14b", frozen_at_local=datetime.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %z"), runner=B.RUNNER, runner_sha256=B.sha(B.RUNNER), seeds=[SEED0, SEED0 + nseeds - 1], n_seeds=nseeds, arms=ARMS,
             timing=dict(duration=B.DUR, warmup=B.WARM, drain_max=B.DRAIN, all_red=2), levels=cal["levels"], webster=cal["webster"], flags=cal["flags"], configs=dict(v4=B.V4, **CFG),
             primary="delay_ng_mean (mean stopped seconds per non-ghost vehicle; stuck vehicles and gridlock victims included) paired by seed: va_g - X, X in {act_sb, v4, webster}, 3 levels = 9 tests; X is beaten when mean difference < 0 and Holm-adjusted one-sided sign-flip p < 0.05 (20000 flips); final only when all seeds are complete in every cell",
             secondary=["delay_ns_mean (stuck vehicles excluded)", "stuck_n", "norm_stopped_s_per_veh", "stopped_p95_ng", "arr_served_rate_main_per_min", "box_jam_s / lock runs", "n_left (queue surviving the drain)", "switches_per_h", "ghost_n"],
             robustness="turning-mix runs (no --straight-only) at level sat, arms va_g and act_sb, first %d seeds: descriptive" % TURNMIX_SEEDS,
             limits=["API vehicle lists = ground truth (upper bound for a camera)", "straight-only flows: no turning conflicts, no protected left, no pedestrians; one junction; Traffic Manager vehicles", "levels defined by the outcome of act_sb on calibration seeds, not by a demand ratio",
                     "Webster plan from served arrivals of the calibration runs of the level (oracle demand)", "emergency overlay OFF, no ambulance", "stuck = front-of-queue vehicle standing >= 25 s cumulatively in its own green: rare at low load (0 per run up to inflow 0.4), grows with load and gridlock (0.5 at 0.5, 5.75 at 0.9); reported as stuck_n and delay_ns_mean (secondary)", "calibration (act_sb, straight-only, 4 seeds): lock share 0 up to inflow 0.7, 0.75-1.0 from 0.9; straight-only capacity about 24 veh/min (turning mix: 14-17)"] + (["the sat level is lock-dominated (lock share %.2f in calibration): at sat the comparison is mostly about gridlock behaviour" % cal["levels"]["sat"]["lock_act_sb"]] if "sat_locky" in cal["flags"] else []) + ["A2 receives almost no arrivals with these spawn points (geometry): demand is concentrated on A0, A1, A3"])
    json.dump(P, open("protocol_e14b.json", "w"), indent=1); open("protocol_e14b.sha256", "w").write(B.sha("protocol_e14b.json")); return P


def load_protocol():
    if B.sha("protocol_e14b.json") != open("protocol_e14b.sha256").read().split()[0]:
        sys.exit("ABORT: protocol_e14b.json differs from its frozen sha256")
    return json.load(open("protocol_e14b.json"))


# ------------------------------------------------------------------ report
def report(P, seeds):
    lv = list(P["levels"]); arms = P["arms"]
    R = {(a, l): B.load_cell("%s_%s" % (a, l), seeds) for a in arms for l in lv}
    full = all(len(R[(a, l)]) == len(seeds) for a in arms for l in lv)
    L = ["# E14b - straight-only flows, levels from the outcome of the reference controller, drained measurement, non-ghost delay (CARLA, API vehicle lists = upper bound)", "",
         "Generated %s. protocol_e14b.json sha256 %s... Seeds %d-%d (%s). Emergency overlay OFF, no ambulance. **%s**" % (time.strftime("%Y-%m-%d %H:%M"), B.sha("protocol_e14b.json")[:12], seeds[0], seeds[-1], "all cells complete" if full else "INCOMPLETE cells",
                                                                                                         "FINAL: decision rule applies" if full else "INTERIM: descriptive only, the decision rule does not apply"), ""]
    if P["flags"]: L += ["Calibration flags: %s" % P["flags"], ""]
    L += ["## Levels (from calibration seeds, act_sb)", ""] + ["- %s: rung %s (inflow %s, n_traffic %s): act_sb delay %.2f s, undrained share %.2f, lock share %.2f, served %.1f veh/min" % (n, c["rung"], c["inflow"], c["n_traffic"], c["D_act_sb"], c["und_act_sb"], c["lock_act_sb"], c["served_per_min"]) for n, c in P["levels"].items()]
    L += ["", "## Cells (means over seeds)", "", "| level | arm | runs | delay_ng (primary) | p95_ng | delay_ns (stuck excl.) | stuck veh/run | served/min | undrained runs | lock runs | box_jam_s | switches/h | ghosts |", "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for l in lv:
        for a in arms:
            v = list(R[(a, l)].values())
            if v: L.append("| %s | %s | %d | %.2f | %.1f | %.2f | %.2f | %.2f | %d | %d | %.1f | %.0f | %.1f |" % (l, a, len(v), B.mean([r["delay_ng_mean"] for r in v]), B.mean([r["stopped_p95_ng"] or 0.0 for r in v]), B.mean([r["delay_ns_mean"] for r in v]), B.mean([r["stuck_n"] for r in v]), B.mean([r["arr_served_rate_main_per_min"] for r in v]),
                                                                                     sum(1 for r in v if r["n_left"] > 0), sum(1 for r in v if r["box_jam_s"] > 0), B.mean([r["box_jam_s"] for r in v]), B.mean([r["switches_per_h"] for r in v]), B.mean([r["ghost_n"] for r in v])))
    L += ["", "## Primary: va_g - X on delay_ng_mean (paired by seed; mean [95%% bootstrap]; Holm over the 9 tests)%s" % ("" if full else "  [INTERIM]"), ""]
    tests = [(l, x, B.paired(R[("va_g", l)], R[(x, l)], "delay_ng_mean")) for l in lv for x in ("act_sb", "v4", "webster") if R[("va_g", l)] and R[(x, l)]]
    ok = [t for t in tests if t[2] is not None]; adj = B.holm([t[2]["p"] for t in ok]) if ok else []
    for (l, x, p), ap in zip(ok, adj):
        L.append("- **%s: va_g - %s**: %s (n=%d), p=%.4f, Holm p=%.4f -> **%s**" % (l, x, B.fm(p), p["n"], p["p"], ap, ("X beaten" if (p["mean"] < 0 and ap < 0.05) else "not shown") if full else "interim"))
    L += ["", "## Secondary paired differences (mean [95% bootstrap]; descriptive)", ""]
    for l in lv:
        for a, b in (("va_g", "act_sb"), ("va_g", "v4"), ("va_g", "webster"), ("act_sb", "v4")):
            if R[(a, l)] and R[(b, l)]:
                L.append("- **%s: %s - %s**: %s" % (l, a, b, "; ".join("%s %s" % (m, B.fm(B.paired(R[(a, l)], R[(b, l)], m))) for m in ("delay_ns_mean", "stuck_n", "stopped_p95_ng", "arr_served_rate_main_per_min", "box_jam_s", "n_left"))))
    L += ["", "## Lock and turning composition", ""]
    for l in lv:
        for a in arms:
            v = R[(a, l)]
            if v:
                t = {k: sum(r["moves"][k] for r in v.values()) for k in ("straight", "turn_pos", "turn_neg")}; n = sum(t.values())
                L.append("- %s %s: lock runs %d/%d (seeds %s); turning share %s" % (l, a, sum(1 for r in v.values() if r["box_jam_s"] > 0), len(v), sorted(s for s, r in v.items() if r["box_jam_s"] > 0), "%.3f" % ((t["turn_pos"] + t["turn_neg"]) / n) if n else "n/a"))
    top = lv[-1]; L += ["", "## Robustness: turning mix vs straight-only (level %s, same seeds; descriptive)" % top, ""]
    for a in ("va_g", "act_sb"):
        s_ = B.load_cell("%s_%s" % (a, top), seeds[:TURNMIX_SEEDS]); t_ = B.load_cell("turnmix_%s_%s" % (a, top), seeds[:TURNMIX_SEEDS]); cs = sorted(set(s_) & set(t_))
        if cs:
            tm = {k: sum(t_[s]["moves"][k] for s in cs) for k in ("straight", "turn_pos", "turn_neg")}
            L.append("- %s (n=%d): straight-only lock runs %d (mean box_jam_s %.1f, delay_ng %.2f, undrained %d) vs turning mix lock runs %d (%.1f, %.2f, %d); turning share in the mix %.3f" % (a, len(cs), sum(1 for s in cs if s_[s]["box_jam_s"] > 0), B.mean([s_[s]["box_jam_s"] for s in cs]), B.mean([s_[s]["delay_ng_mean"] for s in cs]), sum(1 for s in cs if s_[s]["n_left"] > 0),
                                                                                                                                                                                                      sum(1 for s in cs if t_[s]["box_jam_s"] > 0), B.mean([t_[s]["box_jam_s"] for s in cs]), B.mean([t_[s]["delay_ng_mean"] for s in cs]), sum(1 for s in cs if t_[s]["n_left"] > 0), (tm["turn_pos"] + tm["turn_neg"]) / max(1, sum(tm.values()))))
    snaps = [(a, l, s, r["jam_snapshot"]["boxveh"]) for a in arms for l in lv for s, r in R[(a, l)].items() if r.get("jam_snapshot") and r["jam_snapshot"].get("boxveh")]
    if snaps: L.append("- first-jam snapshots in the straight-only runs: %d jammed runs (should be rare)" % len(snaps))
    L.append("")
    open("REPORT_E14B.md", "w", encoding="utf-8", newline="\n").write("\n".join(L) + "\n"); print("report written: REPORT_E14B.md", flush=True)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--seeds", type=int, default=24); ap.add_argument("--report-only", action="store_true"); a = ap.parse_args()
    os.makedirs(B.PDIR, exist_ok=True)
    if a.report_only:
        if not os.path.exists("protocol_e14b.json"): sys.exit("no protocol_e14b.json yet")
        P = load_protocol(); report(P, list(range(SEED0, SEED0 + P["n_seeds"]))); return
    B.preflight()
    if os.path.exists("protocol_e14b.json"): P = load_protocol()
    else: P = freeze(calibrate(), a.seeds)   # gate PASS -> main run starts at once, no confirmation
    seeds = list(range(SEED0, SEED0 + P["n_seeds"])); arms = P["arms"]; lv = list(P["levels"])
    B.WEBSTER.update(P["webster"]); B.CFG14.update(CFG)
    nt = min(TURNMIX_SEEDS, len(seeds)); B.STATE.update(t0=time.time(), ran=0, done=0, total=len(seeds) * len(lv) * len(arms) + 2 * nt)

    def main_cells(ss):
        for s in ss:
            for l in lv:
                for arm in arms:
                    pol, env = B.arm_spec(arm, l); B.run_cell("%s_%s" % (arm, l), pol, env, lvl_flags(P["levels"][l]), s, "main %s %s" % (arm, l))
    main_cells(seeds[:nt])                       # night-1 block: first seeds of every cell, then the turning-mix robustness cell, then the remaining seeds
    top = lv[-1]
    for s in seeds[:nt]:
        for arm in ("va_g", "act_sb"):
            pol, env = B.arm_spec(arm, top); fl = [f for f in lvl_flags(P["levels"][top]) if f != "--straight-only"]
            B.run_cell("turnmix_%s_%s" % (arm, top), pol, env, fl, s, "turnmix %s %s" % (arm, top))
    report(P, seeds)                             # interim report (cells missing -> labelled INTERIM)
    main_cells(seeds[nt:])
    report(P, seeds); open(os.path.join(B.PDIR, "done.txt"), "w").write("done"); print("E14b DONE", flush=True)


if __name__ == "__main__":
    main()
