"""Offline tests for the T4 tracker observer (fake frames and actors, no CARLA, no detector)."""
import os, sys, traceback
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np
from vision_bridge_trk import TrackObserver, assign_greedy


class _Dummy:
    def close(self): pass
    def stop(self): pass


def obs(**kw):
    o = TrackObserver(None, None, _Dummy(), None, _Dummy(), np.eye(3), 1280, 720, target_lane="A0", det_conf=0.5, warmup=0.0, **kw)
    return o


def P(i, typ, box, dist=20.0):
    return dict(id=str(i), type=typ, bbox=tuple(box), dist=dist)


AMB, CAR = "vehicle.ford.ambulance", "vehicle.audi.a2"
CLS = {"ambulance": 0, "police": 1, "firetruck": 2, "car": 3}


def T(box, conf, cls, tid):
    return list(box) + [conf, CLS[cls], tid]


def gt(*ids_lane):
    return [dict(id=i, lane=l, cls=c, dist_m=10.0 + k, speed=3.0) for k, (i, l, c) in enumerate(ids_lane)]


def t_assign_is_one_to_one_and_prefers_best_iou():
    t = np.array([[0, 0, 10, 10], [1, 1, 11, 11]], float)
    p = np.array([[0, 0, 10, 10]], float)
    assert assign_greedy(t, p, 0.5) == {0: 0}
    assert assign_greedy(np.zeros((0, 4)), p) == {} and assign_greedy(t, np.zeros((0, 4))) == {}
    assert assign_greedy(t, np.array([[50, 50, 60, 60]], float), 0.5) == {}


def t_emergency_uses_track_id_and_actor_lane():
    o = obs()
    box = (100, 100, 200, 200)
    o.process(10.0, [T(box, 0.9, "ambulance", 7)], [P(1, AMB, box)])
    out = o.step(10.0, 1.0, gt(("1", "A0", "ambulance"), ("2", "A1", "car")), [])
    em = [x for x in out if x.cls == "ambulance"]
    assert len(em) == 1 and em[0].vid == "trk7" and em[0].lane == "A0" and not em[0].is_fake
    assert {x.vid for x in out} == {"trk7", "2"}        # the actor tracked as emergency is NOT also reported as a car


def t_low_confidence_track_is_a_car_but_still_tracked():
    o = obs()
    box = (100, 100, 200, 200)
    o.process(10.0, [T(box, 0.3, "ambulance", 7)], [P(1, AMB, box)])
    out = o.step(10.0, 1.0, gt(("1", "A0", "ambulance")), [])
    assert [(x.vid, x.cls) for x in out] == [("1", "car")]
    assert o.found_f == 0 and o.last_tid["1"] == 7


def t_id_switches_counted_per_actor():
    o = obs()
    box = (100, 100, 200, 200)
    for t, tid in ((1.0, 3), (1.2, 3), (1.4, 9), (1.6, 9), (1.8, 4)):
        o.process(t, [T(box, 0.9, "ambulance", tid)], [P(1, AMB, box)])
    assert o.sw_all == 2 and o.sw_em == 2
    o2 = obs()
    for t, tid in ((1.0, 3), (1.2, 8), (1.4, 3)):
        o2.process(t, [T(box, 0.9, "car", tid)], [P(5, CAR, box)])
    assert o2.sw_all == 2 and o2.sw_em == 0


def t_track_age_at_first_emergency_report_is_tracker_age():
    o = obs()
    box = (100, 100, 200, 200)
    o.process(5.0, [T(box, 0.4, "ambulance", 2)], [P(1, AMB, box)])     # born, but below the confidence threshold
    o.process(5.2, [T(box, 0.4, "ambulance", 2)], [P(1, AMB, box)])
    o.process(5.4, [T(box, 0.8, "ambulance", 2)], [P(1, AMB, box)])
    assert abs(o.first_emerg_t - 5.4) < 1e-9 and abs(o.emerg_age_first - 0.4) < 1e-9


def t_false_alarm_is_a_real_track_with_age():
    o = obs()
    far = (600, 300, 700, 380)
    for t in (3.0, 3.2, 3.4, 3.6):
        o.process(t, [T(far, 0.9, "police", 11)], [P(1, CAR, (100, 100, 200, 200))])
    out = o.step(3.6, 0.2, gt(("1", "A0", "car")), [])
    fk = [x for x in out if x.is_fake]
    assert len(fk) == 1 and fk[0].vid == "trk11" and fk[0].lane == "A0" and fk[0].cls == "police"
    s = o.stats()
    assert s["trk_fp_tracks"] == 1 and abs(s["trk_fp_max_age_s"] - 0.6) < 1e-9 and s["det_fp_emerg_frames"] == 4


def t_car_taken_for_emergency_is_counted_not_hidden():
    o = obs()
    box = (100, 100, 200, 200)
    o.process(2.0, [T(box, 0.9, "firetruck", 4)], [P(1, CAR, box)])
    assert o.car_as_emerg_n == 1
    out = o.step(2.0, 1.0, gt(("1", "A0", "car")), [])
    assert [(x.vid, x.cls) for x in out] == [("trk4", "firetruck")]


def t_warmup_window_excludes_counters_and_stale_steps_are_counted():
    o = TrackObserver(None, None, _Dummy(), None, _Dummy(), np.eye(3), 1280, 720, target_lane="A0", det_conf=0.5, warmup=20.0)
    box = (100, 100, 200, 200)
    o.process(5.0, [T(box, 0.9, "ambulance", 1)], [P(1, AMB, box)])
    o.process(5.2, [T(box, 0.9, "ambulance", 2)], [P(1, AMB, box)])
    assert o.vis_f == 0 and o.sw_all == 0
    o.step(9.0, 1.0, gt(("1", "A0", "ambulance")), [])
    assert o.stats()["trk_stale_steps"] == 1


def t_no_tracks_no_crash_and_all_actors_are_cars():
    o = obs()
    o.process(1.0, [], [])
    out = o.step(1.0, 1.0, gt(("1", "A0", "car"), ("2", "A1", "car")), [])
    assert [x.cls for x in out] == ["car", "car"]
    out0 = obs().step(0.0, 1.0, gt(("1", "A0", "car")), [])           # before the first frame: no tracker state yet
    assert [x.cls for x in out0] == ["car"]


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
