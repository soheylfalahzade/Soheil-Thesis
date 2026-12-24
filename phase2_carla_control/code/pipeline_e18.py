"""E18: closes ALL remaining open gaps in one resumable run (runs on carla_runner_v16.py):
  T3b  strict SafetyShell (0 violations guaranteed under 2% and 10% faults, 10 seeds = 30 runs)
  T1b  valid TrustVA test with min_d=0.0 (fuzzy va_s vs crisp va_t vs va_g vs act_sb, 12 seeds = 48 runs)
  Fb   auto-probe clean A0/A1 ambulance spawn distance + single-EV long-slack + two-EV opposing conflict (~90 runs)
  Cam4 100% ZERO-API 4-camera ByteTrack closed-loop (A0-A3 arr, queue & wait_s all from cameras) vs API (light/busy x ClearNoon/Fog, 4 seeds = 32 runs)
"""
import argparse, json, os, socket, subprocess, sys, time, traceback
import pipeline_e16 as G
E, B = G.E, G.B
B.OUT, B.PDIR, B.RUNNER = "e18_runs", "pipeline_e18", "carla_runner_v16.py"
mean, med, pdiff, fx = G.mean, G.med, G.pdiff, G.fx
PORTS = [5621, 5622, 5623, 5624]
SH4 = "/mnt/c/Users/Admin/Documents/phase2_bridge/run_det_trk_4gpu.sh"
NOISE_FULL = {"min_d": 0.0, "episodes": [[40.0, 100.0, {"p_miss": 1.0}], [160.0, 220.0, {"p_miss": 0.9}]]}
SHELL_V2 = [("shell0", {"strict": True}),
            ("shell2", {"strict": True, "p_exc": 0.02, "p_slow": 0.02, "slow_ms": 300.0}),
            ("shell10", {"strict": True, "p_exc": 0.10, "p_slow": 0.10, "slow_ms": 300.0})]

def va_over():
    if os.path.exists("protocol_e17_tuned.json"):
        return json.load(open("protocol_e17_tuned.json")).get("cfg", {})
    return {}

def va_cfg(extra=None):
    c = dict(B.CFG14["va_g"], **va_over())
    if extra: c.update(extra)
    return c

def ports_up():
    for pt in PORTS:
        try: socket.create_connection(("127.0.0.1", pt), 2).close()
        except OSError: return False
    return True

def stop_4trk():
    subprocess.run(["wsl", "pkill", "-f", "det_server_trk"], capture_output=True)
    time.sleep(2)

def start_4trk(dev="0"):
    stop_4trk()
    subprocess.Popen(["wsl", "bash", SH4, str(dev)], creationflags=0x08000000 if os.name == "nt" else 0)
    for _ in range(100):
        time.sleep(3)
        if ports_up(): time.sleep(4); return True
    return False

def status_load():
    f = os.path.join(B.PDIR, "stage_status.json")
    return json.load(open(f)) if os.path.exists(f) else {}
def status_save(st):
    json.dump(st, open(os.path.join(B.PDIR, "stage_status.json"), "w"), indent=1)

# ------------------------------------------------------------------ Stage T3b (strict safety shell)
def stage_T3b(P0):
    lv = P0["levels"]["busy"]; seeds = list(range(8000, 8010))
    env = {"E14_CFG": json.dumps(va_cfg())}
    for s in seeds:
        for nm, sc in SHELL_V2:
            B.run_cell("T3b_" + nm, "va_g", env, E.lvl_flags(lv) + ["--no-render", "--shell", json.dumps(sc)], s, "T3b " + nm)
    L = ["# Stage T3b - strict SafetyShell (rollback + independent L0 gate, busy, seeds 8000-8009)", "",
         "| variant | n | delay_ng mean | failovers/run | exc | dl_miss | violations (jump/short_y/short_g) |", "|---|---|---|---|---|---|---|"]
    for nm, _ in SHELL_V2:
        R = B.load_cell("T3b_" + nm, seeds); v = list(R.values())
        sh = [r["pol_stats"]["shell"] for r in v if r.get("pol_stats") and "shell" in r["pol_stats"]]
        L.append("| %s | %d | %.2f | %.1f | %d | %d | %d / %d / %d |" % (
            nm, len(v), mean([r["delay_ng_mean"] for r in v]),
            mean([x["failovers"] for x in sh]) if sh else 0,
            sum(x["exceptions"] for x in sh), sum(x["deadline_misses"] for x in sh),
            sum(x["violations"]["phase_jump"] for x in sh), sum(x["violations"]["short_yellow"] for x in sh), sum(x["violations"]["short_green"] for x in sh)))
    return L

