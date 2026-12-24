"""T4 CARLA experiment (unattended, resumable): oracle association (existing hybrid) vs real ByteTrack ids at 5 Hz and 10 Hz.
Fine-tuned detector (YOLOv8n, CARLA-trained), policy fuzzy, single ambulance on A0 (the camera approach), seeds 3000-3019, ClearNoon and Fog.
Run with the carla_venv python from phase2_bridge. Needs the WSL servers run_det.sh (port 5601) and run_det_trk.sh (port 5611); this script starts them."""
import datetime, hashlib, json, os, random, socket, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)
PY = sys.executable
CARLA_EXE = r"E:\CarlaUE4\CarlaUE4.exe"
SEEDS = list(range(3000, 3020))
WEATHERS = ["ClearNoon", "Fog"]
MODES = {"oracle": ["--hybrid-port", "5601"], "trk5": ["--track-port", "5611", "--track-hz", "5"], "trk10": ["--track-port", "5611", "--track-hz", "10"]}
OUT = "t4_runs"
STATE = {"n": 0}


def sha(p): return hashlib.sha256(open(p, "rb").read()).hexdigest()


def freeze():
    if os.path.exists("protocol_t4.json"):
        if sha("protocol_t4.json") != open("protocol_t4.sha256").read().split()[0]:
            sys.exit("ABORT: protocol_t4.json differs from its frozen sha256")
        return
    P = dict(name="protocol_t4", frozen_at_local=datetime.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %z"),
             label="CARLA, hybrid perception: detector class evidence + oracle lane/distance/speed; camera on target approach A0 only",
             modes={"oracle": "existing hybrid, association by projected-box IoU, track id = actor id",
                    "trk5": "Ultralytics ByteTrack (default bytetrack.yaml), 5 frames/s, track id from the tracker",
                    "trk10": "same at 10 frames/s"},
             seeds="3000-3019 (no tuning)", weathers=WEATHERS, policy="fuzzy", run_args="--inflow 0.25 --n-traffic 20 --all-red 2 --det-conf 0.5",
             detector="CARLA-fine-tuned YOLOv8n, imgsz 960, device cpu, detector floor conf 0.1 in tracker mode (ByteTrack second association), emergency report threshold 0.5",
             metrics=["amb_stopped_s", "amb_time_to_cross_s", "det_first_vis_t", "det_first_emerg_t", "trk_emerg_age_at_first_s", "trk_id_switches_emerg", "trk_id_switches_all",
                      "trk_fp_tracks", "trk_fp_max_age_s", "det_fp_emerg_frames", "det_ms_mean"],
             stats="paired by seed, 95% bootstrap, 4000 resamples",
             limits="single ambulance, one camera, ClearNoon and Fog only; association of tracks to actors for lane/distance/speed is oracle; ByteTrack default parameters")
    open("protocol_t4.json", "w", encoding="utf-8", newline="\n").write(json.dumps(P, indent=1))
    open("protocol_t4.sha256", "w").write(sha("protocol_t4.json"))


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


def run_one(mode, weather, seed):
    os.makedirs(OUT, exist_ok=True)
    out = os.path.join(OUT, "%s_%s_s%d.jsonl" % (mode, weather, seed))
    if os.path.exists(out) and os.path.getsize(out) > 0:
        return
    for attempt in (1, 2):
        if not carla_ok() or STATE["n"] >= 8:
            start_carla(); STATE["n"] = 0
        ensure_servers()
        cmd = [PY, "-u", "carla_runner_v3.py", "--policies", "fuzzy", "--seeds", str(seed), "--inflow", "0.25", "--n-traffic", "20", "--all-red", "2",
               "--weather", weather, "--det-conf", "0.5"] + MODES[mode] + ["--out", out]
        try:
            with open(out.replace(".jsonl", ".log"), "w") as lg:
                subprocess.run(cmd, stdout=lg, stderr=subprocess.STDOUT, timeout=1500)
        except subprocess.TimeoutExpired:
            subprocess.run(["taskkill", "/F", "/IM", "CarlaUE4*"], capture_output=True)
        STATE["n"] += 1
        if os.path.exists(out) and os.path.getsize(out) > 0:
            return
        if os.path.exists(out):
            os.remove(out)
        start_carla(); STATE["n"] = 0


