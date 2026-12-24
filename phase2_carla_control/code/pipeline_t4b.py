"""T4b CARLA experiment (unattended, resumable): occlusion by a heavy vehicle ahead of the ambulance, and counting diagnostics of the real tracker.
Cells (ClearNoon, policy fuzzy, seeds 3100-3119, fresh seeds, no tuning):
  api_blk    no camera (CARLA-API perception) + blocker      reference: physical effect of the blocker on the ambulance
  orc_off    detector, oracle association, no blocker
  orc_blk    detector, oracle association, blocker
  trk5_off   ByteTrack 5 fps + counting diagnostics, no blocker
  trk5_blk   ByteTrack 5 fps + counting diagnostics, blocker
  trk5_heavy ByteTrack 5 fps + counting diagnostics, no blocker, heavy traffic (n-traffic 40, inflow 0.5; saturation NOT verified)
Run with the carla_venv python from phase2_bridge. Needs run_det.sh (port 5601) and run_det_trk.sh (port 5611); this script starts them."""
import datetime, hashlib, json, os, random, socket, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)
PY = sys.executable
CARLA_EXE = r"E:\CarlaUE4\CarlaUE4.exe"
RUNNER = "carla_runner_v4.py"
SEEDS = list(range(3100, 3120))
WEATHER = "ClearNoon"
BLK = ["--blocker-gap", "10"]
TRK = ["--track-port", "5611", "--track-hz", "5", "--count-diag"]
MOD = ["--inflow", "0.25", "--n-traffic", "20"]
HEAVY = ["--inflow", "0.5", "--n-traffic", "40"]
CELLS = {"trk5_blk": MOD + TRK + BLK, "orc_blk": MOD + ["--hybrid-port", "5601"] + BLK, "api_blk": MOD + BLK,   # first job = the cell that exercises blocker + tracker + counting
         "trk5_off": MOD + TRK, "orc_off": MOD + ["--hybrid-port", "5601"], "trk5_heavy": HEAVY + TRK}
PAIRS = [("orc_blk", "api_blk", ["amb_stopped_s", "amb_time_to_cross_s"]),
         ("orc_blk", "orc_off", ["amb_recall", "detect_delay_s", "amb_stopped_s", "amb_time_to_cross_s"]),
         ("trk5_blk", "orc_blk", ["amb_recall", "detect_delay_s", "amb_stopped_s", "amb_time_to_cross_s"]),
         ("trk5_blk", "trk5_off", ["amb_recall", "detect_delay_s", "amb_stopped_s", "cnt_recall", "cnt_mae", "cnt_bias", "cnt_id_ratio", "trk_id_switches_emerg"]),
         ("trk5_heavy", "trk5_off", ["cnt_actor_mean", "cnt_recall", "cnt_mae", "cnt_bias", "cnt_id_ratio", "cnt_ids_per_tracked_actor", "trk_id_switches_all"])]
OUT = "t4b_runs"
STATE = {"n": 0, "fails": 0}


def sha(p): return hashlib.sha256(open(p, "rb").read()).hexdigest()


def freeze():
    if os.path.exists("protocol_t4b.json"):
        if sha("protocol_t4b.json") != open("protocol_t4b.sha256").read().split()[0]:
            sys.exit("ABORT: protocol_t4b.json differs from its frozen sha256")
        return
    P = dict(name="protocol_t4b", frozen_at_local=datetime.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %z"),
             label="CARLA, hybrid perception (detector class evidence + oracle lane/distance/speed); camera on target approach A0 only",
             cells={k: " ".join(v) for k, v in CELLS.items()}, common_args="--policies fuzzy --all-red 2 --weather ClearNoon --det-conf 0.5",
             seeds="3100-3119 (fresh; disjoint from T4 seeds 3000-3019; no tuning)", runner=RUNNER, runner_v3_sha256="5427c735f77d715be9636df65937b47439ceffc2bb190eaf4d8510b68907ae0d",
             detector="CARLA-fine-tuned YOLOv8n, imgsz 960, device cpu, floor conf 0.1 in tracker mode, report threshold 0.5; ByteTrack default parameters",
             blocker="one european_hgv (else carlacola) spawned in the ambulance lane 10 m ahead of the ambulance (closer to the stop line and to the camera) when the ambulance spawns; same autopilot settings",
             metrics=["amb_stopped_s", "amb_time_to_cross_s", "amb_recall = det_amb_found_frames / det_amb_vis_frames", "detect_delay_s = det_first_emerg_t - det_first_vis_t",
                      "cnt_recall", "cnt_mae", "cnt_bias", "cnt_id_ratio", "cnt_ids_per_tracked_actor", "cnt_actor_mean", "trk_id_switches_emerg", "trk_id_switches_all", "blocker_spawned"],
             pairs=[dict(a=a, b=b, metrics=m) for a, b, m in PAIRS],
             stats="paired by seed (only seeds where both runs have the metric and, for blocker cells, blocker_spawned is true), mean difference, 95% bootstrap, 4000 resamples",
             limits=["counting statistics are DIAGNOSTIC: the controller still receives non-emergency vehicles from the CARLA API",
                     "'in view' (cnt_*, det_amb_vis_frames) has no occlusion test, so occlusion appears as lost recall",
                     "one blocker geometry (10 m ahead, same lane), one weather, one ambulance, one camera approach",
                     "the blocker also changes the road physically (the ambulance queues behind it): api_blk is the reference for that, not orc_off",
                     "heavy traffic is not verified to be saturated",
                     "blocker spawn code has not run on CARLA before this experiment; blocker_spawned is reported per run"])
    open("protocol_t4b.json", "w", encoding="utf-8", newline="\n").write(json.dumps(P, indent=1))
    open("protocol_t4b.sha256", "w").write(sha("protocol_t4b.json"))


