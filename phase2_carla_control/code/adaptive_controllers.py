"""Open Problem P controllers: Biased Max-Pressure (bmp_fixed) and Fuzzy Gain-Scheduled B-MP (fuzzy_bmp)."""
from __future__ import annotations

import dataclasses
import json
import os
from typing import Dict, Mapping, Optional, Tuple

from fuzzy_core import TSK, ramp_down, ramp_up, tri
from junction_controller import DEGRADED, FuzzyJunctionController, _clamp
from junction_model import JunctionConfig, JunctionObs

BMP_DEFAULT = dict(min_green=8.0, max_green=65.0, switch_bias=2.5, wait_free=20.0, wait_gain=0.25, down_w=1.0)
FUZZY_BMP_DEFAULT = dict(mg_light=6.5, mg_heavy=14.0, max_green=70.0, bias_light=0.5, bias_heavy=6.0,
                         degraded_extra_bias=2.0, wait_boost_max=8.0, q_sat_ref=32.0, down_w=1.0)

def _merge(default: Mapping[str, float], given: Optional[Mapping[str, float]], name: str) -> Dict[str, float]:
    out = dict(default)
    for k, v in (given or {}).items():
        if k not in default:
            raise ValueError(f"{name}: unknown parameter {k}")
        out[k] = float(v)
    return out

def validate_bmp(p: Mapping[str, float]) -> None:
    if not (4.0 <= p["min_green"] <= p["max_green"] <= 120.0):
        raise ValueError("need 4 <= min_green <= max_green <= 120")
    if not (0.0 <= p["switch_bias"] <= 20.0):
        raise ValueError("switch_bias out of range")
    if not (0.0 <= p["wait_free"] <= 90.0) or not (0.0 <= p["wait_gain"] <= 2.0):
        raise ValueError("wait params out of range")
    if not (0.0 <= p["down_w"] <= 3.0):
        raise ValueError("down_w out of range")

def validate_fuzzy_bmp(p: Mapping[str, float]) -> None:
    if not (4.0 <= p["mg_light"] <= p["mg_heavy"] <= p["max_green"] <= 120.0):
        raise ValueError("need 4 <= mg_light <= mg_heavy <= max_green <= 120")
    if not (0.0 <= p["bias_light"] <= p["bias_heavy"] <= 25.0):
        raise ValueError("need 0 <= bias_light <= bias_heavy <= 25")
    if not (0.0 <= p["degraded_extra_bias"] <= 10.0):
        raise ValueError("degraded_extra_bias out of range")
    if not (0.0 <= p["wait_boost_max"] <= 25.0) or not (5.0 <= p["q_sat_ref"] <= 100.0):
        raise ValueError("wait_boost_max or q_sat_ref out of range")
    if not (0.0 <= p["down_w"] <= 3.0):
        raise ValueError("down_w out of range")

def build_scheduler_tsk(p: Mapping[str, float]) -> Tuple[TSK, TSK, TSK]:
    sets_sat = {
        "sat": {"LIGHT": ramp_down(0.15, 0.45), "MED": tri(0.20, 0.50, 0.80), "HEAVY": ramp_up(0.55, 0.90)},
        "down": {"FREE": ramp_down(0.35, 0.65), "FULL": ramp_up(0.60, 0.90)},
    }
    bl, bh = p["bias_light"], p["bias_heavy"]
    bm = 0.5 * (bl + bh)
    bias_tsk = TSK(sets_sat, [
        ({"sat": "LIGHT", "down": "FREE"}, bl),
        ({"sat": "LIGHT", "down": "FULL"}, bm),
        ({"sat": "MED", "down": "FREE"}, bm),
        ({"sat": "MED", "down": "FULL"}, 0.75 * bh + 0.25 * bl),
        ({"sat": "HEAVY"}, bh),
    ], default=bm)
    ml, mh = p["mg_light"], p["mg_heavy"]
    mm = 0.5 * (ml + mh)
    mg_tsk = TSK({"sat": sets_sat["sat"]}, [({"sat": "LIGHT"}, ml), ({"sat": "MED"}, mm), ({"sat": "HEAVY"}, mh)], default=mm)
    sets_wait = {
        "wait": {"SHORT": ramp_down(0.20, 0.45), "MED": tri(0.25, 0.50, 0.75), "LONG": ramp_up(0.55, 0.90)},
        "down": {"FREE": ramp_down(0.40, 0.70), "FULL": ramp_up(0.65, 0.92)},
    }
    wb = p["wait_boost_max"]
    wait_tsk = TSK(sets_wait, [
        ({"wait": "SHORT"}, 0.0),
        ({"wait": "MED", "down": "FREE"}, 0.35 * wb),
        ({"wait": "MED", "down": "FULL"}, 0.10 * wb),
        ({"wait": "LONG", "down": "FREE"}, wb),
        ({"wait": "LONG", "down": "FULL"}, 0.25 * wb),
    ], default=0.0)
    return bias_tsk, mg_tsk, wait_tsk

