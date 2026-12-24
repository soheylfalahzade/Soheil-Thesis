"""probe_carla.py - isolates why CARLA freezes / crashes between runs (E14b stopped after its first run: later runs timed out waiting for the simulator).
Four variants, each on a freshly started CARLA, N short act_sb runs back to back; after every run it checks (without touching CARLA) whether the process is alive and whether a modal error dialog (e.g. 'Assertion failed!') is open.
  A_plain      : runs only, nothing else touches CARLA
  B_straight   : --straight-only (Traffic Manager set_route)
  C_clientcheck: like A, but this process opens a carla.Client between runs (what the pipeline's health check does)
  D_norender   : --no-render (world no_rendering_mode)
Run from phase2_bridge with the carla_venv python, nothing else running. About 30-40 min. Output: probe_e14b/ + printed table."""
import ctypes, glob, json, os, re, socket, subprocess, sys, time
EXE = r"E:\CarlaUE4\CarlaUE4.exe"; RUNNER = "carla_runner_v12.py"; PY = sys.executable; OUT = "probe_e14b"; N_RUNS = 6
CFG = json.dumps(dict(min_green=6.684, max_green=72.28, emergency=False, gap=3.0, zone=9.0))
VARIANTS = [("A_plain", [], False), ("B_straight", ["--straight-only"], False), ("C_clientcheck", [], True), ("D_norender", ["--no-render"], False)]
BAD = re.compile(r"Runtime Library|Assertion|has stopped|not responding|crash|Fatal|Error", re.I)
def sh(cmd):
    try: return subprocess.run(cmd, capture_output=True, text=True, timeout=60).stdout
    except Exception as e: return "ERR %s" % e
def carla_pids():
    pids = []
    for n in ("CarlaUE4-Win64-Shipping.exe", "CarlaUE4.exe"):
        for l in sh(["tasklist", "/FI", "IMAGENAME eq " + n, "/FO", "CSV", "/NH"]).splitlines():
            p = [x.strip('"') for x in l.split('","')]
            if len(p) > 1 and p[0].lower() == n.lower():
                try: pids.append(int(p[1]))
                except ValueError: pass
    return pids
def windows():
    out = []
    if os.name != "nt": return out
    u = ctypes.windll.user32; Enum = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
    def cb(h, _):
        if u.IsWindowVisible(h):
            n = u.GetWindowTextLengthW(h)
            if n > 0:
                buf = ctypes.create_unicode_buffer(n + 1); u.GetWindowTextW(h, buf, n + 1); pid = ctypes.c_ulong(); u.GetWindowThreadProcessId(h, ctypes.byref(pid)); out.append((pid.value, buf.value))
        return True
    u.EnumWindows(Enum(cb), 0); return out
def dialogs():
    pids = set(carla_pids()); return [t for p, t in windows() if p in pids and BAD.search(t) and "CarlaUE4 (" not in t]
def kill():
    for n in ("CarlaUE4-Win64-Shipping.exe", "CarlaUE4.exe"): sh(["taskkill", "/F", "/IM", n])
    time.sleep(8)
def start():
    kill(); subprocess.Popen([EXE, "-windowed", "-ResX=1280", "-ResY=720"]); t0 = time.time()
    while time.time() - t0 < 300:
        try: socket.create_connection(("127.0.0.1", 2000), 2).close(); break
        except OSError: time.sleep(3)
    else: return None
    time.sleep(45); return time.time() - t0
def client_check():
    try:
        import carla; t = time.time(); c = carla.Client("127.0.0.1", 2000); c.set_timeout(20); m = c.get_world().get_map().name; return "ok %s %.1fs" % (m, time.time() - t)
    except Exception as e: return "FAIL " + str(e)[:80]