def mean(x): return sum(x) / len(x)


def boot(d, n=4000):
    rng = random.Random(0); k = len(d)
    ms = sorted(mean([d[rng.randrange(k)] for _ in range(k)]) for _ in range(n))
    return ms[int(0.025 * n)], ms[int(0.975 * n)]


def last_rec(p): return json.loads(open(p, encoding="utf-8").read().strip().splitlines()[-1])


def report():
    L = ["# T4 - real tracker (ByteTrack) in the CARLA hybrid loop", "",
         "Generated %s. protocol_t4.json sha256 %s... Seeds 3000-3019. Oracle parts: lane/distance/speed from the overlapping actor; camera on approach A0 only." % (time.strftime("%Y-%m-%d %H:%M"), sha("protocol_t4.json")[:12]), ""]
    cols = ["amb_stopped_s", "amb_time_to_cross_s", "det_first_vis_t", "det_first_emerg_t", "detect_delay_s", "trk_emerg_age_at_first_s", "trk_id_switches_emerg", "trk_id_switches_all",
            "trk_fp_tracks", "trk_fp_max_age_s", "det_fp_emerg_frames", "det_ms_mean"]
    for wx in WEATHERS:
        R = {}
        for m in MODES:
            for s in SEEDS:
                f = os.path.join(OUT, "%s_%s_s%d.jsonl" % (m, wx, s))
                if os.path.exists(f) and os.path.getsize(f) > 0:
                    r = last_rec(f)
                    r["detect_delay_s"] = (r["det_first_emerg_t"] - r["det_first_vis_t"]) if r.get("det_first_emerg_t") is not None and r.get("det_first_vis_t") is not None else None
                    R.setdefault(m, {})[s] = r
        L += ["## %s" % wx, "", "| mode | runs | emergency ever reported | " + " | ".join(cols) + " |", "|---|---|---|" + "---|" * len(cols)]
        for m, rs in R.items():
            rep = sum(1 for r in rs.values() if r.get("det_first_emerg_t") is not None)
            cells = []
            for c in cols:
                v = [r[c] for r in rs.values() if r.get(c) is not None]
                cells.append("%.2f" % mean(v) if v else "-")
            L.append("| %s | %d | %d | %s |" % (m, len(rs), rep, " | ".join(cells)))
        for m in ("trk5", "trk10"):
            if m not in R or "oracle" not in R:
                continue
            seeds = sorted(set(R[m]) & set(R["oracle"]))
            cells = []
            for c in ("amb_stopped_s", "amb_time_to_cross_s", "detect_delay_s"):
                d = [R[m][s][c] - R["oracle"][s][c] for s in seeds if R[m][s].get(c) is not None and R["oracle"][s].get(c) is not None]
                if len(d) >= 2:
                    lo, hi = boot(d); cells.append("%s %+.2f [%+.2f, %+.2f] (n=%d)" % (c, mean(d), lo, hi, len(d)))
            L += ["", "Paired difference %s - oracle: %s" % (m, "; ".join(cells) if cells else "n/a")]
        L.append("")
    open("REPORT_T4_carla.md", "w", encoding="utf-8", newline="\n").write("\n".join(L) + "\n")
    print("report written: REPORT_T4_carla.md", flush=True)


def main():
    freeze()
    jobs = [(m, w, s) for w in WEATHERS for s in SEEDS for m in MODES]
    os.makedirs("pipeline_t4", exist_ok=True)
    for k, (m, w, s) in enumerate(jobs):
        open("pipeline_t4/status.txt", "w").write("%s | run %d/%d %s %s seed %d\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), k + 1, len(jobs), m, w, s))
        run_one(m, w, s)
    report()
    open("pipeline_t4/done.txt", "w").write("done")
    print("T4 DONE", flush=True)


if __name__ == "__main__":
    main()