def carla_ok():
    try:
        import carla
        c = carla.Client("127.0.0.1", 2000); c.set_timeout(20); c.get_world().get_map().name
        return True
    except Exception:
        return False


def start_carla():
    subprocess.run(["taskkill", "/F", "/IM", "CarlaUE4*"], capture_output=True); time.sleep(5)
    subprocess.Popen([CARLA_EXE, "-windowed", "-ResX=1280", "-ResY=720"])
    for _ in range(120):
        try:
            socket.create_connection(("127.0.0.1", 2000), 2).close(); break
        except OSError:
            time.sleep(5)
    time.sleep(30)


def det_alive(port):
    try:
        s = socket.create_connection(("127.0.0.1", port), timeout=10); s.sendall(b"PING")
        ok = s.recv(4) == b"PONG"; s.close(); return ok
    except Exception:
        return False


def ensure_servers():
    for port, script in ((5601, "run_det.sh"), (5611, "run_det_trk.sh")):
        if det_alive(port):
            continue
        subprocess.Popen(["wsl", "bash", "/mnt/c/Users/Admin/Documents/phase2_bridge/" + script], creationflags=0x08000000)
        for _ in range(60):
            time.sleep(5)
            if det_alive(port):
                break
        else:
            sys.exit("ABORT: detector server on port %d did not come up" % port)


def preflight():
    for f in (RUNNER, "vision_bridge_trk2.py", "vision_bridge_trk.py", "vision_bridge.py", "run_det.sh", "run_det_trk.sh"):
        if not os.path.exists(f):
            sys.exit("ABORT: missing " + f)
    h = subprocess.run([PY, RUNNER, "--help"], capture_output=True, text=True)
    if h.returncode != 0 or "--count-diag" not in h.stdout or "--blocker-gap" not in h.stdout:
        sys.exit("ABORT: %s does not start or lacks --count-diag/--blocker-gap:\n%s" % (RUNNER, (h.stdout + h.stderr)[-600:]))


def run_one(cell, seed):
    os.makedirs(OUT, exist_ok=True)
    out = os.path.join(OUT, "%s_s%d.jsonl" % (cell, seed))
    if os.path.exists(out) and os.path.getsize(out) > 0:
        return
    for attempt in (1, 2):
        if not carla_ok() or STATE["n"] >= 8:
            start_carla(); STATE["n"] = 0
        ensure_servers()
        cmd = [PY, "-u", RUNNER, "--policies", "fuzzy", "--seeds", str(seed), "--all-red", "2", "--weather", WEATHER, "--det-conf", "0.5"] + CELLS[cell] + ["--out", out]
        try:
            with open(out.replace(".jsonl", ".log"), "w") as lg:
                subprocess.run(cmd, stdout=lg, stderr=subprocess.STDOUT, timeout=1500)
        except subprocess.TimeoutExpired:
            subprocess.run(["taskkill", "/F", "/IM", "CarlaUE4*"], capture_output=True)
        STATE["n"] += 1
        if os.path.exists(out) and os.path.getsize(out) > 0:
            STATE["fails"] = 0
            return
        if os.path.exists(out):
            os.remove(out)
        start_carla(); STATE["n"] = 0
    STATE["fails"] += 1
    if STATE["fails"] >= 3:
        open("pipeline_t4b/ABORTED.txt", "w").write("3 consecutive runs without output; last: %s seed %d; see %s\n" % (cell, seed, out.replace(".jsonl", ".log")))
        sys.exit("ABORT: 3 consecutive runs without output (see t4b_runs/*.log)")