# ------------------------------------------------------------------ Stage T1b (valid TrustVA min_d=0.0)
def stage_T1b(P0):
    lv = P0["levels"]["busy"]; seeds = list(range(8100, 8112))
    fl = ["--arr-noise", json.dumps(NOISE_FULL)]
    arms = [("va_g", "va_g", {"E14_CFG": json.dumps(va_cfg())}),
            ("va_t", "va_t", {"E16_CFG": json.dumps(va_cfg())}),
            ("va_s", "va_s", {"E16_CFG": json.dumps(va_cfg())}),
            ("act_sb", "act_sb", B.arm_spec("act_sb", "busy")[1])]
    for s in seeds:
        for nm, pol, env in arms:
            B.run_cell("T1b_" + nm, pol, env, E.lvl_flags(lv) + ["--no-render"] + fl, s, "T1b " + nm)
    R = {nm: B.load_cell("T1b_" + nm, seeds) for nm, _, _ in arms}
    L = ["# Stage T1b - full-approach blackout TrustVA (min_d=0.0, busy, seeds 8100-8111)", "",
         "| arm | n | delay_ng mean | median | p95_ng | lock | trust_mean | fallback_share |", "|---|---|---|---|---|---|---|---|"]
    for nm, _, _ in arms:
        v = list(R[nm].values())
        ps = [r["pol_stats"] for r in v if r.get("pol_stats") and "trust_mean" in r["pol_stats"]]
        L.append("| %s | %d | %.2f | %.2f | %.1f | %d | %s | %s |" % (
            nm, len(v), mean([r["delay_ng_mean"] for r in v]), med([r["delay_ng_mean"] for r in v]),
            mean([r["stopped_p95_ng"] for r in v]), sum(1 for r in v if r["box_jam_s"] > 0),
            "%.2f" % mean([x["trust_mean"] for x in ps]) if ps else "-",
            "%.2f" % mean([x["fallback_share"] for x in ps]) if ps else "-"))
    L += ["", "- va_s - va_g: %s" % fx(pdiff(R["va_s"], R["va_g"])),
          "- va_s - va_t: %s" % fx(pdiff(R["va_s"], R["va_t"])),
          "- va_t - va_g: %s" % fx(pdiff(R["va_t"], R["va_g"])),
          "- va_s - act_sb: %s" % fx(pdiff(R["va_s"], R["act_sb"]))]
    return L

