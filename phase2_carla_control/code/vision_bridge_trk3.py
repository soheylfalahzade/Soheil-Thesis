"""E12: CountingTrackObserver + queue estimate of the target approach from the tracker (queue_est.py). configure_queue() is called by the runner with the approach geometry and the ground height.
Every control step the runner calls queue_counts() (all variants) and record(api_queue, counts); if `feed` and a variant is selected, the runner replaces the target approach's queue by that variant's count.
Statistics per variant (sums, so they can be pooled across runs): n, sum_err (est - api), sum_abs, sum_sq, sum_est, sum_api, sum_est2, sum_api2, sum_cross. Everything else is inherited unchanged."""
from __future__ import annotations

import math
from typing import Dict, Optional

import numpy as np

from queue_est import QueueEstimator, vname
from vision_bridge_trk2 import CountingTrackObserver


class QueueTrackObserver(CountingTrackObserver):
    def __init__(self, *a, **kw) -> None:
        super().__init__(*a, **kw)
        self.qe: Optional[QueueEstimator] = None
        self.ground_z = 0.0
        self.q_variant: Optional[str] = None
        self.q_feed = False
        self.q_sums: Dict[str, Dict[str, float]] = {}
        self.q_replaced = 0

    def configure_queue(self, info: dict, ground_z: float, variant: Optional[str], feed: bool) -> None:
        pts = info["stop_xy"]
        mid = (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))
        th = math.radians(info["yaw"])
        self.qe = QueueEstimator(self.K, mid, (math.cos(th), math.sin(th)))
        self.ground_z, self.q_variant, self.q_feed = ground_z, variant, feed

    def process(self, t: float, raw, proj) -> None:
        super().process(t, raw, proj)
        if self.qe is not None and self.cur is not None:
            w2c = np.array(self.cam.get_transform().get_inverse_matrix())
            self.qe.update(t, w2c, self.cur["tracks"], self.det_conf, self.ground_z)

    def queue_counts(self) -> Optional[Dict[str, int]]:
        return self.qe.counts() if self.qe is not None and self.qe.t_last is not None else None

    def record(self, t: float, api_q: int, counts: Dict[str, int]) -> None:
        if t < self.warmup:
            return
        for k, e in counts.items():
            s = self.q_sums.setdefault(k, dict(n=0, sum_err=0.0, sum_abs=0.0, sum_sq=0.0, sum_est=0.0, sum_api=0.0, sum_est2=0.0, sum_api2=0.0, sum_cross=0.0))
            d = float(e - api_q)
            s["n"] += 1; s["sum_err"] += d; s["sum_abs"] += abs(d); s["sum_sq"] += d * d
            s["sum_est"] += e; s["sum_api"] += api_q; s["sum_est2"] += e * e; s["sum_api2"] += api_q * api_q; s["sum_cross"] += e * api_q

    def stats(self) -> dict:
        d = super().stats()
        d.update(qest=self.q_sums, qest_variant=self.q_variant, qest_fed=self.q_feed, qest_replaced=self.q_replaced)
        return d
