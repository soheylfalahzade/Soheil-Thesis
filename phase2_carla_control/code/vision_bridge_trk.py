"""T4: hybrid perception with a REAL tracker. Class evidence AND track identity come from Ultralytics ByteTrack (det_server_trk.py); the frame is
processed at track_hz (not only once per control step). ORACLE parts (stated in every result): lane, distance and speed of a tracked vehicle are taken from
the CARLA actor that the track overlaps (IoU >= 0.5); the camera sees only the target approach. Emergency observations use the tracker's id ('trk<ID>'), so
ID switches and late track confirmation reach the controller exactly as a real tracker would deliver them (track age restarts on a new id).
False alarms (emergency-class tracks overlapping no actor) are real tracks with real ids, not quantised box positions."""
from __future__ import annotations

import json
import struct
import time
from typing import Dict, Iterable, List, Optional, Tuple

import numpy as np

from perception_noise import EMERGENCY, Observation
from vision_bridge import CLS, DetClient, VisionObserver, iou_one


class TrkClient(DetClient):
    def track(self, bgr: np.ndarray) -> List[List[float]]:
        h, w, _ = bgr.shape
        data = np.ascontiguousarray(bgr).tobytes()
        self.s.sendall(b"TRK1" + struct.pack("!III", w, h, len(data)) + data)
        n = struct.unpack("!I", self._recv(4))[0]
        return json.loads(self._recv(n).decode())


def assign_greedy(tboxes: np.ndarray, pboxes: np.ndarray, iou_min: float = 0.5) -> Dict[int, int]:
    """One-to-one greedy assignment track -> projected actor by descending IoU (ties: lowest indices)."""
    if len(tboxes) == 0 or len(pboxes) == 0:
        return {}
    M = np.stack([iou_one(t, pboxes) for t in tboxes])
    out, used_r, used_c = {}, set(), set()
    while True:
        best, bi = iou_min, None
        for i in range(M.shape[0]):
            if i in used_r:
                continue
            for j in range(M.shape[1]):
                if j not in used_c and M[i, j] >= best and (bi is None or M[i, j] > M[bi]):
                    bi, best = (i, j), M[i, j]
        if bi is None:
            return out
        out[bi[0]] = bi[1]
        used_r.add(bi[0]); used_c.add(bi[1])


