"""carla_watchdog.py - runs next to a pipeline. When CARLA shows a modal error dialog ('Assertion failed!' etc.) it logs the dialog text plus the pipeline's current job to crash_log.txt and kills CARLA at once,
so the running job fails fast (instead of waiting 120 s timeouts) and the pipeline restarts CARLA by itself. Usage: python carla_watchdog.py <pipeline_dir, e.g. pipeline_e14c>"""
import ctypes, os, re, subprocess, sys, time
PDIR = sys.argv[1] if len(sys.argv) > 1 else "pipeline_e14c"; LOG = "crash_log.txt"
BAD = re.compile(r"Runtime Library|Assertion|has stopped working|Fatal|Error", re.I)
def sh(cmd):
    try: return subprocess.run(cmd, capture_output=True, text=True, timeout=60).stdout
    except Exception: return ""
def carla_pids():
    pids = set()
    for n in ("CarlaUE4-Win64-Shipping.exe", "CarlaUE4.exe"):
        for l in sh(["tasklist", "/FI", "IMAGENAME eq " + n, "/FO", "CSV", "/NH"]).splitlines():
            p = [x.strip('"') for x in l.split('","')]
            if len(p) > 1 and p[0].lower() == n.lower() and p[1].isdigit(): pids.add(int(p[1]))
    return pids
def text(u, h):
    n = u.GetWindowTextLengthW(h)
    if n <= 0: return ""
    b = ctypes.create_unicode_buffer(n + 1); u.GetWindowTextW(h, b, n + 1); return b.value
def dialogs(pids):
    out = []; u = ctypes.windll.user32; Enum = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
    def kids(h):
        ts = []
        def cb2(c, _): ts.append(text(u, c)); return True
        u.EnumChildWindows(h, Enum(cb2), 0); return " | ".join(t for t in ts if t)
    def cb(h, _):
        if u.IsWindowVisible(h):
            pid = ctypes.c_ulong(); u.GetWindowThreadProcessId(h, ctypes.byref(pid)); t = text(u, h)
            if pid.value in pids and t and BAD.search(t) and "CarlaUE4 (" not in t: out.append((t, kids(h)))
        return True
    u.EnumWindows(Enum(cb), 0); return out
def job():
    f = os.path.join(PDIR, "status.txt")
    try: return open(f).read().strip()
    except Exception: return "?"
def main():
    n = 0; print("watchdog on, pipeline dir:", PDIR, flush=True)
    while True:
        pids = carla_pids(); ds = dialogs(pids) if pids else []
        if ds:
            n += 1; msg = "%s | event %d | dialog: %s | text: %s | job: %s" % (time.strftime("%Y-%m-%d %H:%M:%S"), n, ds[0][0], ds[0][1][:300], job())
            open(LOG, "a", encoding="utf-8").write(msg + "\n"); print(msg, flush=True)
            for nm in ("CarlaUE4-Win64-Shipping.exe", "CarlaUE4.exe"): sh(["taskkill", "/F", "/IM", nm])
            time.sleep(20)
        time.sleep(5)
if __name__ == "__main__": main()
