"""E16: four stages run back to back on one CARLA, resumable, every stage guarded (a failing stage is recorded and the chain goes on).
 N  non-stationary demand      : is adaptation (va_g, fuzzy-passage fva) better than fixed-time plans (Webster on the average demand, Webster with a time-of-day plan) when the demand mix changes mid-run?
 F  emergency vehicle + fuzzy  : crisp preemption (va_g_em, act_sb_em) vs fuzzy just-in-time preemption (va_g_fe, fva_fe) vs the original fuzzy controller and fixed-time + naive preemption
 T  trust supervisor + shell   : advance-detector blackouts: plain va_g vs crisp (va_t) vs fuzzy (va_s) sensor-trust supervisor; healthy-sensor cost; safety shell with injected controller faults; decision latency
 D  perception diagnostics     : ByteTrack queue estimate read-only (q-dev) at levels light / busy, ClearNoon / Fog (the controller keeps using the API); latency of the tracker path
All at level busy of protocol_e14b.json (straight-only, 36 spawn points). Decision rules are fixed in protocol_e16.json before the first run; unlisted comparisons are descriptive. Needs carla_runner_v14.py."""
import argparse, datetime, json, os, socket, subprocess, sys, time, traceback
import pipeline_e14b as E
B = E.B
B.OUT, B.PDIR, B.RUNNER = "e16_runs", "pipeline_e16", "carla_runner_v14.py"
REPORT_ONLY = False
SEEDS = dict(N=7300, F=7100, T=7200, D=7400); NSEEDS = dict(N=16, F=16, T=10, D=6)
PLAN = {"0": {"A0": 6, "A1": 1, "A3": 1}, "110": {"A0": 1, "A1": 4, "A3": 4}}
NOISE = {"min_d": 9.0, "episodes": [[50.0, 90.0, {"p_miss": 1.0}], [140.0, 180.0, {"p_miss": 0.8}]]}
SHELL_VARIANTS = [("shell0", {}), ("shell2", {"p_exc": 0.02, "p_slow": 0.02, "slow_ms": 300.0}), ("shell10", {"p_exc": 0.10, "p_slow": 0.10, "slow_ms": 300.0})]
TRK_PORT, TRACKER_SH = 5611, "/mnt/c/Users/Admin/Documents/phase2_bridge/run_det_trk.sh"
TRACKER_HOOK = None   # tests


