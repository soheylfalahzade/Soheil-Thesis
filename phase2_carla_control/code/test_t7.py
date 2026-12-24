"""Offline test (no CARLA): MaxPressure with margin 0.0 is identical to the v4 rule; margin > 0 switches less; mp_sm reads P7_MP_CFG."""
import importlib.util, json, os, random, sys, types
from unittest import mock
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.modules.setdefault("carla", mock.MagicMock())


def load(name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, name + ".py")); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m


v4, v5 = load("carla_runner_v4"), load("carla_runner_v5")
PH = {0: ("A0", "A1"), 1: ("B0", "B1")}


class Ap:
    def __init__(self, q): self.queue = q


class Obs:
    def __init__(self, t, qs): self.t, self.approaches, self.emergencies = t, {a: Ap(q) for a, q in qs.items()}, ()


def seq(seed, n=3000):
    r = random.Random(seed); q = dict(A0=3, A1=2, B0=2, B1=3); out = []
    for k in range(n):
        for a in q: q[a] = max(0, q[a] + r.choice((-1, 0, 0, 1)))
        out.append(Obs(float(k), dict(q)))
    return out


def run(pol, obs):
    d = []
    for o in obs:
        x = pol.step(o, 1.0); d.append((x.phase, bool(x.yellow)))
    return d


def t_margin_zero_identical_to_v4():
    for seed in range(5):
        o = seq(seed)
        assert run(v4.MaxPressure(PH), o) == run(v5.MaxPressure(PH), o) == run(v5.MaxPressure(PH, margin=0.0), o)
        assert run(v4.MaxPressure(PH, min_green=6.684, max_green=72.28), o) == run(v5.MaxPressure(PH, min_green=6.684, max_green=72.28), o)


def t_margin_reduces_switching():
    o = seq(1)
    sw = lambda d: sum(1 for i in range(1, len(d)) if d[i][0] != d[i - 1][0])
    s = [sw(run(v5.MaxPressure(PH, margin=m), o)) for m in (0.0, 1.0, 3.0, 6.0)]
    assert s[0] >= s[1] >= s[2] >= s[3] and s[0] > s[3], s


def t_mp_sm_policy_reads_env():
    os.environ["P7_MP_CFG"] = json.dumps(dict(min_green=12.0, max_green=44.0, margin=2.5))
    p = v5.make_policy("mp_sm", dict(phases={"0": ["A0", "A1"], "1": ["B0", "B1"]}), None)
    assert isinstance(p, v5.MaxPressure) and (p.min_green, p.max_green, p.margin) == (12.0, 44.0, 2.5)
    assert isinstance(v5.make_policy("maxpressure", dict(phases={"0": ["A0"], "1": ["B0"]}), None), v5.MaxPressure)


if __name__ == "__main__":
    bad = 0
    for n, f in sorted(globals().items()):
        if n.startswith("t_") and callable(f):
            try: f(); print("PASS", n)
            except Exception as e:
                import traceback; bad += 1; print("FAIL", n); traceback.print_exc()
    sys.exit(1 if bad else 0)