def run(variant, i, extra):
    out = os.path.join(OUT, "%s_%d.jsonl" % (variant, i)); log = out.replace(".jsonl", ".log")
    if os.path.exists(out): os.remove(out)
    cmd = [PY, "-u", RUNNER, "--policies", "act_sb", "--seeds", str(4900 + i), "--duration", "40", "--warmup", "5", "--drain", "0", "--all-red", "2", "--inflow", "0.3", "--n-traffic", "20", "--amb-t", "1000000", "--amb-jitter", "0", "--out", out] + extra
    env = dict(os.environ); env["E14_CFG"] = CFG; t0 = time.time(); rc = None
    try:
        with open(log, "w") as lg: rc = subprocess.run(cmd, stdout=lg, stderr=subprocess.STDOUT, env=env, timeout=300).returncode
    except subprocess.TimeoutExpired: rc = "TIMEOUT"
    err = [l.strip() for l in open(log, encoding="utf-8", errors="replace").read().splitlines() if l.strip() and not l.startswith("INFO") and not l.lstrip().startswith(("^", "File ", "~"))][-1:] if os.path.exists(log) else []
    return dict(rc=rc, sec=time.time() - t0, ok=os.path.exists(out) and os.path.getsize(out) > 0, err=(err[0][:90] if err else ""))
def ue_logs():
    pats = [r"E:\CarlaUE4\**\Saved\**\*.log", os.path.expandvars(r"%LOCALAPPDATA%\CarlaUE4\**\*.log"), os.path.expandvars(r"%USERPROFILE%\AppData\Local\CarlaUE4\**\*.log")]
    fs = sorted({f for p in pats for f in glob.glob(p, recursive=True)}, key=os.path.getmtime, reverse=True); return fs
def suspicious(f, n=12):
    try:
        with open(f, "rb") as h: h.seek(0, 2); sz = h.tell(); h.seek(max(0, sz - 600000)); tx = h.read().decode("utf-8", "replace").splitlines()
    except Exception as e: return ["cannot read: %s" % e]
    return [l[:190] for l in tx if re.search(r"Assert|Fatal|MultiStream|Unhandled|Device.?lost|D3D|out of (video )?memory|VRAM|CriticalError|exception|LogCrashTracker", l, re.I)][-n:]
def main():
    os.makedirs(OUT, exist_ok=True); print("python", sys.version.split()[0], "| carla:", end=" ")
    try: import carla; print(getattr(carla, "__file__", "?"))
    except Exception as e: print("import failed", e)
    print(sh(["nvidia-smi", "--query-gpu=name,driver_version,memory.used,memory.total", "--format=csv,noheader"]).strip())
    rows = []
    for name, extra, chk in VARIANTS:
        print("\n=== %s: fresh CARLA start ===" % name, flush=True); st = start(); print("  port up + warm-up: %s s" % ("never" if st is None else "%.0f" % st), flush=True)
        if st is None: rows.append((name, 0, "CARLA never opened port 2000")); continue
        fails = 0
        for i in range(1, N_RUNS + 1):
            r = run(name, i, extra); time.sleep(3); alive = bool(carla_pids()); dlg = dialogs(); cc = client_check() if chk and alive and not dlg else "-"
            print("  run %d: ok=%s rc=%s %.0fs | carla alive=%s dialog=%s | client=%s | %s" % (i, r["ok"], r["rc"], r["sec"], alive, dlg or "-", cc, r["err"]), flush=True)
            rows.append((name, i, "ok=%s alive=%s dialog=%s %s" % (r["ok"], alive, bool(dlg), r["err"])))
            fails = 0 if r["ok"] and alive and not dlg else fails + 1
            if dlg or not alive or fails >= 2: print("  -> stopping this variant (crash/dialog/2 failures)", flush=True); break
        kill()
    print("\n=== summary ===")
    for n, i, s in rows: print("  %-14s run %d  %s" % (n, i, s))
    fs = ue_logs(); print("\n=== UE logs found: %d ===" % len(fs))
    for f in fs[:4]:
        print(" ", time.strftime("%m-%d %H:%M", time.localtime(os.path.getmtime(f))), f); [print("      " + l) for l in suspicious(f)]
    if not fs: print("  none under E:\\CarlaUE4\\**\\Saved, %LOCALAPPDATA%\\CarlaUE4 - the real log folder is unknown")
if __name__ == "__main__": main()
