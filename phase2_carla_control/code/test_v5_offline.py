"""Offline verification suite for adaptive_controllers.py and vision_bridge_est.py (zero CARLA required)."""
import ast, math, time, numpy as np
from carla_capture import cam_matrix, project
from junction_model import JunctionConfig, JunctionObs, ApproachObs
from adaptive_controllers import FuzzyBMPController, make_toy_adaptive
from vision_bridge_est import pixel_to_ground, FullVisionTrackObserver
from toy_sim import POLICIES, Scenario, run_sim

for fn in ("adaptive_controllers.py", "vision_bridge_est.py", "perception_noise.py", "carla_adapter.py", "carla_runner_v5.py", "patch_v5.py"):
    ast.parse(open(fn, encoding="utf-8").read(), filename=fn)
print("AST parse: ALL 6 FILES OK")

K = cam_matrix(1280, 720, 70.0)
pitch, yaw = math.radians(-28.0), math.radians(-180.0)
cp, sp, cy, sy = math.cos(pitch), math.sin(pitch), math.cos(yaw), math.sin(yaw)
c2w = np.eye(4)
c2w[:3, :3] = np.array([[cy * cp, -sy, -cy * sp], [sy * cp, cy, -sy * sp], [sp, 0.0, cp]], dtype=float)
c2w[:3, 3] = np.array([48.255, -3.48, 16.0], dtype=float)
w2c = np.linalg.inv(c2w)

pts_true = np.array([[10.55, 2.52, 0.0], [18.0, 4.27, 0.0], [28.5, 5.5, 0.0]])
u, v, _ = project(pts_true, w2c, K)
max_err = max(math.hypot(pixel_to_ground(float(u[i]), float(v[i]), c2w, K, 0.0)[0] - pts_true[i, 0],
                         pixel_to_ground(float(u[i]), float(v[i]), c2w, K, 0.0)[1] - pts_true[i, 1]) for i in range(len(pts_true)))
assert max_err < 1e-6, f"homography round-trip error {max_err}"
print(f"Homography round-trip test PASS (max err = {max_err:.2e} m)")

obs_est = FullVisionTrackObserver.__new__(FullVisionTrackObserver)
obs_est.target_lane, obs_est.det_conf, obs_est.warmup, obs_est.K = "A0", 0.5, 0.0, K
obs_est._mid, obs_est._fwd, obs_est._right = (10.55, 4.27), (1.0, 0.0), (0.0, 1.0)
obs_est._z_road, obs_est._q_len, obs_est._stop_spd, obs_est._coast_s, obs_est._dedup_m = 0.0, 50.0, 0.8, 1.0, 2.5
obs_est._pos_hist, obs_est._spd_ema, obs_est._last_est = {}, {}, {}
obs_est._est_abs = obs_est._est_sgn = obs_est._est_sq = obs_est._est_n = obs_est._dist_abs = obs_est._dist_n = 0.0
obs_est.stale_steps, obs_est.cur = 0, None

px, py, _ = project(np.array([[2.0, 4.27, 0.0]]), w2c, K)
for t_f, tid in [(0.0, 1), (0.2, 1), (0.4, 1), (0.6, 1), (0.8, 99)]:
    trks = [dict(box=[float(px[0])-15, float(py[0])-30, float(px[0])+15, float(py[0])], conf=0.85, cls="car", id=tid)]
    assert len(obs_est.estimate_from_tracks(t_f, trks, c2w)) == 1
kept_occ = obs_est.estimate_from_tracks(1.0, [], c2w)
assert len(kept_occ) == 1 and kept_occ[0]["speed"] < 0.8
print("FullVisionTrackObserver dedup + ID-switch + coasting test PASS")

cfg = JunctionConfig(name="J", phases={0: ("A0", "A2"), 1: ("A1", "A3")})
ctl_f = FuzzyBMPController(cfg)
obs_heavy = JunctionObs(10.0, {"A0": ApproachObs("A0", 18, 25.0, 12), "A2": ApproachObs("A2", 16, 20.0, 12),
                               "A1": ApproachObs("A1", 20, 22.0, 12), "A3": ApproachObs("A3", 18, 18.0, 12)})
t0 = time.perf_counter()
for _ in range(1000):
    ctl_f.step(obs_heavy, 1.0)
ms_step = time.perf_counter() - t0
assert ms_step < 0.5
print(f"FuzzyBMPController latency PASS ({ms_step:.3f} ms/step)")

print("\n=== ABSTRACT QUEUE MODEL SCREENING (NOT CARLA EVIDENCE) ===")
for lam in (0.12, 0.20, 0.28):
    print(f"--- lam={lam} (5 seeds, corridor3) ---")
    for pname, mk in [("Fixed-time", POLICIES["Fixed-time"]), ("Max-pressure", POLICIES["Max-pressure"]),
                      ("Fuzzy (orig)", POLICIES["Fuzzy (full)"]),
                      ("bmp_fixed", lambda s=0: make_toy_adaptive("bmp_fixed", seed=s)),
                      ("fuzzy_bmp", lambda s=0: make_toy_adaptive("fuzzy_bmp", seed=s))]:
        res = [run_sim(mk(s), Scenario(lam=lam, n_emergency=4), 500 + s)[0] for s in range(5)]
        print(f"  {pname:<14}: ord={sum(r['ord_delay_s'] for r in res)/5:6.2f}s | em={sum(r['em_delay_mean'] for r in res)/5:6.2f}s | spill={sum(r['spillback_per_h'] for r in res)/5:6.1f}/h | sw={sum(r['switches_per_h'] for r in res)/5:6.1f}/h")