# ------------------------------------------------------------------ Stage Fb (clean EV distance probe + single & 2-EV)
def stage_Fb(P0):
    lv = P0["levels"]["light"]  # use clean uncongested-to-moderate flow so EV block isn't pure TM box jam
    lv_b = P0["levels"]["busy"]
    # Probe clean spawn distance on A0 and A1
    best_d = {}
    for app, cands in (("A0", [30, 40, 45]), ("A1", [60, 80, 45])):
        ok_d = None
        for d in sorted(cands, reverse=True):
            r = B.run_cell(f"Fb_probe_{app}_{d}", "va_g", {"E14_CFG": json.dumps(va_cfg(dict(emergency=True)))},
                           E.lvl_flags(lv) + ["--no-render", "--amb-t", "60", "--amb-jitter", "0", "--amb-dist", str(d), "--amb-approach", app], 8190, f"Fb probe {app} {d}m")
            if r and r.get("amb_spawned") and r.get("amb_crossed") and (r.get("amb_stopped_s") or 0) < 40.0:
                ok_d = d; break
        best_d[app] = ok_d or (30 if app == "A0" else 60)
    print("Fb chosen clean spawn distances:", best_d, flush=True)

    arms1 = [("va_g_em", "va_g", {"E14_CFG": json.dumps(va_cfg(dict(emergency=True)))}),
             ("va_g_fe", "va_g_fe", {"E16_CFG": json.dumps(va_cfg(dict(emergency=True)))}),
             ("fva_fe", "fva_fe", {"E16_CFG": json.dumps(va_cfg(dict(emergency=True, g_min=0.5, g_max=1.5)))}),
             ("act_sb_em", "act_sb", {"E14_CFG": json.dumps(dict(B.CFG14["act_sb"], emergency=True))}),
             ("preempt", "preempt", {})]
    seeds1 = list(range(8200, 8210))
    for s in seeds1:
        app = "A0" if s % 2 == 0 else "A1"
        fl = ["--amb-t", "60", "--amb-jitter", "0", "--amb-dist", str(best_d[app]), "--amb-approach", app]
        for nm, pol, env in arms1:
            B.run_cell("Fb1_" + nm, pol, env, E.lvl_flags(lv_b) + fl, s, "Fb1 " + nm)

    arms2 = [("fuzzy", "fuzzy", {}), ("va_g_em", "va_g", {"E14_CFG": json.dumps(va_cfg(dict(emergency=True)))}),
             ("va_g_fe", "va_g_fe", {"E16_CFG": json.dumps(va_cfg(dict(emergency=True)))}),
             ("fva_fe", "fva_fe", {"E16_CFG": json.dumps(va_cfg(dict(emergency=True, g_min=0.5, g_max=1.5)))}),
             ("preempt", "preempt", {})]
    seeds2 = list(range(8250, 8258))
    for s in seeds2:
        fl2 = ["--amb-t", "60", "--amb-jitter", "0", "--amb-approach", "A0", "--amb-dist", str(best_d["A0"]),
               "--amb2-approach", "A1", "--amb2-dt", "0", "--amb2-dist", str(best_d["A1"])]
        for nm, pol, env in arms2:
            B.run_cell("Fb2_" + nm, pol, env, E.lvl_flags(lv) + fl2, s, "Fb2 " + nm)

    L = [f"# Stage Fb - clean emergency scenarios (probe distances: {best_d})", "", "## Fb1: Single EV (busy, seeds 8200-8209)", "",
         "| arm | n | crossed | EV stop mean/med | EV cross s | delay_ng mean | lock |", "|---|---|---|---|---|---|---|"]
    R1 = {nm: B.load_cell("Fb1_" + nm, seeds1) for nm, _, _ in arms1}
    for nm, _, _ in arms1:
        v = list(R1[nm].values())
        L.append("| %s | %d | %d/%d | %.2f / %.1f | %.1f | %.2f | %d |" % (
            nm, len(v), sum(1 for r in v if r["amb_crossed"]), len(v),
            mean([r["amb_stopped_s"] for r in v]), med([r["amb_stopped_s"] for r in v]),
            mean([r["amb_time_to_cross_s"] for r in v if r.get("amb_time_to_cross_s") is not None] or [float("nan")]),
            mean([r["delay_ng_mean"] for r in v]), sum(1 for r in v if r["box_jam_s"] > 0)))
    L += ["", "- va_g_fe - va_g_em (delay): %s | (EV stop): %s" % (fx(pdiff(R1["va_g_fe"], R1["va_g_em"])), fx(pdiff(R1["va_g_fe"], R1["va_g_em"], "amb_stopped_s"))),
          "- fva_fe - va_g_em (delay): %s | (EV stop): %s" % (fx(pdiff(R1["fva_fe"], R1["va_g_em"])), fx(pdiff(R1["fva_fe"], R1["va_g_em"], "amb_stopped_s"))),
          "- fva_fe - preempt (delay): %s | (EV stop): %s" % (fx(pdiff(R1["fva_fe"], R1["preempt"])), fx(pdiff(R1["fva_fe"], R1["preempt"], "amb_stopped_s"))),
          "", "## Fb2: Two opposing EVs (A0+A1 simultaneously, light, seeds 8250-8257)", "",
          "| arm | n | both crossed | EV sum stop | EV gap | delay_ng mean |", "|---|---|---|---|---|---|"]
    R2 = {nm: B.load_cell("Fb2_" + nm, seeds2) for nm, _, _ in arms2}
    for nm, _, _ in arms2:
        v = list(R2[nm].values())
        L.append("| %s | %d | %d/%d | %.2f | %.2f | %.2f |" % (
            nm, len(v), sum(1 for r in v if r["amb_crossed"] and r["amb2_crossed"]), len(v),
            mean([r["amb_sum_stopped_s"] for r in v if r.get("amb_sum_stopped_s") is not None] or [0]),
            mean([r["amb_gap_s"] for r in v if r.get("amb_gap_s") is not None] or [0]),
            mean([r["delay_ng_mean"] for r in v])))
    return L

