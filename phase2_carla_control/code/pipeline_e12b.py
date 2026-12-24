"""E12b (unattended, resumable; carla_venv python from phase2_bridge): one targeted fix attempt for the tracker-based queue estimate of approach A0, after E12 found a positive bias (+0.6 to +1.3 vehicles),
no correlation with the API queue at moderate load (r 0.06) and a harmful effect when fed to the controller (J +3.2 at mod/ClearNoon).
Fix under test: lateral tolerance of the approach region (E12 used 7 m, which reaches the opposite-direction lane) as a variant dimension (7 / 3.5 / 2.5 m), plus attribution of every counted track
against the API queue (tp / dup / fp_slow / fp_other_app / fp_outside / fp_unmatched / fn) so that the remaining error is explained, not guessed.
Phase 1 (development, ClearNoon, seeds 3800-3809, levels mod and heavy; estimates recorded, NOT fed): choose the variant with the smallest pooled MAE (tie: smaller |bias|).
Gate (fixed in advance): the chosen variant must reach pooled MAE <= 0.5, |bias| <= 0.25 and Pearson r >= 0.7 against the API queue. Gate failed -> stop here (report only).
Phase 2 (only if the gate passes): fresh seeds 3900-3929, cells mod/ClearNoon, heavy/ClearNoon, mod/Fog, arms api and trkq (chosen variant fed to the controller); no-harm criterion: upper 95% bound of paired J (trkq - api) at mod/ClearNoon <= +0.5."""
import json, os, subprocess, sys, time

import pipeline_e11e12 as E

HERE = os.path.dirname(os.path.abspath(__file__)); os.chdir(HERE)
E.RUNNER = "carla_runner_v9.py"
RUNNER = E.RUNNER
DEV_SEEDS, TEST_SEEDS = list(range(3800, 3810)), list(range(3900, 3930))
D_DEV, D_MAIN = "e12b_runs/dev", "e12b_runs/main"
CELLS = E.E12_CELLS
GATE = dict(mae=0.5, abs_bias=0.25, r=0.7)
BASELINE_VARIANT = "m5_l10_t1_w7"            # the E12 configuration (lateral tolerance 7 m)
STATE = {"n": 0, "fails": 0, "done": 0}
TOTAL = len(DEV_SEEDS) * 2 + len(TEST_SEEDS) * len(CELLS) * 2


def variants():
    from queue_est2 import variants_grid, vname4
    return [vname4(v) for v in variants_grid()]


def design():
    return E.write_protocol("protocol_e12b_design", dict(
        label="E12b: tracker-based queue estimate of A0, lateral-tolerance fix and attribution; CARLA Town05 idx14", runner=RUNNER, controller=E.REF, variants=variants(),
        development="seeds 3800-3809, levels mod and heavy, ClearNoon, --q-dev (recorded, not fed); selection: smallest pooled MAE vs the API queue, tie: smaller |bias|",
        gate=GATE, gate_rule="chosen variant: pooled MAE <= 0.5 and |bias| <= 0.25 and Pearson r >= 0.7; otherwise stop",
        test="seeds 3900-3929, cells mod/ClearNoon, heavy/ClearNoon, mod/Fog, arms api and trkq; no-harm: upper bound of paired J (trkq - api) at mod/ClearNoon <= +0.5",
        limits=["only A0 is estimated", "one fix attempt: if the gate fails the tracker queue is reported as not controller-ready", "the gate thresholds are in vehicles of A0 queue (mean API queue is 0.3 to 0.7)"]))


