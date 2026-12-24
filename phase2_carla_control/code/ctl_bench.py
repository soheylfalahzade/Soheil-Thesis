"""Controller-only compute time (no CARLA, no detector): per-step microseconds of every controller variant."""
import os, random, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fuzzy_variants import VariantController
from junction_controller import FuzzyJunctionController
from junction_model import ApproachObs, EmergencyTrack, JunctionConfig, JunctionObs

APPS = ("A0", "A1", "A2", "A3")
cfg = lambda: JunctionConfig(name="J", phases={0: ("A0", "A2"), 1: ("A1", "A3")})
rng = random.Random(0)
N = 20000
seq = []
for i in range(N):
    em = (EmergencyTrack("a", "ambulance", "A0", 30.0, 0, 0.95, 5.0),) if (i // 200) % 5 == 4 else ()
    seq.append(JunctionObs(t=float(i), approaches={a: ApproachObs(a, rng.randint(0, 14), rng.random() * 40) for a in APPS}, emergencies=em))
mk = {"fuzzy (original)": lambda: FuzzyJunctionController(cfg(), phase0=0),
      "v1_mp_ev": lambda: VariantController(cfg(), "v1_mp_ev"), "v2_fuzzy_dq": lambda: VariantController(cfg(), "v2_fuzzy_dq"),
      "v3_fuzzy_tuned": lambda: VariantController(cfg(), "v3_fuzzy_tuned")}
print("controller step time, microseconds (%d steps, 20%% with an emergency vehicle)" % N)
print("%-18s %9s %9s %9s %9s" % ("controller", "mean", "p50", "p99", "max"))
for name, f in mk.items():
    c = f()
    ts = []
    for o in seq:
        t0 = time.perf_counter_ns()
        c.step(o, 1.0)
        ts.append((time.perf_counter_ns() - t0) / 1000.0)
    ts = ts[100:]
    s = sorted(ts)
    print("%-18s %9.1f %9.1f %9.1f %9.1f" % (name, sum(ts) / len(ts), s[len(s) // 2], s[int(0.99 * (len(s) - 1))], s[-1]))
