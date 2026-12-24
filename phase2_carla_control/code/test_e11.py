"""Offline tests (no CARLA) for E11/E12 runner additions: ScheduledMP, mp_sched policy, queue replacement in a frozen observation."""
import dataclasses, importlib.util, json, os, random, sys
from unittest import mock
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.modules.setdefault("carla", mock.MagicMock())


def load(name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, name + ".py")); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m


v6, v7 = load("carla_runner_v6"), load("carla_runner_v7")
PH = {0: ("A0", "A2"), 1: ("A1", "A3")}
A, B = dict(min_green=6.684, max_green=72.28), dict(min_green=10.0, max_green=60.0)


class Ap:
    def __init__(self, q): self.queue = q


class Obs:
    def __init__(self, t, qs): self.t, self.approaches, self.emergencies = t, {a: Ap(q) for a, q in qs.items()}, ()


def seq(seed, n=2500, lo=0, hi=4):
    r = random.Random(seed); q = dict(A0=2, A1=1, A2=2, A3=1); out = []
    for k in range(n):
        for a in q: q[a] = min(hi, max(lo, q[a] + r.choice((-1, 0, 0, 1))))
        out.append(Obs(float(k), dict(q)))
    return out


def run(pol, obs):
    d = []
    for o in obs:
        x = pol.step(o, 1.0); d.append((x.phase, bool(x.yellow)))
    return d


def t_low_load_equals_set_a():
    for s in range(3):
        o = seq(s, lo=0, hi=4)                                           # total queue <= 16
        p = v7.ScheduledMP(PH, A, B, theta_lo=100.0, theta_hi=200.0)     # load never above theta_lo -> w = 0
        assert run(p, o) == run(v6.MaxPressure(PH, min_green=A["min_green"], max_green=A["max_green"]), o) and p.w_mean == 0.0


def t_high_load_equals_set_b():
    for s in range(3):
        o = seq(s, lo=5, hi=9)                                           # total queue >= 20
        p = v7.ScheduledMP(PH, A, B, theta_lo=1.0, theta_hi=2.0)         # load above theta_hi from the start -> w = 1
        assert run(p, o) == run(v6.MaxPressure(PH, min_green=B["min_green"], max_green=B["max_green"]), o) and abs(p.w_mean - 1.0) < 1e-12


def t_interpolation_and_ema():
    p = v7.ScheduledMP(PH, A, B, theta_lo=10.0, theta_hi=20.0, tau=60.0)
    p.step(Obs(0.0, dict(A0=3, A1=3, A2=3, A3=3)), 1.0)                  # total 12 -> load 12 -> w = 0.2
    assert abs(p.w - 0.2) < 1e-12
    assert abs(p.min_green - (0.8 * 6.684 + 0.2 * 10.0)) < 1e-9 and abs(p.max_green - (0.8 * 72.28 + 0.2 * 60.0)) < 1e-9
    p.step(Obs(1.0, dict(A0=5, A1=5, A2=5, A3=5)), 1.0)                  # total 20: load = 12 + (1/60) * 8
    assert abs(p.load - (12 + 8 / 60.0)) < 1e-12


def t_policy_from_env_and_old_policies_unchanged():
    os.environ["E11_CFG"] = json.dumps(dict(a=A, b=B, theta_lo=5.0, theta_hi=9.0, tau=60.0))
    p = v7.make_policy("mp_sched", dict(phases={"0": ["A0", "A2"], "1": ["A1", "A3"]}), None)
    assert isinstance(p, v7.ScheduledMP) and p.lo == 5.0 and p.hi == 9.0
    os.environ["P7_MP_CFG"] = json.dumps(dict(min_green=10.0, max_green=60.0, margin=0.0))
    o = seq(1)
    q = v7.make_policy("mp_sm", dict(phases={"0": ["A0", "A2"], "1": ["A1", "A3"]}), None)
    assert run(q, o) == run(v6.MaxPressure(PH), o) == run(v7.MaxPressure(PH), o)


def t_queue_replacement_in_frozen_obs():
    from junction_model import ApproachObs, JunctionObs
    obs = JunctionObs(t=1.0, approaches={"A0": ApproachObs("A0", queue=7), "A2": ApproachObs("A2", queue=2)})
    new = dataclasses.replace(obs, approaches={**obs.approaches, "A0": dataclasses.replace(obs.approaches["A0"], queue=4)})
    assert new.approaches["A0"].queue == 4 and new.approaches["A2"].queue == 2 and obs.approaches["A0"].queue == 7


if __name__ == "__main__":
    bad = 0
    for n, f in sorted(globals().items()):
        if n.startswith("t_") and callable(f):
            try: f(); print("PASS", n)
            except Exception:
                import traceback; bad += 1; print("FAIL", n); traceback.print_exc()
    sys.exit(1 if bad else 0)