def status(msg):
    os.makedirs("pipeline_e12b", exist_ok=True); STATE["done"] += 1
    open("pipeline_e12b/status.txt", "w").write("%s | job %d/%d %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), min(STATE["done"], TOTAL), TOTAL, msg))


def run_one(d, name, policy, env_extra, flags, seed, needs_tracker=False):
    os.makedirs(d, exist_ok=True)
    out = os.path.join(d, "%s_s%d.jsonl" % (name, seed))
    if os.path.exists(out) and os.path.getsize(out) > 0:
        return
    env = dict(os.environ); env.update(env_extra)
    for attempt in (1, 2):
        if not E.carla_ok() or STATE["n"] >= 8:
            E.start_carla(); STATE["n"] = 0
        if needs_tracker:
            E.ensure_tracker()
        cmd = [E.PY, "-u", RUNNER, "--policies", policy, "--seeds", str(seed)] + flags + ["--out", out]
        try:
            with open(out.replace(".jsonl", ".log"), "w") as lg:
                subprocess.run(cmd, stdout=lg, stderr=subprocess.STDOUT, env=env, timeout=1800)
        except subprocess.TimeoutExpired:
            subprocess.run(["taskkill", "/F", "/IM", "CarlaUE4*"], capture_output=True)
        STATE["n"] += 1
        if os.path.exists(out) and os.path.getsize(out) > 0:
            STATE["fails"] = 0
            return
        if os.path.exists(out):
            os.remove(out)
        E.start_carla(); STATE["n"] = 0
    STATE["fails"] += 1
    if STATE["fails"] >= 3:
        open("pipeline_e12b/ABORTED.txt", "w").write("3 consecutive runs without output; last: %s seed %d in %s; see %s\n" % (name, seed, d, out.replace(".jsonl", ".log")))
        sys.exit("ABORT: 3 consecutive runs without output (see %s/*.log)" % d)


def job_dev(seed, level):
    status("E12b dev %s seed %d" % (level, seed))
    run_one(D_DEV, "dev_%s" % level, "mp_sm", dict(E.mp_env(E.REF), E12_QCFG="{}"), E.LEVELS[level] + ["--weather", "ClearNoon"] + E.TRK + ["--q-dev"], seed, needs_tracker=True)


def job_test(seed, level, weather, arm, variant):
    tag = "%s_%s_%s" % (arm, level, weather); status("E12b %s seed %d" % (tag, seed))
    if arm == "api":
        run_one(D_MAIN, tag, "mp_sm", E.mp_env(E.REF), E.LEVELS[level] + ["--weather", weather], seed)
    else:
        run_one(D_MAIN, tag, "mp_sm", dict(E.mp_env(E.REF), E12_QCFG=json.dumps(dict(variant=variant))), E.LEVELS[level] + ["--weather", weather] + E.TRK, seed, needs_tracker=True)


def dev_runs(level=None):
    out = []
    for lv in ((level,) if level else ("mod", "heavy")):
        out += list(E.load(D_DEV, "dev_%s" % lv, DEV_SEEDS).values())
    return out


def select():
    table = {v: E.stats_of(E.pooled(dev_runs(), v)) for v in variants()}
    ok = {v: s for v, s in table.items() if s}
    if not ok:
        sys.exit("ABORT: no estimator statistics in the development runs (qest missing)")
    best = min(ok, key=lambda v: (ok[v]["mae"], abs(ok[v]["bias"])))
    s = ok[best]
    passed = s["mae"] <= GATE["mae"] and abs(s["bias"]) <= GATE["abs_bias"] and s["r"] >= GATE["r"]
    return E.write_protocol("protocol_e12b", dict(design="protocol_e12b_design.json", design_sha256=E.sha("protocol_e12b_design.json"), variant=best, gate_passed=bool(passed), dev_table=table))


def attr_table(variant_list):
    runs = dev_runs(); rows = []
    for v in variant_list:
        s = dict(steps=0, tp=0, dup=0, fp_slow=0, fp_other_app=0, fp_outside=0, fp_unmatched=0, fn=0)
        for r in runs:
            a = (r.get("qattr") or {}).get(v)
            if a:
                for k in s:
                    s[k] += a[k]
        if s["steps"]:
            rows.append((v, s))
    return rows


def report(pr):
    var, f = pr["variant"], E.fmt
    L = ["# E12b - tracker-based queue estimate of A0: lateral-tolerance fix and attribution (CARLA)", "",
         "Generated %s. protocol_e12b.json sha256 %s... Development seeds 3800-3809 (mod and heavy, ClearNoon, estimates recorded, not fed). Chosen variant **%s**. Gate (MAE <= %.2f, |bias| <= %.2f, r >= %.2f): **%s**." % (
             time.strftime("%Y-%m-%d %H:%M"), E.sha("protocol_e12b.json")[:12], var, GATE["mae"], GATE["abs_bias"], GATE["r"], "PASSED" if pr["gate_passed"] else "NOT passed - stopped here"), "",
         "## Development: variants (A0 queue, estimate - API, vehicles; pooled over mod and heavy)", "", "| variant | steps | MAE | bias | RMSE | Pearson r | mean API | mean estimate |", "|---|---|---|---|---|---|---|---|"]
    for v, s in pr["dev_table"].items():
        if s:
            L.append("| %s%s | %d | %.3f | %+.3f | %.3f | %.3f | %.2f | %.2f |" % (v, " (chosen)" if v == var else "", s["n"], s["mae"], s["bias"], s["rmse"], s["r"], s["mean_api"], s["mean_est"]))
    L += ["", "## Chosen variant by level", "", "| level | steps | MAE | bias | RMSE | Pearson r | mean API | mean estimate |", "|---|---|---|---|---|---|---|---|"]
    for lv in ("mod", "heavy"):
        s = E.stats_of(E.pooled(dev_runs(lv), var))
        if s:
            L.append("| %s | %d | %.3f | %+.3f | %.3f | %.3f | %.2f | %.2f |" % (lv, s["n"], s["mae"], s["bias"], s["rmse"], s["r"], s["mean_api"], s["mean_est"]))
    L += ["", "## Attribution of counted tracks (per control step, pooled over development runs; bias = dup + fp_* - fn)", "",
          "| variant | steps | tp | dup | fp_slow (A0, moving) | fp_other_app | fp_outside (not on an approach) | fp_unmatched (ghost) | fn (queue actor not counted) |", "|---|---|---|---|---|---|---|---|---|"]
    for v, s in attr_table([BASELINE_VARIANT, var] if var != BASELINE_VARIANT else [var]):
        n = float(s["steps"]); L.append("| %s | %d | %.3f | %.3f | %.3f | %.3f | %.3f | %.3f | %.3f |" % (v, s["steps"], s["tp"] / n, s["dup"] / n, s["fp_slow"] / n, s["fp_other_app"] / n, s["fp_outside"] / n, s["fp_unmatched"] / n, s["fn"] / n))
    if pr["gate_passed"]:
        R = {}
        L += ["", "## Test cells (means over runs; fresh seeds 3900-3929)", "", "| cell | arm | runs | J | norm_stopped | max_wait | crossed/min | box_jam_s | gridlock runs | amb crossed | ID switches (all) |", "|---|---|---|---|---|---|---|---|---|---|---|"]
        for lv, wx in CELLS:
            for arm in ("api", "trkq"):
                R[(lv, wx, arm)] = E.load(D_MAIN, "%s_%s_%s" % (arm, lv, wx), TEST_SEEDS)
                v = list(R[(lv, wx, arm)].values())
                if v:
                    sw = [r["trk_id_switches_all"] for r in v if r.get("trk_id_switches_all") is not None]
                    L.append("| %s/%s | %s | %d | %.2f | %.2f | %.1f | %.2f | %.1f | %d | %d | %s |" % (lv, wx, arm, len(v), E.mean([r["J"] for r in v]), E.mean([r["norm_stopped_s_per_veh"] for r in v]), E.mean([r["max_wait_s"] for r in v]),
                             E.mean([r["norm_crossed_per_min"] for r in v]), E.mean([r["box_jam_s"] for r in v]), sum(1 for r in v if (r.get("box_jam_s") or 0) > 0), sum(1 for r in v if r.get("amb_crossed")), "%.1f" % E.mean(sw) if sw else "-"))
        L += ["", "## Queue accuracy of the chosen variant in the test cells", "", "| cell | steps | MAE | bias | RMSE | Pearson r | mean API | mean estimate |", "|---|---|---|---|---|---|---|---|"]
        for lv, wx in CELLS:
            s = E.stats_of(E.pooled(R[(lv, wx, "trkq")].values(), var))
            if s:
                L.append("| %s/%s | %d | %.3f | %+.3f | %.3f | %.3f | %.2f | %.2f |" % (lv, wx, s["n"], s["mae"], s["bias"], s["rmse"], s["r"], s["mean_api"], s["mean_est"]))
        L += ["", "## Paired trkq - api (mean [95% bootstrap])", ""]
        for lv, wx in CELLS:
            a, b = R[(lv, wx, "trkq")], R[(lv, wx, "api")]
            L.append("- **%s/%s**: %s" % (lv, wx, "; ".join("%s %s" % (m, f(E.paired(a, b, m))) for m in ("J", "norm_stopped_s_per_veh", "max_wait_s", "norm_crossed_per_min", "box_jam_s"))))
        p = E.paired(R[("mod", "ClearNoon", "trkq")], R[("mod", "ClearNoon", "api")], "J")
        L += ["", "## Pre-registered no-harm criterion", "", "- mod/ClearNoon: upper bound of J (trkq - api) <= +0.5: %s" % ("no data" if p is None else "**%s** (upper bound %+.3f)" % ("met" if p[2] <= 0.5 else "NOT met", p[2]))]
    L.append("")
    open("REPORT_E12B.md", "w", encoding="utf-8", newline="\n").write("\n".join(L) + "\n")
    print("report written: REPORT_E12B.md", flush=True)


def main():
    E.preflight_extra = None
    for f in (RUNNER, "queue_est2.py", "vision_bridge_trk4.py", "queue_est.py", "vision_bridge_trk3.py", "run_det_trk.sh"):
        if not os.path.exists(f):
            sys.exit("ABORT: missing " + f)
    h = subprocess.run([E.PY, RUNNER, "--help"], capture_output=True, text=True)
    if h.returncode != 0 or "--track-queue" not in h.stdout:
        sys.exit("ABORT: %s does not start:\n%s" % (RUNNER, (h.stdout + h.stderr)[-600:]))
    design()
    job_dev(DEV_SEEDS[0], "mod")                                   # smoke run of the new observer first
    for s in DEV_SEEDS:
        for lv in ("mod", "heavy"):
            job_dev(s, lv)
    pr = select()
    if pr["gate_passed"]:
        for s in TEST_SEEDS:
            for lv, wx in CELLS:
                for arm in ("trkq", "api"):
                    job_test(s, lv, wx, arm, pr["variant"])
    report(pr)
    open("pipeline_e12b/done.txt", "w").write("done")
    print("E12b DONE (gate %s)" % ("passed" if pr["gate_passed"] else "NOT passed"), flush=True)


if __name__ == "__main__":
    main()
