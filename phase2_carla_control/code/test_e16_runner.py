"""Offline tests (no CARLA) for runner v14: noise episodes, TOD plan, fuzzy passage, fuzzy emergency preemption, trust supervisor, safety shell, demand helpers, latency stats."""
import collections, difflib, importlib.util, json, math, os, random, sys, types
from types import SimpleNamespace as NS
from unittest import mock
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
def load():
    sys.modules.setdefault("carla", mock.MagicMock())
    for m in ("carla_adapter", "junction_controller", "perception_noise"):
        try: __import__(m)
        except Exception: sys.modules[m] = mock.MagicMock()
    try: import junction_model
    except Exception:
        from dataclasses import dataclass
        jm = types.ModuleType("junction_model"); jm.EMERGENCY_CLASSES = ("ambulance",)
        @dataclass
        class Decision:
            t: float; phase: int; yellow: bool; mode: str; reason: str; a: dict; b: tuple; c: tuple
        jm.Decision = Decision; sys.modules["junction_model"] = jm
    spec = importlib.util.spec_from_file_location("carla_runner_v14", os.path.join(HERE, "carla_runner_v14.py")); m = importlib.util.module_from_spec(spec); sys.modules["carla_runner_v14"] = m; spec.loader.exec_module(m); return m
R = load()
PH = {0: ("A0", "A2"), 1: ("A1", "A3")}; PO = {a: p for p, apps in PH.items() for a in apps}
KW = dict(min_green=6.684, max_green=72.28, emergency=False)
VAKW = dict(passage=3.0, det_range=50.0, dz_protect=True, opp_eta=10.0)
class Ap:
    def __init__(self, q=0, w=0.0): self.queue, self.wait_s = q, w
def obs(t=0.0, q=None, w=None, em=None):
    q, w = q or {}, w or {}; return NS(t=t, approaches={a: Ap(q.get(a, 0), w.get(a, 0.0)) for a in ("A0", "A1", "A2", "A3")}, emergencies=em or [])
def run(p, steps, mk):
    out = []
    for i in range(steps):
        o, arr = mk(i); p.arr = arr; d = p.step(o, 1.0); out.append((d.phase, bool(d.yellow)))
    return out
def first_yellow(seq): return next((i for i, (ph, y) in enumerate(seq) if y), None)

def t_patch_additive():
    s13 = open(os.path.join(HERE, "carla_runner_v13.py"), encoding="utf-8").read(); s14 = open(os.path.join(HERE, "carla_runner_v14.py"), encoding="utf-8").read()
    assert not [l for l in difflib.unified_diff(s13.splitlines(), s14.splitlines(), lineterm="", n=0) if l.startswith("-") and not l.startswith("---")]
    for k in ("lat_step_ms", "SafetyShell", "TrustVA", "_FuzzyEM", "WebsterTOD", "--demand-plan", "--shell", "_weighted_sps(_sps0"): assert k in s14, k
def t_noise_episodes():
    arr = {"A0": [(5.0, 0.0), (30.0, 5.0)], "A1": [(20.0, 4.0)]}; rng = random.Random(0)
    cfg = {"min_d": 9.0, "episodes": [[10.0, 20.0, {"p_miss": 1.0}]]}
    assert R._an_apply(arr, 5.0, cfg, rng, collections.deque()) == arr                     # outside the episode: identity
    out = R._an_apply(arr, 12.0, cfg, rng, collections.deque()); assert out == {"A0": [(5.0, 0.0)]}, out    # inside: everything beyond 9 m dropped, the stop-bar zone is kept
    assert R._an_apply(arr, 20.0, cfg, rng, collections.deque()) == arr                    # episode end is exclusive
    h = collections.deque(); [R._an_apply(arr, float(t), {"delay_s": 2.0}, rng, h) for t in range(50)]; assert len(h) <= 4   # history stays bounded
def t_webster_tod():
    p = R.WebsterTOD(plan=[[0, 10, 8], [50, 20, 6]]); sw = []; prev = False
    for i in range(120):
        d = p.step(NS(t=float(i)), 1.0)
        if d.yellow and not prev: sw.append((i, d.phase))
        prev = d.yellow
    assert sw[0] == (9, 0), sw                                                              # first plan: 10 s green of phase 0
    late = [s for s in sw if s[0] > 60]; assert late and late[0][1] in (0, 1)
    p0 = [y[0] - x[0] for x, y in zip(sw, sw[1:]) if x[1] == 1 and x[0] > 55]; p1 = [y[0] - x[0] for x, y in zip(sw, sw[1:]) if x[1] == 0 and x[0] > 55]
    assert p0 and p1 and all(v == 23 for v in p0) and all(v == 9 for v in p1), (sw, p0, p1)       # after t=50: phase 0 gets 20 s green (+3 s yellow), phase 1 gets 6 s (+3 s)
