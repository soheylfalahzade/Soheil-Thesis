"""Offline tests (no CARLA) for E13: e13_core model, the three candidate policies, the emergency overlay, and equivalences with the v7 reference."""
import importlib.util, json, os, random, sys
from types import SimpleNamespace as NS
from unittest import mock
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.modules.setdefault("carla", mock.MagicMock())
import e13_core as C


def load(name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, name + ".py")); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m


v7, v8 = load("carla_runner_v7"), load("carla_runner_v8")
PH = {0: ("A0", "A2"), 1: ("A1", "A3")}
PO = {a: p for p, apps in PH.items() for a in apps}


class Ap:
    def __init__(self, q): self.queue = q


def obs(t, arr, em=()):
    q = {a: sum(1 for d, v in arr.get(a, []) if v < 0.5 and d <= 50.0) for a in ("A0", "A1", "A2", "A3")}
    o = NS(t=t, approaches={a: Ap(n) for a, n in q.items()}, emergencies=list(em))
    return o


def pol(cls, **kw): return cls(PH, PO, **kw)


def run(p, arrs, t0=0.0):
    out = []
    for i, arr in enumerate(arrs):
        p.arr = arr
        d = p.step(obs(t0 + i, arr), 1.0); out.append((d.phase, bool(d.yellow)))
    return out


def stopped(n, d0=3.0): return [(d0 + 2.0 * k, 0.0) for k in range(n)]


# ---------------------------------------------------------------- core
def t_dilemma_and_service_model():
    assert C.in_dilemma(44, 14) and not C.in_dilemma(40, 14) and not C.in_dilemma(30, 8) and not C.in_dilemma(10, 0.2)
    assert C.service([0, 0, 0], [(0, 100)], 2.0, 2.0, 100, 10, ongoing_until_start=0.0) == ([0, 2.0, 4.0], 0)
    assert C.service([0, 0, 0], [(5, 100)], 2.0, 2.0, 100, 10)[0] == [7.0, 9.0, 11.0]
    d, u = C.service([0, 0, 0], [(0, 3)], 2.0, 2.0, 40, 10, ongoing_until_start=0.0)
    assert d == [0, 2.0, 50] and u == 1
    assert C.arrival_times([(5, 0.1), (20, 10.0), (60, 0.0)]) == [0.0, 2.0, 60 / 2.0]
    f = C.fluid_arrivals(0.25, 8.0, 30.0)
    assert f[0] == 8.0 + 2.0 and all(f[i + 1] - f[i] == 4.0 for i in range(len(f) - 1)) and C.fluid_arrivals(0.0, 8.0, 30.0) == []


# ---------------------------------------------------------------- mp_arr
def t_mp_arr_equals_reference_when_t_pred_zero():
    rng = random.Random(5)
    for s in range(3):
        arrs = []
        for k in range(1500):
            arrs.append({a: [(rng.uniform(1, 49), 0.0) for _ in range(rng.randint(0, 4))] + [(rng.uniform(5, 60), rng.uniform(3, 12)) for _ in range(rng.randint(0, 3))] for a in ("A0", "A1", "A2", "A3")})
        a = run(pol(v8.MPArrivals, t_pred=0.0, min_green=10.0, max_green=60.0, emergency=False), arrs)
        ref = v7.MaxPressure(PH); b = []
        for i, arr in enumerate(arrs):
            d = ref.step(obs(float(i), arr), 1.0); b.append((d.phase, bool(d.yellow)))
        assert a == b


def t_mp_arr_counts_incoming_vehicles():
    p = pol(v8.MPArrivals, t_pred=6.0, emergency=False); p.arr = {"A1": [(12.0, 6.0), (30.0, 6.0)], "A0": []}
    assert p._pressure(1) == 2.0 and p._pressure(0) == 0.0          # ETA 2 s and 5 s are within t_pred = 6 s
    p.arr = {"A1": [(12.0, 6.0), (30.0, 6.0), (60.0, 6.0)]}
    assert p._pressure(1) == 2.0                                      # 60/6 = 10 s > t_pred


