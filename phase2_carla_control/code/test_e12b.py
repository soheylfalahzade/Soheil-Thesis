"""Offline tests (no CARLA) for E12b: lateral-tolerance variants, counted ids, attribution classes."""
import math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np
from unittest import mock
sys.modules.setdefault("carla", mock.MagicMock())
import test_e12_est as T
from queue_est2 import QueueEstimator2, variants_grid, vname4


def feed(est, objs, n=16):
    t = 100.0
    for k in range(n):
        tr = [T.track(tid, x + 0.1 * math.sin(k), y + 0.1 * math.cos(k)) for tid, (x, y) in objs.items()]
        est.update(t, T.W2C, tr, 0.5, 0.0); t += 0.2


def t_lateral_tolerance_separates_opposite_lane():
    est = QueueEstimator2(T.K, T.MID, T.FWD)
    # A0 lane centre y = 4.27; own-lane stopped vehicle, opposite-direction lane vehicle at y = -2.8 (7.1 m away: excluded already at 7 m), neighbour at y = 9.8 (5.5 m away: inside 7 m only)
    feed(est, {1: (0.0, 4.2), 2: (-8.0, 9.8), 3: (-12.0, 4.5)})
    c = est.counts()
    for v in variants_grid():
        k = vname4(v)
        expect = 3 if v[3] >= 5.6 else 2
        assert c[k] == expect, (k, c[k], expect)
    ids = est.counted()
    assert sorted(ids[vname4((5, 10, 1.0, 3.5))]) == [1, 3] and sorted(ids[vname4((5, 10, 1.0, 7.0))]) == [1, 2, 3]


def t_grid_names_unique_and_count_matches_counted():
    names = [vname4(v) for v in variants_grid()]
    assert len(names) == len(set(names)) == 9
    est = QueueEstimator2(T.K, T.MID, T.FWD); feed(est, {1: (0.0, 4.2)})
    assert est.counts() == {k: len(v) for k, v in est.counted().items()}


def t_attribution_classes():
    import vision_bridge_trk4 as m
    o = m.QueueTrackObserver2.__new__(m.QueueTrackObserver2)
    o.q_attr, o.warmup, o.target_lane = {}, 20.0, "A0"
    tracks = [dict(id=i) for i in (11, 12, 13, 14, 15, 16)]
    proj = [dict(id=s) for s in ("a", "b", "c", "d", "e")]
    o.cur = dict(tracks=tracks, proj=proj, match={0: 0, 1: 1, 2: 2, 3: 3, 4: 4})     # track 16 is matched to nothing
    api = {"a": ("A0", 0.0, 10.0), "b": ("A0", 3.0, 20.0), "c": ("A1", 0.0, 15.0), "d": (None, 0.0, 0.0), "e": ("A0", 0.0, 30.0), "z": ("A0", 0.0, 40.0)}   # a, e, z in the API queue; z uncovered
    o.record_attr(10.0, api, {"v": [11]})                                   # before warm-up: ignored
    assert o.q_attr == {}
    o.record_attr(30.0, api, {"v": [11, 12, 13, 14, 15, 16, 11]})
    s = o.q_attr["v"]
    assert (s["tp"], s["dup"], s["fp_slow"], s["fp_other_app"], s["fp_outside"], s["fp_unmatched"], s["fn"], s["steps"]) == (2, 1, 1, 1, 1, 1, 1, 1), s


if __name__ == "__main__":
    bad = 0
    for n, f in sorted(globals().items()):
        if n.startswith("t_") and callable(f):
            try: f(); print("PASS", n)
            except Exception:
                import traceback; bad += 1; print("FAIL", n); traceback.print_exc()
    sys.exit(1 if bad else 0)