def t_fuzzy_passage():
    p = R.FuzzyVA(PH, PO, **KW, **VAKW)
    idle = p.factor(obs()); assert abs(idle - 1.0) < 0.35, idle
    p.arr = {"A0": [(10.0, 5.0), (20.0, 6.0), (30.0, 6.0), (40.0, 7.0)]}; dense = p.factor(obs()); assert dense > 1.2, dense
    p.arr = {}; pressed = p.factor(obs(w={"A1": 40.0}, q={"A1": 8})); assert pressed < 0.65, pressed
    assert R.FuzzyVA(PH, PO, g_min=0.4, g_max=1.6, **KW, **VAKW).g_min == 0.4
    seq = run(p, 30, lambda i: (obs(w={"A1": 40.0}), {"A1": [(3.0, 0.0)]})); assert first_yellow(seq) is not None
def em(conf, d, v, t_in_phase=20.0, n_cur=0):
    p = R.ActuatedVAGFE(PH, PO, **dict(KW, emergency=True), **VAKW); p.t = t_in_phase; p.ev = ("A1", d, v)
    p.arr = {"A0": [(10.0 + 5 * k, 5.0) for k in range(n_cur)], "A1": [(d, v)]}
    tr = NS(conf=conf, track_age_s=2.0, cls="ambulance", approach="A1")
    return p, p.step(obs(em=[tr]), 1.0)
def t_fuzzy_em():
    p, d = em(0.95, 100.0, 8.0); assert not d.yellow and "emergency" not in d.reason and p._defer == 1     # slack 6 s > margin 3 s: wait, normal logic runs
    p, d = em(0.95, 70.0, 8.0); assert d.yellow and d.reason.startswith("emergency[")                       # slack 2.25 s <= 3 s: preempt now
    p, d = em(0.95, 80.0, 8.0); slack_hi = d.reason.startswith("emergency")                                                          # eta 10, slack 3.5 > 3 -> deferred
    p, d2 = em(0.65, 80.0, 8.0); assert (not slack_hi) and d2.reason.startswith("emergency")                                         # low confidence widens the margin (about 5.5 s): preempt
    p, d = em(0.95, 100.0, 8.0, n_cur=6); assert not d.yellow                                                # costly cross flow: even later
    p = R.ActuatedVAGFE(PH, PO, **dict(KW, emergency=True), **VAKW); p.t = 20.0; p.arr = {}; tr = NS(conf=0.95, track_age_s=2.0, cls="ambulance", approach="A1")
    assert p.step(obs(em=[tr]), 1.0).yellow                                                                  # no ambulance state fed: behaves like the crisp rule
    p = R.ActuatedVAGFE(PH, PO, **dict(KW, emergency=True), **VAKW); p.t = 20.0; p.ev = ("A0", 30.0, 8.0); p.arr = {}; tr = NS(conf=0.95, track_age_s=2.0, cls="ambulance", approach="A0")
    d = p.step(obs(em=[tr]), 1.0); assert (not d.yellow) and d.reason.startswith("emergency[") and p._trig   # ambulance phase already green: hold at once
    low = NS(conf=0.4, track_age_s=2.0, cls="ambulance", approach="A1"); p, d = em(0.4, 10.0, 8.0); assert "emergency" not in d.reason         # untrusted track ignored
def consistent(i, qa=None):
    return obs(), {}
