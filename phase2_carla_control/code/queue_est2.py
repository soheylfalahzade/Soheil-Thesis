"""E12b: queue estimator with a lateral-tolerance dimension in the variants and the list of counted track ids (for attribution against the API queue).
Variant = (n, lag, thr, lat_tol). Everything else is as in queue_est.py. Motivation: E12 used lat_tol = 7 m, which reaches the opposite-direction lane (about 6.8 m from the lane centre of A0 at this junction),
so stationary vehicles of the exit lanes can be counted; lat_tol = 3.5 m / 2.5 m keeps only the lane group of the approach."""
from typing import Dict, List, Optional, Tuple

import numpy as np

from queue_est import QueueEstimator, pixel_to_ground  # noqa: F401  (pixel_to_ground re-exported)


def variants_grid() -> List[Tuple[int, int, float, float]]:
    return [(n, lag, thr, lat) for (n, lag, thr) in ((3, 5, 1.0), (5, 10, 1.0), (5, 10, 0.6)) for lat in (7.0, 3.5, 2.5)]


def vname4(v: Tuple[int, int, float, float]) -> str:
    return "m%d_l%d_t%g_w%g" % v


class QueueEstimator2(QueueEstimator):
    def __init__(self, K, mid, fwd, queue_len: float = 50.0, variants: Optional[List[Tuple[int, int, float, float]]] = None, forget_s: float = 2.0) -> None:
        self.v4 = variants or variants_grid()
        super().__init__(K, mid, fwd, queue_len=queue_len, lat_tol=max(v[3] for v in self.v4), variants=[(n, lag, thr) for n, lag, thr, _ in self.v4], forget_s=forget_s)

    def _lat(self, x: float, y: float) -> Tuple[float, float]:
        dx, dy = self.mid[0] - x, self.mid[1] - y
        return dx * self.fwd[0] + dy * self.fwd[1], -dx * self.fwd[1] + dy * self.fwd[0]

    def counted(self) -> Dict[str, List[int]]:
        out: Dict[str, List[int]] = {vname4(v): [] for v in self.v4}
        for v in self.v4:
            n, lag, thr, lat = v
            for tid, h in self.hist.items():
                if h[-1][0] != self.t_last or len(h) < lag + n:
                    continue
                a, l = self._lat(h[-1][1], h[-1][2])
                if not (-1.0 <= a <= self.queue_len and abs(l) <= lat):
                    continue
                now = np.median(np.array(h[-n:])[:, 1:], axis=0)
                prev = np.median(np.array(h[-(lag + n):-lag])[:, 1:], axis=0)
                if float(np.hypot(*(now - prev))) < thr:
                    out[vname4(v)].append(tid)
        return out

    def counts(self) -> Dict[str, int]:
        return {k: len(v) for k, v in self.counted().items()}