def mean(x): return sum(x) / len(x)
def med(x): s = sorted(x); n = len(s); return s[n // 2] if n % 2 else 0.5 * (s[n // 2 - 1] + s[n // 2])
def boot_med(d, n=3000):
    import random; rng = random.Random(0); k = len(d); ms = sorted(med([d[rng.randrange(k)] for _ in range(k)]) for _ in range(n)); return ms[int(0.025 * n)], ms[int(0.975 * n)]


def pdiff(a, b, key="delay_ng_mean"):
    ss = sorted(set(a) & set(b)); d = [a[s][key] - b[s][key] for s in ss if a[s].get(key) is not None and b[s].get(key) is not None]
    if len(d) < 3: return None
    lo, hi = B.boot(d); mlo, mhi = boot_med(d); return dict(n=len(d), mean=mean(d), lo=lo, hi=hi, med=med(d), mlo=mlo, mhi=mhi, frac_neg=sum(1 for v in d if v < 0) / len(d), p=B.signflip_p(d))


def fx(p): return "n/a" if p is None else "mean %+.2f [%+.2f, %+.2f] | median %+.2f [%+.2f, %+.2f] | first better in %.0f%% (n=%d)" % (p["mean"], p["lo"], p["hi"], p["med"], p["mlo"], p["mhi"], 100 * p["frac_neg"], p["n"])


# ------------------------------------------------------------------ arms
def arm_spec(arm, P):
    """-> (policy, env_extra)"""
    c = B.CFG14["va_g"]
    if arm in ("va_g", "act_sb", "v4"): return B.arm_spec(arm, "busy")
    if arm == "fva": return "fva", {"E16_CFG": json.dumps(dict(c, g_min=0.5, g_max=1.5))}
    if arm == "va_g_em": return "va_g", {"E14_CFG": json.dumps(dict(c, emergency=True))}
    if arm == "act_sb_em": return "act_sb", {"E14_CFG": json.dumps(dict(B.CFG14["act_sb"], emergency=True))}
    if arm == "va_g_fe": return "va_g_fe", {"E16_CFG": json.dumps(dict(c, emergency=True))}
    if arm == "fva_fe": return "fva_fe", {"E16_CFG": json.dumps(dict(c, emergency=True, g_min=0.5, g_max=1.5))}
    if arm in ("va_t", "va_s"): return arm, {"E16_CFG": json.dumps(dict(c))}
    if arm in ("fuzzy", "preempt"): return arm, {}
    if arm == "webster_avg": return "webster", {"E14_CFG": json.dumps(dict(g0=P["wavg"]["g0"], g1=P["wavg"]["g1"]))}
    if arm == "webster_tod": return "webster_tod", {"E16_CFG": json.dumps(dict(plan=P["wtod"]))}
    raise KeyError(arm)


def webster_plans(P0):
    phases = {0: ("A0", "A2"), 1: ("A1", "A3")}; by = P0["levels"]["busy"]["by_app"]; tot = sum(by.values()); per = {}
    ts = sorted(float(k) for k in PLAN); ends = ts[1:] + [B.DUR]
    rates = {}
    for t0, t1 in zip(ts, ends):
        w = PLAN[str(int(t0))]; sw = sum(w.values()); per[t0] = {a: tot * w.get(a, 0) / sw for a in ("A0", "A1", "A2", "A3")}
        for a in per[t0]: rates[a] = rates.get(a, 0.0) + per[t0][a] * (t1 - t0) / B.DUR
    avg = B.webster_plan(rates, phases); tod = [[t0, B.webster_plan(per[t0], phases)["g0"], B.webster_plan(per[t0], phases)["g1"]] for t0 in ts]
    return dict(wavg=dict(g0=avg["g0"], g1=avg["g1"]), wtod=tod, rates_avg=rates)


# ------------------------------------------------------------------ stage plumbing
def run_arm(stage, tag, arm, flags, seed, P, label):
    pol, env = arm_spec(arm, P); return B.run_cell("%s_%s" % (stage, tag), pol, env, E.lvl_flags(P["level"]) + flags, seed, label)


def smoke_gate(stage, items, need_keys):
    """items: list of (tag, arm, flags, seed); the first main seed doubles as the smoke run. Fails the stage (SystemExit) when an arm gives no result or lacks the new keys."""
    bad = []
    if REPORT_ONLY: return
    for tag, arm, flags, seed, P in items:
        r = run_arm(stage, tag, arm, flags, seed, P, "smoke %s %s" % (stage, arm))
        if r is None or any(r.get(k) is None for k in need_keys.get(arm, ())) or (r.get("switches_per_h", 1) <= 0): bad.append(arm)
    if bad: raise RuntimeError("smoke gate failed for %s" % bad)


def cells(stage, tags, seeds): return {t: B.load_cell("%s_%s" % (stage, t), seeds) for t in tags}


def table(R, order, extra=()):
    L = ["| arm | runs | delay_ng mean | median | p90 | p95_ng | stuck/run | lock runs | undrained | switches/h |" + "".join(" %s |" % e[0] for e in extra), "|---|---|---|---|---|---|---|---|---|---|" + "---|" * len(extra)]
    for a in order:
        v = [r for s, r in sorted(R[a].items())]
        if v:
            x = sorted(r["delay_ng_mean"] for r in v); L.append("| %s | %d | %.2f | %.2f | %.1f | %.1f | %.2f | %d | %d | %.0f |" % (a, len(v), mean(x), med(x), x[int(0.9 * (len(x) - 1))], mean([r["stopped_p95_ng"] or 0.0 for r in v]), mean([r["stuck_n"] for r in v]), sum(1 for r in v if r["box_jam_s"] > 0), sum(1 for r in v if r["n_left"] > 0), mean([r["switches_per_h"] for r in v])) + "".join(" %s |" % e[1](v) for e in extra))
    return L


def lat_row(v, key="lat_step_ms"):
    xs = [r[key] for r in v if r.get(key)]
    return "n/a" if not xs else "p99 %.2f / max %.1f ms (mean p50 %.2f)" % (mean([x["p99"] for x in xs]), max(x["max"] for x in xs), mean([x["p50"] for x in xs]))


# ------------------------------------------------------------------ stage N
def stage_N(P):
    arms = ["va_g", "fva", "act_sb", "v4", "webster_avg", "webster_tod"]; seeds = list(range(SEEDS["N"], SEEDS["N"] + NSEEDS["N"])); fl = ["--demand-plan", json.dumps(PLAN)]
    smoke_gate("N", [("demand_" + a, a, fl, seeds[0], P) for a in ("fva", "webster_tod", "webster_avg")], {"fva": ("pol_stats",), "webster_tod": ()})
    for s in seeds:
        for a in arms: run_arm("N", "demand_" + a, a, fl, s, P, "N %s" % a)
    R = {a: B.load_cell("N_demand_" + a, seeds) for a in arms}
    L = ["# Stage N - non-stationary demand (level busy, straight-only; mix shifts A0-heavy -> A1/A3-heavy at t=110 s; same total inflow)", "", "Webster plans: average %s, time-of-day %s" % (P["wavg"], P["wtod"]), ""] + table(R, arms, [("g_mean(fva)", lambda v: "%.2f" % mean([r["pol_stats"]["g_mean"] for r in v]) if v and v[0].get("pol_stats") and "g_mean" in v[0]["pol_stats"] else "-")])
    L += ["", "## Pre-declared primary contrasts (delay_ng_mean, paired; Holm over 3; X better when mean < 0 and Holm p < 0.05)", ""]
    tests = [("va_g - webster_avg", "va_g", "webster_avg"), ("va_g - webster_tod", "va_g", "webster_tod"), ("fva - va_g", "fva", "va_g")]; ps = [(n, pdiff(R[a], R[b])) for n, a, b in tests]; ok = [(n, p) for n, p in ps if p]; adj = B.holm([p["p"] for _, p in ok]) if ok else []
    full = all(len(R[a]) == len(seeds) for a in arms)
    for (n, p), ap in zip(ok, adj): L.append("- **%s**: %s, p=%.4f, Holm p=%.4f -> **%s**" % (n, fx(p), p["p"], ap, ("supported" if (p["mean"] < 0 and ap < 0.05) else "not shown") if full else "interim"))
    L += ["", "## Descriptive paired differences", ""] + ["- %s - %s: %s" % (a, b, fx(pdiff(R[a], R[b]))) for a, b in (("va_g", "act_sb"), ("va_g", "v4"), ("fva", "act_sb"), ("fva", "webster_tod"), ("webster_tod", "webster_avg"))]
    return L


# ------------------------------------------------------------------ stage F
def amb_flags(seed): return ["--amb-t", "70", "--amb-jitter", "0", "--amb-dist", "60", "--amb-approach", "A0" if seed % 2 == 0 else "A1"]


def stage_F(P):
    arms = ["va_g_em", "va_g_fe", "fva_fe", "act_sb_em", "fuzzy", "preempt"]; seeds = list(range(SEEDS["F"], SEEDS["F"] + NSEEDS["F"]))
    smoke_gate("F", [("em_" + a, a, amb_flags(seeds[0]), seeds[0], P) for a in arms], {"va_g_fe": ("pol_stats", "lat_step_ms"), "fva_fe": ("pol_stats",)})
    for s in seeds:
        for a in arms: run_arm("F", "em_" + a, a, amb_flags(s), s, P, "F %s" % a)
    R = {a: B.load_cell("F_em_" + a, seeds) for a in arms}
    ex = [("EV crossed", lambda v: "%d/%d" % (sum(1 for r in v if r["amb_crossed"]), len(v))), ("EV stopped s (mean / median / max)", lambda v: "%.2f / %.2f / %.1f" % (mean([r["amb_stopped_s"] for r in v]), med([r["amb_stopped_s"] for r in v]), max(r["amb_stopped_s"] for r in v))),
          ("EV time to cross s", lambda v: "%.1f" % mean([r["amb_time_to_cross_s"] for r in v if r["amb_time_to_cross_s"] is not None] or [float("nan")])), ("false preempt s", lambda v: "%.1f" % mean([r["false_preempt_s"] for r in v]))]
    L = ["# Stage F - emergency vehicle at level busy (ambulance from 60 m at t=70 s, alternating A0 / A1; detection from the API; non-ambulance traffic is what delay_ng measures)", ""] + table(R, arms, ex)
    L += ["", "## Pre-declared primary contrasts (paired by seed)", ""]
    full = all(len(R[a]) == len(seeds) for a in arms)
    for fz in ("va_g_fe", "fva_fe"):
        pd_ = pdiff(R[fz], R["va_g_em"]); pe = pdiff(R[fz], R["va_g_em"], "amb_stopped_s")
        if pd_: L.append("- **%s - va_g_em, normal-traffic delay**: %s, one-sided p=%.4f -> %s" % (fz, fx(pd_), pd_["p"], ("benefit supported" if (pd_["mean"] < 0 and pd_["p"] < 0.025) else "benefit not shown") if full else "interim"))
        if pe: L.append("- **%s - va_g_em, ambulance stopped time**: %s; non-inferiority margin +1.0 s -> %s" % (fz, fx(pe), ("non-inferior" if pe["hi"] <= 1.0 else "NOT shown non-inferior") if full else "interim"))
    L += ["", "(two benefit tests: Bonferroni alpha 0.025 each)", "", "## Descriptive", ""] + ["- %s - va_g_em: delay %s | EV stopped %s" % (a, fx(pdiff(R[a], R["va_g_em"])), fx(pdiff(R[a], R["va_g_em"], "amb_stopped_s"))) for a in ("act_sb_em", "fuzzy", "preempt")]
    return L


# ------------------------------------------------------------------ stage T
def stage_T(P):
    seeds = list(range(SEEDS["T"], SEEDS["T"] + NSEEDS["T"])); fl_f = ["--arr-noise", json.dumps(NOISE)]; faulty = ["va_g", "va_t", "va_s", "act_sb", "v4"]; clean = ["va_g", "va_t", "va_s"]
    smoke_gate("T", [("f_" + a, a, fl_f, seeds[0], P) for a in ("va_t", "va_s")] + [("shell0", "va_g", ["--shell", json.dumps(SHELL_VARIANTS[0][1])], seeds[0], P)], {"va_s": ("pol_stats",), "va_t": ("pol_stats",), "va_g": ("lat_step_ms",)})
    for s in seeds:
        for a in faulty: run_arm("T", "f_" + a, a, fl_f, s, P, "T faulty %s" % a)
        for a in clean: run_arm("T", "c_" + a, a, [], s, P, "T clean %s" % a)
        for n, cfg in SHELL_VARIANTS: run_arm("T", n, "va_g", ["--shell", json.dumps(cfg)], s, P, "T %s" % n)
    F = {a: B.load_cell("T_f_" + a, seeds) for a in faulty}; C = {a: B.load_cell("T_c_" + a, seeds) for a in clean}; S = {n: B.load_cell("T_" + n, seeds) for n, _ in SHELL_VARIANTS}
    tr = lambda v: "trust %.2f / fallback %.2f" % (mean([r["pol_stats"]["trust_mean"] for r in v]), mean([r["pol_stats"]["fallback_share"] for r in v])) if v and v[0].get("pol_stats") and "trust_mean" in v[0]["pol_stats"] else "-"
    L = ["# Stage T - trust supervisor, safety shell, decision latency (level busy)", "", "## T1 advance-detector blackouts (vehicles farther than 9 m: 100%% miss at 50-90 s, 80%% at 140-180 s; the stop-bar zone and the queue detector stay intact)", ""] + table(F, faulty, [("trust", tr), ("decision latency", lambda v: lat_row(v))])
    L += ["", "Pre-declared primary contrasts (delay_ng_mean, paired; Holm over 2): ", ""]
    full = all(len(F[a]) == len(seeds) for a in faulty); ps = [("va_s - va_g (blackouts)", pdiff(F["va_s"], F["va_g"])), ("va_s - va_t (blackouts)", pdiff(F["va_s"], F["va_t"]))]; ok = [(n, p) for n, p in ps if p]; adj = B.holm([p["p"] for _, p in ok]) if ok else []
    for (n, p), ap in zip(ok, adj): L.append("- **%s**: %s, p=%.4f, Holm p=%.4f -> **%s**" % (n, fx(p), p["p"], ap, ("supported" if (p["mean"] < 0 and ap < 0.05) else "not shown") if full else "interim"))
    L += ["", "Descriptive: " + "; ".join("%s - %s: %s" % (a, b, fx(pdiff(F[a], F[b]))) for a, b in (("va_t", "va_g"), ("va_s", "act_sb"), ("va_s", "v4"), ("va_g", "act_sb"))), "", "## T2 healthy sensors (cost of the supervisor)", ""] + table(C, clean, [("trust", tr)])
    L += ["", "- va_s - va_g: %s" % fx(pdiff(C["va_s"], C["va_g"])), "- va_t - va_g: %s" % fx(pdiff(C["va_t"], C["va_g"])), "", "## T3 safety shell around va_g (faults injected into the controller: exception / 300 ms stall; deadline 150 ms)", "",
          "| variant | runs | delay_ng mean | vs clean va_g (paired mean [CI]) | failovers/run | exceptions | deadline misses | violations (phase jump / short yellow / short green) | policy ms p99 / max |", "|---|---|---|---|---|---|---|---|---|"]
    for n, _ in SHELL_VARIANTS:
        v = [r for s, r in sorted(S[n].items())]
        if v:
            sh = [r["pol_stats"]["shell"] for r in v if r.get("pol_stats") and "shell" in r["pol_stats"]]; p = pdiff(S[n], C["va_g"])
            L.append("| %s | %d | %.2f | %s | %.1f | %d | %d | %d / %d / %d | %s |" % (n, len(v), mean([r["delay_ng_mean"] for r in v]), "n/a" if p is None else "%+.2f [%+.2f, %+.2f]" % (p["mean"], p["lo"], p["hi"]), mean([x["failovers"] for x in sh]) if sh else 0, sum(x["exceptions"] for x in sh), sum(x["deadline_misses"] for x in sh),
                                                                                  sum(x["violations"]["phase_jump"] for x in sh), sum(x["violations"]["short_yellow"] for x in sh), sum(x["violations"]["short_green"] for x in sh), "p99 %.2f / max %.1f" % (mean([x["policy_ms"]["p99"] for x in sh]), max(x["policy_ms"]["max"] for x in sh)) if sh else "-"))
    L += ["", "## T4 wall-clock cost per call inside the simulator (all runs of this stage; python on this laptop, not an embedded target)", "", "| call | p99 / max |", "|---|---|", "| policy.step | %s |" % lat_row([r for a in faulty for r in F[a].values()]), "| read_obs (API) | %s |" % lat_row([r for a in faulty for r in F[a].values()], "lat_obs_ms")]
    return L


# ------------------------------------------------------------------ stage D
def tracker_up():
    try: socket.create_connection(("127.0.0.1", TRK_PORT), 2).close(); return True
    except OSError: return False


def start_tracker():
    if TRACKER_HOOK: return TRACKER_HOOK("start")
    if tracker_up(): return True
    subprocess.Popen(["wsl", "bash", TRACKER_SH], creationflags=0x08000000 if os.name == "nt" else 0)
    for _ in range(100):
        time.sleep(3)
        if tracker_up(): time.sleep(5); return True
    return False


def stop_tracker():
    if TRACKER_HOOK: return TRACKER_HOOK("stop")
    subprocess.run(["wsl", "pkill", "-f", "det_server_trk"], capture_output=True)


def stage_D(P0, P):
    seeds = list(range(SEEDS["D"], SEEDS["D"] + NSEEDS["D"])); cellsD = [(lv, w) for lv in ("light", "busy") for w in ("ClearNoon", "Fog")]
    if not REPORT_ONLY and not start_tracker(): raise RuntimeError("tracker server on port %d did not start (run_det_trk.sh in WSL)" % TRK_PORT)
    env_q = {"E12_QCFG": json.dumps({"variant": "m3_l5_t1_w3.5"})}
    try:
        for s in seeds:
            for lv, w in cellsD:
                Pl = dict(P, level=P0["levels"][lv]); pol, env = arm_spec("va_g", P); env = dict(env, **env_q)
                B.run_cell("D_va_g_%s_%s" % (lv, w), pol, env, E.lvl_flags(Pl["level"]) + ["--track-port", str(TRK_PORT), "--track-queue", "--q-dev", "--track-hz", "5", "--weather", w], s, "D %s %s" % (lv, w))
    finally:
        if not REPORT_ONLY: stop_tracker()
    L = ["# Stage D - ByteTrack queue estimate (read-only, controller uses the API), straight-only, va_g", "", "Per cell: mean of every numeric perception key the runner wrote (q_dev / attribution / tracker counters), the decision-time breakdown, and the delay of the API-driven controller as the reference.", ""]
    for lv, w in cellsD:
        c = B.load_cell("D_va_g_%s_%s" % (lv, w), seeds); v = [r for s, r in sorted(c.items())]
        if not v: continue
        L.append("## %s / %s (n=%d)" % (lv, w, len(v))); L.append("- delay_ng mean %.2f, lock runs %d, wall mean %.0f s" % (mean([r["delay_ng_mean"] for r in v]), sum(1 for r in v if r["box_jam_s"] > 0), mean([r["wall_s"] for r in v])))
        L.append("- latency of the tracker call (ms): %s; decision: %s; read_obs: %s" % (lat_row(v, "lat_trk_ms"), lat_row(v), lat_row(v, "lat_obs_ms")))
        pat = ("q_", "qe_", "qattr", "cnt_", "trk", "track", "det_", "id_", "fp_", "fn_", "tp_", "recall", "mae", "bias", "corr")
        for k in sorted({k for r in v for k in r if any(k.startswith(p_) or p_ in k for p_ in pat) and k not in ("q_total_mean", "q_ema60_mean", "track_age_s", "lat_trk_ms")}):
            xs = [r[k] for r in v if isinstance(r.get(k), (int, float)) and not isinstance(r.get(k), bool)]
            if xs and len(xs) == len(v): L.append("- %s: mean %.3f (min %.3f, max %.3f)" % (k, mean(xs), min(xs), max(xs)))
            elif any(r.get(k) is not None for r in v): L.append("- %s: %s" % (k, json.dumps(next(r[k] for r in v if r.get(k) is not None))[:200]))
        L.append("")
    return L


# ------------------------------------------------------------------ chain
STAGES = ["N", "F", "T", "D"]


def status_load():
    f = os.path.join(B.PDIR, "stage_status.json"); return json.load(open(f)) if os.path.exists(f) else {}


def status_save(st): json.dump(st, open(os.path.join(B.PDIR, "stage_status.json"), "w"), indent=1)


def freeze(P0, plans):
    P = dict(name="protocol_e16", frozen_at_local=datetime.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %z"), runner=B.RUNNER, runner_sha256=B.sha(B.RUNNER), e14b_protocol_sha256=B.sha("protocol_e14b.json"), level=P0["levels"]["busy"], seeds=SEEDS, n_seeds=NSEEDS,
             demand_plan=PLAN, webster=plans, noise=NOISE, shell_variants=dict(SHELL_VARIANTS), configs=P0["configs"], timing=P0["timing"],
             decisions=dict(N="Holm over 3: va_g-webster_avg, va_g-webster_tod, fva-va_g (delay_ng_mean, one-sided sign-flip, <0 and Holm p<0.05)", F="va_g_fe / fva_fe vs va_g_em: benefit on normal-traffic delay (one-sided p<0.025 each) AND ambulance stopped time non-inferior (upper 95% bound <= +1.0 s)",
                            T="Holm over 2: va_s-va_g and va_s-va_t under blackouts (delay_ng_mean); healthy-sensor cost, shell and latency are descriptive", D="descriptive"),
             limits=P0["limits"] + ["fuzzy components (fva passage factor, fuzzy just-in-time preemption, fuzzy trust) use fixed a-priori membership functions, not tuned", "injected faults and blackouts are idealised; shell faults are injected into the controller call, not real failures", "latency numbers are python on this laptop (not an embedded target)", "stage D only reads the tracker estimate (q-dev); the controller still uses API vehicle lists"])
    json.dump(P, open("protocol_e16.json", "w"), indent=1); open("protocol_e16.sha256", "w").write(B.sha("protocol_e16.json")); return P


def load_protocol():
    if B.sha("protocol_e16.json") != open("protocol_e16.sha256").read().split()[0]: sys.exit("ABORT: protocol_e16.json differs from its frozen sha256")
    return json.load(open("protocol_e16.json"))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--stages", default="N,F,T,D"); ap.add_argument("--report-only", action="store_true"); a = ap.parse_args()
    os.makedirs(B.PDIR, exist_ok=True)
    if not os.path.exists("protocol_e14b.json"): sys.exit("ABORT: protocol_e14b.json missing")
    P0 = E.load_protocol(); plans = webster_plans(P0)
    Pr = load_protocol() if os.path.exists("protocol_e16.json") else freeze(P0, plans)
    P = dict(level=Pr["level"], wavg=Pr["webster"]["wavg"], wtod=Pr["webster"]["wtod"]); B.CFG14.update(E.CFG)
    st = status_load(); want = [x for x in a.stages.split(",") if x in STAGES]
    global REPORT_ONLY
    if a.report_only:
        REPORT_ONLY = True; B.run_cell = lambda *x, **k: None
    else:
        if not os.path.exists(B.RUNNER): sys.exit("ABORT: missing " + B.RUNNER)
        h = subprocess.run([B.PY, B.RUNNER, "--help"], capture_output=True, text=True)
        if h.returncode != 0 or "--demand-plan" not in h.stdout or "--shell" not in h.stdout: sys.exit("ABORT: %s does not start or lacks --demand-plan/--shell" % B.RUNNER)
        B.single_instance()
    B.STATE.update(t0=time.time(), ran=0, done=0, total=sum(NSEEDS[x] * {"N": 6, "F": 6, "T": 11, "D": 4}[x] for x in want))
    for attempt in (1, 2):
        for s in want:
            if st.get(s, {}).get("state") == "done" and not a.report_only: continue
            fn = {"N": lambda: stage_N(P), "F": lambda: stage_F(P), "T": lambda: stage_T(P), "D": lambda: stage_D(P0, P)}[s]
            try:
                lines = fn(); open("REPORT_E16_%s.md" % s, "w", encoding="utf-8", newline="\n").write("\n".join(lines) + "\n")
                if not a.report_only: st[s] = dict(state="done", at=time.strftime("%Y-%m-%d %H:%M:%S"))
            except SystemExit as e:
                if a.report_only: continue
                st[s] = dict(state="failed", why=str(e)[:300], at=time.strftime("%Y-%m-%d %H:%M:%S")); B.STATE["fails"] = 0
                try: os.remove(os.path.join(B.PDIR, "ABORTED.txt"))
                except OSError: pass
                if not B.FAKE: B.start_carla()
            except Exception as e:
                if a.report_only: print("report of stage %s not possible yet: %s" % (s, e)); continue
                st[s] = dict(state="failed", why=("%s: %s" % (type(e).__name__, e))[:300], trace=traceback.format_exc()[-600:], at=time.strftime("%Y-%m-%d %H:%M:%S"))
            if not a.report_only: status_save(st); print("stage %s -> %s" % (s, st[s]["state"]), flush=True)
        if a.report_only or all(st.get(x, {}).get("state") == "done" for x in want): break
    out = ["# E16 summary (stages N, F, T, D)", "", "Stage status: %s" % json.dumps({s: st.get(s, {}).get("state", "not run") + (" - " + st[s]["why"] if st.get(s, {}).get("state") == "failed" else "") for s in STAGES}), ""]
    for s in STAGES:
        f = "REPORT_E16_%s.md" % s
        if os.path.exists(f): out += [open(f, encoding="utf-8").read(), ""]
    open("REPORT_E16.md", "w", encoding="utf-8", newline="\n").write("\n".join(out) + "\n"); print("report written: REPORT_E16.md", flush=True)
    if not a.report_only: open(os.path.join(B.PDIR, "done.txt"), "w").write("done"); print("E16 DONE", flush=True)


if __name__ == "__main__":
    main()
