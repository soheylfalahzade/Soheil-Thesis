"""T2 sanity check (CARLA venv python, run from phase2_bridge): (1) the tie-rule policies really get a different controller config,
(2) what kind of emergency decisions occur in a few real two-ambulance runs (min-delay / hold / tie-break / cap), per policy."""
import collections, json, os, socket, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); os.chdir(HERE); sys.path.insert(0, HERE)
OUT = "t2_check"; os.makedirs(OUT, exist_ok=True)


def wiring():
    import carla_runner_v2 as R
    from carla_adapter import build_config, load_spec
    spec = load_spec("junction_spec_town05_idx14.json"); cfg = build_config(spec)
    os.environ["P2_CREDIT_GAIN"] = "16"
    for n in ("fuzzy", "fuzzy_fair", "fuzzy_credit"):
        c = R.make_policy(n, spec, cfg).ctl.cfg
        print("wiring %-13s tie_rule=%-7s fair_eps=%.1f credit_gain=%.1f" % (n, c.tie_rule, c.fair_eps, c.credit_gain))


def carla_ok():
    try:
        import carla
        c = carla.Client("127.0.0.1", 2000); c.set_timeout(20); c.get_world().get_map().name
        return True
    except Exception:
        return False


def start_carla():
    subprocess.run(["taskkill", "/F", "/IM", "CarlaUE4*"], capture_output=True); time.sleep(5)
    subprocess.Popen([r"E:\CarlaUE4\CarlaUE4.exe", "-windowed", "-ResX=1280", "-ResY=720"])
    for _ in range(120):
        try:
            socket.create_connection(("127.0.0.1", 2000), 2).close(); break
        except OSError:
            time.sleep(5)
    time.sleep(30)


def kind(reason):
    for k in ("tie-break[fair]", "tie-break", "min-delay", "hold", "cap"):
        if k in reason: return k
    return "other"


def summarize(path):
    H = collections.defaultdict(collections.Counter); steps = collections.Counter()
    for l in open(path, encoding="utf-8"):
        r = json.loads(l)
        if r["reason"].startswith("emergency"):
            H[r["policy"]][kind(r["reason"])] += 1; steps[r["policy"]] += 1
    for p in H:
        print("%-13s emergency steps %4d | %s" % (p, steps[p], ", ".join("%s %d" % (k, v) for k, v in sorted(H[p].items()))))


if __name__ == "__main__":
    wiring()
    sp = os.path.join(OUT, "steps.jsonl")
    if os.path.exists(sp): os.remove(sp)
    n = 0
    for pol in ("fuzzy", "fuzzy_credit"):
        for s in (2000, 2001, 2002):
            if not carla_ok() or n >= 8: start_carla(); n = 0
            env = dict(os.environ, P2_CREDIT_GAIN="16")
            subprocess.run([sys.executable, "-u", "carla_runner_v2.py", "--policies", pol, "--seeds", str(s), "--inflow", "0.25", "--n-traffic", "20", "--all-red", "2",
                            "--amb2-approach", "A1", "--amb2-dt", "0", "--amb2-dist", "30", "--step-log", sp, "--out", os.path.join(OUT, "res.jsonl")],
                           stdout=open(os.path.join(OUT, "log_%s_%d.txt" % (pol, s)), "w"), stderr=subprocess.STDOUT, env=env, timeout=420)
            n += 1
    summarize(sp)
