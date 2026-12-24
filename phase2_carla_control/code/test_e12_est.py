"""Offline tests (no CARLA) for E12: ground back-projection round trip, estimator behaviour, observer bookkeeping."""
import math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np
from unittest import mock
sys.modules.setdefault("carla", mock.MagicMock())
from carla_capture import cam_matrix, project
from queue_est import QueueEstimator, pixel_to_ground, vname, default_variants


def cam_c2w(x, y, z, pitch_deg, yaw_deg):
    p, yw = math.radians(pitch_deg), math.radians(yaw_deg)
    f = np.array([math.cos(p) * math.cos(yw), math.cos(p) * math.sin(yw), math.sin(p)])
    r = np.array([-math.sin(yw), math.cos(yw), 0.0])
    u = np.cross(f, r)
    M = np.eye(4); M[:3, 0], M[:3, 1], M[:3, 2], M[:3, 3] = f, r, u, [x, y, z]       # columns: forward, right, up (UE4 camera frame), location
    return M


K = cam_matrix(1280, 720, 90.0)
# camera at the opposite stop line of A0 (spec idx14): A0 heads +x with stop line mid (10.55, 4.27); opposite A2 stop mid (48.25, -3.48), camera looks along -x
C2W = cam_c2w(48.25, -3.48, 16.0, -28.0, 180.0)
W2C = np.linalg.inv(C2W)
MID, FWD = (10.55, 4.27), (1.0, 0.0)


def pix(x, y, z=0.0):
    u, v, d = project(np.array([[x, y, z]]), W2C, K)
    assert d[0] > 0
    return float(u[0]), float(v[0])


def track(tid, x, y, conf=0.9):
    u, v = pix(x, y)
    return dict(id=tid, conf=conf, box=[u - 25.0, v - 45.0, u + 25.0, v])


def t_round_trip_on_ground():
    for (x, y) in [(5.0, 4.0), (-20.0, 5.5), (-35.0, 3.0), (0.0, 2.0)]:
        u, v = pix(x, y)
        g = pixel_to_ground(W2C, K, u, v, 0.0)
        assert g is not None and abs(g[0] - x) < 1e-6 and abs(g[1] - y) < 1e-6, (x, y, g)
    g = pixel_to_ground(W2C, K, 640.0, 5.0, 0.0)       # near the horizon / above it: no ground hit in front
    assert g is None or math.hypot(g[0] - 48.25, g[1] + 3.48) > 100


def t_pixel_error_scale():
    u, v = pix(-20.0, 4.0)
    g0 = pixel_to_ground(W2C, K, u, v, 0.0); g1 = pixel_to_ground(W2C, K, u, v + 3.0, 0.0)
    err = math.hypot(g0[0] - g1[0], g0[1] - g1[1])
    assert 0.2 < err < 3.0, err            # a 3 px error at about 70 m range is about a metre (informational bound)


def run(est, ground, moving, n_frames=16):
    t = 100.0
    for k in range(n_frames):
        tracks = []
        for tid, (x, y) in ground.items():
            tracks.append(track(tid, x + 0.15 * math.sin(k), y + 0.1 * math.cos(k)))   # sub-metre jitter
        for tid, (x0, y, vx) in moving.items():
            tracks.append(track(tid, x0 + vx * 0.2 * k, y))
        est.update(t, W2C, tracks, 0.5, 0.0)
        t += 0.2
    return est.counts()


def t_stationary_in_region_counts_moving_and_outside_do_not():
    est = QueueEstimator(K, MID, FWD)
    c = run(est, {1: (0.0, 4.2), 2: (-6.0, 5.0), 3: (-12.0, 3.5), 9: (-10.0, 18.0)}, {5: (-40.0, 4.0, 8.0)})
    for name, v in c.items():
        assert v == 3, (name, v)             # three stationary in-region tracks; the moving one and the off-lane one are not counted


def t_new_ids_not_counted_until_history_is_long_enough():
    est = QueueEstimator(K, MID, FWD)
    c = run(est, {1: (0.0, 4.2)}, {}, n_frames=7)         # 7 frames: enough for (3,5) = 8? no -> not yet for any variant
    assert all(v == 0 for v in c.values()), c
    est2 = QueueEstimator(K, MID, FWD)
    c2 = run(est2, {1: (0.0, 4.2)}, {}, n_frames=9)
    assert c2[vname((3, 5, 1.0))] == 1 and c2[vname((5, 10, 1.0))] == 0, c2


def t_low_confidence_and_stale_tracks():
    est = QueueEstimator(K, MID, FWD)
    for k in range(12):
        est.update(100.0 + 0.2 * k, W2C, [track(1, 0.0, 4.2, conf=0.3)], 0.5, 0.0)
    assert all(v == 0 for v in est.counts().values()) and not est.hist
    est.update(110.0, W2C, [track(2, 0.0, 4.2)], 0.5, 0.0)
    est.update(113.0, W2C, [], 0.5, 0.0)                    # track 2 unseen for > forget_s
    assert 2 not in est.hist


def t_region_geometry():
    est = QueueEstimator(K, MID, FWD)
    assert est.in_region(10.0, 4.0) and est.in_region(-35.0, 6.0) and est.in_region(11.0, 4.3)
    assert not est.in_region(-45.0, 4.0) and not est.in_region(0.0, 14.0) and not est.in_region(20.0, 4.0)


def t_observer_bookkeeping():
    from unittest import mock
    sys.modules.setdefault("carla", mock.MagicMock())
    import vision_bridge_trk3 as m
    o = m.QueueTrackObserver.__new__(m.QueueTrackObserver)
    o.q_sums, o.warmup = {}, 20.0
    o.record(10.0, 3, {"a": 4})                              # before warmup: ignored
    o.record(30.0, 3, {"a": 4}); o.record(31.0, 5, {"a": 3})
    s = o.q_sums["a"]
    assert s["n"] == 2 and s["sum_err"] == 1 - 2 and s["sum_abs"] == 3 and s["sum_cross"] == 12 + 15


if __name__ == "__main__":
    bad = 0
    for n, f in sorted(globals().items()):
        if n.startswith("t_") and callable(f):
            try: f(); print("PASS", n)
            except Exception:
                import traceback; bad += 1; print("FAIL", n); traceback.print_exc()
    sys.exit(1 if bad else 0)