class BiasedMPController(FuzzyJunctionController):
    def __init__(self, cfg: JunctionConfig, params: Optional[Mapping[str, float]] = None, phase0: Optional[int] = 0) -> None:
        self.p = _merge(BMP_DEFAULT, params, "bmp_fixed")
        validate_bmp(self.p)
        cfg = dataclasses.replace(cfg, min_green_s=max(4.0, self.p["min_green"]), max_green_s=self.p["max_green"])
        super().__init__(cfg, phase0=phase0)
        self._dt, self._obs = 1.0, None

    def step(self, obs: JunctionObs, dt: float):
        self._dt, self._obs = dt, obs
        return super().step(obs, dt)

    def _raw_phase_metrics(self, obs: JunctionObs) -> Tuple[Dict[int, float], Dict[int, float], Dict[int, float]]:
        q, w, down_max = {}, {}, {}
        for p, apps in self.cfg.phases.items():
            present = [obs.approaches[a] for a in apps if a in obs.approaches]
            q_sum = float(sum(a.queue for a in present))
            down_veh, d_occ = 0.0, 0.0
            for a in apps:
                occ = self._downstream(a, obs.t)
                d_occ = max(d_occ, occ)
                if self._out_links.get(a) and a in obs.approaches:
                    down_veh += obs.approaches[a].capacity * occ
            q[p] = q_sum - self.p["down_w"] * down_veh
            w[p] = max((a.wait_s for a in present), default=0.0)
            down_max[p] = d_occ
        return q, w, down_max

    def _pressures(self, obs: JunctionObs) -> Dict[int, float]:
        return self._raw_phase_metrics(obs)[0]

    def _fuzzy_target(self, pressure: Dict[int, float], mode: str) -> Tuple[int, str]:
        cfg = self.cfg
        cur, t_in = self._current()
        others = [p for p in sorted(cfg.phases) if p != cur]
        if not others:
            return cur, "single phase"
        q, w, _ = self._raw_phase_metrics(self._obs)
        score = {p: q[p] + self.p["wait_gain"] * max(0.0, w[p] - self.p["wait_free"]) for p in cfg.phases}
        best = max(others, key=lambda p: (score[p], w[p], -p))
        if self._yellow_left <= 0.0 and t_in + self._dt >= cfg.max_green_s:
            return best, f"max green {cfg.max_green_s:.0f}s reached"
        if t_in + self._dt < self.p["min_green"]:
            return cur, f"bmp min_green hold ({t_in:.0f}s)"
        bias = self.p["switch_bias"] + (1.5 if mode == DEGRADED else 0.0)
        if score[best] - score[cur] > bias:
            return best, f"bmp switch {score[best]:.2f} > {score[cur]:.2f}+{bias:.2f}"
        return cur, f"bmp keep ({score[cur]:.2f})"

