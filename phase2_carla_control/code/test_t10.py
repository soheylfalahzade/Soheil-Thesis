"""Offline tests (no CARLA) for T10: exit_sense geometry on the real junction spec, and MaxPressure beta."""
import importlib.util, json, math, os, random, sys
from unittest import mock
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.modules.setdefault("carla", mock.MagicMock())
import exit_sense as es


def load(name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, name + ".py")); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m


v5, v6 = load("carla_runner_v5"), load("carla_runner_v6")
SPEC = json.load(open(os.path.join(HERE, "junction_spec_town05_idx14.json")))
pts = [p for i in SPEC["approaches"].values() for p in i["stop_xy"]]
CX, CY = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)


def t_corridor_geometry():
    cor = es.corridors(SPEC, CX, CY)
    for a, (th, d0, la, fx, fy) in cor.items():
        assert 15.0 < d0 < 23.0, (a, d0)                       # far stop line about 19 m from the centre
    assert abs(CX - 29.6) < 0.1 and abs(CY - 0.24) < 0.1


def t_counts_by_arm():
    V = [(60.0, 4.3, 0.0, 0.0),      # east arm, heading east, stopped  -> exit of A0
         (62.0, 3.0, 2.0, 8.0),      # east arm, heading east, moving   -> exit of A0 (all, not slow)
         (60.0, -4.0, 180.0, 0.0),   # east arm, heading west (incoming lane of A2) -> not an exit
         (0.0, -4.2, 180.0, 0.5),    # west arm, heading west, slow     -> exit of A2
         (30.0, 0.0, 0.0, 0.0),      # inside the box                   -> nothing
         (10.0, 4.0, 0.0, 0.0)]      # A0 entry queue                   -> nothing
    r = es.exit_counts(SPEC, CX, CY, V)
    assert r["A0"] == (1, 2), r
    assert r["A2"] == (1, 1), r
    assert r["A1"] == (0, 0) and r["A3"] == (0, 0), r
    assert es.exit_counts(SPEC, CX, CY, [(60.0 + 45.0, 4.3, 0.0, 0.0)])["A0"] == (0, 0)     # beyond the corridor length


def t_other_arms():
    r = es.exit_counts(SPEC, CX, CY, [(CX - 4.5, 55.0, 90.0, 0.0)])   # south/north arm heading +y: exit of A1 (heading 90)
    assert sum(c[1] for c in r.values()) <= 1


PH = {0: ("A0", "A2"), 1: ("A1", "A3")}


class Ap:
    def __init__(self, q): self.queue = q


class Obs:
    def __init__(self, t, qs): self.t, self.approaches, self.emergencies = t, {a: Ap(q) for a, q in qs.items()}, ()


def seq(seed, n=3000):
    r = random.Random(seed); q = dict(A0=3, A1=2, A2=2, A3=3); out = []
    for k in range(n):
        for a in q: q[a] = max(0, q[a] + r.choice((-1, 0, 0, 1)))
        out.append(Obs(float(k), dict(q)))
    return out


def run(pol, obs, exits=None):
    d = []
    for i, o in enumerate(obs):
        if exits is not None: pol.exit_q = exits[i]
        x = pol.step(o, 1.0); d.append((x.phase, bool(x.yellow)))
    return d


def t_beta_zero_identical_to_v5():
    for seed in range(4):
        o = seq(seed); ex = [{"A0": 5.0, "A1": 3.0, "A2": 0.0, "A3": 7.0}] * len(o)
        assert run(v5.MaxPressure(PH), o) == run(v6.MaxPressure(PH), o) == run(v6.MaxPressure(PH, beta=0.0), o, ex)   # exit_q ignored at beta 0


def t_beta_blocks_full_exit():
    p = v6.MaxPressure(PH, beta=1.0); assert p.wants_exit
    o = Obs(100.0, dict(A0=6, A2=6, A1=3, A3=3)); p.t = 50.0   # phase 0 has the long queues but its exits are full
    p.exit_q = {"A0": 7.0, "A2": 7.0, "A1": 0.0, "A3": 0.0}
    d = p.step(o, 1.0)
    assert d.pressure[0] == -2.0 and d.pressure[1] == 6.0, d.pressure
    q0 = v6.MaxPressure(PH, beta=0.0); q0.t = 50.0; q0.exit_q = dict(p.exit_q)
    assert q0.step(o, 1.0).pressure == {0: 12.0, 1: 6.0}


def t_mp_sm_reads_beta():
    os.environ["P7_MP_CFG"] = json.dumps(dict(min_green=10.0, max_green=60.0, margin=0.0, beta=1.0))
    p = v6.make_policy("mp_sm", dict(phases={"0": ["A0", "A2"], "1": ["A1", "A3"]}), None)
    assert p.beta == 1.0 and p.wants_exit
    os.environ["P7_MP_CFG"] = json.dumps(dict(min_green=10.0, max_green=60.0, margin=0.0))
    assert v6.make_policy("mp_sm", dict(phases={"0": ["A0"], "1": ["B0"]}), None).beta == 0.0


if __name__ == "__main__":
    bad = 0
    for n, f in sorted(globals().items()):
        if n.startswith("t_") and callable(f):
            try: f(); print("PASS", n)
            except Exception:
                import traceback; bad += 1; print("FAIL", n); traceback.print_exc()
    sys.exit(1 if bad else 0)
