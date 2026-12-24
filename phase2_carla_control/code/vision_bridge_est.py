"""Real-tracker queue, speed and emergency estimator on camera approach A0 (no CARLA actor oracle on A0)."""
from __future__ import annotations

import math
from typing import Dict, Iterable, List, Optional, Tuple

import numpy as np

from perception_noise import EMERGENCY, Observation
from vision_bridge_trk2 import CountingTrackObserver


def pixel_to_ground(u: float, v: float, cam_to_world: np.ndarray, K: np.ndarray, z_road: float = 0.0) -> Optional[Tuple[float, float]]:
    sx = (u - K[0, 2]) / K[0, 0]
    sy = (v - K[1, 2]) / K[1, 1]
    ray_cam = np.array([1.0, sx, -sy], dtype=float)
    ray_w = cam_to_world[:3, :3] @ ray_cam
    if ray_w[2] >= -1e-4:
        return None
    cam_pos = cam_to_world[:3, 3]
    s = (z_road - cam_pos[2]) / ray_w[2]
    if s <= 0.0 or s > 200.0:
        return None
    return float(cam_pos[0] + s * ray_w[0]), float(cam_pos[1] + s * ray_w[1])


class FullVisionTrackObserver(CountingTrackObserver):
    def __init__(self, *a, stop_xy: Optional[List[List[float]]] = None, approach_yaw: float = 0.0,
                 z_road: float = 0.0, queue_len_m: float = 50.0, stop_speed: float = 0.8,
                 coast_s: float = 1.0, dedup_m: float = 2.5, **kw) -> None:
        super().__init__(*a, **kw)
        pts = stop_xy or [[10.55, 2.52], [10.55, 6.02]]
        self._mid = (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))
        rad = math.radians(approach_yaw)
        self._fwd = (math.cos(rad), math.sin(rad))
        self._right = (-math.sin(rad), math.cos(rad))
        self._z_road, self._q_len, self._stop_spd = float(z_road), float(queue_len_m), float(stop_speed)
        self._coast_s, self._dedup_m = float(coast_s), float(dedup_m)
        self._pos_hist: Dict[int, List[Tuple[float, float, float]]] = {}
        self._spd_ema: Dict[int, float] = {}
        self._last_est: Dict[int, dict] = {}
        self._est_abs = self._est_sgn = self._est_sq = self._est_n = 0.0
        self._dist_abs = self._dist_n = 0.0

    def _to_lane_coords(self, x: float, y: float) -> Tuple[float, float]:
        dx, dy = self._mid[0] - x, self._mid[1] - y
        return dx * self._fwd[0] + dy * self._fwd[1], (x - self._mid[0]) * self._right[0] + (y - self._mid[1]) * self._right[1]

    def _cam_to_world(self) -> np.ndarray:
        return np.linalg.inv(np.array(self.cam.get_transform().get_inverse_matrix(), dtype=float))

    def estimate_from_tracks(self, t: float, tracks: List[dict], c2w: np.ndarray) -> List[dict]:
        active = []
        for tr in tracks:
            if tr["conf"] < 0.25:
                continue
            bx = tr["box"]
            xy = pixel_to_ground(0.5 * (bx[0] + bx[2]), bx[3], c2w, self.K, self._z_road)
            if xy is None:
                continue
            gx, gy = xy
            dist, lat = self._to_lane_coords(gx, gy)
            if not (-2.0 <= dist <= self._q_len + 8.0 and abs(lat) <= 6.5):
                continue
            dist = max(0.0, dist)
            tid = tr["id"]
            if tid not in self._pos_hist:
                near = [old for old in self._last_est.values() if 0.0 < t - old["t"] <= 0.6 and math.hypot(gx - old["x"], gy - old["y"]) < self._dedup_m]
                if near:
                    src = min(near, key=lambda o: math.hypot(gx - o["x"], gy - o["y"]))
                    if src["tid"] in self._pos_hist:
                        self._pos_hist[tid] = list(self._pos_hist[src["tid"]])
                    if src["tid"] in self._spd_ema:
                        self._spd_ema[tid] = self._spd_ema[src["tid"]]
            hist = self._pos_hist.setdefault(tid, [])
            hist.append((t, gx, gy))
            if len(hist) > 12:
                hist.pop(0)
            spd = 3.0
            ref = next((h for h in hist if t - h[0] >= 0.35), None)
            if ref is not None:
                inst_spd = math.hypot(gx - ref[1], gy - ref[2]) / max(t - ref[0], 1e-3)
                spd = 0.5 * inst_spd + 0.5 * self._spd_ema.get(tid, inst_spd)
                self._spd_ema[tid] = spd
            rec = dict(tid=tid, cls=tr["cls"], conf=tr["conf"], x=gx, y=gy, dist_m=dist, speed=spd, t=t)
            self._last_est[tid] = rec
            active.append(rec)

        active.sort(key=lambda r: (-r["conf"], r["dist_m"]))
        kept: List[dict] = []
        for r in active:
            if not any(math.hypot(r["x"] - k["x"], r["y"] - k["y"]) < self._dedup_m for k in kept):
                kept.append(r)

        kept_ids = {k["tid"] for k in kept}
        for tid, old in list(self._last_est.items()):
            if t - old["t"] > self._coast_s:
                self._last_est.pop(tid, None); self._pos_hist.pop(tid, None); self._spd_ema.pop(tid, None)
                continue
            if tid not in kept_ids and old["speed"] < self._stop_spd and old["dist_m"] <= self._q_len:
                if not any(math.hypot(old["x"] - k["x"], old["y"] - k["y"]) < self._dedup_m for k in kept):
                    kept.append(dict(old))
        return kept

    def process(self, t: float, raw: List[List[float]], proj: List[dict]) -> None:
        super().process(t, raw, proj)
        if self.cur is not None:
            self.cur["est_a0"] = self.estimate_from_tracks(t, self.cur["tracks"], self._cam_to_world())

    def step(self, t: float, dt: float, vehicles: Iterable[dict], lanes: Iterable[str]) -> List[Observation]:
        gt = {str(v["id"]): v for v in vehicles}
        cur = self.cur
        if cur is None or abs(cur["t"] - t) > 0.5 * max(dt, 1e-3):
            self.stale_steps += 1
        out: List[Observation] = []
        for vid in sorted(gt, key=lambda k: (str(gt[k]["lane"]), round(float(gt[k]["dist_m"]), 2), str(gt[k]["cls"]))):
            if gt[vid]["lane"] != self.target_lane:
                out.append(Observation(vid, gt[vid]["lane"], "car", 0.9))

        est_list = cur.get("est_a0", []) if cur is not None else []
        est_q = 0
        for r in est_list:
            rep_cls = r["cls"] if (r["cls"] in EMERGENCY and r["conf"] >= self.det_conf) else "car"
            if r["speed"] < self._stop_spd and r["dist_m"] <= self._q_len:
                est_q += 1
            out.append(Observation("trk%d" % r["tid"], self.target_lane, rep_cls, float(r["conf"]),
                                   False, float(r["dist_m"]), float(r["speed"])))

        if t >= self.warmup:
            gt_q = sum(1 for v in gt.values() if v["lane"] == self.target_lane and v["speed"] < 0.5 and v["dist_m"] <= self._q_len)
            err = est_q - gt_q
            self._est_abs += abs(err); self._est_sgn += err; self._est_sq += err * err; self._est_n += 1.0
            if cur is not None:
                for p in cur["proj"]:
                    aid = p["id"]
                    if aid in gt and gt[aid]["lane"] == self.target_lane:
                        for k_ti, k_pj in cur["match"].items():
                            if cur["proj"][k_pj]["id"] == aid:
                                rec = next((x for x in est_list if x["tid"] == cur["tracks"][k_ti]["id"]), None)
                                if rec is not None:
                                    self._dist_abs += abs(rec["dist_m"] - gt[aid]["dist_m"]); self._dist_n += 1.0
                                break
        return out

    def stats(self) -> dict:
        d = super().stats()
        d["perception"] = "vision-estimated-A0(ByteTrack + ground-plane homography on A0; API on A1-A3)"
        n = max(self._est_n, 1.0)
        d.update(est_a0_steps=int(self._est_n), est_q_mae=self._est_abs / n if self._est_n else None,
                 est_q_bias=self._est_sgn / n if self._est_n else None,
                 est_q_rmse=math.sqrt(self._est_sq / n) if self._est_n else None,
                 est_dist_mae=(self._dist_abs / self._dist_n) if self._dist_n else None)
        return d