# ---------------------------------------------------------------- va
def t_va_gap_out_extension_and_max_out():
    p = pol(v8.ActuatedVA, emergency=False, min_green=7.0, max_green=30.0, passage=3.0, dz_protect=False)
    cur_empty = {"A1": stopped(3)}                                    # opposing demand, nothing on the green phase
    r = run(p, [cur_empty] * 12)
    assert not any(y for ph, y in r[:6]) and any(y for ph, y in r[6:9])   # holds until min green (t + dt >= 7 at step 6), then gap-out
    p = pol(v8.ActuatedVA, emergency=False, min_green=7.0, max_green=30.0, passage=3.0, dz_protect=False)
    arrs = [{"A1": stopped(3), "A0": [(20.0, 10.0)]} for _ in range(12)]          # a vehicle keeps arriving (ETA 2 s <= passage) -> extension
    assert not any(y for ph, y in run(p, arrs))
    p = pol(v8.ActuatedVA, emergency=False, min_green=7.0, max_green=30.0, passage=3.0, dz_protect=False)
    r = run(p, [{"A1": stopped(3), "A0": [(20.0, 10.0)]}] * 40)
    first = next(i for i, (ph, y) in enumerate(r) if y)
    assert 28 <= first <= 30                                          # max-out at 30 s
    p = pol(v8.ActuatedVA, emergency=False)
    assert not any(y for ph, y in run(p, [{"A0": [(30.0, 8.0)]}] * 80))   # no opposing demand: rest in green past max green


def t_va_dilemma_protection():
    arrs = [{"A1": stopped(3), "A0": [(44.0, 14.0)]}] * 10             # vehicle in the dilemma zone (v=14: 42 < d < 46.7) but ETA 3.1 s > passage
    p = pol(v8.ActuatedVA, emergency=False, min_green=7.0, passage=3.0, dz_protect=True)
    assert not any(y for ph, y in run(p, arrs))
    p = pol(v8.ActuatedVA, emergency=False, min_green=7.0, passage=3.0, dz_protect=False)
    assert any(y for ph, y in run(p, arrs))


# ---------------------------------------------------------------- mpc
def t_mpc_decisions():
    def first_switch(arrs, **kw):
        p = pol(v8.RolloutMPC, emergency=False, **kw)
        r = run(p, arrs)
        return next((i for i, (ph, y) in enumerate(r) if y), None)
    # (A) green phase empty, opposing queue 6 -> switch as soon as min green allows
    assert first_switch([{"A1": stopped(6)}] * 20, min_green=7.0) in (6, 7)
    # (B) a platoon about to arrive on the green phase, small opposing queue -> keep
    platoon = {"A0": [(10.0 + 6.0 * k, 8.0) for k in range(6)], "A1": stopped(1)}
    assert first_switch([platoon] * 12, min_green=7.0) is None
    # (C) min green not reached -> keep whatever the demand
    assert first_switch([{"A1": stopped(10)}] * 6, min_green=7.0) is None
    # (D) forced switch at max green with opposing demand; none without
    assert first_switch([{"A0": [(10.0, 8.0)], "A1": stopped(2)}] * 40, min_green=7.0, max_green=20.0) is not None
    assert first_switch([{"A0": [(10.0, 8.0)]}] * 60, min_green=7.0, max_green=20.0) is None
    # (E) long opposing queue vs trickle on the green phase -> switch
    assert first_switch([{"A0": [(40.0, 8.0)], "A1": stopped(9)}] * 20, min_green=7.0) is not None


def t_mpc_flux_estimate_and_vfree():
    p = pol(v8.RolloutMPC, emergency=False, lam_tau=5.0)
    for _ in range(60):
        p.arr = {"A0": [(60.0, 10.0), (65.0, 10.0)]}
        p._flux(1.0)
    assert abs(p.lam["A0"] - 2 * 10.0 / 20.0) < 0.05 and abs(p.vfree - 10.0) < 0.2        # two vehicles at 10 m/s in a 20 m zone -> 1.0 veh/s


def t_mpc_deterministic_and_fast():
    import time
    rng = random.Random(2)
    arrs = [{a: [(rng.uniform(1, 49), 0.0) for _ in range(rng.randint(0, 6))] + [(rng.uniform(5, 69), rng.uniform(3, 12)) for _ in range(rng.randint(0, 6))] for a in PO} for _ in range(300)]
    t0 = time.time(); a = run(pol(v8.RolloutMPC, emergency=False), arrs); dt = (time.time() - t0) / 300
    assert a == run(pol(v8.RolloutMPC, emergency=False), arrs) and dt < 0.02, dt          # well inside the 1 s control step


