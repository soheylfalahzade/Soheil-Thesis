"""Offline tests for E18 (zero CARLA / zero GPU): SafetyShell strict (0 violations under 50% fault rate) + TrustVA with min_d=0.0."""
import ast, importlib.util, os, sys, types
from dataclasses import dataclass
from unittest import mock
HERE = os.path.dirname(os.path.abspath(__file__))
sys.modules.setdefault("carla", mock.MagicMock())
for m in ("carla_adapter", "junction_controller", "perception_noise"):
    try: __import__(m)
    except Exception: sys.modules[m] = mock.MagicMock()
spec = importlib.util.spec_from_file_location("v16", os.path.join(HERE, "carla_runner_v16.py"))
V = importlib.util.module_from_spec(spec); sys.modules["v16"] = V; spec.loader.exec_module(V)

from junction_model import ApproachObs, JunctionObs

# 1. SafetyShell strict=True under EXTREME 50% faults (25% exc, 25% 300ms stall)
phases = {0: ("A0", "A2"), 1: ("A1", "A3")}
pof = {"A0": 0, "A2": 0, "A1": 1, "A3": 1}
inn = V.ActuatedVAG(phases, pof, min_green=6.684, max_green=30.0, emergency=False)
sh = V.SafetyShell(inn, dict(strict=True, p_exc=0.25, p_slow=0.25, slow_ms=300.0, deadline_ms=150.0, min_green=6.684), seed=42)
for t in range(500):
    sh.arr = {"A0": [(10.0, 0.0)] * (1 if (t // 10) % 2 == 0 else 0), "A1": [(10.0, 0.0)] * (1 if (t // 10) % 2 == 1 else 0), "A2": [], "A3": []}
    obs = JunctionObs(float(t), {a: ApproachObs(a, queue=len(sh.arr[a]), wait_s=float(t % 20)) for a in pof})
    sh.step(obs, 1.0)
st = sh.stats()["shell"]
print("SafetyShell strict stats (500 steps, 50% fault rate):", st["violations"], "failovers=", st["failovers"])
assert st["violations"] == dict(phase_jump=0, short_yellow=0, short_green=0), st["violations"]

# 2. TrustVA with min_d=0.0 really triggers fallback during blackout
import collections, random
tv = V.TrustVA(phases, pof, fuzzy=True, min_green=6.684, max_green=30.0, emergency=False)
tt = V.TrustVAThr(phases, pof, fuzzy=False, min_green=6.684, max_green=30.0, emergency=False)
noise = {"min_d": 0.0, "episodes": [[30.0, 100.0, {"p_miss": 1.0}]]}
rng1, h1 = random.Random(1), collections.deque()
rng2, h2 = random.Random(1), collections.deque()
for t in range(150):
    raw_arr = {"A0": [(5.0, 0.0), (12.0, 0.0)], "A1": [(6.0, 0.0)], "A2": [], "A3": []}
    obs = JunctionObs(float(t), {a: ApproachObs(a, queue=len(raw_arr[a]), wait_s=5.0) for a in pof})
    tv.arr = V._an_apply(raw_arr, float(t), noise, rng1, h1); tv.step(obs, 1.0)
    tt.arr = V._an_apply(raw_arr, float(t), noise, rng2, h2); tt.step(obs, 1.0)
print("TrustVA fuzzy (min_d=0.0):", tv.stats())
print("TrustVA crisp (min_d=0.0):", tt.stats())
assert tv.stats()["fallback_share"] > 0.35 and tt.stats()["fallback_share"] > 0.35
print("ALL E18 OFFLINE TESTS PASSED")