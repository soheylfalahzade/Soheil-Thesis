"""E12: queue estimate for ONE approach from tracker output (pure numpy; no CARLA import; tested offline).
Per tracker frame each confirmed track (conf >= det_conf) is placed on the ground plane by back-projecting the bottom-centre of its box (the front-bumper line of a vehicle that
drives towards the camera), using the camera pose of that frame and the ground height z_g (road surface at the stop line). A track counts towards the queue when
  (1) its ground point lies in the approach region: along-coordinate a = (mid - p) . fwd in [-1, queue_len] (behind the stop line, same 50 m as the IO) and |lateral| <= lat_tol, and
  (2) it is STATIONARY: |median(last n positions) - median(n positions lag frames earlier)| < thr, which needs a track history of lag + n frames (a new id, e.g. after an ID switch, is not counted until then).
Several (n, lag, thr) variants are computed side by side; the pipeline picks one on development seeds. Monocular ground-plane error grows with range (about 0.4 m per pixel at 60 m for h = 16 m, f = 640 px)."""
import math
from typing import Dict, List, Optional, Tuple

import numpy as np


def pixel_to_ground(w2c: np.ndarray, K: np.ndarray, u: float, v: float, ground_z: float) -> Optional[Tuple[float, float]]:
    """Inverse of carla_capture.project for points on the plane z = ground_z. w2c is the world-to-camera matrix (UE4 camera frame: forward, right, up)."""
    c2w = np.linalg.inv(w2c)
    a, b = (u - K[0, 2]) / K[0, 0], (v - K[1, 2]) / K[1, 1]      # (right, down) per unit forward
    d_ue = np.array([1.0, a, -b])                                   # (forward, right, up)
    d = c2w[:3, :3] @ d_ue
    if d[2] >= -1e-9:
        return None                                                 # ray does not hit the ground in front of the camera
    o = c2w[:3, 3]
    s = (ground_z - o[2]) / d[2]
    if s <= 0:
        return None
    p = o + s * d
    return float(p[0]), float(p[1])


def default_variants() -> List[Tuple[int, int, float]]:
    return [(n, lag, thr) for (n, lag) in ((3, 5), (5, 10)) for thr in (1.0, 1.5, 2.5)]


def vname(v: Tuple[int, int, float]) -> str:
    return "m%d_l%d_t%g" % v


class QueueEstimator:
    def __init__(self, K: np.ndarray, mid: Tuple[float, float], fwd: Tuple[float, float], queue_len: float = 50.0, lat_tol: float = 7.0,
                 variants: Optional[List[Tuple[int, int, float]]] = None, forget_s: float = 2.0) -> None:
        self.K, self.mid, self.fwd = K, mid, fwd
        self.n_vec = (-fwd[1], fwd[0])
        self.queue_len, self.lat_tol, self.forget_s = queue_len, lat_tol, forget_s
        self.variants = variants or default_variants()
        self.hist: Dict[int, List[Tuple[float, float, float]]] = {}
        self.t_last = None
        self.max_hist = max(n + lag for n, lag, _ in self.variants) + 2

    def in_region(self, x: float, y: float) -> bool:
        dx, dy = self.mid[0] - x, self.mid[1] - y
        a = dx * self.fwd[0] + dy * self.fwd[1]
        lat = -dx * self.fwd[1] + dy * self.fwd[0]
        return -1.0 <= a <= self.queue_len and abs(lat) <= self.lat_tol

    def update(self, t: float, w2c: np.ndarray, tracks: List[dict], det_conf: float, ground_z: float) -> None:
        self.t_last = t
        seen = set()
        for tr in tracks:
            if tr["conf"] < det_conf:
                continue
            x1, y1, x2, y2 = tr["box"]
            g = pixel_to_ground(w2c, self.K, 0.5 * (x1 + x2), y2, ground_z)
            if g is None:
                continue
            h = self.hist.setdefault(tr["id"], [])
            h.append((t, g[0], g[1]))
            if len(h) > self.max_hist:
                del h[0]
            seen.add(tr["id"])
        for tid in [k for k, h in self.hist.items() if k not in seen and t - h[-1][0] > self.forget_s]:
            del self.hist[tid]

    def counts(self) -> Dict[str, int]:
        out = {}
        for v in self.variants:
            n, lag, thr = v
            c = 0
            for tid, h in self.hist.items():
                if h[-1][0] != self.t_last or len(h) < lag + n:
                    continue
                if not self.in_region(h[-1][1], h[-1][2]):
                    continue
                now = np.median(np.array(h[-n:])[:, 1:], axis=0)
                prev = np.median(np.array(h[-(lag + n):-lag])[:, 1:], axis=0)
                if float(np.hypot(*(now - prev))) < thr:
                    c += 1
            out[vname(v)] = c
        return out
