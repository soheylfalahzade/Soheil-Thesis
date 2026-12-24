"""Post-E17 sensitivity sweep: va_g gap-out passage time in {2, 3, 4, 5} s on light and busy (12 fresh seeds = 96 runs)."""
import json, os, sys, time
import pipeline_e16 as G
E, B = G.E, G.B
B.OUT, B.PDIR, B.RUNNER = "e17_gap_runs", "pipeline_e17_gap", "carla_runner_v15.py"
GAPS = [2.0, 3.0, 4.0, 5.0]
SEEDS = list(range(7800, 7812))

def main():
    os.makedirs(B.PDIR, exist_ok=True)
    P0 = E.load_protocol()
    B.CFG14.update(E.CFG)
    tuned = json.load(open("protocol_e17_tuned.json")) if os.path.exists("protocol_e17_tuned.json") else {"chosen": "base", "cfg": {}}
    base_over = {k: v for k, v in tuned.get("cfg", {}).items() if k != "passage"}
    B.single_instance()
    B.STATE.update(t0=time.time(), ran=0, done=0, total=len(SEEDS) * 2 * len(GAPS))
    for s in SEEDS:
        for lv in ("light", "busy"):
            for g in GAPS:
                env = {"E14_CFG": json.dumps(dict(B.CFG14["va_g"], **base_over, passage=g))}
                B.run_cell(f"gap_{lv}_{int(g)}", "va_g", env, E.lvl_flags(P0["levels"][lv]), s, f"gap {lv} {g:.0f}s")
    L = [f"# E17 Gap-Out Sensitivity (va_g, base={tuned.get('chosen')}, {base_over}, seeds {SEEDS[0]}-{SEEDS[-1]})", ""]
    for lv in ("light", "busy"):
        R = {g: B.load_cell(f"gap_{lv}_{int(g)}", SEEDS) for g in GAPS}
        L += [f"## Level {lv}", "", "| passage (s) | n | delay_ng mean | median | p95_ng | lock runs | switches/h | vs 3s (mean [95% CI]) |", "|---|---|---|---|---|---|---|---|"]
        for g in GAPS:
            rs = list(R[g].values())
            if not rs: continue
            pd = None if g == 3.0 else G.pdiff(R[g], R[3.0])
            cmp_s = "ref" if g == 3.0 else (G.fx(pd) if pd else "n/a")
            L.append("| %.1f | %d | %.2f | %.2f | %.1f | %d | %.0f | %s |" % (
                g, len(rs), G.mean([r["delay_ng_mean"] for r in rs]), G.med([r["delay_ng_mean"] for r in rs]),
                G.mean([r["stopped_p95_ng"] for r in rs]), sum(1 for r in rs if r["box_jam_s"] > 0),
                G.mean([r["switches_per_h"] for r in rs]), cmp_s))
        L.append("")
    open("REPORT_E17_GAP.md", "w", encoding="utf-8", newline="\n").write("\n".join(L) + "\n")
    open(os.path.join(B.PDIR, "done.txt"), "w").write("done")
    print("E17 GAP DONE", flush=True)

if __name__ == "__main__":
    main()