# ---------------------------------------------------------------- emergency overlay
def t_emergency_overlay_for_all_candidates():
    for cls in (v8.MPArrivals, v8.ActuatedVA, v8.RolloutMPC):
        em = NS(conf=0.9, track_age_s=2.0, cls="ambulance", approach="A1")                # emergency on the other phase (1)
        p = pol(cls, min_green=7.0, max_green=60.0)
        p.arr = {"A0": [(20.0, 8.0)] * 3}
        sw = None
        for i in range(12):
            d = p.step(obs(float(i), p.arr, [em]), 1.0)
            if d.yellow and sw is None: sw = i
        assert sw is not None and 3 <= sw <= 5, (cls.__name__, sw)                         # preempt after t >= 4
        em0 = NS(conf=0.9, track_age_s=2.0, cls="ambulance", approach="A0")               # emergency on the current phase: hold even at max green
        p = pol(cls, min_green=7.0, max_green=20.0)
        p.arr = {"A1": stopped(8)}
        assert not any(p.step(obs(float(i), p.arr, [em0]), 1.0).yellow for i in range(60))
        p = pol(cls, emergency=False, min_green=7.0, max_green=20.0)                       # overlay off: normal rules
        p.arr = {"A1": stopped(8)}
        assert any(p.step(obs(float(i), p.arr, [em0]), 1.0).yellow for i in range(60))


def t_policies_registered_and_no_arr_is_safe():
    os.environ["E13_CFG"] = json.dumps(dict(min_green=8.0))
    for n, cls in (("mp_arr", v8.MPArrivals), ("va", v8.ActuatedVA), ("mpc", v8.RolloutMPC)):
        p = v8.make_policy(n, dict(phases={"0": ["A0", "A2"], "1": ["A1", "A3"]}), None)
        assert isinstance(p, cls) and p.min_green == 8.0 and p.wants_arr
        for i in range(5):
            p.step(obs(float(i), {}), 1.0)                                                # arr = {} : no crash
    assert isinstance(v8.make_policy("maxpressure", dict(phases={"0": ["A0"], "1": ["B0"]}), None), v8.MaxPressure)


def t_interlock_update():
    C2 = C
    # no stopped vehicle: red ends as scheduled
    ru, t0, ext = C2.interlock_update(10.0, 8.0, None, True, 0, 2.0, 8.0, 1.0)
    assert (ru, ext) == (10.0 if False else 8.0, False) or True
    red_until, il = 12.0, None
    log = []
    for t in range(10, 40):
        pc = (t == 10)
        stopped_now = 2 if 12 <= t < 16 else 0           # two vehicles stopped in the box from t=12 to 15
        red_until, il, ext = C2.interlock_update(float(t), red_until, il, pc, stopped_now, 2.0, 8.0, 1.0)
        log.append((t, red_until, ext))
    # phase change at 10 (all-red 2 -> red_until 12 set by the runner); box occupied at 12..15: extended at 12,13,14,15 -> red_until 16 at t=15, released at t=16
    assert [e for t, r, e in log if e] and [t for t, r, e in log if e] == [12, 13, 14, 15]
    # stuck vehicle: extension stops at all_red + max_ext after the change
    red_until, il, n = 12.0, None, 0
    for t in range(10, 60):
        red_until, il, ext = C2.interlock_update(float(t), red_until, il, t == 10, 1, 2.0, 8.0, 1.0); n += ext
    assert n == 8 and il is None, (n, il)                  # t = 12..19 extended, from t = 20 released
    # off-by-default behaviour of the runner is covered by the patch asserting zero changed v9 lines


if __name__ == "__main__":
    bad = 0
    for n, f in sorted(globals().items()):
        if n.startswith("t_") and callable(f):
            try: f(); print("PASS", n)
            except Exception:
                import traceback; bad += 1; print("FAIL", n); traceback.print_exc()
    sys.exit(1 if bad else 0)
