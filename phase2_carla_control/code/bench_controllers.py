"""bench_controllers.py - decision-time benchmark of the controllers on synthetic worst-case inputs (no CARLA). python, this machine; one decision = one policy.step call.
Usage: python bench_controllers.py [steps] -> BENCH_CONTROLLERS.md"""
import importlib.util, json, os, random, sys, time, gc
from types import SimpleNamespace as NS
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
STEPS = int(sys.argv[1]) if len(sys.argv) > 1 else 20000
def load():
    try:
        import carla  # noqa
    except Exception:
        from unittest import mock; sys.modules["carla"] = mock.MagicMock()
    spec = importlib.util.spec_from_file_location("carla_runner_v14", os.path.join(HERE, "carla_runner_v14.py")); m = importlib.util.module_from_spec(spec); sys.modules["carla_runner_v14"] = m; spec.loader.exec_module(m); return m
R = load()
PH = {0: ("A0", "A2"), 1: ("A1", "A3")}; PO = {a: p for p, apps in PH.items() for a in apps}; SPEC = {"phases": {"0": ["A0", "A2"], "1": ["A1", "A3"]}}
KW = dict(min_green=6.684, max_green=72.28, emergency=False); VA = dict(passage=3.0, det_range=50.0, dz_protect=True, opp_eta=10.0)
class Ap:
    def __init__(self, q, w): self.queue, self.wait_s = q, w
def build(name):
    if name == "act_sb": return R.ActuatedSB(PH, PO, gap=3.0, zone=9.0, **KW)
    if name == "va_g": return R.ActuatedVAG(PH, PO, wait_guard=40.0, **KW, **VA)
    if name == "fva": return R.FuzzyVA(PH, PO, **KW, **VA)
    if name == "va_s": return R.TrustVA(PH, PO, **KW, **VA)
    if name == "va_t": return R.TrustVAThr(PH, PO, **KW, **VA)
    if name == "va_g_fe": return R.ActuatedVAGFE(PH, PO, **dict(KW, emergency=True), **VA)
    if name == "shell(va_g)": return R.SafetyShell(R.ActuatedVAG(PH, PO, wait_guard=40.0, **KW, **VA), {}, 1)
    if name in ("mpc", "mp_sm (v4)"):
        os.environ["E13_CFG"] = json.dumps(dict(KW, horizon=40.0, lost=5.0, h=1.5, u=2.0, tail=10.0, w_max=0.1, margin=0.5, v_min=2.5, det_range=70.0, zone=20.0, lam_tau=30.0, v_free0=4.8, dz_protect=True))
        os.environ["P7_MP_CFG"] = json.dumps(dict(min_green=6.684, max_green=72.28, margin=0.0, beta=0.0))
        return R.make_policy("mpc" if name == "mpc" else "mp_sm", SPEC, None)
    raise KeyError(name)
def bench(name, n):
    rng = random.Random(1); p = build(name); lat = []; gc.collect()
    mk = lambda: {a: [(rng.uniform(1, 70), rng.choice([0.0, 0.0, 3.0, 6.0])) for _ in range(n)] for a in ("A0", "A1", "A2", "A3")}
    pool = [mk() for _ in range(64)]; obs = NS(t=0.0, emergencies=[], approaches={a: Ap(n // 2, 12.0) for a in ("A0", "A1", "A2", "A3")})
    for i in range(STEPS):
        arr = pool[i % 64]
        if hasattr(p, "arr") or True: p.arr = arr
        obs.t = float(i); t0 = time.perf_counter_ns(); p.step(obs, 1.0); lat.append((time.perf_counter_ns() - t0) / 1e3)
    lat.sort(); q = lambda x: lat[min(len(lat) - 1, int(x * (len(lat) - 1) + 0.5))]; return q(0.5), q(0.99), q(0.999), lat[-1]
names = ["act_sb", "va_g", "fva", "va_s", "va_t", "va_g_fe", "shell(va_g)", "mp_sm (v4)", "mpc"]
L = ["# Controller decision time (synthetic worst-case lists, %d steps per cell; python %s; microseconds per policy.step)" % (STEPS, sys.version.split()[0]), "", "| controller | vehicles/approach | p50 | p99 | p99.9 | max |", "|---|---|---|---|---|---|"]
for nme in names:
    for n in (5, 20, 60, 120):
        try: a, b, c, d = bench(nme, n); L.append("| %s | %d | %.1f | %.1f | %.1f | %.1f |" % (nme, n, a, b, c, d))
        except Exception as e: L.append("| %s | %d | error: %s | | | |" % (nme, n, str(e)[:60]))
open("BENCH_CONTROLLERS.md", "w", encoding="utf-8", newline="\n").write("\n".join(L) + "\n"); print("\n".join(L[:12]))