class FuzzyBMPController(BiasedMPController):
    def __init__(self, cfg: JunctionConfig, params: Optional[Mapping[str, float]] = None, phase0: Optional[int] = 0) -> None:
        self.fp = _merge(FUZZY_BMP_DEFAULT, params, "fuzzy_bmp")
        validate_fuzzy_bmp(self.fp)
        bmp_equiv = dict(min_green=self.fp["mg_light"], max_green=self.fp["max_green"],
                         switch_bias=self.fp["bias_light"], wait_free=20.0, wait_gain=0.0, down_w=self.fp["down_w"])
        super().__init__(cfg, params=bmp_equiv, phase0=phase0)
        self._bias_tsk, self._mg_tsk, self._wait_tsk = build_scheduler_tsk(self.fp)

    def _fuzzy_target(self, pressure: Dict[int, float], mode: str) -> Tuple[int, str]:
        cfg = self.cfg
        cur, t_in = self._current()
        others = [p for p in sorted(cfg.phases) if p != cur]
        if not others:
            return cur, "single phase"
        q, w, down_max = self._raw_phase_metrics(self._obs)
        q_tot = sum(max(0.0, sum(self._obs.approaches[a].queue for a in apps if a in self._obs.approaches))
                    for apps in cfg.phases.values())
        sat = _clamp(q_tot / self.fp["q_sat_ref"], 0.0, 1.0)
        score = {p: q[p] + self._wait_tsk.infer({"wait": _clamp(w[p] / 60.0, 0.0, 1.0), "down": _clamp(down_max[p], 0.0, 1.0)}) for p in cfg.phases}
        best = max(others, key=lambda p: (score[p], w[p], -p))
        if self._yellow_left <= 0.0 and t_in + self._dt >= cfg.max_green_s:
            return best, f"max green {cfg.max_green_s:.0f}s reached"
        eff_mg = self._mg_tsk.infer({"sat": sat})
        if t_in + self._dt < eff_mg:
            return cur, f"fuzzy-bmp min_green hold ({t_in:.0f}<{eff_mg:.1f}s)"
        stay_bias = self._bias_tsk.infer({"sat": sat, "down": _clamp(down_max[best], 0.0, 1.0)})
        if mode == DEGRADED:
            stay_bias += self.fp["degraded_extra_bias"]
        if score[best] - score[cur] > stay_bias:
            return best, f"fuzzy-bmp switch {score[best]:.2f} > {score[cur]:.2f}+{stay_bias:.2f}"
        return cur, f"fuzzy-bmp keep (sat={sat:.2f}, bias={stay_bias:.2f})"

def load_adaptive_params(name: str) -> Optional[dict]:
    path = os.environ.get("P2_VARIANT_PARAMS", "")
    return json.load(open(path, encoding="utf-8")).get(name) if (path and os.path.exists(path)) else None

def make_adaptive_policy(name: str, cfg: JunctionConfig, params: Optional[Mapping[str, float]] = None):
    p = params if params is not None else load_adaptive_params(name)
    if name == "bmp_fixed":
        return BiasedMPController(cfg, p, phase0=0)
    if name == "fuzzy_bmp":
        return FuzzyBMPController(cfg, p, phase0=0)
    raise ValueError(f"unknown adaptive policy {name}")

def make_toy_adaptive(name: str, params: Optional[Mapping[str, float]] = None, seed: int = 0, n: int = 3,
                      hops: int = 1, delay_s: float = 0.0, drop_p: float = 0.0):
    from coordination import MessageBus, NetworkController
    from toy_sim import FuzzyPolicy, make_cfg, names
    pol = FuzzyPolicy(seed=seed, n=n, hops=hops, delay_s=delay_s, drop_p=drop_p)
    ctl = {nm: make_adaptive_policy(name, make_cfg(j, n, hops), params) for j, nm in enumerate(names(n))}
    pol.net = NetworkController(ctl, MessageBus(delay_s=delay_s, drop_p=drop_p, seed=seed))
    return pol