def t_trust_supervisor():
    rnd = random.Random(5)
    def mk(i):
        arr = {a: [(rnd.uniform(1, 45), rnd.choice([0.0, 0.0, 3.0, 6.0])) for _ in range(rnd.randint(0, 4))] for a in ("A0", "A1", "A2", "A3")}
        q = {a: sum(1 for d, v in arr[a] if v < 0.5 and d <= 35.0) for a in arr}; return obs(q=q), arr
    seqs = {}
    for name, cls, kw in (("va_g", R.ActuatedVAG, {}), ("va_s", R.TrustVA, {}), ("va_t", R.TrustVAThr, {})):
        rnd.seed(5); p = cls(PH, PO, **KW, **VAKW, **kw); seqs[name] = run(p, 400, mk)
    assert seqs["va_s"] == seqs["va_g"] == seqs["va_t"]                                                       # consistent sensors: trust 1, identical to va_g
    for cls, nm in ((R.TrustVA, "fuzzy"), (R.TrustVAThr, "crisp")):
        p = cls(PH, PO, **KW, **VAKW); seq = run(p, 40, lambda i: (obs(q={"A1": 5}), {}))                     # advance detector dead, queue detector sees 5 vehicles on A1
        fy = first_yellow(seq); assert fy is not None and fy < 20, (nm, fy)
        g = R.ActuatedVAG(PH, PO, **KW, **VAKW); assert first_yellow(run(g, 40, lambda i: (obs(q={"A1": 5}), {}))) is None   # plain va_g is blind until its 40 s guard
    p = R.TrustVA(PH, PO, **KW, **VAKW); run(p, 40, lambda i: (obs(q={"A1": 5}), {})); st = p.stats(); assert st["fallback_share"] > 0.3 and st["trust_mean"] < 0.8, st
def t_safety_shell():
    class Inner(R.FixedTime):
        pass
    sh = R.SafetyShell(Inner(green=10.0), {}, 1); prev = None; seq = []
    for i in range(300): d = sh.step(NS(t=float(i)), 1.0); seq.append((d.phase, d.yellow))
    ref = Inner(green=10.0); assert seq == [(lambda x: (x.phase, x.yellow))(ref.step(NS(t=float(i)), 1.0)) for i in range(300)]    # transparent without faults
    st = sh.stats()["shell"]; assert st["failovers"] == 0 and sum(st["violations"].values()) == 0 and st["policy_ms"]["n"] == 300, st
    for cfg in (dict(p_exc=1.0), dict(p_exc=0.3), dict(p_slow=0.3, slow_ms=500.0, deadline_ms=150.0), dict(p_exc=0.1, p_slow=0.1, slow_ms=500.0)):
        sh = R.SafetyShell(Inner(green=10.0), cfg, 3); ys = []
        for i in range(600): d = sh.step(NS(t=float(i)), 1.0); ys.append((d.phase, d.yellow))
        st = sh.stats()["shell"]; assert st["failovers"] > 0 and st["violations"]["phase_jump"] == 0, (cfg, st)
        assert all(ph in (0, 1) for ph, _ in ys) and any(ph == 1 for ph, _ in ys) and any(ph == 0 for ph, _ in ys), cfg            # the junction keeps cycling safely
    sh = R.SafetyShell(R.ActuatedVAG(PH, PO, **KW, **VAKW), {}, 1); sh.arr = {"A0": [(3.0, 0.0)]}; assert sh.inner.arr == {"A0": [(3.0, 0.0)]} and sh.wants_arr and hasattr(sh, "queue_len") is False
def t_demand_helpers():
    spec = {"approaches": {"A0": dict(yaw=0.0, stop_xy=[[0.0, 0.0], [0.0, 3.0]]), "A1": dict(yaw=90.0, stop_xy=[[3.0, 0.0]])}}
    L = lambda x, y, yaw: NS(location=NS(x=x, y=y), rotation=NS(yaw=yaw))
    sps = [L(-60.0, 1.5, 0.0), L(-60.0, 40.0, 0.0), L(3.0, -50.0, 90.0), L(50.0, 1.5, 180.0), L(-10.0, 1.5, 0.0)]
    m = R._sp_approach_map(spec, sps); assert m == {0: "A0", 2: "A1"}, m                                      # off-axis, wrong heading and too-close points are not mapped
    dp = [(0.0, {"A0": 3, "A1": 1}), (100.0, {"A0": 1, "A1": 4})]
    a = R._weighted_sps(sps, m, dp, 10.0); b = R._weighted_sps(sps, m, dp, 150.0)
    assert [x for x in a].count(sps[0]) == 3 and a.count(sps[2]) == 1 and b.count(sps[0]) == 1 and b.count(sps[2]) == 4
def t_latency_stats():
    s = R._lat_stats([float(i) for i in range(1, 101)]); assert s["n"] == 100 and abs(s["p50"] - 50) <= 1 and s["p99"] >= 98 and s["max"] == 100 and R._lat_stats([]) is None
if __name__ == "__main__":
    ts = [(k, v) for k, v in sorted(globals().items()) if k.startswith("t_") and callable(v)]
    for k, v in ts: v(); print("ok", k)
    print("ALL %d TESTS PASSED" % len(ts))