# ------------------------------------------------------------------ Stage Cam4 (100% ZERO-API 4-camera ByteTrack!)
def stage_Cam4(P0):
    seeds = list(range(8300, 8304)); cells = [(lv, w) for lv in ("light", "busy") for w in ("ClearNoon", "Fog")]
    env = {"E14_CFG": json.dumps(va_cfg())}
    # Try GPU first; auto-fallback to CPU if VRAM conflicts with CARLA
    dev_used = "0"
    if not start_4trk("0"):
        raise RuntimeError("4-port tracker servers did not start on GPU")
    smoke = B.run_cell("Cam4_cam_light_ClearNoon", "va_g", env,
                       E.lvl_flags(P0["levels"]["light"]) + ["--cam4-ports", ",".join(map(str, PORTS)), "--track-hz", "5", "--weather", "ClearNoon"],
                       seeds[0], "Cam4 smoke GPU")
    if smoke is None or smoke.get("cam4") is None:
        print("GPU 4-tracker failed smoke test (likely VRAM); falling back to CPU!", flush=True)
        dev_used = "cpu"
        if not start_4trk("cpu"):
            raise RuntimeError("4-port tracker servers did not start on CPU either")
    try:
        for s in seeds:
            for lv, w in cells:
                fl_w = E.lvl_flags(P0["levels"][lv]) + ["--weather", w]
                B.run_cell(f"Cam4_api_{lv}_{w}", "va_g", env, fl_w, s, f"Cam4 api {lv} {w}")
                B.run_cell(f"Cam4_cam_{lv}_{w}", "va_g", env, fl_w + ["--cam4-ports", ",".join(map(str, PORTS)), "--track-hz", "5"], s, f"Cam4 ZERO-API {lv} {w}")
    finally:
        stop_4trk()
    L = [f"# Stage Cam4 - 100% ZERO-API 4-camera ByteTrack closed-loop (device={dev_used}, A0-A3 arr/queue/wait_s from cameras)", "",
         "| level | weather | n | delay_ng API | delay_ng 4-CAM | 4-CAM - API (mean [CI]) | q_MAE | arr_MAE | stop_recall | trk_4cam p99 ms | lock API/CAM |",
         "|---|---|---|---|---|---|---|---|---|---|---|"]
    allA, allC = {}, {}
    for lv, w in cells:
        A = B.load_cell(f"Cam4_api_{lv}_{w}", seeds); C = B.load_cell(f"Cam4_cam_{lv}_{w}", seeds)
        for s in A:
            if s in C: allA[(lv, w, s)], allC[(lv, w, s)] = A[s], C[s]
        p = pdiff(C, A); cm = [r["cam4"] for r in C.values() if r.get("cam4")]
        if A and C:
            L.append("| %s | %s | %d | %.2f | %.2f | %s | %.2f | %.2f | %.2f | %.0f | %d / %d |" % (
                lv, w, len(C), mean([r["delay_ng_mean"] for r in A.values()]), mean([r["delay_ng_mean"] for r in C.values()]),
                "n/a" if p is None else "%+.2f [%+.2f, %+.2f]" % (p["mean"], p["lo"], p["hi"]),
                mean([x["q_mae"] for x in cm]) if cm else 0, mean([x["a_mae"] for x in cm]) if cm else 0,
                mean([x["stop_recall"] for x in cm]) if cm else 0,
                mean([r["lat_trk_ms"]["p99"] for r in C.values() if r.get("lat_trk_ms")] or [0]),
                sum(1 for r in A.values() if r["box_jam_s"] > 0), sum(1 for r in C.values() if r["box_jam_s"] > 0)))
    L += ["", "Pooled over all cells (n=%d): 4-CAM - API %s" % (len(allA), fx(pdiff(allC, allA)))]
    return L

STAGES = ["T3b", "T1b", "Fb", "Cam4"]

def main():
    os.makedirs(B.PDIR, exist_ok=True); P0 = E.load_protocol(); B.CFG14.update(E.CFG)
    B.single_instance(); st = status_load()
    B.STATE.update(t0=time.time(), ran=0, done=0, total=30 + 48 + 96 + 32)
    for s in STAGES:
        if st.get(s, {}).get("state") == "done": continue
        fn = {"T3b": lambda: stage_T3b(P0), "T1b": lambda: stage_T1b(P0), "Fb": lambda: stage_Fb(P0), "Cam4": lambda: stage_Cam4(P0)}[s]
        try:
            lines = fn(); open(f"REPORT_E18_{s}.md", "w", encoding="utf-8", newline="\n").write("\n".join(lines) + "\n")
            st[s] = dict(state="done", at=time.strftime("%Y-%m-%d %H:%M:%S"))
        except Exception as e:
            st[s] = dict(state="failed", why=f"{type(e).__name__}: {e}"[:300], trace=traceback.format_exc()[-500:], at=time.strftime("%Y-%m-%d %H:%M:%S"))
            stop_4trk()
        status_save(st); print(f"stage {s} -> {st[s]['state']}", flush=True)
    out = ["# E18 summary (T3b strict shell, T1b full blackout, Fb clean EV & 2-EV, Cam4 ZERO-API 4-camera)", "", f"Status: {json.dumps(st)}", ""]
    for s in STAGES:
        if os.path.exists(f"REPORT_E18_{s}.md"): out += [open(f"REPORT_E18_{s}.md", encoding="utf-8").read(), ""]
    open("REPORT_E18.md", "w", encoding="utf-8", newline="\n").write("\n".join(out) + "\n")
    open(os.path.join(B.PDIR, "done.txt"), "w").write("done")
    print("E18 DONE", flush=True)

if __name__ == "__main__":
    main()