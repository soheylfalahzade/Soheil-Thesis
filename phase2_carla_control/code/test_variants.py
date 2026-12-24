"""Offline tests for fuzzy_variants (no CARLA, no GPU). The toy_sim smoke test runs only if toy_sim imports."""
import os, random, sys, traceback
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from fuzzy_variants import VariantController, build_pressure_tsk_p, V3_DEFAULT, make_toy_policy
from junction_controller import build_pressure_tsk, FuzzyJunctionController
from junction_model import ApproachObs, EmergencyTrack, JunctionConfig, JunctionObs

APPS = ("A0", "A1", "A2", "A3")
PH = {0: ("A0", "A2"), 1: ("A1", "A3")}


def cfg():
    return JunctionConfig(name="J", phases=dict(PH))


def obs(t, q=None, w=None, em=()):
    q, w = q or {}, w or {}
    return JunctionObs(t=float(t), approaches={a: ApproachObs(a, q.get(a, 0), w.get(a, 0.0)) for a in APPS},
                       emergencies=tuple(em))


def run(c, n, f, dt=1.0):
    return [c.step(f(i * dt), dt) for i in range(n)]


def t_v3_default_equals_original():
    a, b = build_pressure_tsk(), build_pressure_tsk_p(V3_DEFAULT)
    for q in [i / 40 for i in range(0, 41)]:
        for w in (0.0, 0.2, 0.5, 0.9, 1.0):
            for d in (0.0, 0.4, 0.7, 1.0):
                x = {"queue": q, "wait": w, "down": d}
                assert abs(a.infer(x) - b.infer(x)) < 1e-9, (x, a.infer(x), b.infer(x))


def t_v3_default_controller_equals_v0():
    rng = random.Random(1)
    seq = [{x: rng.randint(0, 20) for x in APPS} for _ in range(300)]
    c0, c3 = FuzzyJunctionController(cfg(), phase0=0), VariantController(cfg(), "v3_fuzzy_tuned")
    for i, q in enumerate(seq):
        d0, d3 = c0.step(obs(i, q), 1.0), c3.step(obs(i, q), 1.0)
        assert (d0.phase, d0.yellow) == (d3.phase, d3.yellow), i


def t_v1_matches_maxpressure_rule():
    """Reference: the CARLA MaxPressure policy (carla_runner._Machine + MaxPressure), copied here."""
    class Ref:
        def __init__(self):
            self.phase, self.t, self.yel, self.pend = 0, 0.0, 0.0, None
        def adv(self, dt, want):
            if self.yel > 0.0:
                self.yel -= dt
                if self.yel <= 1e-9:
                    self.phase, self.pend, self.yel, self.t = self.pend, None, 0.0, 0.0
                    return self.phase, False
                return self.phase, True
            self.t += dt
            if want is not None and want != self.phase:
                self.pend, self.yel = want, 3.0
                return self.phase, True
            return self.phase, False
        def step(self, q, dt):
            pr = {p: float(sum(q[a] for a in apps)) for p, apps in PH.items()}
            want = None
            if self.yel <= 0.0:
                cur, oth = self.phase, 1 - self.phase
                if self.t + dt >= 60.0 or (self.t + dt >= 10.0 and pr[oth] > pr[cur]):
                    want = oth
            return self.adv(dt, want)
    rng = random.Random(7)
    ref, c = Ref(), VariantController(cfg(), "v1_mp_ev")
    for i in range(600):
        hi = rng.choice((1, 3, 8))
        q = {x: rng.randint(0, hi) for x in APPS}
        d = c.step(obs(i, q), 1.0)
        assert ref.step(q, 1.0) == (d.phase, d.yellow), i


def t_v2_switch_on_one_vehicle_and_hold_on_tie():
    ds = run(VariantController(cfg(), "v2_fuzzy_dq"), 16, lambda t: obs(t, q={"A0": 2, "A1": 3}))
    y = next(i for i, d in enumerate(ds) if d.yellow)
    assert y == 9, y            # min green 10 s -> first possible switch at step 9
    ds = run(VariantController(cfg(), "v2_fuzzy_dq"), 40, lambda t: obs(t, q={"A0": 3, "A1": 3}))
    assert not any(d.yellow for d in ds)


def t_v2_full_downstream_blocks_small_lead():
    c = VariantController(cfg(), "v2_fuzzy_dq")
    c._downstream = lambda a, t: 1.0 if a in ("A1", "A3") else 0.0
    ds = run(c, 30, lambda t: obs(t, q={"A0": 2, "A1": 3}))
    assert not any(d.yellow for d in ds)


def t_v2_large_lead_switches_even_if_full():
    c = VariantController(cfg(), "v2_fuzzy_dq")
    c._downstream = lambda a, t: 1.0 if a in ("A1", "A3") else 0.0
    ds = run(c, 30, lambda t: obs(t, q={"A0": 0, "A1": 12}))
    assert any(d.yellow for d in ds)


def t_max_green_all_variants():
    for v in ("v1_mp_ev", "v2_fuzzy_dq", "v3_fuzzy_tuned"):
        ds = run(VariantController(cfg(), v), 70, lambda t: obs(t, q={"A0": 18, "A2": 18, "A1": 4, "A3": 4}))
        y = next((i for i, d in enumerate(ds) if d.yellow), None)
        assert y in (59, 60), (v, y)


def t_emergency_layer_identical_to_v0():
    em = [EmergencyTrack("a", "ambulance", "A1", 30.0, 0, 0.95, 5.0)]
    for v in ("v1_mp_ev", "v2_fuzzy_dq", "v3_fuzzy_tuned"):
        c0, c = FuzzyJunctionController(cfg(), phase0=0), VariantController(cfg(), v)
        for i in range(10):
            a, b = c0.step(obs(i, em=em), 1.0), c.step(obs(i, em=em), 1.0)
            assert (a.phase, a.yellow, a.reason) == (b.phase, b.yellow, b.reason), (v, i)


def t_bad_params_rejected():
    for v, p in (("v3_fuzzy_tuned", {"q_scale": 3.0}), ("v3_fuzzy_tuned", {"low_free": 0.9, "med_free": 0.5}),
                 ("v3_fuzzy_tuned", {"nope": 1.0}), ("v2_fuzzy_dq", {"switch_thr": 1.5}),
                 ("v3_fuzzy_tuned", {"min_green": 30.0, "max_green": 20.0})):
        try:
            VariantController(cfg(), v, p)
        except ValueError:
            continue
        raise AssertionError(("accepted", v, p))


def t_toy_smoke():
    try:
        import toy_sim
    except Exception as e:
        print("   (toy_sim not importable here: %s) skipped" % e)
        return
    sc = toy_sim.Scenario(duration_s=120.0, n_emergency=2)
    for v in ("v1_mp_ev", "v2_fuzzy_dq", "v3_fuzzy_tuned"):
        m, _ = toy_sim.run_sim(make_toy_policy(v, seed=0), sc, 0)
        assert "ord_delay_s" in m and m["ord_delay_s"] == m["ord_delay_s"], v


if __name__ == "__main__":
    tests = [(n, f) for n, f in sorted(globals().items()) if n.startswith("t_") and callable(f)]
    bad = 0
    for n, f in tests:
        try:
            f(); print("PASS", n)
        except Exception:
            bad += 1; print("FAIL", n); traceback.print_exc()
    print("%d tests, %d failed" % (len(tests), bad))
    sys.exit(1 if bad else 0)
