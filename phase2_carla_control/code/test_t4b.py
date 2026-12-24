"""Offline tests for T4b (no CARLA): CountingTrackObserver is a pure addition to TrackObserver."""
import os, random, sys, traceback
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np
from vision_bridge_trk import TrackObserver
from vision_bridge_trk2 import CountingTrackObserver

AMB, CAR, POL = "vehicle.ford.ambulance", "vehicle.audi.a2", "vehicle.dodge.charger_police"
CLS = {"ambulance": 0, "police": 1, "firetruck": 2, "car": 3}


class _D:
    def close(self): pass
    def stop(self): pass


def mk(cls=CountingTrackObserver, warmup=0.0):
    return cls(None, None, _D(), None, _D(), np.eye(3), 1280, 720, target_lane="A0", det_conf=0.5, warmup=warmup)


def P(i, typ, box): return dict(id=str(i), type=typ, bbox=tuple(box), dist=20.0)
def T(box, conf, cls, tid): return list(box) + [conf, CLS[cls], tid]


def t_pure_addition_identical_observations_and_base_stats():
    rng = random.Random(7)
    a, b = mk(TrackObserver), mk(CountingTrackObserver)
    types = [AMB, CAR, CAR, POL, CAR]
    for k in range(300):
        t = 0.2 * k
        proj, raw, gtv = [], [], []
        for i in range(rng.randint(0, 5)):
            x = rng.randint(0, 1000); box = (x, 100 + 40 * i, x + 90, 180 + 40 * i)
            typ = rng.choice(types)
            proj.append(P(i, typ, box)); gtv.append(dict(id=i, lane="A%d" % (i % 2), cls="car", dist_m=10.0 + i, speed=3.0))
            if rng.random() < 0.8:
                raw.append(T(box, rng.choice([0.3, 0.7, 0.95]), rng.choice(list(CLS)), rng.randint(1, 12)))
        if rng.random() < 0.2:
            raw.append(T((700, 300, 790, 380), 0.9, "police", rng.randint(20, 25)))
        for o in (a, b):
            o.process(t, raw, proj)
        if k % 5 == 4:
            assert a.step(t, 1.0, gtv, []) == b.step(t, 1.0, gtv, [])
    sa, sb = a.stats(), b.stats()
    assert {k: v for k, v in sb.items() if not k.startswith("cnt_")} == sa
    assert sb["cnt_frames"] == 300


def t_perfect_tracking_has_zero_error_and_ratio_one():
    o = mk(); b1, b2 = (100, 100, 200, 200), (400, 100, 500, 200)
    for t in (1.0, 1.2, 1.4):
        o.process(t, [T(b1, 0.9, "car", 1), T(b2, 0.9, "car", 2)], [P(10, CAR, b1), P(11, CAR, b2)])
    s = o.stats()
    assert s["cnt_mae"] == 0 and s["cnt_bias"] == 0 and s["cnt_recall"] == 1.0 and s["cnt_id_ratio"] == 1.0 and s["cnt_ids_per_tracked_actor"] == 1.0


def t_id_switch_and_missed_vehicle_and_duplicate_track():
    o = mk(); b1, b2 = (100, 100, 200, 200), (400, 100, 500, 200)
    o.process(1.0, [T(b1, 0.9, "car", 1)], [P(10, CAR, b1), P(11, CAR, b2)])          # b2 missed: recall 1/2, error -1
    o.process(1.2, [T(b1, 0.9, "car", 5), T(b2, 0.9, "car", 6), T((700, 300, 790, 380), 0.8, "car", 7)], [P(10, CAR, b1), P(11, CAR, b2)])   # id switch + one unmatched track
    s = o.stats()
    assert s["cnt_frames"] == 2 and abs(s["cnt_mae"] - 1.0) < 1e-12 and abs(s["cnt_bias"] - 0.0) < 1e-12
    assert abs(s["cnt_recall"] - 3 / 4) < 1e-12 and abs(s["cnt_unmatched_per_frame"] - 0.5) < 1e-12
    assert s["cnt_unique_actors"] == 2 and s["cnt_unique_ids"] == 4 and abs(s["cnt_id_ratio"] - 2.0) < 1e-12
    assert abs(s["cnt_ids_per_tracked_actor"] - 1.5) < 1e-12        # actor 10 had ids {1,5}, actor 11 had {6}


def t_low_confidence_tracks_are_not_reported_and_warmup_excluded():
    o = mk(warmup=5.0); b1 = (100, 100, 200, 200)
    o.process(1.0, [T(b1, 0.9, "car", 1)], [P(10, CAR, b1)])                           # before the window
    o.process(6.0, [T(b1, 0.3, "car", 2)], [P(10, CAR, b1)])                           # tracked but conf < 0.5
    s = o.stats()
    assert s["cnt_frames"] == 1 and s["cnt_reported_mean"] == 0 and s["cnt_recall"] == 0.0 and s["cnt_unique_ids"] == 0


def t_empty_scene_no_crash():
    o = mk(); o.process(1.0, [], [])
    s = o.stats()
    assert s["cnt_frames"] == 1 and s["cnt_recall"] is None and s["cnt_id_ratio"] is None and s["cnt_ids_per_tracked_actor"] is None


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