def mean(x): return sum(x) / len(x)


def boot(d, n=4000):
    rng = random.Random(0); k = len(d)
    ms = sorted(mean([d[rng.randrange(k)] for _ in range(k)]) for _ in range(n))
    return ms[int(0.025 * n)], ms[int(0.975 * n)]


def last_rec(p): return json.loads(open(p, encoding="utf-8").read().strip().splitlines()[-1])


def derive(r):
    v, f = r.get("det_amb_vis_frames"), r.get("det_amb_found_frames")
    r["amb_recall"] = (f / v) if v else None
    a, b = r.get("det_first_emerg_t"), r.get("det_first_vis_t")
    r["detect_delay_s"] = (a - b) if a is not None and b is not None else None
    return r


def load():
    R = {}
    for c in CELLS:
        for s in SEEDS:
            f = os.path.join(OUT, "%s_s%d.jsonl" % (c, s))
            if os.path.exists(f) and os.path.getsize(f) > 0:
                R.setdefault(c, {})[s] = derive(last_rec(f))
    return R


def report():
    R = load()
    L = ["# T4b - occlusion by a heavy vehicle and tracker counting diagnostics (CARLA)", "",
         "Generated %s. protocol_t4b.json sha256 %s... Seeds 3100-3119, ClearNoon, policy fuzzy. Counting numbers are diagnostics: the controller still gets non-emergency vehicles from the CARLA API. "
         "'In view' has no occlusion test." % (time.strftime("%Y-%m-%d %H:%M"), sha("protocol_t4b.json")[:12] if os.path.exists("protocol_t4b.json") else "?"), "",
         "## Cells (means over runs)", ""]
    cols = ["amb_stopped_s", "amb_time_to_cross_s", "amb_recall", "detect_delay_s", "cnt_actor_mean", "cnt_recall", "cnt_mae", "cnt_bias", "cnt_id_ratio", "cnt_ids_per_tracked_actor",
            "trk_id_switches_emerg", "trk_id_switches_all", "trk_fp_tracks", "false_preempt_s"]
    L += ["| cell | runs | amb spawned | blocker spawned | amb crossed | " + " | ".join(cols) + " |", "|---|---|---|---|---|" + "---|" * len(cols)]
    for c, rs in R.items():
        cells = []
        for k in cols:
            v = [r[k] for r in rs.values() if r.get(k) is not None]
            cells.append("%.3f" % mean(v) if v else "-")
        L.append("| %s | %d | %d | %d | %d | %s |" % (c, len(rs), sum(1 for r in rs.values() if r.get("amb_spawned")), sum(1 for r in rs.values() if r.get("blocker_spawned")),
                                                      sum(1 for r in rs.values() if r.get("amb_crossed")), " | ".join(cells)))
    L += ["", "## Paired differences a - b (mean [95% bootstrap]; an interval containing 0 is 'difference not detected', not 'equal')", ""]
    for a, b, ms in PAIRS:
        if a not in R or b not in R:
            L.append("- %s - %s: no data" % (a, b)); continue
        seeds = [s for s in sorted(set(R[a]) & set(R[b]))
                 if all(R[c][s].get("amb_spawned") and (R[c][s].get("blocker_spawned") or "blk" not in c) for c in (a, b))]
        cells = []
        for m in ms:
            d = [R[a][s][m] - R[b][s][m] for s in seeds if R[a][s].get(m) is not None and R[b][s].get(m) is not None]
            if len(d) >= 2:
                lo, hi = boot(d); cells.append("%s %+.3f [%+.3f, %+.3f] (n=%d)" % (m, mean(d), lo, hi, len(d)))
            else:
                cells.append("%s n/a" % m)
        L.append("- **%s - %s** (seeds used %d): %s" % (a, b, len(seeds), "; ".join(cells)))
    L.append("")
    open("REPORT_T4b_carla.md", "w", encoding="utf-8", newline="\n").write("\n".join(L) + "\n")
    print("report written: REPORT_T4b_carla.md", flush=True)


def main():
    preflight()
    freeze()
    jobs = [(c, s) for s in SEEDS for c in CELLS]
    os.makedirs("pipeline_t4b", exist_ok=True)
    for k, (c, s) in enumerate(jobs):
        open("pipeline_t4b/status.txt", "w").write("%s | run %d/%d %s seed %d\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), k + 1, len(jobs), c, s))
        run_one(c, s)
    report()
    open("pipeline_t4b/done.txt", "w").write("done")
    print("T4b DONE", flush=True)


if __name__ == "__main__":
    main()
