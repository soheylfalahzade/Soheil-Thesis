"""T4b: TrackObserver + COUNTING diagnostics. Pure addition: observations, controller path and every base statistic are identical to TrackObserver
(test_t4b.py proves it on a seeded random replay). The diagnostics compare, per tracker frame inside the measurement window (t >= warmup), the vehicles
the tracker REPORTS (conf >= det_conf, any class) with the vehicles in view according to the CARLA API.
"In view" = actors whose projected box is >= 50 % inside the image, >= 400 px^2, within max_dist of the camera. NO occlusion test: a vehicle hidden behind
a truck is still 'in view' here, so occlusion shows up as lost recall, not as a smaller denominator.
Counting here is a DIAGNOSTIC only: the controller still receives non-emergency vehicles from the CARLA API (TrackObserver.step), so these numbers say
how well a tracker WOULD count on the camera approach, not what the controller used."""
from __future__ import annotations

from typing import Dict, Set

from vision_bridge_trk import TrackObserver


class CountingTrackObserver(TrackObserver):
    def __init__(self, *a, **kw) -> None:
        super().__init__(*a, **kw)
        self.c_frames = self.c_actor = self.c_rep = self.c_match = self.c_unmatched = 0
        self.c_abs = self.c_sgn = 0
        self.c_ids_of: Dict[str, Set[int]] = {}
        self.c_actors: Set[str] = set()
        self.c_rep_ids: Set[int] = set()

    def process(self, t: float, raw, proj) -> None:
        super().process(t, raw, proj)
        if t < self.warmup or self.cur is None:
            return
        tracks, match = self.cur["tracks"], self.cur["match"]
        rep = [i for i, tr in enumerate(tracks) if tr["conf"] >= self.det_conf]
        mrep = [i for i in rep if i in match]
        self.c_frames += 1
        self.c_actor += len(proj)
        self.c_rep += len(rep)
        self.c_match += len(mrep)
        self.c_unmatched += len(rep) - len(mrep)
        self.c_abs += abs(len(rep) - len(proj))
        self.c_sgn += len(rep) - len(proj)
        for p in proj:
            self.c_actors.add(p["id"])
        for i in rep:
            self.c_rep_ids.add(tracks[i]["id"])
        for i in mrep:
            self.c_ids_of.setdefault(proj[match[i]]["id"], set()).add(tracks[i]["id"])

    def stats(self) -> dict:
        d = super().stats()
        n = max(self.c_frames, 1)
        tracked = list(self.c_ids_of.values())
        d.update(cnt_frames=self.c_frames, cnt_actor_mean=self.c_actor / n, cnt_reported_mean=self.c_rep / n,
                 cnt_mae=self.c_abs / n, cnt_bias=self.c_sgn / n,
                 cnt_recall=(self.c_match / self.c_actor) if self.c_actor else None,
                 cnt_unmatched_per_frame=self.c_unmatched / n,
                 cnt_unique_actors=len(self.c_actors), cnt_unique_ids=len(self.c_rep_ids),
                 cnt_id_ratio=(len(self.c_rep_ids) / len(self.c_actors)) if self.c_actors else None,
                 cnt_ids_per_tracked_actor=(sum(len(s) for s in tracked) / len(tracked)) if tracked else None)
        return d
