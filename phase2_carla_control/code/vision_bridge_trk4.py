"""E12b: QueueTrackObserver with the lateral-tolerance grid and ATTRIBUTION of the counted tracks against the API queue (dev runs only).
Per control step and variant every counted track is classified by the actor it is matched to (IoU match of the tracker, already computed in TrackObserver):
tp (actor is in the API queue of the target approach), dup (second track on an actor already counted), fp_slow (actor assigned to the target approach but moving at >= 0.5 m/s),
fp_other_app (actor assigned to another approach), fp_outside (actor not assigned to any approach: box, exit lanes, beyond range), fp_unmatched (no actor matched: ghost track);
fn = API-queue actors not covered by any counted track. bias of the count = (dup + fp_*) - fn."""
from __future__ import annotations

import math
from typing import Dict, Optional

import numpy as np

from queue_est2 import QueueEstimator2, variants_grid
from vision_bridge_trk3 import QueueTrackObserver


class QueueTrackObserver2(QueueTrackObserver):
    def __init__(self, *a, **kw) -> None:
        super().__init__(*a, **kw)
        self.q_attr: Dict[str, Dict[str, int]] = {}

    def configure_queue(self, info: dict, ground_z: float, variant: Optional[str], feed: bool) -> None:
        pts = info["stop_xy"]
        mid = (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))
        th = math.radians(info["yaw"])
        self.qe = QueueEstimator2(self.K, mid, (math.cos(th), math.sin(th)), variants=variants_grid())
        self.ground_z, self.q_variant, self.q_feed = ground_z, variant, feed

    def queue_counted(self):
        return self.qe.counted() if self.qe is not None and self.qe.t_last is not None else None

    def record_attr(self, t: float, api_info: Dict[str, tuple], counted: Optional[Dict[str, list]]) -> None:
        if counted is None or t < self.warmup or self.cur is None:
            return
        tracks, match, proj = self.cur["tracks"], self.cur["match"], self.cur["proj"]
        tid2actor = {tracks[i]["id"]: proj[j]["id"] for i, j in match.items()}
        tgt = self.target_lane
        api_ids = {aid for aid, (a, v, d) in api_info.items() if a == tgt and v < 0.5 and d <= 50.0}
        for var, tids in counted.items():
            s = self.q_attr.setdefault(var, dict(steps=0, tp=0, dup=0, fp_slow=0, fp_other_app=0, fp_outside=0, fp_unmatched=0, fn=0))
            seen = set()
            for tid in tids:
                aid = tid2actor.get(tid)
                if aid is None:
                    s["fp_unmatched"] += 1
                elif aid in api_ids:
                    if aid in seen:
                        s["dup"] += 1
                    else:
                        s["tp"] += 1; seen.add(aid)
                else:
                    a, v, d = api_info.get(aid, (None, 0.0, 0.0))
                    if a == tgt:
                        s["fp_slow"] += 1
                    elif a is not None:
                        s["fp_other_app"] += 1
                    else:
                        s["fp_outside"] += 1
            s["fn"] += len(api_ids - seen)
            s["steps"] += 1

    def stats(self) -> dict:
        d = super().stats()
        d.update(qattr=self.q_attr)
        return d
