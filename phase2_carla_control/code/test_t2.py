"""Offline tests for T2 (fairness between same-priority emergency vehicles in opposite phases)."""
import dataclasses, json, os, sys, traceback
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import golden_gen
import t2_scenarios as T
from junction_controller import FuzzyJunctionController
from junction_model import ApproachObs, EmergencyTrack, JunctionConfig, JunctionObs

APPS = T.APPS


def ctl(**kw):
    return FuzzyJunctionController(T.make_cfg(**kw), phase0=0)


def idle(c, n=20, t0=0.0):
    for i in range(n):
        c.step(JunctionObs(t=t0 + i, approaches={a: ApproachObs(a, 0, 0.0) for a in APPS}), 1.0)
    return t0 + n


def two(eta, age_a, age_b, qa=0, qb=0, cls_a="ambulance", cls_b="ambulance"):
    return (EmergencyTrack("a", cls_a, "A0", eta, qa, 0.95, age_a), EmergencyTrack("b", cls_b, "A1", eta, qb, 0.95, age_b))


def t_default_identical_to_original():
    gold = json.load(open(os.path.join(HERE, "golden_t2.json")))
    for s in range(6):
        assert golden_gen.run("junction_controller", "junction_model", s) == gold[str(s)], s


def t_equal_class_weights_change_nothing():
    base = T.simulate(T.make_cfg(), T.episodes(3, 25.0, 8.0), t_end=120.0)
    same = T.simulate(T.make_cfg(class_weight={"ambulance": 1.0, "police": 1.0, "firetruck": 1.0}), T.episodes(3, 25.0, 8.0), t_end=120.0)
    assert base == same


def t_bad_parameters_rejected():
    for kw in (dict(tie_rule="x"), dict(fair_eps=-1.0), dict(credit_gain=-1.0), dict(credit_ref_s=0.0),
               dict(class_weight={"bus": 1.0}), dict(class_weight={"ambulance": 0.0}), dict(class_weight={"ambulance": 3.0})):
        try:
            T.make_cfg(**kw)
        except ValueError:
            continue
        raise AssertionError(("accepted", kw))


def t_legacy_tie_keeps_current_phase():
    c = ctl(); t = idle(c)
    d = c.step(JunctionObs(t=t, approaches={a: ApproachObs(a, 0, 0.0) for a in APPS}, emergencies=two(40.0, 3.0, 12.0)), 1.0)
    assert "tie-break" in d.reason and "phase 0 first" in d.reason, d.reason      # B is older, legacy still prefers the current phase... see below


def t_legacy_tie_current_phase_beats_age():
    # legacy order is (current phase, age, index): the current phase wins even if the other vehicle was seen much earlier
    c = ctl(); t = idle(c)
    d = c.step(JunctionObs(t=t, approaches={a: ApproachObs(a, 0, 0.0) for a in APPS}, emergencies=two(40.0, 2.0, 30.0)), 1.0)
    assert "phase 0 first" in d.reason, d.reason


def t_fair_tie_prefers_earlier_arrival():
    c = ctl(tie_rule="fair"); t = idle(c)
    d = c.step(JunctionObs(t=t, approaches={a: ApproachObs(a, 0, 0.0) for a in APPS}, emergencies=two(40.0, 2.0, 30.0)), 1.0)
    assert "tie-break[fair]" in d.reason and "phase 1 first" in d.reason, d.reason


def t_fair_rotation_between_episodes():
    c = ctl(tie_rule="fair"); t = idle(c)
    firsts = []
    for ep in range(4):
        d = c.step(JunctionObs(t=t, approaches={a: ApproachObs(a, 0, 0.0) for a in APPS}, emergencies=two(40.0, 5.0, 5.0)), 1.0)
        assert "tie-break[fair]" in d.reason, d.reason
        firsts.append(int(d.reason.split("phase ")[1].split(" ")[0]))
        t += 1.0
        for i in range(10):   # episode over: no emergencies for longer than the clearance grace
            c.step(JunctionObs(t=t + i, approaches={a: ApproachObs(a, 0, 0.0) for a in APPS}), 1.0)
        t += 10.0
    assert set(firsts[:2]) == {0, 1} and abs(firsts.count(0) - firsts.count(1)) <= 1, firsts   # balanced; equal counts fall back to the current phase


def t_credit_gain_zero_is_legacy():
    bg = {"A0": 10, "A2": 10, "A1": 1, "A3": 1}
    a = T.simulate(T.make_cfg(), T.episodes(4, 25.0, 8.0), t_end=150.0, bg=bg)
    b = T.simulate(T.make_cfg(tie_rule="credit", credit_gain=0.0), T.episodes(4, 25.0, 8.0), t_end=150.0, bg=bg)
    assert a == b


def t_credit_reduces_gap_when_ordinary_traffic_favours_one_phase():
    bg = {"A0": 10, "A2": 10, "A1": 1, "A3": 1}
    gaps = {}
    for name, kw in (("legacy", {}), ("credit", dict(tie_rule="credit", credit_gain=16.0))):
        dl, sw, order = T.simulate(T.make_cfg(**kw), T.episodes(8, 25.0, 8.0), t_end=300.0, bg=bg)
        gaps[name] = T.metrics(dl)["fairness_gap"]
    assert gaps["credit"] < gaps["legacy"], gaps


def t_symmetric_repeated_events_are_already_balanced():
    for kw in ({}, dict(tie_rule="fair", fair_eps=3.0), dict(tie_rule="credit", credit_gain=8.0)):
        dl, sw, order = T.simulate(T.make_cfg(**kw), T.episodes(8, 25.0, 8.0), t_end=300.0)
        assert T.metrics(dl)["fairness_gap"] < 1e-9, (kw, dl)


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