class TrackObserver(VisionObserver):
    """Same interface as PerceptionNoise: step(t, dt, vehicles, lanes) -> List[Observation]."""

    def __init__(self, *a, **kw) -> None:
        super().__init__(*a, **kw)
        self.cur: Optional[dict] = None
        self.last_tid: Dict[str, int] = {}
        self.born: Dict[int, float] = {}
        self.sw_all = self.sw_em = 0
        self.trk_frames = self.stale_steps = 0
        self.emerg_age_first: Optional[float] = None
        self.fp_tracks: Dict[int, List[float]] = {}
        self.fp_frames = 0

    # ---- per-frame work (called at track_hz) -------------------------------------------------------------------------
    def track_frame(self, t: float) -> None:
        bgr = self._frame()
        if bgr is None:
            return
        t0 = time.time()
        raw = self.client.track(bgr)
        self.ms += (time.time() - t0) * 1000.0
        self.n_frames += 1
        self.process(t, raw, self._projected())

    def process(self, t: float, raw: List[List[float]], proj: List[dict]) -> None:
        from carla_adapter import cls_of
        self.trk_frames += 1
        tracks = [dict(box=d[:4], conf=float(d[4]), cls=CLS[int(d[5])], id=int(d[6])) for d in raw if int(d[6]) >= 0]
        for tr in tracks:
            self.born.setdefault(tr["id"], t)
        pbox = np.array([p["bbox"] for p in proj], dtype=float).reshape(-1, 4)
        tbox = np.array([tr["box"] for tr in tracks], dtype=float).reshape(-1, 4)
        match = assign_greedy(tbox, pbox, 0.5)
        in_win = t >= self.warmup
        matched_actor = {}
        for ti, pj in match.items():
            aid, tid = proj[pj]["id"], tracks[ti]["id"]
            matched_actor[aid] = ti
            if in_win:
                prev = self.last_tid.get(aid)
                if prev is not None and prev != tid:
                    self.sw_all += 1
                    if cls_of(proj[pj]["type"]) in EMERGENCY:
                        self.sw_em += 1
            self.last_tid[aid] = tid
        fps = []
        for ti, tr in enumerate(tracks):
            if tr["cls"] not in EMERGENCY or tr["conf"] < self.det_conf:
                continue
            if ti in match:
                if cls_of(proj[match[ti]]["type"]) not in EMERGENCY and in_win:
                    self.car_as_emerg_n += 1
                continue
            ious = iou_one(tr["box"], pbox)
            if len(ious) and ious.max() >= 0.3:
                if in_win:
                    self.ambig_emerg_n += 1
            else:
                fps.append(ti)
                if in_win:
                    s = self.fp_tracks.setdefault(tr["id"], [t, t]); s[1] = t
        if fps and in_win:
            self.fp_frames += 1
            self.fp_emerg_frames += 1
            self.fp_emerg_n += len(fps)
        for p in proj:
            if cls_of(p["type"]) not in EMERGENCY or not in_win:
                continue
            self.vis_f += 1
            if self.first_vis_t is None:
                self.first_vis_t = t
            ti = matched_actor.get(p["id"])
            if ti is None or tracks[ti]["conf"] < self.det_conf:
                continue
            self.found_f += 1
            tr = tracks[ti]
            if tr["cls"] in EMERGENCY:
                self.emerg_f += 1
                if self.first_emerg_t is None:
                    self.first_emerg_t = t
                    self.emerg_age_first = t - self.born[tr["id"]]
            if tr["cls"] == cls_of(p["type"]):
                self.cls_f += 1
        self.cur = dict(t=t, tracks=tracks, match=match, proj=proj, fps=fps)

    # ---- per control step ---------------------------------------------------------------------------------------------
    def step(self, t: float, dt: float, vehicles: Iterable[dict], lanes: Iterable[str]) -> List[Observation]:
        gt = {str(v["id"]): v for v in vehicles}
        cur = self.cur
        if cur is None or abs(cur["t"] - t) > 0.5 * max(dt, 1e-3):
            self.stale_steps += 1
        out: List[Observation] = []
        used = set()
        if cur is not None:
            for ti, tr in enumerate(cur["tracks"]):
                if tr["cls"] not in EMERGENCY or tr["conf"] < self.det_conf:
                    continue
                pj = cur["match"].get(ti)
                aid = cur["proj"][pj]["id"] if pj is not None else None
                if aid is not None and aid in gt and aid not in used:
                    out.append(Observation("trk%d" % tr["id"], gt[aid]["lane"], tr["cls"], tr["conf"]))
                    used.add(aid)
        for vid in sorted(gt, key=lambda k: (str(gt[k]["lane"]), round(float(gt[k]["dist_m"]), 2), str(gt[k]["cls"]))):
            if vid not in used:
                out.append(Observation(vid, gt[vid]["lane"], "car", 0.9))
        if cur is not None:
            for ti in cur["fps"]:
                tr = cur["tracks"][ti]
                out.append(Observation("trk%d" % tr["id"], self.target_lane, tr["cls"], tr["conf"], True))
        return out

    def stats(self) -> dict:
        d = super().stats()
        d["perception"] = "hybrid-tracker(ByteTrack via Ultralytics; oracle: lane/distance/speed from the overlapping actor)"
        ages = [b - a for a, b in self.fp_tracks.values()]
        d.update(trk_frames=self.trk_frames, trk_id_switches_all=self.sw_all, trk_id_switches_emerg=self.sw_em,
                 trk_emerg_age_at_first_s=self.emerg_age_first, trk_fp_tracks=len(self.fp_tracks), trk_fp_max_age_s=max(ages) if ages else 0.0,
                 trk_fp_frames=self.fp_frames, trk_stale_steps=self.stale_steps)
        return d
