import glob, json, os, sys
D = sys.argv[1]
rows = [json.load(open(f)) for f in sorted(glob.glob(os.path.join(D, "lat_*.json")))]
rows = [r for r in rows if r.get("raw", {}).get("detect_rtt")]
def pool(key):
    a = []
    for r in rows:
        a += r["raw"].get(key, [])[3:]
    return sorted(a)
def pc(a, p): return a[min(len(a) - 1, int(round(p / 100.0 * (len(a) - 1))))]
L = ["# Decision latency, detector in the loop (CARLA hybrid mode)", "",
     "Runs: %d (%s). Control step = 1.0 s. Detector: CARLA-fine-tuned YOLOv8n, imgsz 960, device as in run_det.sh, WSL server, frame 1280x720." % (len(rows), ", ".join(r["tag"] for r in rows)),
     "Not measured: real camera capture/encode/transport and signal-head actuation. Simulator-synchronous mode: the loop waits for the sensor, so these are compute latencies, not an end-to-end field measurement.", "",
     "| stage (ms) | n | mean | p50 | p95 | p99 | max | share > 500 ms | share > 1000 ms |", "|---|---|---|---|---|---|---|---|---|"]
for k in ("ping_rtt_ms", "detect_rtt", "project", "controller", "decision", "frame_wait"):
    if k == "ping_rtt_ms":
        a = sorted(x for r in rows for x in r.get(k, [])[2:])
    else:
        a = pool(k)
    if not a:
        continue
    L.append("| %s | %d | %.2f | %.2f | %.2f | %.2f | %.2f | %.3f | %.3f |" % (k.replace("_ms", ""), len(a), sum(a) / len(a), pc(a, 50), pc(a, 95), pc(a, 99), a[-1], sum(1 for x in a if x > 500) / len(a), sum(1 for x in a if x > 1000) / len(a)))
open(os.path.join(D, "LATENCY_SUMMARY.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")
print("\n".join(L))
